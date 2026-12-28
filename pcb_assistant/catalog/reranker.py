"""Local ONNX Cross-Encoder Reranker (BGE-reranker-base) + Non-Process Noise Suppressor.

Runs INT8-quantized ``BAAI/bge-reranker-base`` on CPU via ``onnxruntime`` + ``tokenizers``
over the Top-K coarse candidates returned by LanceDB + SQLite RRF fusion. Also applies a
deterministic PCB-process noise penalty so non-engineering OCR clutter (shipping schedules,
HR/shareholder forms, chat timestamp screenshots) cannot hijack Top-3 engineering answers.
"""
from __future__ import annotations

import math
from pathlib import Path
import re
import threading
from urllib.request import Request, urlopen

try:
    import numpy as np
except ImportError:
    np = None

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RERANKER_DIR = REPO_ROOT / ".private" / "models" / "bge-reranker-base"
BGE_RERANKER_NAME = "BAAI/bge-reranker-base"

_RERANKER_MIRRORS = (
    "https://hf-mirror.com/Xenova/bge-reranker-base/resolve/main",
    "https://huggingface.co/Xenova/bge-reranker-base/resolve/main",
)
_RERANKER_FILES = (
    ("onnx/model_quantized.onnx", "model_quantized.onnx"),
    ("tokenizer.json", "tokenizer.json"),
)

# Non-engineering administrative / clutter OCR patterns that should be demoted
_NOISE_PATTERNS: tuple[tuple[re.Pattern, float], ...] = (
    (re.compile(r"(股东或员工|离职员工|行动电话|传真号码|身份证号|填表时无)"), 0.42),
    (re.compile(r"(交[貨货]日期及[數数]量|目前站[别別]及|重要量[產产]|[进進]度正常|4067PCS)"), 0.48),
    (re.compile(r"((?:上午|下午)\s*\d{1,2}:\d{2}.*(?:上午|下午)\s*\d{1,2}:\d{2}|@[实實]体|设计一课\(\d+\))"), 0.50),
    (re.compile(r"(多次反[馈饋]没人[关關]心|沒人關|沒有停線給廠商處理)"), 0.58),
    (re.compile(r"(列1=製程代碼.*列2=製程名稱.*列3=子製程代碼)"), 0.65),
)

_PROCESS_SIGNAL_RE = re.compile(
    r"(压合|壓合|升温速率|升溫速率|固化|保温|保溫|白斑|分层|分層|爆板|起泡|缺胶|缺膠|翘曲|翹曲|空洞|"
    r"层偏|層偏|涨缩|漲縮|靶标|靶標|叠构|疊構|半固化片|棕化|烘烤|切片|金相|粉红圈|粉紅圈|"
    r"IPC-|TDS|T260|T288|DSC|CAF|Tg|CTE|RC%|psi|MPa|kg/cm|1080|2116|7628|106|3313|IT-180|S1000|Megtron|EM-8|TU-872|RO4350)",
    re.IGNORECASE,
)

_SESSION_LOCK = threading.Lock()
_CACHED_RERANKER: "OnnxBgeReranker | None" = None
_CACHED_RERANKER_DIR: str | None = None


def noise_penalty_multiplier(title: str, text: str) -> float:
    """Return a multiplier in [0.38, 1.08] that demotes non-process OCR clutter."""
    combined = f"{title or ''}\n{(text or '')[:1200]}"
    mult = 1.0
    for pat, penalty in _NOISE_PATTERNS:
        if pat.search(combined):
            mult = min(mult, penalty)

    # Slight boost when document has rich PCB process terminology and isn't noise
    proc_hits = len(_PROCESS_SIGNAL_RE.findall(combined))
    if mult >= 0.99 and proc_hits >= 3:
        mult = 1.06
    elif mult < 0.7 and proc_hits >= 4:
        # Don't over-penalize if it genuinely contains dense PCB process data
        mult = min(0.82, mult + 0.25)
    return mult


def reranker_model_available(model_dir: Path = DEFAULT_RERANKER_DIR) -> bool:
    d = Path(model_dir)
    has_onnx = (d / "model_quantized.onnx").is_file() or (d / "model.onnx").is_file()
    return has_onnx and (d / "tokenizer.json").is_file()


class OnnxBgeReranker:
    """CPU ONNXRuntime Cross-Encoder reranker for Chinese/English PCB queries."""

    def __init__(self, model_dir: Path):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.model_dir = Path(model_dir)
        model_file = self.model_dir / "model_quantized.onnx"
        if not model_file.is_file():
            model_file = self.model_dir / "model.onnx"
        tok_file = self.model_dir / "tokenizer.json"
        if not model_file.is_file() or not tok_file.is_file():
            raise FileNotFoundError(f"ONNX reranker files missing in {self.model_dir}")

        raw_tok = Tokenizer.from_file(str(tok_file))
        # Support both tokenizers 1.x (tok.compile()) and 0.x (tok.encode_batch())
        self.tokenizer = raw_tok.compile() if hasattr(raw_tok, "compile") else raw_tok
        self.pad_id = 1
        try:
            pid = self.tokenizer.token_to_id("<pad>")
            if pid is not None:
                self.pad_id = int(pid)
        except Exception:
            pass

        opts = ort.SessionOptions()
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.session = ort.InferenceSession(
            str(model_file),
            sess_options=opts,
            providers=["CPUExecutionProvider"],
        )
        self.input_names = {inp.name for inp in self.session.get_inputs()}

    def score_pairs(
        self,
        query: str,
        passages: list[str],
        *,
        batch_size: int = 8,
        max_length: int = 160,
    ) -> list[float]:
        if not passages or np is None:
            return []
        pairs = [(query, (p or "")[:360]) for p in passages]
        scores: list[float] = []
        for start in range(0, len(pairs), max(1, batch_size)):
            batch = pairs[start : start + batch_size]
            encs = self.tokenizer.encode_batch(batch)
            seqs = [list(e.ids)[:max_length] for e in encs]
            max_len = max((len(s) for s in seqs), default=2)
            b_n = len(seqs)
            input_ids = np.full((b_n, max_len), self.pad_id, dtype=np.int64)
            attention_mask = np.zeros((b_n, max_len), dtype=np.int64)
            for i, s in enumerate(seqs):
                L = len(s)
                input_ids[i, :L] = s
                attention_mask[i, :L] = 1
            feeds = {"input_ids": input_ids, "attention_mask": attention_mask}
            if "token_type_ids" in self.input_names:
                feeds["token_type_ids"] = np.zeros((b_n, max_len), dtype=np.int64)
            logits = self.session.run(None, feeds)[0]
            flat = logits.reshape(-1).tolist()
            for x in flat:
                if x >= 0:
                    prob = 1.0 / (1.0 + math.exp(-float(x)))
                else:
                    ex = math.exp(float(x))
                    prob = ex / (1.0 + ex)
                scores.append(prob)
        return scores


def get_onnx_reranker(model_dir: Path = DEFAULT_RERANKER_DIR) -> OnnxBgeReranker | None:
    global _CACHED_RERANKER, _CACHED_RERANKER_DIR
    resolved = str(Path(model_dir).expanduser().resolve())
    with _SESSION_LOCK:
        if _CACHED_RERANKER is not None and _CACHED_RERANKER_DIR == resolved:
            return _CACHED_RERANKER
        if not reranker_model_available(Path(resolved)):
            return None
        try:
            _CACHED_RERANKER = OnnxBgeReranker(Path(resolved))
            _CACHED_RERANKER_DIR = resolved
            return _CACHED_RERANKER
        except Exception:
            return None


def download_bge_reranker(
    model_dir: Path = DEFAULT_RERANKER_DIR,
    *,
    timeout_seconds: int = 180,
) -> dict:
    """Download INT8-quantized BGE-reranker-base ONNX + tokenizer.json into .private/models/."""
    target_dir = Path(model_dir).expanduser().resolve()
    target_dir.mkdir(parents=True, exist_ok=True)
    if reranker_model_available(target_dir):
        return {"status": "already_present", "model_dir": str(target_dir), "model": BGE_RERANKER_NAME}

    downloaded: dict[str, int] = {}
    last_err: str | None = None
    for remote_rel, local_name in _RERANKER_FILES:
        dest = target_dir / local_name
        if dest.is_file() and dest.stat().st_size > 1024:
            downloaded[local_name] = dest.stat().st_size
            continue
        ok = False
        for base in _RERANKER_MIRRORS:
            url = f"{base}/{remote_rel}"
            tmp_dest = dest.with_suffix(dest.suffix + ".part")
            try:
                req = Request(url, headers={"User-Agent": "pcb-assistant/2.0"})
                with urlopen(req, timeout=timeout_seconds) as resp, tmp_dest.open("wb") as out:
                    while True:
                        buf = resp.read(65536)
                        if not buf:
                            break
                        out.write(buf)
                tmp_dest.replace(dest)
                downloaded[local_name] = dest.stat().st_size
                ok = True
                break
            except Exception as exc:
                last_err = f"{url}: {exc}"
                tmp_dest.unlink(missing_ok=True)
        if not ok:
            raise RuntimeError(f"Failed to download {local_name}: {last_err}")

    return {
        "status": "downloaded",
        "model_dir": str(target_dir),
        "model": BGE_RERANKER_NAME,
        "files": downloaded,
    }


def rerank_search_results(
    query: str,
    results: list[dict],
    *,
    top_k: int = 16,
    model_dir: Path = DEFAULT_RERANKER_DIR,
) -> list[dict]:
    """Rerank Top-K search results using local ONNX Cross-Encoder + PCB noise suppression."""
    if not results or not (query or "").strip():
        return results

    head = [dict(r) for r in results[:top_k]]
    tail = list(results[top_k:])

    reranker = get_onnx_reranker(model_dir)
    passages = [f"{r.get('title') or ''}\n{r.get('preview') or ''}" for r in head]
    ce_scores: list[float] | None = None
    if reranker is not None:
        try:
            ce_scores = reranker.score_pairs(query, passages)
        except Exception:
            ce_scores = None

    # Base rank prior (1.0 -> 0.25)
    n_head = max(1, len(head))
    scored: list[tuple[float, int, dict]] = []
    for idx, item in enumerate(head):
        rank_prior = 1.0 - (idx / max(n_head, 1)) * 0.65
        noise_mult = noise_penalty_multiplier(str(item.get("title") or ""), str(item.get("preview") or ""))
        if ce_scores is not None and idx < len(ce_scores):
            ce_p = float(ce_scores[idx])
            final_s = (0.72 * ce_p + 0.28 * rank_prior) * noise_mult
            item["rerank_score"] = round(final_s, 4)
        else:
            final_s = rank_prior * noise_mult
            item["rerank_score"] = round(final_s, 4)
        scored.append((final_s, idx, item))

    scored.sort(key=lambda t: (-t[0], t[1]))
    return [t[2] for t in scored] + tail

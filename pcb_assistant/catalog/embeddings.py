"""Local ONNX Chinese dense embedding engine (BGE-small-zh-v1.5) with zero-dependency fallback.

Runs INT8-quantized ``BAAI/bge-small-zh-v1.5`` directly on ``onnxruntime`` + ``numpy``
with a pure-Python WordPiece tokenizer (zero PyTorch / transformers dependency).
When local ONNX weights are absent (e.g. air-gapped CI / unit tests), transparently
falls back to deterministic ``local_semantic_hash`` embeddings so all tests stay fast
and 100% offline.
"""
from __future__ import annotations

from pathlib import Path
import threading
import unicodedata
from urllib.request import Request, urlopen

try:
    import numpy as np
except ImportError:  # Pure stdlib fallback on minimal CI environments.
    np = None

from pcb_assistant.catalog.vectors import (
    DEFAULT_HASH_DIM,
    embed_local_semantic,
    embed_openai_compatible,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ONNX_MODEL_DIR = REPO_ROOT / ".private" / "models" / "bge-small-zh-v1.5"
BGE_SMALL_ZH_NAME = "BAAI/bge-small-zh-v1.5"
BGE_SMALL_ZH_DIM = 512
BGE_ZH_QUERY_PREFIX = "为这个句子生成表示以用于检索相关文章："

_MODEL_MIRROR_URLS = (
    "https://hf-mirror.com/Xenova/bge-small-zh-v1.5/resolve/main",
    "https://huggingface.co/Xenova/bge-small-zh-v1.5/resolve/main",
)
_MODEL_FILES = (
    ("onnx/model_quantized.onnx", "model_quantized.onnx"),
    ("vocab.txt", "vocab.txt"),
)

_SESSION_LOCK = threading.Lock()
_CACHED_ENCODER: "OnnxBgeEncoder | None" = None
_CACHED_MODEL_DIR: str | None = None


def _is_cjk_char(ch: str) -> bool:
    cp = ord(ch)
    return (
        (0x4E00 <= cp <= 0x9FFF)
        or (0x3400 <= cp <= 0x4DBF)
        or (0x20000 <= cp <= 0x2A6DF)
        or (0xF900 <= cp <= 0xFAFF)
        or (0x2F800 <= cp <= 0x2FA1F)
    )


def _is_punctuation(ch: str) -> bool:
    cp = ord(ch)
    if (33 <= cp <= 47) or (58 <= cp <= 64) or (91 <= cp <= 96) or (123 <= cp <= 126):
        return True
    return unicodedata.category(ch).startswith("P")


class PureWordPieceTokenizer:
    """Minimal, fast BERT/BGE WordPiece tokenizer in pure Python (zero HF dependency)."""

    def __init__(self, vocab_path: Path):
        self.vocab: dict[str, int] = {}
        with Path(vocab_path).open("r", encoding="utf-8") as fh:
            for idx, line in enumerate(fh):
                tok = line.rstrip("\r\n")
                if tok:
                    self.vocab[tok] = idx
        self.cls_id = self.vocab.get("[CLS]", 101)
        self.sep_id = self.vocab.get("[SEP]", 102)
        self.pad_id = self.vocab.get("[PAD]", 0)
        self.unk_id = self.vocab.get("[UNK]", 100)

    def _basic_tokenize(self, text: str) -> list[str]:
        out: list[str] = []
        buf: list[str] = []
        for ch in (text or "").lower():
            if ch.isspace() or unicodedata.category(ch).startswith("C"):
                if buf:
                    out.append("".join(buf))
                    buf = []
                continue
            if _is_cjk_char(ch) or _is_punctuation(ch):
                if buf:
                    out.append("".join(buf))
                    buf = []
                out.append(ch)
            else:
                buf.append(ch)
        if buf:
            out.append("".join(buf))
        return out

    def _wordpiece(self, token: str) -> list[int]:
        if token in self.vocab:
            return [self.vocab[token]]
        if len(token) > 64:
            return [self.unk_id]
        sub_ids: list[int] = []
        start = 0
        n = len(token)
        while start < n:
            end = n
            found = None
            while start < end:
                piece = token[start:end] if start == 0 else ("##" + token[start:end])
                tid = self.vocab.get(piece)
                if tid is not None:
                    found = tid
                    break
                end -= 1
            if found is None:
                return [self.unk_id]
            sub_ids.append(found)
            start = end
        return sub_ids

    def encode_batch(self, texts: list[str], *, max_length: int = 256) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        seqs: list[list[int]] = []
        max_len = 2
        limit = max(8, max_length - 2)
        for text in texts:
            ids = [self.cls_id]
            for tok in self._basic_tokenize(text):
                ids.extend(self._wordpiece(tok))
                if len(ids) - 1 >= limit:
                    ids = ids[: limit + 1]
                    break
            ids.append(self.sep_id)
            seqs.append(ids)
            if len(ids) > max_len:
                max_len = len(ids)

        batch_n = len(seqs)
        input_ids = np.full((batch_n, max_len), self.pad_id, dtype=np.int64)
        attention_mask = np.zeros((batch_n, max_len), dtype=np.int64)
        token_type_ids = np.zeros((batch_n, max_len), dtype=np.int64)
        for i, seq in enumerate(seqs):
            L = len(seq)
            input_ids[i, :L] = seq
            attention_mask[i, :L] = 1
        return input_ids, attention_mask, token_type_ids


class OnnxBgeEncoder:
    """CPU ONNXRuntime encoder for BGE-small-zh-v1.5 (512-dim L2-normalized vectors)."""

    def __init__(self, model_dir: Path):
        import onnxruntime as ort

        self.model_dir = Path(model_dir)
        model_file = self.model_dir / "model_quantized.onnx"
        if not model_file.is_file():
            model_file = self.model_dir / "model.onnx"
        vocab_file = self.model_dir / "vocab.txt"
        if not model_file.is_file() or not vocab_file.is_file():
            raise FileNotFoundError(f"ONNX model or vocab missing in {self.model_dir}")
        self.tokenizer = PureWordPieceTokenizer(vocab_file)
        opts = ort.SessionOptions()
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.session = ort.InferenceSession(
            str(model_file),
            sess_options=opts,
            providers=["CPUExecutionProvider"],
        )
        self.input_names = {inp.name for inp in self.session.get_inputs()}
        out_shape = self.session.get_outputs()[0].shape
        self.dim = int(out_shape[-1]) if (out_shape and isinstance(out_shape[-1], int)) else BGE_SMALL_ZH_DIM

    def encode(
        self,
        texts: list[str],
        *,
        is_query: bool = False,
        batch_size: int = 32,
        max_length: int = 192,
    ) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        prepared = [
            (BGE_ZH_QUERY_PREFIX + (t or "")) if is_query else (t or "")
            for t in texts
        ]
        n = len(prepared)
        # Sort by character length so batches minimize padding waste (O(L^2) attention speedup on CPU)
        order = sorted(range(n), key=lambda i: len(prepared[i]))
        out = np.empty((n, self.dim), dtype=np.float32)
        for start in range(0, n, max(1, batch_size)):
            idxs = order[start : start + batch_size]
            batch = [prepared[i] for i in idxs]
            input_ids, attention_mask, token_type_ids = self.tokenizer.encode_batch(
                batch, max_length=max_length
            )
            feeds = {
                "input_ids": input_ids,
                "attention_mask": attention_mask,
            }
            if "token_type_ids" in self.input_names:
                feeds["token_type_ids"] = token_type_ids
            outputs = self.session.run(None, feeds)
            hidden = outputs[0]
            # BGE uses [CLS] token pooling (shape [B, seq, dim] -> [B, dim])
            cls_emb = hidden[:, 0, :].astype(np.float32) if hidden.ndim == 3 else hidden.astype(np.float32)
            norms = np.linalg.norm(cls_emb, axis=1, keepdims=True)
            norms = np.where(norms > 1e-12, norms, 1.0)
            normed = cls_emb / norms
            for row_i, orig_i in enumerate(idxs):
                out[orig_i] = normed[row_i]
        return out


def onnx_model_available(model_dir: Path = DEFAULT_ONNX_MODEL_DIR) -> bool:
    d = Path(model_dir)
    has_model = (d / "model_quantized.onnx").is_file() or (d / "model.onnx").is_file()
    return has_model and (d / "vocab.txt").is_file()


def get_onnx_encoder(model_dir: Path = DEFAULT_ONNX_MODEL_DIR) -> OnnxBgeEncoder | None:
    global _CACHED_ENCODER, _CACHED_MODEL_DIR
    resolved = str(Path(model_dir).expanduser().resolve())
    with _SESSION_LOCK:
        if _CACHED_ENCODER is not None and _CACHED_MODEL_DIR == resolved:
            return _CACHED_ENCODER
        if not onnx_model_available(Path(resolved)):
            return None
        try:
            _CACHED_ENCODER = OnnxBgeEncoder(Path(resolved))
            _CACHED_MODEL_DIR = resolved
            return _CACHED_ENCODER
        except Exception:
            return None


def download_bge_small_zh(
    model_dir: Path = DEFAULT_ONNX_MODEL_DIR,
    *,
    timeout_seconds: int = 120,
) -> dict:
    """Download INT8-quantized BGE-small-zh-v1.5 ONNX weights + vocab (~25 MB total)."""
    target_dir = Path(model_dir).expanduser().resolve()
    target_dir.mkdir(parents=True, exist_ok=True)
    if onnx_model_available(target_dir):
        return {
            "status": "already_present",
            "model_dir": str(target_dir),
            "model": BGE_SMALL_ZH_NAME,
            "dim": BGE_SMALL_ZH_DIM,
        }

    downloaded: dict[str, int] = {}
    last_err: str | None = None
    for remote_rel, local_name in _MODEL_FILES:
        dest = target_dir / local_name
        if dest.is_file() and dest.stat().st_size > 1024:
            downloaded[local_name] = dest.stat().st_size
            continue
        ok = False
        for base in _MODEL_MIRROR_URLS:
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
        "model": BGE_SMALL_ZH_NAME,
        "dim": BGE_SMALL_ZH_DIM,
        "files": downloaded,
    }


def embed_texts(
    texts: list[str],
    *,
    backend: str = "auto",
    is_query: bool = False,
    model_dir: Path = DEFAULT_ONNX_MODEL_DIR,
    base_url: str = "",
    model: str = "",
    api_key: str = "",
    dim: int = DEFAULT_HASH_DIM,
    batch_size: int = 32,
) -> tuple[np.ndarray, str, str, int]:
    """Embed texts using ONNX BGE-small-zh, OpenAI API, or local semantic hash.

    Returns ``(matrix_float32, resolved_backend, resolved_model_name, resolved_dim)``.
    """
    choice = (backend or "auto").strip().lower()
    if choice in ("auto", "onnx", "onnx_bge"):
        enc = get_onnx_encoder(model_dir)
        if enc is not None:
            mat = enc.encode(texts, is_query=is_query, batch_size=batch_size)
            return mat, "onnx_bge", BGE_SMALL_ZH_NAME, enc.dim
        if choice in ("onnx", "onnx_bge"):
            raise RuntimeError(f"onnx_model_not_found: {model_dir}")

    if choice == "openai_compatible":
        vecs = embed_openai_compatible(texts, base_url=base_url, model=model, api_key=api_key)
        mat = np.asarray(vecs, dtype=np.float32)
        rdim = int(mat.shape[1]) if mat.ndim == 2 and mat.shape[0] > 0 else dim
        return mat, "openai_compatible", model or "openai-embeddings", rdim

    # Deterministic zero-dependency offline fallback
    if not texts:
        return np.zeros((0, dim), dtype=np.float32), "local_semantic_hash", f"pcb-concept-hash-d{dim}", dim
    mat = np.asarray([embed_local_semantic(t, dim=dim) for t in texts], dtype=np.float32)
    return mat, "local_semantic_hash", f"pcb-concept-hash-d{dim}", dim

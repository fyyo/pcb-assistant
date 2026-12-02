"""External Sidecar semantic vector index and BM25+Vector RRF hybrid reranking.

Stored strictly as ``<catalog_dir>/sidecar_vectors.sqlite3`` outside the
immutable ``catalog.sqlite3`` baseline so delivery SHA-256 verification and
read-only guarantees remain 100% untouched.
"""
from __future__ import annotations

from array import array
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import threading
from urllib.request import Request, urlopen

try:
    import numpy as _np
except ImportError:  # Pure stdlib fallback when numpy is not installed.
    _np = None

from pcb_assistant.catalog.common import CatalogError, DEFAULT_CATALOG, connect_readonly


SIDECAR_FILENAME = "sidecar_vectors.sqlite3"
SIDECAR_SCHEMA_VERSION = 1
DEFAULT_HASH_DIM = 128

# Canonical PCB lamination concept clusters so colloquial descriptions map onto
# shared semantic axes even in zero-model offline mode.
_CONCEPT_CLUSTERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("concept_measling", ("白斑", "微裂纹", "发白", "起雾", "白点", "织纹显露", "measling", "crazing", "weave exposure")),
    ("concept_delam", ("分层", "分層", "爆板", "起泡", "鼓包", "剥离", "离层", "delamination", "blister", "blistering")),
    ("concept_resin_starvation", ("缺胶", "贫胶", "流胶", "干板", "流胶过快", "树脂不足", "resin starvation", "resin flow")),
    ("concept_void", ("空洞", "气泡", "气孔", "针孔", "微孔", "void", "voids", "air trap", "bubble")),
    ("concept_warpage", ("翘曲", "翹曲", "板弯", "板翘", "弓曲", "扭曲", "变形", "warpage", "bow", "twist")),
    ("concept_vacuum", ("真空", "抽真空", "真空度", "负压", "vacuum", "degas")),
    ("concept_pressure", ("压力", "壓力", "加压", "高压", "低压", "卸压", "压合压力", "pressure", "kiss pressure")),
    ("concept_temperature", ("温度", "溫度", "升温", "升温速率", "保温", "固化", "热压", "冷压", "temperature", "cure", "heating rate")),
    ("concept_moisture", ("吸湿", "受潮", "水分", "烘烤", "除湿", "潮湿", "moisture", "baking", "humidity")),
    ("concept_materials", ("半固化片", "pp", "树脂含量", "rc", "流胶量", "rf", "凝胶时间", "gt", "tg", "td", "dk", "df", "cte", "prepreg")),
    ("concept_location_edge", ("板边", "板邊", "边缘", "边角", "外圈", "board edge", "edge")),
    ("concept_location_center", ("板中", "中心区", "内区", "板内", "center")),
    ("concept_location_hole", ("孔区", "孔壁", "过孔", "密集孔", "pth", "via", "hole")),
    ("concept_inspection", ("切片", "金相", "热冲击", "回流焊", "reflow", "microsection", "thermal shock", "tma", "dsc")),
    ("concept_stackup", ("叠构", "疊構", "介厚", "介质厚度", "层数", "铜厚", "铜箔", "stackup", "dielectric")),
)

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9._+-]{1,31}|[\u4e00-\u9fff]{2,}")
_MEM_CACHE_LOCK = threading.Lock()
_MEM_CACHE: dict[str, tuple[tuple[int, int], int, str, list[str], object]] = {}


def sidecar_path(catalog_directory: Path = DEFAULT_CATALOG) -> Path:
    return Path(catalog_directory).expanduser().resolve() / SIDECAR_FILENAME


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash_feature(token: str, dim: int) -> tuple[int, float]:
    digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
    val = int.from_bytes(digest[:4], "little")
    idx = val % dim
    sign = 1.0 if (digest[4] & 1) == 0 else -1.0
    return idx, sign


def embed_local_semantic(text: str, *, dim: int = DEFAULT_HASH_DIM) -> list[float]:
    """Deterministic zero-dependency semantic vector combining concept clusters + n-grams."""
    vec = [0.0] * dim
    cleaned = (text or "").casefold().strip()
    if not cleaned:
        return vec

    # 1. High-weight canonical PCB concept axes (bridges colloquial phrasing)
    for concept_name, aliases in _CONCEPT_CLUSTERS:
        hits = sum(1 for alias in aliases if alias in cleaned)
        if hits:
            idx, sign = _hash_feature("C:" + concept_name, dim)
            vec[idx] += sign * (3.0 + min(2.0, 0.5 * hits))

    # 2. CJK character bigrams + English technical tokens
    for tok in _TOKEN_RE.findall(cleaned[:4000]):
        if "\u4e00" <= tok[0] <= "\u9fff":
            # Add both full CJK span (up to 4 chars) and sliding bigrams
            if len(tok) <= 4:
                idx, sign = _hash_feature("W:" + tok, dim)
                vec[idx] += sign * 1.2
            for i in range(len(tok) - 1):
                bg = tok[i:i + 2]
                idx, sign = _hash_feature("B:" + bg, dim)
                vec[idx] += sign * 0.8
        else:
            idx, sign = _hash_feature("E:" + tok, dim)
            vec[idx] += sign * 1.4

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0.0:
        inv = 1.0 / norm
        vec = [v * inv for v in vec]
    return vec


def embed_openai_compatible(
    texts: list[str],
    *,
    base_url: str,
    model: str,
    api_key: str = "",
    timeout_seconds: int = 30,
) -> list[list[float]]:
    """Call an OpenAI-compatible /v1/embeddings endpoint (e.g. Ollama bge-m3 / cloud API)."""
    endpoint = base_url.rstrip("/")
    if not endpoint.endswith("/embeddings"):
        endpoint += "/embeddings"
    payload = {"model": model, "input": texts}
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "pcb-assistant/6.3",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urlopen(req, timeout=timeout_seconds) as resp:
        data = json.loads(resp.read(16_000_000).decode("utf-8"))
    rows = sorted(data.get("data") or [], key=lambda item: item.get("index", 0))
    vectors: list[list[float]] = []
    for row in rows:
        raw = [float(x) for x in (row.get("embedding") or [])]
        norm = math.sqrt(sum(v * v for v in raw))
        if norm > 0.0:
            inv = 1.0 / norm
            raw = [v * inv for v in raw]
        vectors.append(raw)
    if len(vectors) != len(texts):
        raise CatalogError("embedding_count_mismatch")
    return vectors


def _pack_f32(values: list[float]) -> bytes:
    arr = array("f", values)
    return arr.tobytes()


def _unpack_f32(blob: bytes) -> list[float]:
    arr = array("f")
    arr.frombytes(blob)
    return list(arr)


def sidecar_status(catalog_directory: Path = DEFAULT_CATALOG) -> dict:
    path = sidecar_path(catalog_directory)
    if not path.is_file():
        return {
            "present": False,
            "path": str(path),
            "documents": 0,
            "backend": None,
            "dim": 0,
            "bytes": 0,
        }
    try:
        conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        with closing(conn):
            meta = dict(conn.execute("SELECT key, value FROM metadata").fetchall())
            count = conn.execute("SELECT COUNT(*) FROM doc_vectors").fetchone()[0]
        return {
            "present": True,
            "path": str(path),
            "documents": int(count),
            "backend": meta.get("backend"),
            "model": meta.get("model"),
            "dim": int(meta.get("dim", "0")),
            "built_at": meta.get("built_at"),
            "bytes": path.stat().st_size,
        }
    except (OSError, sqlite3.Error, ValueError):
        return {
            "present": True,
            "path": str(path),
            "status": "corrupted",
            "documents": 0,
            "bytes": path.stat().st_size if path.is_file() else 0,
        }


def build_sidecar_index(
    catalog_directory: Path = DEFAULT_CATALOG,
    *,
    backend: str = "local_semantic_hash",
    dim: int = DEFAULT_HASH_DIM,
    base_url: str = "",
    model: str = "",
    api_key: str = "",
    limit: int | None = None,
    batch_size: int = 64,
) -> dict:
    """Build or rebuild <catalog_dir>/sidecar_vectors.sqlite3 without touching catalog.sqlite3."""
    if backend not in ("local_semantic_hash", "openai_compatible"):
        raise CatalogError("invalid_vector_backend")
    cat_dir = Path(catalog_directory).expanduser().resolve()
    target = sidecar_path(cat_dir)
    tmp_path = target.with_suffix(".sqlite3.tmp")
    if tmp_path.exists():
        tmp_path.unlink()

    docs: list[tuple[str, str, str, str]] = []
    with closing(connect_readonly(cat_dir)) as src:
        sql = (
            "SELECT d.doc_id, d.type, d.title, "
            "substr(COALESCE(c.normalized_text, c.original_text, ''), 1, 1600) "
            "FROM documents d JOIN contents c USING(content_id) "
            "ORDER BY d.doc_id"
        )
        if limit is not None and int(limit) > 0:
            sql += f" LIMIT {int(limit)}"
        for row in src.execute(sql):
            docs.append((row[0], row[1], row[2] or "", row[3] or ""))

    out = sqlite3.connect(str(tmp_path))
    try:
        out.execute("PRAGMA journal_mode=DELETE")
        out.execute("PRAGMA synchronous=OFF")
        out.execute("CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        out.execute(
            "CREATE TABLE doc_vectors ("
            "doc_id TEXT PRIMARY KEY, doc_type TEXT NOT NULL, vector BLOB NOT NULL)"
        )
        actual_dim = dim
        inserted = 0
        for start in range(0, len(docs), max(1, int(batch_size))):
            chunk = docs[start:start + max(1, int(batch_size))]
            texts = [f"{title}\n{body}".strip() for _id, _tp, title, body in chunk]
            if backend == "openai_compatible":
                vecs = embed_openai_compatible(
                    texts, base_url=base_url, model=model, api_key=api_key
                )
                if vecs:
                    actual_dim = len(vecs[0])
            else:
                vecs = [embed_local_semantic(t, dim=dim) for t in texts]
            out.executemany(
                "INSERT OR REPLACE INTO doc_vectors(doc_id, doc_type, vector) VALUES(?,?,?)",
                [
                    (chunk[i][0], chunk[i][1], _pack_f32(vecs[i]))
                    for i in range(len(chunk))
                ],
            )
            inserted += len(chunk)
        meta_rows = [
            ("schema_version", str(SIDECAR_SCHEMA_VERSION)),
            ("backend", backend),
            ("model", model or "local_semantic_hash_v1"),
            ("dim", str(actual_dim)),
            ("documents", str(inserted)),
            ("built_at", _utc_now()),
        ]
        out.executemany("INSERT OR REPLACE INTO metadata(key, value) VALUES(?,?)", meta_rows)
        out.commit()
    finally:
        out.close()

    tmp_path.replace(target)
    with _MEM_CACHE_LOCK:
        _MEM_CACHE.pop(str(target), None)
    return sidecar_status(cat_dir)


def _load_sidecar_matrix(path: Path):
    st = path.stat()
    sig = (st.st_mtime_ns, st.st_size)
    key = str(path)
    with _MEM_CACHE_LOCK:
        cached = _MEM_CACHE.get(key)
        if cached is not None and cached[0] == sig:
            return cached[1], cached[2], cached[3], cached[4]

    conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    with closing(conn):
        meta = dict(conn.execute("SELECT key, value FROM metadata").fetchall())
        dim = int(meta.get("dim", "0"))
        backend = meta.get("backend", "local_semantic_hash")
        rows = conn.execute("SELECT doc_id, vector FROM doc_vectors ORDER BY doc_id").fetchall()

    doc_ids = [r[0] for r in rows]
    if _np is not None and doc_ids and dim > 0:
        buf = b"".join(r[1] for r in rows)
        matrix = _np.frombuffer(buf, dtype=_np.float32).reshape(len(doc_ids), dim).copy()
    else:
        matrix = [_unpack_f32(r[1]) for r in rows]

    with _MEM_CACHE_LOCK:
        _MEM_CACHE[key] = (sig, dim, backend, doc_ids, matrix)
    return dim, backend, doc_ids, matrix


def semantic_search(
    catalog_directory: Path,
    query: str,
    *,
    limit: int = 30,
    min_score: float = 0.18,
    base_url: str = "",
    model: str = "",
    api_key: str = "",
) -> list[tuple[str, float]]:
    """Return top (doc_id, cosine_similarity) pairs from sidecar_vectors.sqlite3."""
    path = sidecar_path(catalog_directory)
    if not path.is_file() or not (query or "").strip():
        return []
    try:
        dim, backend, doc_ids, matrix = _load_sidecar_matrix(path)
    except (OSError, sqlite3.Error, ValueError):
        return []
    if not doc_ids or dim <= 0:
        return []

    if backend == "openai_compatible":
        if not base_url or not model:
            return []
        try:
            q_vec = embed_openai_compatible(
                [query.strip()], base_url=base_url, model=model, api_key=api_key
            )[0]
        except Exception:
            return []
    else:
        q_vec = embed_local_semantic(query.strip(), dim=dim)

    if len(q_vec) != dim:
        return []

    if _np is not None and not isinstance(matrix, list):
        qv = _np.asarray(q_vec, dtype=_np.float32)
        scores = matrix @ qv
        k = min(len(doc_ids), max(1, int(limit)))
        if k < len(doc_ids):
            top_idx = _np.argpartition(-scores, k - 1)[:k]
            top_idx = top_idx[_np.argsort(-scores[top_idx])]
        else:
            top_idx = _np.argsort(-scores)
        return [
            (doc_ids[int(i)], float(scores[int(i)]))
            for i in top_idx
            if float(scores[int(i)]) >= min_score
        ]

    scored = []
    for doc_id, vec in zip(doc_ids, matrix):
        sim = sum(a * b for a, b in zip(q_vec, vec))
        if sim >= min_score:
            scored.append((doc_id, float(sim)))
    scored.sort(key=lambda item: (-item[1], item[0]))
    return scored[:max(1, int(limit))]


def rrf_fuse_ids(
    lexical_ids: list[str],
    semantic_hits: list[tuple[str, float]],
    *,
    k: int = 60,
    semantic_weight: float = 0.85,
) -> list[tuple[str, float]]:
    """Fuse lexical FTS5 ranks and semantic vector ranks via Reciprocal Rank Fusion."""
    scores: dict[str, float] = {}
    for rank, doc_id in enumerate(lexical_ids, start=1):
        scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    for rank, (doc_id, _sim) in enumerate(semantic_hits, start=1):
        scores[doc_id] = scores.get(doc_id, 0.0) + semantic_weight / (k + rank)
    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return ranked

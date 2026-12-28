"""Unified LanceDB Parent-Child Hybrid Engine (Vectors + BM25 FTS + Scalar Facets + Delta).

Stored strictly in ``<catalog_dir>/lancedb/`` outside the immutable ``catalog.sqlite3``
baseline so SHA-256 verification and read-only SQLite relationship graph guarantees remain
100% untouched. Consolidates both semantic vector retrieval and millisecond incremental
document ingestion into a single Apache Arrow / Lance columnar database.
"""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import threading
import time

try:
    import numpy as np
except ImportError:
    np = None

from pcb_assistant.catalog.common import (
    CatalogError,
    DEFAULT_CATALOG,
    DOCUMENT_TYPES,
    SOURCE_TYPES,
    canonical_topic,
    connect_readonly,
    digest_text,
    json_text,
    normalize_text,
    normalize_title,
    stable_id,
)
import pcb_assistant.catalog.embeddings as catalog_embeddings

LANCE_DIRNAME = "lancedb"
LANCE_SCHEMA_VERSION = 1
CHUNKS_TABLE = "chunks"
DELTA_DOCS_TABLE = "delta_docs"
META_TABLE = "meta"

_SUBSTANTIVE_RE = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")
_MATERIAL_RE = re.compile(
    r"\b(?:IT-\d{3}[A-Z0-9-]*|S\d{4}(?:-[A-Z0-9]+|H)?|TU-\d{3}[A-Z0-9-]*|"
    r"EM-\d{3}[A-Z0-9-]*|NP-\d{3}[A-Z0-9-]*|RO\d{4}[A-Z0-9]*|IS\d{3}[A-Z0-9]*|"
    r"370HR|FR-?4|R-1755[A-Z]?|SY-\d{4}[A-Z0-9-]*|M[4678](?:G)?|MEGTRON\s*[4678])\b",
    re.IGNORECASE,
)
_PP_SPEC_RE = re.compile(r"(?<![0-9])(1067|1078|1080|2113|2116|2313|3313|7628|106)(?![0-9])")
_LAYER_RE = re.compile(r"(?:^|[^0-9])([2468]|1[02468]|2[02468]|3[02])\s*(?:层板|层|L\b)", re.IGNORECASE)

_DEFECT_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("white_spot", ("白斑", "微裂纹", "发白", "白点", "measling", "crazing")),
    ("delamination", ("分层", "分層", "爆板", "起泡", "鼓包", "剥离", "离层", "delamination", "blister")),
    ("resin_starvation", ("缺胶", "贫胶", "干板", "流胶过快", "树脂不足", "resin starvation")),
    ("warpage", ("翘曲", "翹曲", "板弯", "板翘", "弓曲", "扭曲", "变形", "warpage")),
    ("void", ("空洞", "气泡", "气孔", "针孔", "微孔", "void")),
    ("registration", ("层偏", "漲縮", "涨缩", "靶标", "靶標", "对位", "错位", "偏移")),
    ("weave_exposure", ("织纹显露", "露布", "显布", "weave exposure")),
    ("thickness", ("板厚", "介厚", "介质厚度", "偏薄", "偏厚")),
)

_DB_LOCK = threading.Lock()
_META_CACHE: dict[str, tuple[float, dict]] = {}


def lance_path(catalog_directory: Path = DEFAULT_CATALOG) -> Path:
    return Path(catalog_directory).expanduser().resolve() / LANCE_DIRNAME


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _dir_size_bytes(path: Path) -> int:
    if not path.is_dir():
        return 0
    total = 0
    for p in path.rglob("*"):
        if p.is_file():
            try:
                total += p.stat().st_size
            except OSError:
                pass
    return total


def _invalidate_meta_cache(catalog_directory: Path) -> None:
    key = str(lance_path(catalog_directory))
    with _DB_LOCK:
        _META_CACHE.pop(key, None)


def _tokenize_fts(text: str) -> str:
    """Space-tokenize CJK and technical terms so LanceDB Tantivy BM25 matches Chinese cleanly."""
    from pcb_assistant.knowledge import term_groups

    tokens: list[str] = []
    for group in term_groups(text or ""):
        for term in group:
            if term:
                tokens.append(term)
    if not tokens:
        return " ".join((text or "").split())
    return " ".join(tokens)


def extract_pcb_facets(title: str, text: str) -> dict:
    """Extract structured PCB process columns for native LanceDB scalar filtering/boosting."""
    combined = f"{title or ''}\n{(text or '')[:4000]}"
    mats = sorted({m.group(0).upper().replace(" ", "") for m in _MATERIAL_RE.finditer(combined)})
    pps = sorted({m.group(1) for m in _PP_SPEC_RE.finditer(combined)})

    layer_count = 0
    lm = _LAYER_RE.search(combined)
    if lm:
        try:
            layer_count = int(lm.group(1))
        except ValueError:
            layer_count = 0

    low = combined.casefold()
    defects = [code for code, kws in _DEFECT_KEYWORDS if any(kw in low for kw in kws)]

    return {
        "materials": ("|" + "|".join(mats[:12]) + "|") if mats else "",
        "pp_specs": ("|" + "|".join(pps[:10]) + "|") if pps else "",
        "layer_count": layer_count,
        "defect_types": ("|" + "|".join(defects[:8]) + "|") if defects else "",
    }


def _is_table_line(line: str) -> bool:
    s = line.strip()
    if not s:
        return False
    if s.count("|") >= 2 or s.count("\t") >= 2:
        return True
    if s.count(",") >= 3 and len(s) < 260:
        return True
    return False


def chunk_document_text(
    text: str,
    *,
    doc_type: str = "KNOWLEDGE",
    target_chars: int = 760,
    overlap_chars: int = 80,
    max_chunks_per_doc: int = 10,
) -> list[dict]:
    """Split a parent document into clean Parent-Child semantic & header-bound table chunks.

    - Filters out tiny broken OCR fragments (<20 substantive chars) on KNOWLEDGE units.
    - Detects tabular blocks and injects the table header row into every table chunk.
    - Preserves exact ``char_start`` / ``char_end`` Unicode offsets into ``text``.
    """
    raw = str(text or "")
    stripped = raw.strip()
    if not stripped:
        return []

    substantive_len = len(_SUBSTANTIVE_RE.findall(stripped))
    if doc_type == "KNOWLEDGE" and substantive_len < 20:
        return []
    if substantive_len < 8:
        return []

    # Fast path for compact single-chunk documents
    if len(stripped) <= target_chars + 120:
        start_idx = raw.find(stripped)
        if start_idx < 0:
            start_idx = 0
        lines = [ln for ln in stripped.splitlines() if ln.strip()]
        is_tbl = len(lines) >= 2 and sum(1 for ln in lines[:6] if _is_table_line(ln)) >= 2
        return [{
            "chunk_index": 0,
            "char_start": start_idx,
            "char_end": start_idx + len(stripped),
            "is_table": is_tbl,
            "text": stripped,
        }]

    # Line-aware segmentation so tabular blocks keep their header pinned
    chunks: list[dict] = []
    lines = raw.splitlines(keepends=True)
    pos = 0
    buf_lines: list[str] = []
    buf_start = 0
    buf_len = 0
    in_table = False
    table_header = ""

    def _flush() -> None:
        nonlocal buf_lines, buf_len, buf_start
        if not buf_lines:
            return
        body = "".join(buf_lines).strip()
        if len(_SUBSTANTIVE_RE.findall(body)) >= 12:
            chunk_text = body
            if in_table and table_header and table_header not in body[: len(table_header) + 20]:
                chunk_text = f"[表头] {table_header}\n{body}"
            chunks.append({
                "chunk_index": len(chunks),
                "char_start": buf_start,
                "char_end": min(len(raw), buf_start + buf_len),
                "is_table": in_table,
                "text": chunk_text,
            })
        buf_lines = []
        buf_len = 0

    for line in lines:
        if len(chunks) >= max_chunks_per_doc:
            break
        line_is_tbl = _is_table_line(line)

        if line_is_tbl and not in_table:
            if buf_len >= 120:
                _flush()
            in_table = True
            table_header = line.strip()[:220]
            if not buf_lines:
                buf_start = pos
        elif not line_is_tbl and in_table and line.strip():
            _flush()
            in_table = False
            table_header = ""
            buf_start = pos

        if not buf_lines:
            buf_start = pos

        # Handle single ultra-long line without newlines (e.g. raw OCR blob)
        if len(line) > target_chars * 1.6:
            if buf_lines:
                _flush()
            step = max(200, target_chars - overlap_chars)
            sub_pos = 0
            while sub_pos < len(line) and len(chunks) < max_chunks_per_doc:
                piece = line[sub_pos : sub_pos + target_chars].strip()
                if len(_SUBSTANTIVE_RE.findall(piece)) >= 12:
                    chunks.append({
                        "chunk_index": len(chunks),
                        "char_start": pos + sub_pos,
                        "char_end": min(len(raw), pos + sub_pos + len(piece)),
                        "is_table": False,
                        "text": piece,
                    })
                sub_pos += step
            pos += len(line)
            continue

        buf_lines.append(line)
        buf_len += len(line)
        if buf_len >= target_chars:
            _flush()
            # Carry small overlap line into next non-table chunk
            if not in_table and overlap_chars > 0 and len(line) <= overlap_chars + 40:
                buf_lines = [line]
                buf_len = len(line)
                buf_start = pos
        pos += len(line)

    if len(chunks) < max_chunks_per_doc:
        _flush()

    return chunks


def _open_db(catalog_directory: Path):
    import lancedb

    target = lance_path(catalog_directory)
    target.mkdir(parents=True, exist_ok=True)
    return lancedb.connect(str(target))


def _table_names(db) -> set[str]:
    res = db.list_tables()
    if hasattr(res, "tables"):
        return set(res.tables)
    return set(res)


def _read_meta(catalog_directory: Path) -> dict | None:
    target = lance_path(catalog_directory)
    if not target.is_dir():
        return None
    cache_key = str(target)
    now = time.monotonic()
    with _DB_LOCK:
        cached = _META_CACHE.get(cache_key)
        if cached is not None and (now - cached[0]) < 10.0:
            return dict(cached[1])
    try:
        db = _open_db(catalog_directory)
        if META_TABLE not in _table_names(db):
            return None
        tbl = db.open_table(META_TABLE)
        rows = tbl.to_arrow().to_pylist()
        if not rows:
            return None
        meta = dict(rows[-1])
        with _DB_LOCK:
            _META_CACHE[cache_key] = (now, meta)
        return meta
    except Exception:
        return None


def _write_meta(db, meta: dict) -> None:
    db.create_table(META_TABLE, data=[meta], mode="overwrite")


def lance_status(catalog_directory: Path = DEFAULT_CATALOG) -> dict:
    """Inspect LanceDB unified Parent-Child + Vector + Delta store status."""
    target = lance_path(catalog_directory)
    onnx_ready = catalog_embeddings.onnx_model_available()
    if not target.is_dir():
        return {
            "present": False,
            "path": str(target),
            "chunks": 0,
            "documents": 0,
            "delta_documents": 0,
            "bytes": 0,
            "backend": None,
            "model": None,
            "dim": 0,
            "updated_at": None,
            "onnx_ready": onnx_ready,
        }
    meta = _read_meta(catalog_directory)
    if not meta:
        return {
            "present": False,
            "path": str(target),
            "chunks": 0,
            "documents": 0,
            "delta_documents": 0,
            "bytes": _dir_size_bytes(target),
            "backend": None,
            "model": None,
            "dim": 0,
            "updated_at": None,
            "onnx_ready": onnx_ready,
        }
    return {
        "present": True,
        "path": str(target),
        "schema_version": int(meta.get("schema_version", LANCE_SCHEMA_VERSION)),
        "chunks": int(meta.get("chunk_count", 0)),
        "documents": int(meta.get("catalog_doc_count", 0)),
        "delta_documents": int(meta.get("delta_doc_count", 0)),
        "bytes": _dir_size_bytes(target),
        "backend": meta.get("backend"),
        "model": meta.get("model"),
        "dim": int(meta.get("dim", 0)),
        "updated_at": meta.get("updated_at"),
        "onnx_ready": onnx_ready,
    }


def _chunks_arrow_schema(dim: int):
    import pyarrow as pa

    return pa.schema([
        pa.field("chunk_id", pa.string()),
        pa.field("doc_id", pa.string()),
        pa.field("source_origin", pa.string()),
        pa.field("doc_type", pa.string()),
        pa.field("source_type", pa.string()),
        pa.field("title", pa.string()),
        pa.field("chunk_index", pa.int32()),
        pa.field("char_start", pa.int32()),
        pa.field("char_end", pa.int32()),
        pa.field("is_table", pa.bool_()),
        pa.field("text", pa.string()),
        pa.field("fts_text", pa.string()),
        pa.field("materials", pa.string()),
        pa.field("pp_specs", pa.string()),
        pa.field("layer_count", pa.int32()),
        pa.field("defect_types", pa.string()),
        pa.field("vector", pa.list_(pa.float32(), dim)),
    ])


def _delta_docs_arrow_schema():
    import pyarrow as pa

    return pa.schema([
        pa.field("doc_id", pa.string()),
        pa.field("type", pa.string()),
        pa.field("source_type", pa.string()),
        pa.field("source_id", pa.string()),
        pa.field("source_version", pa.string()),
        pa.field("source_path", pa.string()),
        pa.field("locator_json", pa.string()),
        pa.field("title", pa.string()),
        pa.field("original_title", pa.string()),
        pa.field("original_text", pa.string()),
        pa.field("normalized_text", pa.string()),
        pa.field("normalized_sha256", pa.string()),
        pa.field("duplicate_group_id", pa.string()),
        pa.field("content_status", pa.string()),
        pa.field("evidence_status", pa.string()),
        pa.field("format", pa.string()),
        pa.field("extraction_method", pa.string()),
        pa.field("indexed_at", pa.string()),
        pa.field("metadata_json", pa.string()),
        pa.field("tags_json", pa.string()),
    ])


def build_lance_index(
    catalog_directory: Path = DEFAULT_CATALOG,
    *,
    backend: str = "auto",
    model_dir: Path = catalog_embeddings.DEFAULT_ONNX_MODEL_DIR,
    base_url: str = "",
    model: str = "",
    api_key: str = "",
    dim: int = catalog_embeddings.DEFAULT_HASH_DIM,
    batch_size: int = 256,
    embed_batch_size: int = 48,
    max_docs: int | None = None,
    progress_callback=None,
) -> dict:
    """Build or rebuild ``<catalog_dir>/lancedb/`` from read-only ``catalog.sqlite3``.

    Preserves any existing incremental ``delta_docs`` rows by re-chunking and
    re-embedding them into the freshly built ``chunks`` table automatically.
    """
    import pyarrow as pa

    t0 = time.monotonic()
    resolved_dir = Path(catalog_directory).expanduser().resolve()

    # Probe embedding backend & dimension once
    probe_mat, resolved_backend, resolved_model, resolved_dim = catalog_embeddings.embed_texts(
        ["PCB 压合 叠构"],
        backend=backend,
        is_query=False,
        model_dir=model_dir,
        base_url=base_url,
        model=model,
        api_key=api_key,
        dim=dim,
    )
    del probe_mat

    db = _open_db(resolved_dir)

    # Preserve existing incremental delta_docs if present
    existing_delta_docs: list[dict] = []
    if DELTA_DOCS_TABLE in _table_names(db):
        try:
            existing_delta_docs = db.open_table(DELTA_DOCS_TABLE).to_arrow().to_pylist()
        except Exception:
            existing_delta_docs = []

    schema = _chunks_arrow_schema(resolved_dim)
    chunks_tbl = db.create_table(CHUNKS_TABLE, schema=schema, mode="overwrite")

    sql = """
        SELECT d.doc_id, d.type, d.source_type, d.title,
               COALESCE(c.original_text, c.normalized_text, '') AS body_text
        FROM documents d
        JOIN contents c ON d.content_id = c.content_id
        WHERE LENGTH(TRIM(COALESCE(c.original_text, c.normalized_text, ''))) > 0
        ORDER BY d.doc_id
    """
    if max_docs is not None and max_docs > 0:
        sql += f" LIMIT {int(max_docs)}"

    pending_rows: list[dict] = []
    pending_embed_texts: list[str] = []
    catalog_doc_count = 0
    total_chunks = 0
    catalog_version = "unknown"

    def _flush_pending() -> None:
        nonlocal pending_rows, pending_embed_texts, total_chunks
        if not pending_rows:
            return
        mat, _, _, _ = catalog_embeddings.embed_texts(
            pending_embed_texts,
            backend=resolved_backend,
            is_query=False,
            model_dir=model_dir,
            base_url=base_url,
            model=model,
            api_key=api_key,
            dim=resolved_dim,
            batch_size=embed_batch_size,
        )
        for idx, row in enumerate(pending_rows):
            row["vector"] = mat[idx].tolist()
        arrow_batch = pa.Table.from_pylist(pending_rows, schema=schema)
        chunks_tbl.add(arrow_batch)
        total_chunks += len(pending_rows)
        pending_rows = []
        pending_embed_texts = []
        if progress_callback:
            progress_callback(catalog_doc_count, total_chunks)

    with closing(connect_readonly(resolved_dir)) as conn:
        vrow = conn.execute("SELECT value FROM metadata WHERE key='catalog_version'").fetchone()
        if vrow:
            catalog_version = str(vrow[0])
        for row in conn.execute(sql):
            doc_id = str(row["doc_id"])
            doc_type = str(row["type"] or "KNOWLEDGE")
            source_type = str(row["source_type"] or "")
            title = str(row["title"] or "")
            body_text = str(row["body_text"] or "")

            pieces = chunk_document_text(body_text, doc_type=doc_type)
            if not pieces:
                continue
            catalog_doc_count += 1
            for piece in pieces:
                c_text = piece["text"]
                facets = extract_pcb_facets(title, c_text)
                embed_input = f"{title}\n{c_text}"[:1200]
                pending_rows.append({
                    "chunk_id": f"{doc_id}#c{piece['chunk_index']}",
                    "doc_id": doc_id,
                    "source_origin": "catalog",
                    "doc_type": doc_type,
                    "source_type": source_type,
                    "title": title,
                    "chunk_index": int(piece["chunk_index"]),
                    "char_start": int(piece["char_start"]),
                    "char_end": int(piece["char_end"]),
                    "is_table": bool(piece["is_table"]),
                    "text": c_text,
                    "fts_text": _tokenize_fts(f"{title} {c_text}"),
                    "materials": facets["materials"],
                    "pp_specs": facets["pp_specs"],
                    "layer_count": int(facets["layer_count"]),
                    "defect_types": facets["defect_types"],
                })
                pending_embed_texts.append(embed_input)
                if len(pending_rows) >= batch_size:
                    _flush_pending()

    # Re-index any existing delta_docs seamlessly
    for ddoc in existing_delta_docs:
        pieces = chunk_document_text(ddoc.get("original_text") or "", doc_type=ddoc.get("type") or "KNOWLEDGE")
        for piece in pieces:
            c_text = piece["text"]
            title = str(ddoc.get("title") or "")
            facets = extract_pcb_facets(title, c_text)
            pending_rows.append({
                "chunk_id": f"{ddoc['doc_id']}#c{piece['chunk_index']}",
                "doc_id": str(ddoc["doc_id"]),
                "source_origin": "delta",
                "doc_type": str(ddoc.get("type") or "KNOWLEDGE"),
                "source_type": str(ddoc.get("source_type") or "delta_import"),
                "title": title,
                "chunk_index": int(piece["chunk_index"]),
                "char_start": int(piece["char_start"]),
                "char_end": int(piece["char_end"]),
                "is_table": bool(piece["is_table"]),
                "text": c_text,
                "fts_text": _tokenize_fts(f"{title} {c_text}"),
                "materials": facets["materials"],
                "pp_specs": facets["pp_specs"],
                "layer_count": int(facets["layer_count"]),
                "defect_types": facets["defect_types"],
            })
            pending_embed_texts.append(f"{title}\n{c_text}"[:1200])
            if len(pending_rows) >= batch_size:
                _flush_pending()

    _flush_pending()

    # Create native Tantivy BM25 FTS index on fts_text
    if total_chunks > 0:
        try:
            from lancedb.index import FTS
            chunks_tbl.create_index("fts_text", config=FTS(), replace=True)
        except Exception:
            try:
                chunks_tbl.create_fts_index("fts_text", replace=True)
            except Exception:
                pass
        # Create IVF_PQ vector ANN index when corpus is large enough
        if total_chunks >= 4096:
            try:
                num_parts = min(128, max(16, int(total_chunks ** 0.5)))
                num_sub = 16 if resolved_dim % 16 == 0 else 8
                chunks_tbl.create_index(
                    metric="cosine",
                    num_partitions=num_parts,
                    num_sub_vectors=num_sub,
                    vector_column_name="vector",
                    replace=True,
                )
            except Exception:
                pass

        # Compact small batch fragments & prune pre-compaction snapshots
        try:
            from datetime import timedelta
            chunks_tbl.optimize(cleanup_older_than=timedelta(seconds=0))
        except Exception:
            try:
                chunks_tbl.optimize()
            except Exception:
                pass

    meta = {
        "schema_version": LANCE_SCHEMA_VERSION,
        "backend": resolved_backend,
        "model": resolved_model,
        "dim": resolved_dim,
        "chunk_count": total_chunks,
        "catalog_doc_count": catalog_doc_count,
        "delta_doc_count": len(existing_delta_docs),
        "catalog_version": catalog_version,
        "updated_at": _utc_now(),
    }
    _write_meta(db, meta)
    _invalidate_meta_cache(resolved_dir)

    return {
        "status": "built",
        "path": str(lance_path(resolved_dir)),
        "backend": resolved_backend,
        "model": resolved_model,
        "dim": resolved_dim,
        "documents": catalog_doc_count,
        "delta_documents": len(existing_delta_docs),
        "chunks": total_chunks,
        "bytes": _dir_size_bytes(lance_path(resolved_dir)),
        "elapsed_seconds": round(time.monotonic() - t0, 2),
    }


def _sql_quote(val: str) -> str:
    return "'" + str(val).replace("'", "''") + "'"


def lance_search(
    catalog_directory: Path,
    query: str,
    *,
    doc_type: str | None = None,
    source_type: str | None = None,
    limit: int = 20,
    model_dir: Path = catalog_embeddings.DEFAULT_ONNX_MODEL_DIR,
) -> tuple[list[dict], list[dict]]:
    """Run unified hybrid Vector + BM25 FTS + structured PCB facet search over LanceDB.

    Returns ``(catalog_doc_hits, delta_doc_hits)`` where each item contains
    ``doc_id``, ``score``, ``chunk_preview``, ``is_table``, ``source_origin``, etc.
    """
    q = (query or "").strip()
    if not q:
        return ([], [])
    meta = _read_meta(catalog_directory)
    if not meta or int(meta.get("chunk_count", 0)) <= 0:
        return ([], [])

    backend = str(meta.get("backend") or "local_semantic_hash")
    dim = int(meta.get("dim") or catalog_embeddings.DEFAULT_HASH_DIM)

    q_mat, _, _, _ = catalog_embeddings.embed_texts(
        [q],
        backend=backend,
        is_query=True,
        model_dir=model_dir,
        dim=dim,
    )
    q_vec = q_mat[0].tolist()

    where_clauses: list[str] = []
    if doc_type:
        where_clauses.append(f"doc_type = {_sql_quote(doc_type)}")
    if source_type:
        where_clauses.append(f"source_type = {_sql_quote(source_type)}")
    where_expr = " AND ".join(where_clauses) if where_clauses else None

    fetch_n = max(limit * 4, 40)
    db = _open_db(catalog_directory)
    if CHUNKS_TABLE not in _table_names(db):
        return ([], [])
    tbl = db.open_table(CHUNKS_TABLE)

    # 1. Dense Vector ANN / SIMD search
    vec_q = tbl.search(q_vec, vector_column_name="vector").metric("cosine")
    if where_expr:
        vec_q = vec_q.where(where_expr, prefilter=True)
    vec_rows = vec_q.limit(fetch_n).to_arrow().to_pylist()

    # 2. Native Tantivy BM25 FTS search on space-tokenized fts_text
    fts_rows: list[dict] = []
    fts_query = _tokenize_fts(q)
    if fts_query.strip():
        try:
            fq = tbl.search(fts_query, query_type="fts", fts_columns="fts_text")
            if where_expr:
                fq = fq.where(where_expr, prefilter=True)
            fts_rows = fq.limit(fetch_n).to_arrow().to_pylist()
        except Exception:
            fts_rows = []

    # 3. Structured PCB Facet-Aware RRF Fusion (parent doc dedup keeping best child chunk!)
    q_facets = extract_pcb_facets("", q)
    q_mats = [m for m in q_facets["materials"].split("|") if m]
    q_pps = [p for p in q_facets["pp_specs"].split("|") if p]
    q_layer = int(q_facets["layer_count"])
    q_defects = [d for d in q_facets["defect_types"].split("|") if d]

    rrf_k = 60.0
    doc_scores: dict[str, float] = {}
    best_chunk: dict[str, dict] = {}

    def _accumulate(rows: list[dict], weight: float) -> None:
        seen_in_rank: set[str] = set()
        rank = 0
        for row in rows:
            did = str(row.get("doc_id") or "")
            if not did or did in seen_in_rank:
                continue
            seen_in_rank.add(did)
            rank += 1
            bonus = 0.0
            if q_mats and any(f"|{m}|" in (row.get("materials") or "") for m in q_mats):
                bonus += 0.008
            if q_pps and any(f"|{p}|" in (row.get("pp_specs") or "") for p in q_pps):
                bonus += 0.004
            if q_layer > 0 and int(row.get("layer_count") or 0) == q_layer:
                bonus += 0.004
            if q_defects and any(f"|{d}|" in (row.get("defect_types") or "") for d in q_defects):
                bonus += 0.005
            score_add = (weight / (rrf_k + rank)) + bonus
            doc_scores[did] = doc_scores.get(did, 0.0) + score_add
            if did not in best_chunk:
                best_chunk[did] = row

    _accumulate(vec_rows, 1.0)
    _accumulate(fts_rows, 1.0)

    ranked_ids = sorted(doc_scores.items(), key=lambda kv: (-kv[1], kv[0]))
    catalog_hits: list[dict] = []
    delta_hits: list[dict] = []
    for did, score in ranked_ids:
        row = best_chunk[did]
        item = {
            "doc_id": did,
            "score": round(score, 6),
            "source_origin": str(row.get("source_origin") or "catalog"),
            "doc_type": str(row.get("doc_type") or ""),
            "source_type": str(row.get("source_type") or ""),
            "title": str(row.get("title") or ""),
            "chunk_preview": str(row.get("text") or "")[:280],
            "is_table": bool(row.get("is_table", False)),
            "char_start": int(row.get("char_start") or 0),
            "char_end": int(row.get("char_end") or 0),
        }
        if item["source_origin"] == "delta":
            delta_hits.append(item)
        else:
            catalog_hits.append(item)
        if len(catalog_hits) >= limit and len(delta_hits) >= limit:
            break

    return (catalog_hits[:limit], delta_hits[:limit])


def lance_ingest_bytes(
    catalog_directory: Path,
    *,
    filename: str,
    raw_bytes: bytes,
    title: str | None = None,
    doc_type: str = "KNOWLEDGE",
    source_type: str = "delta_import",
    tags: list[str] | None = None,
    backend: str = "auto",
    model_dir: Path = catalog_embeddings.DEFAULT_ONNX_MODEL_DIR,
) -> dict:
    """Millisecond hot-import of a new document directly into LanceDB (delta_docs + chunks)."""
    import pyarrow as pa
    from pcb_assistant.ingestion.extract import decode_text, extract_attachment, file_kind

    if doc_type not in DOCUMENT_TYPES:
        raise CatalogError("invalid_document_type")
    if source_type not in SOURCE_TYPES and source_type != "delta_import":
        source_type = "delta_import"

    clean_name = Path(str(filename or "document.txt").replace("\\", "/")).name.strip()
    if not clean_name or not raw_bytes:
        raise CatalogError("invalid_delta_file")
    kind = file_kind(clean_name, raw_bytes)
    if kind == "unsupported":
        ext = Path(clean_name).suffix.lower().lstrip(".")
        if ext in ("md", "log", "json", "yaml", "yml"):
            kind = "txt"
        else:
            raise CatalogError("unsupported_delta_file_type")

    try:
        units, _stats = extract_attachment(bytes(raw_bytes), kind, ocr=False)
        extracted_text = "\n\n".join(str(u.get("text") or "").strip() for u in units if str(u.get("text") or "").strip())
    except Exception:
        extracted_text = ""
    if not extracted_text and kind in ("txt", "csv"):
        extracted_text = decode_text(bytes(raw_bytes))

    original_text = (extracted_text or "").strip()
    if not original_text:
        raise CatalogError("delta_empty_document_text")

    resolved_dir = Path(catalog_directory).expanduser().resolve()
    db = _open_db(resolved_dir)
    meta = _read_meta(resolved_dir)

    if meta and meta.get("backend") and int(meta.get("dim", 0)) > 0:
        use_backend = str(meta["backend"])
        use_dim = int(meta["dim"])
        use_model = str(meta.get("model") or "")
    else:
        _, use_backend, use_model, use_dim = catalog_embeddings.embed_texts(
            ["PCB 压合"], backend=backend, model_dir=model_dir
        )

    normalized_text, _norm_meta = normalize_text(original_text)
    sha256 = digest_text(normalized_text)
    doc_title, _ = normalize_title(str(title or ""), clean_name)
    source_id = f"lance_delta:{clean_name}:{sha256[:16]}"
    doc_id = stable_id(doc_type, "lance_delta", source_id)
    now = _utc_now()

    tag_objs = []
    for t in (tags or []):
        if str(t or "").strip():
            tid, tlabel = canonical_topic(str(t))
            tag_objs.append({"tag_id": tid, "label": tlabel, "origin": "delta_import"})
    doc_record = {
        "doc_id": doc_id,
        "type": doc_type,
        "source_type": "public_reference" if source_type == "delta_import" else source_type,
        "source_id": source_id,
        "source_version": "lancedb_delta_v1",
        "source_path": f"lancedb://{clean_name}",
        "locator_json": json_text({"kind": "lancedb_delta", "filename": clean_name}),
        "title": doc_title,
        "original_title": title or clean_name,
        "original_text": original_text,
        "normalized_text": normalized_text,
        "normalized_sha256": sha256,
        "duplicate_group_id": stable_id("DUP", sha256),
        "content_status": "full_text",
        "evidence_status": "local_unverified",
        "format": kind,
        "extraction_method": f"lancedb_delta_{kind}",
        "indexed_at": now,
        "metadata_json": json_text({"filename": clean_name, "bytes": len(raw_bytes), "kind": kind}),
        "tags_json": json_text(tag_objs),
    }

    # Upsert into delta_docs table
    dd_schema = _delta_docs_arrow_schema()
    if DELTA_DOCS_TABLE not in _table_names(db):
        dd_tbl = db.create_table(DELTA_DOCS_TABLE, schema=dd_schema, mode="overwrite")
    else:
        dd_tbl = db.open_table(DELTA_DOCS_TABLE)
        try:
            dd_tbl.delete(f"doc_id = {_sql_quote(doc_id)}")
        except Exception:
            pass
    dd_tbl.add(pa.Table.from_pylist([doc_record], schema=dd_schema))

    # Chunk & embed into unified chunks table
    pieces = chunk_document_text(original_text, doc_type=doc_type)
    if not pieces:
        pieces = [{
            "chunk_index": 0,
            "char_start": 0,
            "char_end": len(original_text),
            "is_table": False,
            "text": original_text[:1000],
        }]

    embed_inputs = [f"{doc_title}\n{p['text']}"[:1200] for p in pieces]
    mat, _, _, _ = catalog_embeddings.embed_texts(
        embed_inputs, backend=use_backend, is_query=False, model_dir=model_dir, dim=use_dim
    )
    chunk_rows = []
    for idx, p in enumerate(pieces):
        facets = extract_pcb_facets(doc_title, p["text"])
        chunk_rows.append({
            "chunk_id": f"{doc_id}#c{p['chunk_index']}",
            "doc_id": doc_id,
            "source_origin": "delta",
            "doc_type": doc_type,
            "source_type": doc_record["source_type"],
            "title": doc_title,
            "chunk_index": int(p["chunk_index"]),
            "char_start": int(p["char_start"]),
            "char_end": int(p["char_end"]),
            "is_table": bool(p["is_table"]),
            "text": p["text"],
            "fts_text": _tokenize_fts(f"{doc_title} {p['text']}"),
            "materials": facets["materials"],
            "pp_specs": facets["pp_specs"],
            "layer_count": int(facets["layer_count"]),
            "defect_types": facets["defect_types"],
            "vector": mat[idx].tolist(),
        })

    c_schema = _chunks_arrow_schema(use_dim)
    if CHUNKS_TABLE not in _table_names(db):
        c_tbl = db.create_table(CHUNKS_TABLE, schema=c_schema, mode="overwrite")
    else:
        c_tbl = db.open_table(CHUNKS_TABLE)
        try:
            c_tbl.delete(f"doc_id = {_sql_quote(doc_id)}")
        except Exception:
            pass
    c_tbl.add(pa.Table.from_pylist(chunk_rows, schema=c_schema))
    try:
        from lancedb.index import FTS
        c_tbl.create_index("fts_text", config=FTS(), replace=True)
    except Exception:
        try:
            c_tbl.create_fts_index("fts_text", replace=True)
        except Exception:
            pass

    # Update metadata counts
    total_chunks = c_tbl.count_rows()
    delta_count = dd_tbl.count_rows()
    new_meta = dict(meta or {})
    new_meta.update({
        "schema_version": LANCE_SCHEMA_VERSION,
        "backend": use_backend,
        "model": use_model,
        "dim": use_dim,
        "chunk_count": int(total_chunks),
        "catalog_doc_count": int(new_meta.get("catalog_doc_count", 0)),
        "delta_doc_count": int(delta_count),
        "catalog_version": str(new_meta.get("catalog_version", "unknown")),
        "updated_at": now,
    })
    _write_meta(db, new_meta)
    _invalidate_meta_cache(resolved_dir)

    return {
        "status": "imported",
        "engine": "lancedb",
        "doc_id": doc_id,
        "title": doc_title,
        "type": doc_type,
        "format": kind,
        "chars": len(original_text),
        "chunks_added": len(chunk_rows),
        "lance_path": str(lance_path(resolved_dir)),
        "catalog_mutated": False,
    }


def lance_document(catalog_directory: Path, doc_id: str) -> dict | None:
    """Read one incremental parent document from LanceDB ``delta_docs`` table."""
    target = lance_path(catalog_directory)
    if not target.is_dir():
        return None
    try:
        db = _open_db(catalog_directory)
        if DELTA_DOCS_TABLE not in _table_names(db):
            return None
        tbl = db.open_table(DELTA_DOCS_TABLE)
        rows = tbl.search().where(f"doc_id = {_sql_quote(doc_id)}").limit(1).to_arrow().to_pylist()
        if not rows:
            return None
        r = rows[0]
        return {
            "doc_id": r["doc_id"],
            "type": r["type"],
            "source_type": r["source_type"],
            "source_id": r["source_id"],
            "source_version": r["source_version"],
            "source_path": r["source_path"],
            "locator": json.loads(r["locator_json"]),
            "title": r["title"],
            "original_title": r["original_title"],
            "original_text": r["original_text"],
            "normalized_text": r["normalized_text"],
            "normalized_sha256": r["normalized_sha256"],
            "duplicate_group_id": r["duplicate_group_id"],
            "content_status": r["content_status"],
            "evidence_status": r["evidence_status"],
            "independently_verified": False,
            "format": r["format"],
            "extraction_method": r["extraction_method"],
            "indexed_at": r["indexed_at"],
            "metadata": json.loads(r["metadata_json"]),
            "tags": json.loads(r["tags_json"]),
            "source_count": 1,
            "quality_issue_count": 0,
            "duplicate_count": 1,
            "source_origin": "delta",
        }
    except Exception:
        return None


def lance_list_delta_docs(catalog_directory: Path = DEFAULT_CATALOG, *, limit: int = 100) -> list[dict]:
    """List all hot-imported incremental documents in LanceDB ``delta_docs``."""
    target = lance_path(catalog_directory)
    if not target.is_dir():
        return []
    try:
        db = _open_db(catalog_directory)
        if DELTA_DOCS_TABLE not in _table_names(db):
            return []
        tbl = db.open_table(DELTA_DOCS_TABLE)
        rows = tbl.to_arrow().to_pylist()
        items = []
        for r in rows:
            tags = []
            try:
                tags = [t.get("label") for t in json.loads(r.get("tags_json") or "[]") if t.get("label")]
            except Exception:
                pass
            items.append({
                "doc_id": r["doc_id"],
                "type": r.get("type") or "KNOWLEDGE",
                "title": r.get("title") or r["doc_id"],
                "format": r.get("format") or "txt",
                "chars": len(r.get("original_text") or ""),
                "indexed_at": r.get("indexed_at") or "",
                "tags": tags,
            })
        items.sort(key=lambda x: x.get("indexed_at") or "", reverse=True)
        return items[:limit]
    except Exception:
        return []


def lance_delete_delta_doc(catalog_directory: Path, doc_id: str) -> dict:
    """Delete one incremental document and its child chunks from LanceDB."""
    resolved_dir = Path(catalog_directory).expanduser().resolve()
    target = lance_path(resolved_dir)
    if not target.is_dir():
        raise CatalogError("lancedb_not_found")
    db = _open_db(resolved_dir)
    tables = _table_names(db)
    if DELTA_DOCS_TABLE not in tables:
        raise CatalogError("document_not_found")

    dd_tbl = db.open_table(DELTA_DOCS_TABLE)
    existing = dd_tbl.search().where(f"doc_id = {_sql_quote(doc_id)}").limit(1).to_arrow().to_pylist()
    if not existing:
        raise CatalogError("document_not_found")
    dd_tbl.delete(f"doc_id = {_sql_quote(doc_id)}")

    total_chunks = 0
    if CHUNKS_TABLE in tables:
        c_tbl = db.open_table(CHUNKS_TABLE)
        c_tbl.delete(f"doc_id = {_sql_quote(doc_id)}")
        total_chunks = int(c_tbl.count_rows())
        try:
            from lancedb.index import FTS
            if total_chunks > 0:
                c_tbl.create_index("fts_text", config=FTS(), replace=True)
        except Exception:
            pass

    meta = _read_meta(resolved_dir) or {}
    delta_count = int(dd_tbl.count_rows())
    meta.update({
        "chunk_count": total_chunks,
        "delta_doc_count": delta_count,
        "updated_at": _utc_now(),
    })
    if "schema_version" not in meta:
        meta["schema_version"] = LANCE_SCHEMA_VERSION
    _write_meta(db, meta)
    _invalidate_meta_cache(resolved_dir)
    return {
        "status": "deleted",
        "doc_id": doc_id,
        "delta_documents": delta_count,
        "chunks": total_chunks,
    }


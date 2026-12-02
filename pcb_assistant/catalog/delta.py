"""Lightweight incremental Delta Overlay (delta.sqlite3) over an immutable Catalog.

Allows engineers to import new local documents (PDF/Excel/Word/Markdown/TXT)
in milliseconds into ``<catalog_dir>/delta.sqlite3`` without copying or
mutating the immutable 667 MB ``catalog.sqlite3`` baseline.
"""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

from pcb_assistant.catalog.common import (
    CatalogError,
    DEFAULT_CATALOG,
    DOCUMENT_TYPES,
    SOURCE_TYPES,
    canonical_topic,
    digest_text,
    json_text,
    normalize_text,
    normalize_title,
    stable_id,
)


DELTA_FILENAME = "delta.sqlite3"
DELTA_SCHEMA_VERSION = 1

DELTA_SCHEMA = """
PRAGMA foreign_keys=ON;
PRAGMA journal_mode=DELETE;
CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS contents (
    content_id TEXT PRIMARY KEY,
    original_text TEXT NOT NULL,
    normalized_text TEXT NOT NULL,
    normalized_sha256 TEXT NOT NULL,
    normalization_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS documents (
    doc_id TEXT PRIMARY KEY,
    type TEXT NOT NULL CHECK(type IN ('MAIL','CASE','ATTACHMENT','KNOWLEDGE','PUBLIC')),
    source_type TEXT NOT NULL,
    source_id TEXT NOT NULL,
    source_version TEXT NOT NULL,
    source_path TEXT NOT NULL,
    locator_json TEXT NOT NULL,
    title TEXT NOT NULL,
    original_title TEXT NOT NULL,
    content_id TEXT NOT NULL REFERENCES contents(content_id),
    duplicate_group_id TEXT NOT NULL,
    content_status TEXT NOT NULL,
    evidence_status TEXT NOT NULL,
    independently_verified INTEGER NOT NULL CHECK(independently_verified IN (0,1)),
    format TEXT,
    extraction_method TEXT,
    source_created_at TEXT,
    indexed_at TEXT NOT NULL,
    metadata_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS delta_doc_type ON documents(type, source_type);
CREATE TABLE IF NOT EXISTS tags (tag_id TEXT PRIMARY KEY, label TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS document_tags (
    doc_id TEXT NOT NULL REFERENCES documents(doc_id),
    tag_id TEXT NOT NULL REFERENCES tags(tag_id),
    origin TEXT NOT NULL,
    PRIMARY KEY(doc_id, tag_id, origin)
);
CREATE VIRTUAL TABLE IF NOT EXISTS document_search USING fts5(
    doc_id UNINDEXED, title_tokens, body_tokens, tag_tokens
);
"""


def delta_path(catalog_directory: Path = DEFAULT_CATALOG) -> Path:
    return Path(catalog_directory).expanduser().resolve() / DELTA_FILENAME


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _tokenize_for_fts(text: str) -> str:
    from pcb_assistant.knowledge import term_groups

    tokens: list[str] = []
    for group in term_groups(text or ""):
        for term in group:
            if term:
                tokens.append(term)
    if not tokens:
        return " ".join((text or "").split())
    return " ".join(tokens)


def delta_status(catalog_directory: Path = DEFAULT_CATALOG) -> dict:
    path = delta_path(catalog_directory)
    if not path.is_file():
        return {
            "present": False,
            "path": str(path),
            "documents": 0,
            "bytes": 0,
            "updated_at": None,
        }
    try:
        conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        with closing(conn):
            count = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            row = conn.execute("SELECT MAX(indexed_at) FROM documents").fetchone()
            latest = row[0] if row else None
        return {
            "present": True,
            "path": str(path),
            "documents": int(count),
            "bytes": path.stat().st_size,
            "updated_at": latest,
        }
    except (OSError, sqlite3.Error):
        return {
            "present": True,
            "path": str(path),
            "status": "corrupted",
            "documents": 0,
            "bytes": path.stat().st_size if path.is_file() else 0,
        }


def delta_add_document(
    catalog_directory: Path,
    *,
    title: str,
    text: str,
    doc_type: str = "KNOWLEDGE",
    source_type: str = "attachment",
    tags: tuple[str, ...] = (),
    source_name: str = "local_delta",
    fmt: str = "txt",
    metadata: dict | None = None,
) -> dict:
    """Append one document into <catalog_dir>/delta.sqlite3 without touching catalog.sqlite3."""
    if doc_type not in DOCUMENT_TYPES:
        raise CatalogError("invalid_delta_doc_type")
    if source_type not in SOURCE_TYPES:
        raise CatalogError("invalid_delta_source_type")
    raw_text = str(text or "").strip()
    if not raw_text:
        raise CatalogError("empty_delta_document")

    norm_text, norm_flags = normalize_text(raw_text)
    content_id = digest_text(raw_text)
    norm_sha = digest_text(norm_text)
    clean_title, _ = normalize_title(str(title or ""), source_name)
    doc_id = stable_id(doc_type, "delta", content_id, clean_title)
    now = _utc_now()

    path = delta_path(catalog_directory)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    try:
        conn.executescript(DELTA_SCHEMA)
        conn.execute(
            "INSERT OR REPLACE INTO metadata(key, value) VALUES('schema_version', ?)",
            (str(DELTA_SCHEMA_VERSION),),
        )
        conn.execute(
            "INSERT OR IGNORE INTO contents(content_id, original_text, normalized_text, normalized_sha256, normalization_json) "
            "VALUES(?,?,?,?,?)",
            (content_id, raw_text, norm_text, norm_sha, json_text(norm_flags)),
        )
        existed = conn.execute("SELECT 1 FROM documents WHERE doc_id=?", (doc_id,)).fetchone() is not None
        conn.execute(
            """INSERT OR REPLACE INTO documents(
                doc_id, type, source_type, source_id, source_version, source_path, locator_json,
                title, original_title, content_id, duplicate_group_id, content_status,
                evidence_status, independently_verified, format, extraction_method,
                source_created_at, indexed_at, metadata_json
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                doc_id,
                doc_type,
                source_type,
                f"delta:{content_id[:16]}",
                "delta_overlay_v1",
                source_name,
                json_text({"overlay": "delta", "source": source_name}),
                clean_title,
                str(title or clean_title),
                content_id,
                f"GRP_{content_id[:24]}",
                "ready",
                "local_delta_unverified",
                0,
                fmt,
                "delta_ingest",
                now,
                now,
                json_text(metadata or {"overlay": "delta"}),
            ),
        )
        tag_labels = []
        for raw_tag in tags:
            if not str(raw_tag).strip():
                continue
            tid, label = canonical_topic(str(raw_tag))
            conn.execute("INSERT OR IGNORE INTO tags(tag_id, label) VALUES(?,?)", (tid, label))
            conn.execute(
                "INSERT OR IGNORE INTO document_tags(doc_id, tag_id, origin) VALUES(?,?,?)",
                (doc_id, tid, "delta"),
            )
            tag_labels.append(label)

        conn.execute("DELETE FROM document_search WHERE doc_id=?", (doc_id,))
        conn.execute(
            "INSERT INTO document_search(doc_id, title_tokens, body_tokens, tag_tokens) VALUES(?,?,?,?)",
            (
                doc_id,
                _tokenize_for_fts(clean_title),
                _tokenize_for_fts(norm_text[:20000]),
                " ".join(tag_labels),
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return {
        "status": "updated" if existed else "added",
        "doc_id": doc_id,
        "type": doc_type,
        "title": clean_title,
        "chars": len(raw_text),
        "overlay": "delta",
    }


def delta_ingest_bytes(
    catalog_directory: Path,
    filename: str,
    raw_bytes: bytes,
    *,
    title: str | None = None,
    doc_type: str = "KNOWLEDGE",
    source_type: str = "attachment",
    tags: tuple[str, ...] = (),
) -> dict:
    """Extract a local file (Excel/PDF/Word/CSV/TXT) and append it to delta.sqlite3."""
    from pcb_assistant.ingestion.extract import decode_text, extract_attachment, file_kind

    safe_name = Path(str(filename or "").replace("\\", "/")).name.strip()
    if not safe_name or not raw_bytes:
        raise CatalogError("invalid_delta_file")
    kind = file_kind(safe_name, raw_bytes)
    if kind == "unsupported":
        ext = Path(safe_name).suffix.lower().lstrip(".")
        if ext in ("md", "log", "json", "yaml", "yml"):
            kind = "txt"
        else:
            raise CatalogError("unsupported_delta_file_type")

    try:
        units, _stats = extract_attachment(bytes(raw_bytes), kind, ocr=False)
        text = "\n\n".join(
            f"[{u.label}]\n{u.text}" if u.label else u.text
            for u in units
            if getattr(u, "text", "").strip()
        )
    except Exception:
        if kind in ("txt", "csv", "xml", "html", "htm"):
            text = decode_text(bytes(raw_bytes))
        else:
            raise CatalogError("delta_extract_failed") from None

    return delta_add_document(
        catalog_directory,
        title=(title or safe_name),
        text=text,
        doc_type=doc_type,
        source_type=source_type,
        tags=tags,
        source_name=safe_name,
        fmt=kind,
        metadata={"overlay": "delta", "filename": safe_name, "bytes": len(raw_bytes)},
    )


def delta_search(
    catalog_directory: Path,
    query: str = "",
    *,
    doc_type: str | None = None,
    source_type: str | None = None,
    limit: int = 20,
) -> list[dict]:
    """Read-only search over delta.sqlite3 returning cli.search()-compatible result rows."""
    path = delta_path(catalog_directory)
    if not path.is_file():
        return []
    try:
        conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
    except sqlite3.Error:
        return []

    from pcb_assistant.knowledge import term_groups

    with closing(conn):
        conditions = []
        params: list = []
        join = ""
        score = "0.0"
        q = (query or "").strip()
        if q:
            terms = [t for g in term_groups(q) for t in g if t]
            if not terms:
                terms = [q]
            expr = " OR ".join('"' + t.replace('"', '""') + '"' for t in terms[:24])
            join = "JOIN document_search ON document_search.doc_id=d.doc_id"
            score = "bm25(document_search,0.0,5.0,1.0,2.0)"
            conditions.append("document_search MATCH ?")
            params.append(expr)
        if doc_type:
            conditions.append("d.type=?")
            params.append(doc_type)
        if source_type:
            conditions.append("d.source_type=?")
            params.append(source_type)
        where = " AND ".join(conditions) if conditions else "1=1"
        sql = f"""
            SELECT d.doc_id, d.type, d.source_type, d.title, d.source_version, d.source_path,
                   d.locator_json, d.evidence_status, d.independently_verified, d.content_status,
                   d.format, d.extraction_method, d.duplicate_group_id, 1 AS matching_duplicates,
                   {score} AS score, substr(COALESCE(c.normalized_text, c.original_text), 1, 240) AS preview
            FROM documents d JOIN contents c USING(content_id) {join}
            WHERE {where}
            ORDER BY score, d.doc_id
            LIMIT ?
        """
        rows = []
        try:
            for row in conn.execute(sql, [*params, max(1, int(limit))]):
                entry = dict(row)
                entry["locator"] = json.loads(entry.pop("locator_json"))
                entry["independently_verified"] = bool(entry["independently_verified"])
                entry["overlay"] = "delta"
                entry["tags"] = [
                    dict(t) for t in conn.execute(
                        "SELECT t.tag_id, t.label FROM document_tags dt JOIN tags t USING(tag_id) WHERE dt.doc_id=?",
                        (row["doc_id"],),
                    )
                ]
                rows.append(entry)
        except sqlite3.Error:
            return []
        return rows


def delta_document(catalog_directory: Path, doc_id: str) -> dict | None:
    """Read full document record from delta.sqlite3 in strict read-only mode."""
    path = delta_path(catalog_directory)
    if not path.is_file():
        return None
    try:
        conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
    except sqlite3.Error:
        return None
    with closing(conn):
        row = conn.execute(
            """SELECT d.*, c.original_text, c.normalized_text, c.normalized_sha256, c.normalization_json
               FROM documents d JOIN contents c USING(content_id) WHERE d.doc_id=?""",
            (doc_id,),
        ).fetchone()
        if row is None:
            return None
        entry = dict(row)
        for name in list(entry):
            if name.endswith("_json"):
                entry[name[:-5]] = json.loads(entry.pop(name))
        entry["independently_verified"] = bool(entry["independently_verified"])
        entry["overlay"] = "delta"
        entry["tags"] = [
            dict(t) for t in conn.execute(
                "SELECT t.tag_id, t.label, dt.origin FROM document_tags dt JOIN tags t USING(tag_id) WHERE dt.doc_id=?",
                (doc_id,),
            )
        ]
        entry["source_count"] = 1
        entry["quality_issue_count"] = 0
        entry["duplicate_count"] = 1
        return entry

"""Interactive multi-turn PCB Agent workbench and persistent local Case workspace.

All case state and optional local API profiles are stored strictly under
``.private/`` (never inside the read-only Catalog and never committed to Git).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time

from pcb_assistant.catalog.common import CatalogError, DEFAULT_CATALOG, json_text
import pcb_assistant.catalog.feedback as pilot_feedback
import pcb_assistant.config as runtime_config
import pcb_assistant.interfaces.mcp as phase6_mcp
from pcb_assistant.knowledge import term_groups
from pcb_assistant.paths import ROOT, python_executable
import pcb_assistant.router as router


MAX_CASE_ATTACHMENT_BYTES = 12 * 1024 * 1024
MAX_CASE_ATTACHMENT_CHARS = 30_000
_FILE_ID_RE = re.compile(r"^FILE_[0-9a-f]{16}$")


DEFAULT_PROFILE_PATH = runtime_config.DEFAULT_PROFILE_PATH
DEFAULT_CASES_DIR = ROOT / ".private" / "cases"
CASE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
CASE_SCHEMA = "pcb-case-workspace-v1"
ALLOWED_PROFILE_ENV_KEYS = runtime_config.ALLOWED_PROFILE_ENV_KEYS
_KEY_NAME_RE = runtime_config.KEY_NAME_RE


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _compact_sop_summary(result: dict) -> dict | None:
    diag = result.get("diagnosis")
    if not isinstance(diag, dict):
        return None
    hyps = []
    for h in (diag.get("hypotheses") or [])[:5]:
        if not isinstance(h, dict):
            continue
        contra = [
            str(item.get("observation") or "")
            for item in (h.get("contradicting_evidence") or [])
            if isinstance(item, dict) and item.get("observation")
        ]
        hyps.append({
            "rank": h.get("rank"),
            "cause_id": h.get("cause_id"),
            "cause_label": h.get("cause_label"),
            "score": h.get("score"),
            "evidence_strength": h.get("evidence_strength"),
            "contradicting": contra,
            "verification_steps": list(h.get("verification_steps") or [])[:2],
        })
    return {
        "defect": diag.get("defect"),
        "defect_label": diag.get("defect_label"),
        "facts": dict(diag.get("facts") or {}),
        "hypotheses": hyps,
    }


def validate_case_id(case_id: str) -> str:
    if not isinstance(case_id, str) or not CASE_ID_RE.fullmatch(case_id.strip()):
        raise CatalogError("invalid_case_id")
    return case_id.strip()


def load_local_agent_env(
    profile_path: Path | None = None,
    *,
    profile_name: str | None = None,
    dotenv_path: Path | None = None,
    base_env: dict[str, str] | None = None,
) -> tuple[dict[str, str], bool]:
    """Load optional local agent profile JSON + .env into an environment mapping.

    Explicit environment variables in ``base_env`` always take precedence over
    values from ``.env`` and the profile file. Never logs or prints secret values.
    """
    target = Path(profile_path) if profile_path is not None else DEFAULT_PROFILE_PATH
    use_default_dotenv = (
        base_env is None and dotenv_path is None and target == DEFAULT_PROFILE_PATH
    )
    return runtime_config.load_runtime_env(
        target,
        profile_name=profile_name,
        dotenv_path=dotenv_path,
        base_env=base_env,
        include_default_dotenv=use_default_dotenv,
    )


class CaseWorkspace:
    """Local persistent case store under .private/cases/ (never writes to Catalog)."""

    def __init__(self, cases_dir: Path = DEFAULT_CASES_DIR, *, catalog_directory: Path = DEFAULT_CATALOG):
        self.cases_dir = Path(cases_dir).expanduser().resolve()
        self.catalog_directory = Path(catalog_directory).expanduser().resolve()
        if (
            self.cases_dir == self.catalog_directory
            or self.cases_dir.is_relative_to(self.catalog_directory)
        ):
            raise CatalogError("case_workspace_inside_catalog_forbidden")

    def _path(self, case_id: str) -> Path:
        clean_id = validate_case_id(case_id)
        return self.cases_dir / f"{clean_id}.json"

    def list_cases(self) -> list[dict]:
        if not self.cases_dir.is_dir():
            return []
        items = []
        for path in sorted(self.cases_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(data, dict) or data.get("schema") != CASE_SCHEMA:
                continue
            items.append({
                "case_id": data.get("case_id", path.stem),
                "title": data.get("title", ""),
                "turns": len(data.get("turns") or []),
                "notes": len(data.get("notes") or []),
                "attachments": len(data.get("attachments") or []),
                "updated_at": data.get("updated_at", ""),
            })
        items.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
        return items

    def open_or_create(self, case_id: str, *, title: str = "") -> dict:
        clean_id = validate_case_id(case_id)
        path = self._path(clean_id)
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise CatalogError("invalid_case_workspace_file") from exc
            if not isinstance(data, dict) or data.get("schema") != CASE_SCHEMA:
                raise CatalogError("invalid_case_workspace_file")
            data.setdefault("attachments", [])
            return data
        now = _utc_now()
        data = {
            "schema": CASE_SCHEMA,
            "case_id": clean_id,
            "title": title.strip() or clean_id,
            "created_at": now,
            "updated_at": now,
            "catalog_version": phase6_mcp.catalog_version(self.catalog_directory),
            "history": [],
            "turns": [],
            "notes": [],
            "attachments": [],
        }
        self.save(data)
        return data

    def save(self, case_data: dict) -> Path:
        clean_id = validate_case_id(case_data.get("case_id", ""))
        self.cases_dir.mkdir(parents=True, exist_ok=True)
        case_data["updated_at"] = _utc_now()
        target = self._path(clean_id)
        temp = target.with_suffix(".json.tmp")
        temp.write_text(json_text(case_data, pretty=True) + "\n", encoding="utf-8")
        temp.replace(target)
        return target

    def append_turn(self, case_data: dict, question: str, outcome) -> dict:
        import pcb_assistant.interfaces.presentation as presentation

        result = outcome.result
        raw_answer = str(result.get("answer") or "").strip()
        raw_citations = [
            item for item in (result.get("citations") or [])
            if isinstance(item, dict) and (item.get("excerpt_id") or item.get("citation_id"))
        ]
        answer_text, polished_cits = presentation.polish_answer_for_ui(
            raw_answer,
            raw_citations,
            answer_mode=result.get("answer_mode"),
        )
        case_data.setdefault("history", []).append({"role": "user", "content": question})
        case_data["history"].append({"role": "assistant", "content": answer_text[:2800]})
        if case_data.get("title") == case_data.get("case_id") and question:
            case_data["title"] = question[:60]
        citations = [
            {
                "excerpt_id": item.get("excerpt_id") or item.get("citation_id"),
                "ref_num": item.get("ref_num", idx),
                "doc_id": item.get("doc_id", ""),
                "title": item.get("title", ""),
                "display_title": item.get("display_title") or item.get("title", ""),
                "source_type": item.get("source_type", ""),
                "text": str(item.get("text") or "")[:600],
                "display_text": str(item.get("display_text") or item.get("text") or "")[:600],
            }
            for idx, item in enumerate(polished_cits, start=1)
        ]
        turn = {
            "timestamp": _utc_now(),
            "question": question,
            "status": outcome.status,
            "route": (result.get("workflow") or {}).get("route"),
            "answer_mode": result.get("answer_mode"),
            "evidence_status": result.get("evidence_status"),
            "data_egress": outcome.data_egress,
            "answer": answer_text,
            "citations": citations,
            "missing_information": list(result.get("missing_information") or []),
            "clarifying_questions": list(result.get("clarifying_questions") or []),
            "sop": _compact_sop_summary(result),
            "agent_trace": list(result.get("agent_trace") or []),
            "result_fingerprint": result.get("result_fingerprint"),
        }
        case_data.setdefault("turns", []).append(turn)
        self.save(case_data)
        return turn

    def append_note(self, case_data: dict, text: str) -> dict:
        clean = str(text or "").strip()
        if not clean:
            raise CatalogError("note_text_required")
        entry = {"timestamp": _utc_now(), "text": clean}
        case_data.setdefault("notes", []).append(entry)
        self.save(case_data)
        return entry

    def update_rca(self, case_data: dict, payload: dict) -> dict:
        """Persist structured D4 Root Cause Analysis (6M Fishbone + 5-Why) on a case."""
        if not isinstance(payload, dict):
            raise CatalogError("invalid_rca_payload")
        raw_fb = payload.get("fishbone") or {}
        fishbone = {}
        for key in ("machine", "material", "method", "environment", "measurement", "man"):
            items = raw_fb.get(key) if isinstance(raw_fb, dict) else []
            if not isinstance(items, list):
                items = []
            cleaned: list[str] = []
            for it in items:
                s = str(it or "").strip()[:180]
                if s and s not in cleaned:
                    cleaned.append(s)
            fishbone[key] = cleaned[:12]

        raw_whys = payload.get("five_whys") or []
        if not isinstance(raw_whys, list):
            raw_whys = []
        five_whys = [str(w or "").strip()[:240] for w in raw_whys[:5]]
        while len(five_whys) < 5:
            five_whys.append("")

        rca = {
            "problem": str(payload.get("problem") or case_data.get("title") or "").strip()[:240],
            "fishbone": fishbone,
            "five_whys": five_whys,
            "root_cause": str(payload.get("root_cause") or "").strip()[:300],
            "updated_at": _utc_now(),
        }
        case_data["rca"] = rca
        self.save(case_data)
        return rca

    def auto_draft_rca(self, case_data: dict) -> dict:
        """Deterministically draft a 6M Fishbone + 5-Why starting point from the latest SOP state."""
        turns = case_data.get("turns") or []
        last_sop = next(
            (t.get("sop") for t in reversed(turns) if isinstance(t, dict) and t.get("sop")),
            None,
        )
        fishbone: dict[str, list[str]] = {
            "machine": [],
            "material": [],
            "method": [],
            "environment": [],
            "measurement": [],
            "man": [],
        }
        buckets = (
            ("machine", ("压机", "热盘", "真空", "钢板", "缓冲垫", "设备", "油压", "加压机构", "加热")),
            ("material", ("板材", "PP", "半固化片", "树脂", "铜箔", "吸潮", "吸湿", "老化", "棕化", "黑化", "流胶", "胶量", "介质")),
            ("method", ("升温", "曲线", "配方", "烘板", "烘烤", "铆钉", "叠构", "对称", "程序", "压力", "保压", "冷却", "窗口")),
            ("environment", ("湿度", "环境", "洁净", "露点", "存储", "温湿", "车间")),
            ("measurement", ("切片", "测厚", "X-Ray", "曲线记录", "检测", "监控", "热电偶")),
            ("man", ("操作", "配料", "装板", "错料", "清洁", "人为")),
        )

        def _classify(text: str) -> str:
            for key, kws in buckets:
                if any(kw in text for kw in kws):
                    return key
            return "method"

        problem = str(case_data.get("title") or "")
        five_whys = ["", "", "", "", ""]
        if isinstance(last_sop, dict):
            defect = str(last_sop.get("defect_label") or "").strip()
            facts = last_sop.get("facts") or {}
            parts = [p for p in (facts.get("stackup"), facts.get("material"), facts.get("location"), defect) if p]
            if parts:
                problem = " / ".join(str(p) for p in parts)
            hyps = [h for h in (last_sop.get("hypotheses") or []) if isinstance(h, dict)]
            active_hyps = [h for h in hyps if not (h.get("contradicting") or [])]
            for h in active_hyps[:8]:
                label = str(h.get("cause_label") or h.get("cause_id") or "").strip()
                if not label:
                    continue
                branch = _classify(label)
                if label not in fishbone[branch]:
                    fishbone[branch].append(label)
            for h in active_hyps[:2]:
                for step in (h.get("verification_steps") or [])[:2]:
                    s = str(step or "").strip()
                    if s and s not in fishbone["measurement"] and len(fishbone["measurement"]) < 4:
                        fishbone["measurement"].append(f"待测：{s}")
            if active_hyps:
                top = active_hyps[0]
                top_label = str(top.get("cause_label") or top.get("cause_id") or "").strip()
                five_whys[0] = f"现象：{problem or '压合异常'}，首要指向「{top_label}」"
                steps = [str(s).strip() for s in (top.get("verification_steps") or []) if str(s).strip()]
                if steps:
                    five_whys[1] = f"待通过现场复核确认：{steps[0]}"
            normals = facts.get("normal_observations") or []
            if normals:
                excl = "已排除正常项：" + "、".join(str(n) for n in normals[:3])
                if excl not in fishbone["measurement"]:
                    fishbone["measurement"].append(excl)

        return self.update_rca(case_data, {
            "problem": problem,
            "fishbone": fishbone,
            "five_whys": five_whys,
            "root_cause": (case_data.get("rca") or {}).get("root_cause", ""),
        })

    def rename_case(self, case_id: str, title: str) -> dict:
        clean_title = str(title or "").strip()[:120]
        if not clean_title:
            raise CatalogError("case_title_required")
        data = self.open_or_create(case_id)
        data["title"] = clean_title
        self.save(data)
        return data

    def delete_case(self, case_id: str) -> dict:
        clean_id = validate_case_id(case_id)
        path = self._path(clean_id)
        if not path.is_file():
            raise CatalogError("case_not_found")
        path.unlink()
        files_dir = self._files_dir(clean_id)
        if files_dir.is_dir():
            shutil.rmtree(files_dir, ignore_errors=True)
        return {"status": "deleted", "case_id": clean_id}

    def _files_dir(self, case_id: str) -> Path:
        clean_id = validate_case_id(case_id)
        return self.cases_dir / f"{clean_id}_files"

    def attach_file(
        self,
        case_data: dict,
        filename: str,
        raw_bytes: bytes,
        *,
        max_bytes: int = MAX_CASE_ATTACHMENT_BYTES,
    ) -> dict:
        """Persist and locally extract a field attachment strictly inside cases_dir."""
        clean_id = validate_case_id(case_data.get("case_id", ""))
        safe_name = Path(str(filename or "").replace("\\", "/")).name.strip()
        if not safe_name or safe_name in (".", ".."):
            raise CatalogError("invalid_attachment_filename")
        if not isinstance(raw_bytes, (bytes, bytearray)) or not raw_bytes:
            raise CatalogError("empty_attachment_file")
        if len(raw_bytes) > max_bytes:
            raise CatalogError("attachment_too_large")

        from pcb_assistant.ingestion.extract import (
            IMAGE_TYPES,
            decode_text,
            extract_attachment,
            file_kind,
        )

        kind = file_kind(safe_name, raw_bytes)
        if kind == "unsupported":
            ext = Path(safe_name).suffix.lower().lstrip(".")
            if ext in ("md", "log", "json", "yaml", "yml"):
                kind = "txt"
            else:
                raise CatalogError("unsupported_attachment_type")

        use_ocr = (
            kind in IMAGE_TYPES
            and importlib.util.find_spec("rapidocr_onnxruntime") is not None
        )
        extracted_text = ""
        units_count = 0
        try:
            units, _stats = extract_attachment(bytes(raw_bytes), kind, ocr=use_ocr)
            units_count = len(units)
            parts = [
                f"[{u.label}]\n{u.text}" if u.label else u.text
                for u in units
                if getattr(u, "text", "").strip()
            ]
            extracted_text = "\n\n".join(parts)[:MAX_CASE_ATTACHMENT_CHARS]
        except Exception as exc:
            if kind in ("txt", "csv", "xml", "html", "htm"):
                extracted_text = decode_text(bytes(raw_bytes))[:MAX_CASE_ATTACHMENT_CHARS]
                units_count = 1 if extracted_text.strip() else 0
            else:
                raise CatalogError(f"attachment_extract_failed:{type(exc).__name__}") from exc

        digest = hashlib.sha256(raw_bytes).hexdigest()
        file_id = "FILE_" + digest[:16]
        files_dir = self._files_dir(clean_id)
        files_dir.mkdir(parents=True, exist_ok=True)
        txt_path = files_dir / f"{file_id}.extracted.txt"
        txt_path.write_text(extracted_text, encoding="utf-8")

        preview = " ".join(extracted_text.split())[:260]
        entry = {
            "file_id": file_id,
            "filename": safe_name[:160],
            "kind": kind,
            "bytes": len(raw_bytes),
            "chars": len(extracted_text),
            "units_count": units_count,
            "preview": preview,
            "uploaded_at": _utc_now(),
        }
        attachments = [
            item for item in (case_data.get("attachments") or [])
            if isinstance(item, dict) and item.get("file_id") != file_id
        ]
        attachments.append(entry)
        case_data["attachments"] = attachments
        self.save(case_data)
        return entry

    def read_attachment_text(
        self,
        case_data: dict,
        file_id: str,
        *,
        max_chars: int = 10_000,
    ) -> dict:
        clean_id = validate_case_id(case_data.get("case_id", ""))
        if not isinstance(file_id, str) or not _FILE_ID_RE.fullmatch(file_id.strip()):
            raise CatalogError("invalid_file_id")
        meta = next(
            (item for item in (case_data.get("attachments") or []) if item.get("file_id") == file_id),
            None,
        )
        if meta is None:
            raise CatalogError("attachment_not_found")
        txt_path = self._files_dir(clean_id) / f"{file_id}.extracted.txt"
        text = txt_path.read_text(encoding="utf-8") if txt_path.is_file() else ""
        return {
            **meta,
            "text": text[:max_chars],
            "truncated": len(text) > max_chars,
        }

    def remove_attachment(self, case_data: dict, file_id: str) -> dict:
        clean_id = validate_case_id(case_data.get("case_id", ""))
        if not isinstance(file_id, str) or not _FILE_ID_RE.fullmatch(file_id.strip()):
            raise CatalogError("invalid_file_id")
        before = list(case_data.get("attachments") or [])
        after = [item for item in before if item.get("file_id") != file_id]
        if len(after) == len(before):
            raise CatalogError("attachment_not_found")
        case_data["attachments"] = after
        self.save(case_data)
        txt_path = self._files_dir(clean_id) / f"{file_id}.extracted.txt"
        try:
            txt_path.unlink()
        except OSError:
            pass
        return {"status": "deleted", "file_id": file_id}

    def build_attachment_context(
        self,
        case_data: dict,
        question: str,
        *,
        max_chars: int = 2400,
    ) -> str:
        """Build a bounded relevant snippet from attached case files for Q&A comparison."""
        attachments = case_data.get("attachments") or []
        if not attachments:
            return ""
        clean_id = validate_case_id(case_data.get("case_id", ""))
        groups = term_groups(question) if question else []
        terms = [t.casefold() for g in groups for t in g if t]
        blocks = []
        used = 0
        per_file_cap = max(400, max_chars // max(1, len(attachments)))
        for meta in attachments[:4]:
            fid = meta.get("file_id")
            if not fid:
                continue
            txt_path = self._files_dir(clean_id) / f"{fid}.extracted.txt"
            if not txt_path.is_file():
                continue
            text = txt_path.read_text(encoding="utf-8").strip()
            if not text:
                continue
            lowered = text.casefold()
            hit_pos = -1
            for term in terms:
                idx = lowered.find(term)
                if idx >= 0 and (hit_pos < 0 or idx < hit_pos):
                    hit_pos = idx
            start = max(0, hit_pos - 120) if hit_pos >= 0 else 0
            snippet = text[start:start + per_file_cap].strip()
            block = f"【现场上传文件：{meta.get('filename', fid)}】\n{snippet}"
            if used + len(block) > max_chars:
                block = block[:max(0, max_chars - used)]
            if block:
                blocks.append(block)
                used += len(block)
            if used >= max_chars:
                break
        return "\n\n".join(blocks)


def recall_private_experience(
    question: str,
    *,
    cases_dir: Path = DEFAULT_CASES_DIR,
    feedback_root: Path = pilot_feedback.DEFAULT_FEEDBACK_ROOT,
    exclude_case_id: str | None = None,
    limit: int = 3,
) -> list[dict]:
    """Recall matching local engineer notes, closed cases, and feedback ledger lessons."""
    q = (question or "").strip()
    if not q:
        return []
    groups = term_groups(q)
    terms = list(dict.fromkeys(
        t.casefold() for g in groups for t in g if isinstance(t, str) and len(t.strip()) >= 2
    ))
    q_facts = router._facts(q)
    q_defect = q_facts.get("defect")
    q_material = str(q_facts.get("material") or "").casefold()

    hits: list[tuple[int, str, dict]] = []

    # 1. Scan local persisted cases with engineer field notes or matching SOP
    cdir = Path(cases_dir)
    if cdir.is_dir():
        for path in cdir.glob("*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(data, dict) or data.get("schema") != CASE_SCHEMA:
                continue
            cid = data.get("case_id", path.stem)
            if exclude_case_id and cid == exclude_case_id:
                continue
            notes = data.get("notes") or []
            if not notes:
                continue
            turns = data.get("turns") or []
            last_sop = next(
                (t.get("sop") for t in reversed(turns) if isinstance(t, dict) and t.get("sop")),
                None,
            )
            corpus = " ".join([
                str(data.get("title") or ""),
                " ".join(str(n.get("text") or "") for n in notes),
                " ".join(str(t.get("question") or "") for t in turns[:3]),
            ]).casefold()
            matched = [t for t in terms if t in corpus]
            score = len(matched) * 2
            if q_defect and isinstance(last_sop, dict) and last_sop.get("defect") == q_defect:
                score += 4
                if last_sop.get("defect_label") and last_sop["defect_label"] not in matched:
                    matched.insert(0, str(last_sop["defect_label"]))
            if q_material and q_material in corpus:
                score += 4
            if score >= 3:
                latest_note = notes[-1]
                hits.append((
                    score,
                    str(latest_note.get("timestamp") or data.get("updated_at") or ""),
                    {
                        "source": "case_note",
                        "ref_id": cid,
                        "title": str(data.get("title") or cid)[:80],
                        "matched_terms": matched[:5],
                        "summary": str(latest_note.get("text") or "")[:240],
                        "timestamp": str(latest_note.get("timestamp") or data.get("updated_at") or ""),
                    },
                ))

    # 2. Scan local private feedback / lesson ledger
    fb_file = Path(feedback_root) / "feedback.jsonl"
    if fb_file.is_file():
        rows, _ = pilot_feedback._read_rows(fb_file)
        for row in rows:
            txt = str(row.get("text") or "").strip()
            if not txt:
                continue
            corpus = txt.casefold()
            matched = [t for t in terms if t in corpus]
            score = len(matched) * 2
            if q_material and q_material in corpus:
                score += 4
            if q_defect and router._facts(txt).get("defect") == q_defect:
                score += 3
            if score >= 3:
                hits.append((
                    score,
                    str(row.get("created_at") or ""),
                    {
                        "source": "feedback_ledger",
                        "ref_id": str(row.get("feedback_id") or ""),
                        "title": f"人工经验回流 ({row.get('kind', 'other')})",
                        "matched_terms": matched[:5],
                        "summary": txt[:240],
                        "timestamp": str(row.get("created_at") or ""),
                    },
                ))

    hits.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in hits[:max(1, int(limit))]]


def export_case_markdown(
    case_data: dict,
    destination: Path,
    *,
    overwrite: bool = False,
    catalog_directory: Path | None = None,
) -> dict:
    """Export one persisted Case workspace to a Markdown 8D / troubleshooting draft."""
    target = Path(destination).expanduser().resolve(strict=False)
    if target.suffix.lower() != ".md":
        raise CatalogError("case_export_requires_markdown")
    if catalog_directory is not None:
        cat_root = Path(catalog_directory).expanduser().resolve(strict=False)
        if target == cat_root or target.is_relative_to(cat_root):
            raise CatalogError("case_export_inside_catalog_forbidden")
    if not target.parent.is_dir():
        raise CatalogError("case_export_parent_missing")

    lines = [
        f"# PCB 压合异常排查草稿：{case_data.get('case_id', '')}",
        "",
        f"- 标题：{case_data.get('title', '')}",
        f"- 创建时间：{case_data.get('created_at', '')}",
        f"- 更新时间：{case_data.get('updated_at', '')}",
        f"- Catalog 版本：{case_data.get('catalog_version') or 'unknown'}",
        "",
        "> 边界说明：本草稿由本地检索与受控排查辅助生成，引用的邮件、附件和 OCR 数值均未独立核验，**不可直接作为放行或生产工艺参数**，需结合现场曲线、切片与工程师确认。",
        "",
    ]
    notes = case_data.get("notes") or []
    if notes:
        lines.append("## 现场补充记录")
        for note in notes:
            lines.append(f"- [{note.get('timestamp', '')}] {note.get('text', '')}")
        lines.append("")

    turns = case_data.get("turns") or []
    lines.append("## 排查回合记录")
    for idx, turn in enumerate(turns, start=1):
        lines.extend([
            f"### 第 {idx} 轮（{turn.get('route') or 'unknown'} / {turn.get('answer_mode') or 'unknown'}）",
            f"**问题**：{turn.get('question', '')}",
            "",
            turn.get("answer", ""),
            "",
        ])
        cits = turn.get("citations") or []
        if cits:
            lines.append("**引用清单**：")
            for cit in cits:
                lines.append(
                    f"- `{cit.get('excerpt_id')}` · {cit.get('source_type') or ''} · {cit.get('title') or ''}"
                )
            lines.append("")

    payload = "\n".join(lines).rstrip() + "\n"
    try:
        with target.open("w" if overwrite else "x", encoding="utf-8", newline="\n") as stream:
            stream.write(payload)
    except FileExistsError as exc:
        raise CatalogError("case_export_exists") from exc
    return {
        "status": "exported",
        "path": str(target),
        "bytes": len(payload.encode("utf-8")),
        "turns": len(turns),
        "notes": len(notes),
    }


def mcp_client_config(
    catalog_directory: Path = DEFAULT_CATALOG,
    *,
    toolset: str = "agent",
    include_agent_env_placeholders: bool = True,
    http_origin: str = "http://127.0.0.1:8765",
) -> dict:
    """Return ready-to-paste MCP client & mcpo snippets without secrets."""
    cat = str(Path(catalog_directory).expanduser().resolve())
    py_venv = Path(python_executable(".venv"))
    py = str(py_venv) if py_venv.is_file() else sys.executable
    script = str((ROOT / "phase6_mcp.py").resolve())
    args = ["-X", "utf8", "-B", script, "--catalog", cat]
    if toolset == "agent":
        args.extend(["--toolset", "agent"])
    env_block = {}
    if include_agent_env_placeholders:
        env_block = {
            "PCB_ALLOW_CLOUD_EGRESS": "true",
            "PCB_EGRESS_SCOPE": "sanitized_catalog",
            "PCB_AGENT_LOOP": "true",
            "PCB_LLM_PROVIDER": "openai_chat_completions",
            "PCB_LLM_BASE_URL": "https://api.deepseek.com/v1",
            "PCB_LLM_MODEL": "deepseek-chat",
            "PCB_LLM_API_KEY_ENV": "DEEPSEEK_API_KEY",
            "DEEPSEEK_API_KEY": "<YOUR_API_KEY>",
        }
    return {
        "recommended_mcpServers_using_local_profile": {
            "mcpServers": {
                "pcb-assistant": {
                    "command": py,
                    "args": args,
                    "cwd": str(ROOT),
                }
            }
        },
        "mcpServers": {
            "pcb-assistant": {
                "command": py,
                "args": args,
                "cwd": str(ROOT),
                **({"env": env_block} if env_block else {}),
            }
        },
        "streamable_http_mcp": {
            "mcpServers": {
                "pcb-assistant-http": {
                    "type": "streamable-http",
                    "url": f"{http_origin.rstrip('/')}/mcp",
                }
            }
        },
        "mcpo_command_for_open_webui": (
            f"uvx mcpo --port 8000 -- \"{py}\" "
            + " ".join(f'"{item}"' if " " in item else item for item in args)
        ),
    }


def _ask_once(
    question: str,
    history: list[dict],
    *,
    mode: str,
    catalog_directory: Path,
    env: dict[str, str],
    filters: dict | None = None,
    on_event=None,
):
    """Execute one turn through router.answer() under the active environment."""
    arguments = {
        "question": question,
        "mode": "managed" if mode == "agent" else "evidence_only",
        "history": list(history)[-8:],
        **{k: v for k, v in (filters or {}).items() if v},
    }
    request_id = f"REQ_WB_{int(time.time() * 1000)}"
    # Apply merged profile env only for the duration of this turn.
    saved = {k: os.environ.get(k) for k in env}
    try:
        for k, v in env.items():
            os.environ[k] = v
        if mode == "agent" and "PCB_AGENT_LOOP" not in env:
            os.environ["PCB_AGENT_LOOP"] = "true"
        with phase6_mcp._catalog_context(catalog_directory):
            return router.answer(
                arguments,
                request_id,
                catalog_directory=catalog_directory,
                operation_runner=lambda name, inputs: phase6_mcp._tool_call_result(
                    name, inputs, request_id),
                on_event=on_event,
            )
    finally:
        for k, old in saved.items():
            if old is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = old


def _print_turn(outcome, elapsed_s: float):
    result = outcome.result
    route = (result.get("workflow") or {}).get("route", "unknown")
    answer_mode = result.get("answer_mode", "unknown")
    trace = result.get("agent_trace") or []
    print()
    print(result.get("answer", ""))
    meta = [
        f"route={route}",
        f"mode={answer_mode}",
        f"status={outcome.status}",
        f"egress={outcome.data_egress}",
        f"elapsed={elapsed_s:.1f}s",
    ]
    if trace:
        tools_summary = ",".join(item.get("tool", "?") for item in trace)
        meta.append(f"tools={len(trace)}({tools_summary})")
    usage = (result.get("model") or {}).get("usage") or {}
    if usage.get("total_tokens"):
        meta.append(f"tokens={usage['total_tokens']}")
    if outcome.status == "fallback":
        reason = (result.get("model") or {}).get("fallback_reason")
        if reason:
            meta.append(f"fallback={reason}")
    print("\n[" + " | ".join(meta) + "]")


def _repl(
    *,
    catalog_directory: Path,
    workspace: CaseWorkspace,
    initial_case: dict | None,
    mode: str,
    env: dict[str, str],
    profile_loaded: bool,
):
    active_case = initial_case
    ephemeral_history: list[dict] = []
    last_outcome = None
    active_mode = mode

    print("PCB 压合排查工作台（只读 Catalog + 脱敏出境受控 Agent）")
    print(
        f"当前模式：{active_mode} | 本地配置：{'已加载' if profile_loaded else '未找到（使用当前环境变量）'}"
        + (f" | 当前病例：{active_case['case_id']}" if active_case else "")
    )
    print(
        "指令：/mode agent|local 切换模式 | /case new|open|list|show|close <ID> 管理病例 | "
        "/note <记录> | /report <路径.md> [--overwrite] 导出排查草稿 | /sources | /trace | /clear | /exit"
    )

    while True:
        prompt = f"\n[{active_case['case_id']}|{active_mode}] 你> " if active_case else f"\n[{active_mode}] 你> "
        try:
            line = input(prompt).strip()
        except (EOFError, KeyboardInterrupt):
            print("\n已退出。")
            return 0
        if not line:
            continue
        if line in ("/exit", "/quit"):
            print("已退出。")
            return 0
        if line == "/clear":
            if active_case:
                active_case["history"] = []
                workspace.save(active_case)
            ephemeral_history.clear()
            print("当前对话上下文已清空。")
            continue
        if line.startswith("/mode"):
            parts = line.split()
            if len(parts) == 2 and parts[1] in ("agent", "local"):
                active_mode = parts[1]
                print(f"已切换为 {active_mode} 模式。")
            else:
                print("用法：/mode agent 或 /mode local")
            continue
        if line == "/sources":
            if not last_outcome:
                print("还没有查询记录。")
                continue
            cits = last_outcome.result.get("citations") or []
            if not cits:
                print("上一轮没有返回引用。")
                continue
            for item in cits:
                cid = item.get("excerpt_id") or item.get("citation_id")
                print(f"- {cid} | {item.get('source_type', '')} | {item.get('title', '')}")
            continue
        if line == "/trace":
            if not last_outcome:
                print("还没有查询记录。")
                continue
            trace = last_outcome.result.get("agent_trace") or []
            print(json.dumps(trace, ensure_ascii=False, indent=2))
            continue
        if line.startswith("/case"):
            parts = line.split(maxsplit=2)
            sub = parts[1] if len(parts) >= 2 else "list"
            if sub == "list":
                print(json.dumps(workspace.list_cases(), ensure_ascii=False, indent=2))
            elif sub in ("new", "open") and len(parts) >= 3:
                try:
                    active_case = workspace.open_or_create(parts[2])
                    print(f"已打开病例：{active_case['case_id']}（已有 {len(active_case['turns'])} 轮记录）")
                except CatalogError as exc:
                    print(f"病例操作失败：{exc}", file=sys.stderr)
            elif sub == "show":
                if not active_case:
                    print("当前未打开病例。")
                else:
                    summary = {
                        "case_id": active_case["case_id"],
                        "title": active_case["title"],
                        "turns": len(active_case["turns"]),
                        "notes": active_case["notes"],
                        "updated_at": active_case["updated_at"],
                    }
                    print(json.dumps(summary, ensure_ascii=False, indent=2))
            elif sub == "close":
                active_case = None
                print("已关闭当前病例，回到临时会话。")
            else:
                print("用法：/case list | /case new <ID> | /case open <ID> | /case show | /case close")
            continue
        if line.startswith("/note"):
            if not active_case:
                print("请先用 /case new <ID> 打开一个病例。", file=sys.stderr)
                continue
            note_text = line[5:].strip()
            try:
                entry = workspace.append_note(active_case, note_text)
                print(f"已记录现场备注：{entry['text']}")
            except CatalogError as exc:
                print(f"记录失败：{exc}", file=sys.stderr)
            continue
        if line.startswith("/report"):
            if not active_case:
                print("请先用 /case new <ID> 打开一个病例。", file=sys.stderr)
                continue
            parts = line.split()
            overwrite = "--overwrite" in parts
            path_parts = [p for p in parts[1:] if p != "--overwrite"]
            if not path_parts:
                print("用法：/report <路径.md> [--overwrite]", file=sys.stderr)
                continue
            try:
                receipt = export_case_markdown(
                    active_case,
                    Path(path_parts[0]),
                    overwrite=overwrite,
                    catalog_directory=catalog_directory,
                )
                print(json.dumps(receipt, ensure_ascii=False, indent=2))
            except CatalogError as exc:
                print(f"导出失败：{exc}", file=sys.stderr)
            continue

        current_history = active_case["history"] if active_case else ephemeral_history
        started = time.monotonic()
        try:
            outcome = _ask_once(
                line,
                current_history,
                mode=active_mode,
                catalog_directory=catalog_directory,
                env=env,
            )
        except Exception as exc:
            print(f"执行失败：{exc}", file=sys.stderr)
            continue
        elapsed_s = time.monotonic() - started
        last_outcome = outcome
        if active_case:
            workspace.append_turn(active_case, line, outcome)
        else:
            ephemeral_history.append({"role": "user", "content": line})
            ephemeral_history.append({
                "role": "assistant",
                "content": str(outcome.result.get("answer") or "")[:2800],
            })
        _print_turn(outcome, elapsed_s)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="PCB 压合多轮排查工作台（受控出境 Agent + 本地持久化病例）",
    )
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument(
        "--mode", choices=("agent", "local"), default="agent",
        help="agent 启用脱敏出境受控 Agent（无配置自动回退本地）；local 强制纯本地",
    )
    parser.add_argument("--case", dest="case_id", help="打开或新建本地持久化病例 ID")
    parser.add_argument("--cases-dir", type=Path, default=DEFAULT_CASES_DIR)
    parser.add_argument(
        "--agent-config", type=Path, default=None,
        help="可选本地配置 JSON（默认读取 .private/agent_profile.json）",
    )
    parser.add_argument("--profile", default=None, help="选择命名模型渠道（默认使用当前激活渠道）")
    parser.add_argument("--json", action="store_true", dest="as_json", help="单次提问输出完整 JSON")
    parser.add_argument("--mcp-config", action="store_true", help="输出 MCP 客户端 / Open WebUI (mcpo) 接入配置")
    parser.add_argument("--toolset", choices=("single", "agent"), default="agent")
    parser.add_argument("question", nargs="?", default="")
    args = parser.parse_args(argv)

    if args.mcp_config:
        cfg = mcp_client_config(args.catalog, toolset=args.toolset)
        print(json.dumps(cfg, ensure_ascii=False, indent=2))
        return 0

    try:
        env, loaded = load_local_agent_env(args.agent_config, profile_name=args.profile)
        workspace = CaseWorkspace(args.cases_dir, catalog_directory=args.catalog)
        active_case = workspace.open_or_create(args.case_id) if args.case_id else None
    except CatalogError as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2

    if args.question:
        history = active_case["history"] if active_case else []
        started = time.monotonic()
        outcome = _ask_once(
            args.question,
            history,
            mode=args.mode,
            catalog_directory=args.catalog,
            env=env,
        )
        elapsed_s = time.monotonic() - started
        if active_case:
            workspace.append_turn(active_case, args.question, outcome)
        if args.as_json:
            print(json.dumps({
                "status": outcome.status,
                "external_services": outcome.external_services,
                "data_egress": outcome.data_egress,
                "warnings": list(outcome.warnings),
                "errors": list(outcome.errors),
                "result": outcome.result,
            }, ensure_ascii=False, indent=2))
        else:
            _print_turn(outcome, elapsed_s)
        return 0

    return _repl(
        catalog_directory=args.catalog,
        workspace=workspace,
        initial_case=active_case,
        mode=args.mode,
        env=env,
        profile_loaded=loaded,
    )


if __name__ == "__main__":
    raise SystemExit(main())

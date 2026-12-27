"""Human-friendly presentation polisher for Web Workbench & /v1 Mobile Gateway.

Transforms mechanical fallback / deterministic catalog dumps into clean, deduplicated,
source-grouped engineering cards without altering raw ``pcb_assistant.catalog.chat``
contract payloads used by CLI / MCP contract tests:
- Strips the redundant ``## 可追溯依据`` machine dump (internal IDs / offsets / duplicate quotes).
- Eliminates internal snake_case warning codes (e.g. ``bounded_candidate_window_truncated``).
- Filters out tiny broken OCR fragments (e.g. ``"[实体]面靶标)"``, ``"1 组靶标"``) and complaint noise.
- Deduplicates near-identical OCR lines (merging their citation references).
- Cleans jarring ``[实体]`` / ``====>`` OCR artifacts and groups local excerpts by source document.
- Maps verbose ``[EXC_<24hex>]`` hashes to compact sequential ``[1]``, ``[2]`` footnote numbers.
"""
from __future__ import annotations

import re

_EXC_BRACKET_RE = re.compile(r"\[((?:EXC_[0-9a-f]{24})(?:\s*,\s*EXC_[0-9a-f]{24})*)\]")
_SINGLE_EXC_RE = re.compile(r"EXC_[0-9a-f]{24}")
_APPENDIX_SPLIT_RE = re.compile(r"\n+##\s*可追溯依据\b", re.MULTILINE)
_RAW_CODE_PAREN_RE = re.compile(r"[（(]`?[a-z][a-z0-9_]{6,}`?[）)]")
_NOISE_COMPLAINT_RE = re.compile(r"(没人关心|没人关|沒有停線|没有停线|不予理会|扯皮)")
_SUBSTANTIVE_CHAR_RE = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")


def clean_excerpt_display_text(raw: str) -> str:
    """Clean OCR noise, redundant quotes, and jarring ``[实体]`` markers for human reading."""
    s = str(raw or "").strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        s = s[1:-1].strip()
    # Clean noisy ASCII separator runs before/around [实体]
    s = re.sub(r"={2,}>?\s*(?:\[实体\])?\s*", "：", s)
    s = re.sub(r"-{3,}>?\s*", " → ", s)
    # Collapse consecutive [实体] placeholders
    s = re.sub(r"(?:\[实体\][,，、\s]*){2,}", " … ", s)
    # Soften remaining [实体] placeholders:
    # - When flanked by CJK characters inside a word (e.g. "靶[实体]移量"), mark subtly with "·"
    s = re.sub(r"(?<=[\u4e00-\u9fff])\[实体\](?=[\u4e00-\u9fff])", "·", s)
    # - Leading/trailing/standalone [实体] with comma -> remove noise
    s = re.sub(r"[,，、]\s*\[实体\]\s*[,，、]", "，", s)
    s = re.sub(r"^\[实体\][,，、:：\s]*", "", s)
    s = re.sub(r"[,，、\s]*\[实体\]$", "", s)
    s = s.replace("[实体]", "…")
    s = re.sub(r"[,，]\s*…\s*[,，]", "，", s)
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = re.sub(r"^[,，、:：;；\s]+", "", s)
    return s.strip()


def clean_source_title(title: str) -> str:
    """Humanize internal attachment/mail titles (e.g. ``ZIP 附件/压缩成员20/图片``)."""
    t = str(title or "").strip() or "本地资料"
    t = re.sub(r"ZIP\s*附件/压缩成员\d+/图片", "图示附件（OCR 提取）", t)
    t = re.sub(r"ZIP\s*附件/压缩成员\d+/", "归档附件 · ", t)
    t = clean_excerpt_display_text(t)
    return t or "本地资料"


def _char_bigrams(text: str) -> set[str]:
    norm = "".join(_SUBSTANTIVE_CHAR_RE.findall(text.lower()))
    if len(norm) < 2:
        return {norm} if norm else set()
    return {norm[i : i + 2] for i in range(len(norm) - 1)}


def _is_near_duplicate(a: str, b: str) -> bool:
    norm_a = "".join(_SUBSTANTIVE_CHAR_RE.findall(a.lower()))
    norm_b = "".join(_SUBSTANTIVE_CHAR_RE.findall(b.lower()))
    if not norm_a or not norm_b:
        return True
    if norm_a in norm_b or norm_b in norm_a:
        shorter, longer = sorted((len(norm_a), len(norm_b)))
        if shorter >= 8 and shorter / max(1, longer) >= 0.55:
            return True
    bg_a = _char_bigrams(norm_a)
    bg_b = _char_bigrams(norm_b)
    if not bg_a or not bg_b:
        return False
    inter = len(bg_a & bg_b)
    smaller = min(len(bg_a), len(bg_b))
    union = len(bg_a | bg_b)
    return (inter / max(1, union) >= 0.58) or (smaller >= 8 and inter / smaller >= 0.78)


def _excerpt_quality_score(raw_text: str, cleaned_text: str) -> int:
    """Score an excerpt by information density so substantive steps outrank fragments/chatter."""
    meaningful = "".join(_SUBSTANTIVE_CHAR_RE.findall(cleaned_text))
    n = len(meaningful)
    if n < 6:
        return -50
    score = min(n, 90)
    entity_hits = raw_text.count("[实体]")
    score -= entity_hits * 12
    if _NOISE_COMPLAINT_RE.search(raw_text):
        score -= 45
    if any(kw in cleaned_text for kw in ("方法", "步骤", "检查", "确认", "原因", "温度", "压力", "厚度", "计算", "测量", "流程", "标准")):
        score += 18
    return score


def _restructure_raw_excerpt_answer(body: str, citations: list[dict]) -> str:
    """Rebuild raw ``## 资料中的解释`` / ``## 选型资料与条件核对`` dumps into clean grouped cards."""
    cit_map: dict[str, dict] = {}
    for c in citations or []:
        if isinstance(c, dict):
            cid = str(c.get("excerpt_id") or c.get("citation_id") or "").strip()
            if cid:
                cit_map[cid] = c

    # Extract all cited excerpt items in order
    candidates: list[dict] = []
    if cit_map:
        for cid, c in cit_map.items():
            raw_txt = str(c.get("text") or "").strip()
            cleaned = clean_excerpt_display_text(raw_txt)
            candidates.append({
                "cids": [cid],
                "raw": raw_txt,
                "text": cleaned,
                "title": clean_source_title(str(c.get("title") or "")),
                "doc_id": str(c.get("doc_id") or ""),
                "score": _excerpt_quality_score(raw_txt, cleaned),
            })
    else:
        # Fallback: parse inline - "..." [EXC_...] bullets directly from body
        for line in body.splitlines():
            s = line.strip()
            if not s.startswith("- "):
                continue
            cids = _SINGLE_EXC_RE.findall(s)
            if not cids:
                continue
            txt_part = _EXC_BRACKET_RE.sub("", s[2:]).strip()
            cleaned = clean_excerpt_display_text(txt_part)
            candidates.append({
                "cids": list(dict.fromkeys(cids)),
                "raw": txt_part,
                "text": cleaned,
                "title": "本地资料摘录",
                "doc_id": "",
                "score": _excerpt_quality_score(txt_part, cleaned),
            })

    if not candidates:
        return body

    # Filter out broken tiny fragments & pure complaint chatter when good excerpts exist
    good = [item for item in candidates if item["score"] >= 6]
    pool = good if good else [item for item in candidates if len("".join(_SUBSTANTIVE_CHAR_RE.findall(item["text"]))) >= 3]
    if not pool:
        pool = candidates[:3]

    # Sort best information density first, then deduplicate near-identical OCR lines
    pool.sort(key=lambda item: item["score"], reverse=True)
    deduped: list[dict] = []
    for item in pool:
        merged = False
        for existing in deduped:
            if _is_near_duplicate(item["text"], existing["text"]):
                for cid in item["cids"]:
                    if cid not in existing["cids"]:
                        existing["cids"].append(cid)
                # Keep the cleaner/more informative phrasing
                if len(item["text"]) > len(existing["text"]) and item["raw"].count("[实体]") <= existing["raw"].count("[实体]"):
                    existing["text"] = item["text"]
                merged = True
                break
        if not merged:
            deduped.append(item)
        if len(deduped) >= 6:
            break

    # Group cleanly by humanized source title (merging pages of the same PDF/doc family)
    grouped_order: list[str] = []
    grouped_items: dict[str, list[dict]] = {}
    for item in deduped:
        grp = re.sub(r"/第\d+页$", "", item["title"])
        if grp not in grouped_items:
            grouped_order.append(grp)
            grouped_items[grp] = []
        grouped_items[grp].append(item)

    header = "## 选型参考要点" if "## 选型资料与条件核对" in body else "## 本地资料检索要点"
    out_lines: list[str] = [header]
    for grp in grouped_order:
        items = grouped_items[grp]
        if len(grouped_order) > 1 or grp != "本地资料摘录":
            out_lines.append(f"### 📄 {grp}")
        for it in items:
            cite_tags = " ".join(f"[{cid}]" for cid in it["cids"][:3])
            page_m = re.search(r"(第\d+页)", it["title"])
            page_prefix = f"（{page_m.group(1)}）" if (page_m and page_m.group(1) not in grp) else ""
            out_lines.append(f"- {page_prefix}{it['text']} {cite_tags}")

    # Preserve meaningful domain gap notes (excluding boilerplate machine codes)
    if "## 适用范围与缺口" in body:
        gap_part = body.split("## 适用范围与缺口", 1)[1]
        meaningful_gaps: list[str] = []
        for ln in gap_part.splitlines():
            t = ln.strip().lstrip("- ").strip()
            if not t:
                continue
            if any(skip in t for skip in (
                "bounded_candidate_window_truncated",
                "more_sources_available_in_bounded_window",
                "历史试验数值不作为通用工艺设定",
            )):
                continue
            t = _RAW_CODE_PAREN_RE.sub("", t).strip()
            if t:
                meaningful_gaps.append(f"- {t}")
        if meaningful_gaps:
            out_lines.extend(["", "### 🔍 待核对条件", *meaningful_gaps[:3]])

    out_lines.extend([
        "",
        "> 注：以上摘自本地历史资料（离线展示，未经过大模型推理润色），具体工艺参数请结合对应板材规格书与现场实测核对。",
    ])
    return "\n".join(out_lines)


def polish_answer_for_ui(
    answer: str,
    citations: list[dict] | None = None,
    *,
    answer_mode: str | None = None,
) -> tuple[str, list[dict]]:
    """Polish ``answer`` and ``citations`` for Web Workbench & external chat clients.

    Keeps ``[EXC_<24hex>]`` tokens inside the returned markdown so UI renderers can
    turn them into interactive ``[1]``, ``[2]`` pills, while stripping duplicate
    machine appendices, snake_case codes, and raw OCR fragment clutter.
    """
    raw = str(answer or "").strip()
    cits = [dict(c) for c in (citations or []) if isinstance(c, dict)]
    for c in cits:
        if c.get("title"):
            c["display_title"] = clean_source_title(str(c["title"]))
        if c.get("text"):
            c["display_text"] = clean_excerpt_display_text(str(c["text"]))

    if not raw:
        return ("", cits)

    # 1. Always strip the redundant "## 可追溯依据" raw machine dump
    body = _APPENDIX_SPLIT_RE.split(raw, maxsplit=1)[0].strip()

    # 2. If this is a raw deterministic excerpt dump (knowledge / selection / diagnosis fallback), restructure cleanly
    is_raw_dump = (
        body.startswith("## 资料中的解释\n以下为本地资料原文")
        or body.startswith("## 选型资料与条件核对\n以下为本地资料原文")
    )
    if is_raw_dump:
        body = _restructure_raw_excerpt_answer(body, cits)
    elif "## 证据中的直接线索\n" in body:
        # Clean the raw quoted clue bullets inside diagnosis fallback while keeping directions & steps
        before_clues, rest = body.split("## 证据中的直接线索\n", 1)
        # Split rest at next "## " heading
        next_sec_m = re.search(r"\n##\s+", rest)
        clue_block = rest[:next_sec_m.start()] if next_sec_m else rest
        tail_block = rest[next_sec_m.start():] if next_sec_m else ""
        grouped_clues = _restructure_raw_excerpt_answer("## 资料中的解释\n" + clue_block, cits)
        # Strip the trailing "> 注：..." disclaimer inside middle block and replace header
        grouped_clues = re.sub(r"\n+> 注：.*$", "", grouped_clues).replace("## 本地资料检索要点", "## 证据中的关键线索", 1)
        cleaned_tail: list[str] = []
        skip_sec = False
        for ln in tail_block.splitlines():
            if ln.startswith("## 证据覆盖情况") or ln.startswith("## 建议补充信息"):
                skip_sec = True
                continue
            if ln.startswith("## "):
                skip_sec = False
            if skip_sec:
                continue
            if any(code in ln for code in (
                "bounded_candidate_window_truncated",
                "more_sources_available_in_bounded_window",
            )):
                continue
            cleaned_tail.append(_RAW_CODE_PAREN_RE.sub("", ln))
        body = (before_clues.rstrip() + "\n\n" + grouped_clues.strip() + "\n" + "\n".join(cleaned_tail)).strip()
    else:
        # Clean machine codes & bracketed comma lists [EXC_a, EXC_b] -> [EXC_a] [EXC_b]
        cleaned_lines: list[str] = []
        for ln in body.splitlines():
            if any(code in ln for code in (
                "bounded_candidate_window_truncated",
                "more_sources_available_in_bounded_window",
            )):
                continue
            ln = _RAW_CODE_PAREN_RE.sub("", ln)
            ln = _EXC_BRACKET_RE.sub(
                lambda m: " ".join(f"[{cid}]" for cid in _SINGLE_EXC_RE.findall(m.group(1))),
                ln,
            )
            cleaned_lines.append(ln)
        body = "\n".join(cleaned_lines).strip()

    # Reorder/filter citations so #1, #2, #3 match the exact order they appear in body!
    referenced_in_order = list(dict.fromkeys(_SINGLE_EXC_RE.findall(body)))
    if referenced_in_order and cits:
        by_id = {str(c.get("excerpt_id") or c.get("citation_id") or ""): c for c in cits}
        ordered_cits: list[dict] = []
        for idx, cid in enumerate(referenced_in_order, start=1):
            if cid in by_id:
                item = dict(by_id[cid])
                item["ref_num"] = idx
                ordered_cits.append(item)
        # For raw excerpt dumps we intentionally pruned noise/fragments, so keep only referenced citations;
        # for synthesized answers keep any extra supporting citations afterwards.
        if not is_raw_dump:
            seen_ids = set(referenced_in_order)
            next_num = len(ordered_cits) + 1
            for c in cits:
                cid = str(c.get("excerpt_id") or c.get("citation_id") or "")
                if cid and cid not in seen_ids:
                    item = dict(c)
                    item["ref_num"] = next_num
                    next_num += 1
                    ordered_cits.append(item)
        cits = ordered_cits
    else:
        for idx, c in enumerate(cits, start=1):
            c["ref_num"] = idx

    return (body, cits)


def replace_exc_with_numbered_badges(markdown_text: str, citations: list[dict]) -> tuple[str, list[dict]]:
    """Replace ``[EXC_<24hex>]`` inline with ``[1]``, ``[2]`` for external clients (Kelivo / Open WebUI / Dify)."""
    num_map: dict[str, int] = {}
    used_cits: list[dict] = []
    for c in citations or []:
        cid = str(c.get("excerpt_id") or c.get("citation_id") or "")
        if cid:
            num = int(c.get("ref_num") or (len(num_map) + 1))
            num_map[cid] = num

    referenced: list[str] = []

    def _sub(match: re.Match) -> str:
        cids = _SINGLE_EXC_RE.findall(match.group(0))
        badges: list[str] = []
        for cid in cids:
            if cid not in num_map:
                num_map[cid] = len(num_map) + 1
            if cid not in referenced:
                referenced.append(cid)
            badges.append(f"[{num_map[cid]}]")
        return "".join(badges)

    converted = _EXC_BRACKET_RE.sub(_sub, markdown_text)
    by_id = {str(c.get("excerpt_id") or c.get("citation_id") or ""): c for c in (citations or [])}
    for cid in referenced:
        if cid in by_id:
            used_cits.append(by_id[cid])
    if not used_cits:
        used_cits = list(citations or [])[:5]
    return (converted, used_cits)

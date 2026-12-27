"""OpenAI-compatible (/v1/models, /v1/chat/completions) multi-modal & reasoning gateway.

Allows native mobile AI apps (Kelivo, RikkaHub, Chatbox) and team portals
(Open WebUI, LobeChat, Dify, FastGPT, AstrBot/LangBot) to connect directly to
the local PCB Lamination Workbench while preserving 100% of local privacy guards:
- Inline base64 photos/files from mobile cameras are extracted locally via RapidOCR/extractors
  (raw images NEVER leave this machine).
- Live retrieval & verification steps stream as ``delta.reasoning_content`` so mobile clients
  render a collapsible native "Thinking / 查证过程" card.
- Every answer passes through ``workbench._ask_once`` (scope gate, negative-evidence damping,
  two-hop attachment lookup, EgressGuard zero-residue check, and [EXC_...] citation whitelist).
"""
from __future__ import annotations

import base64
import importlib.util
import json
from pathlib import Path
import queue
import re
import threading
import time
import uuid

from pcb_assistant.catalog.common import CatalogError
import pcb_assistant.interfaces.mcp as phase6_mcp
import pcb_assistant.interfaces.presentation as presentation
import pcb_assistant.interfaces.workbench as workbench

MODEL_AGENT = "pcb-agent"
MODEL_LOCAL = "pcb-local"

_FOOTER_MARKER = "\n\n---\n### 📚 参考资料来源"
_DATA_URI_RE = re.compile(
    r"^data:([A-Za-z0-9.+/-]+)?;base64,([A-Za-z0-9+/=\s]+)$",
    re.DOTALL,
)
_MAX_INLINE_IMAGES = 4
_MAX_SINGLE_IMAGE_BYTES = 12 * 1024 * 1024

_MIME_EXT_MAP = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/webp": "webp",
    "image/bmp": "bmp",
    "application/pdf": "pdf",
    "text/csv": "csv",
    "text/plain": "txt",
}


def list_models_payload() -> dict:
    """Return standard OpenAI GET /v1/models response."""
    now = int(time.time())
    return {
        "object": "list",
        "data": [
            {
                "id": MODEL_AGENT,
                "object": "model",
                "created": now,
                "owned_by": "pcb-assistant-local",
                "description": "PCB 压合受控脱敏多步排查 Agent（支持手机拍照本地 OCR + 思考链 + 强制引用校验）",
            },
            {
                "id": MODEL_LOCAL,
                "object": "model",
                "created": now,
                "owned_by": "pcb-assistant-local",
                "description": "PCB 压合 100% 纯本地离线确定性检索与诊断引擎（零外网）",
            },
        ],
    }


def _strip_appended_footer(text: str) -> str:
    idx = text.find(_FOOTER_MARKER)
    return text[:idx].rstrip() if idx >= 0 else text


def _extract_data_uri_locally(data_uri: str, index: int, filename_hint: str = "") -> tuple[str, str]:
    """Decode a base64 data: URI strictly in-memory and extract text/OCR locally.

    Returns ``(display_name, extracted_text)``. Never makes network requests.
    """
    match = _DATA_URI_RE.match(data_uri.strip())
    if not match:
        return ("", "")
    mime = (match.group(1) or "image/jpeg").lower().strip()
    b64_data = re.sub(r"\s+", "", match.group(2))
    try:
        raw_bytes = base64.b64decode(b64_data, validate=False)
    except (ValueError, TypeError):
        return ("", "")
    if not raw_bytes or len(raw_bytes) > _MAX_SINGLE_IMAGE_BYTES:
        return ("", "")

    from pcb_assistant.ingestion.extract import (
        IMAGE_TYPES,
        decode_text,
        extract_attachment,
        file_kind,
    )

    ext = _MIME_EXT_MAP.get(mime, "jpg")
    safe_name = filename_hint.strip() or f"mobile_upload_{index}.{ext}"
    kind = file_kind(safe_name, raw_bytes)
    if kind == "unsupported":
        kind = ext if ext in ("txt", "csv", "pdf") else "jpg"

    use_ocr = (
        kind in IMAGE_TYPES
        and importlib.util.find_spec("rapidocr_onnxruntime") is not None
    )
    try:
        units, _stats = extract_attachment(raw_bytes, kind, ocr=use_ocr)
        parts = [
            f"[{u.label}]\n{u.text}" if getattr(u, "label", "") else u.text
            for u in units
            if getattr(u, "text", "").strip()
        ]
        extracted = "\n".join(parts).strip()[:5000]
        return (safe_name, extracted)
    except Exception:
        if kind in ("txt", "csv"):
            return (safe_name, decode_text(raw_bytes).strip()[:5000])
        return (safe_name, "")


def _extract_message_text_and_media(content) -> tuple[str, list[tuple[str, str]], int]:
    """Parse OpenAI string or multi-part content array into (text, [(name, ocr_text)], image_count)."""
    if isinstance(content, str):
        return (content.strip(), [], 0)
    if not isinstance(content, list):
        return ("", [], 0)

    texts: list[str] = []
    extracted_media: list[tuple[str, str]] = []
    media_seen = 0

    for part in content:
        if not isinstance(part, dict):
            continue
        ptype = str(part.get("type") or "").lower()
        if ptype in ("text", "input_text"):
            t = str(part.get("text") or "").strip()
            if t:
                texts.append(t)
        elif ptype in ("image_url", "input_image") and media_seen < _MAX_INLINE_IMAGES:
            img_obj = part.get("image_url")
            url = img_obj.get("url", "") if isinstance(img_obj, dict) else str(img_obj or part.get("url") or "")
            if url.startswith("data:"):
                media_seen += 1
                name, ocr_txt = _extract_data_uri_locally(url, media_seen)
                extracted_media.append((name or f"photo_{media_seen}.jpg", ocr_txt))
        elif ptype == "file" and media_seen < _MAX_INLINE_IMAGES:
            fobj = part.get("file") if isinstance(part.get("file"), dict) else {}
            f_data = str(fobj.get("file_data") or "")
            f_name = str(fobj.get("filename") or "")
            if f_data.startswith("data:"):
                media_seen += 1
                name, txt = _extract_data_uri_locally(f_data, media_seen, filename_hint=f_name)
                extracted_media.append((name or f_name or f"file_{media_seen}", txt))

    return ("\n".join(texts).strip(), extracted_media, media_seen)


def _detect_client_meta_task(messages: list[dict]) -> str | None:
    """Detect automatic title/follow-up generation prompts sent by Open WebUI, Kelivo, RikkaHub, LobeChat.

    Returns a fast deterministic string reply if matched, avoiding wasted RAG runs or scope-gate rejections.
    """
    if not messages:
        return None
    last_text, _, _ = _extract_message_text_and_media(messages[-1].get("content"))
    sys_texts = [
        _extract_message_text_and_media(m.get("content"))[0]
        for m in messages
        if isinstance(m, dict) and m.get("role") == "system"
    ]
    combined = ("\n".join(sys_texts) + "\n" + last_text).lower()

    is_followup_task = (
        "follow-up questions" in combined
        or "follow_ups" in combined
        or "suggest 3-5 relevant" in combined
    )
    if is_followup_task and "json" in combined:
        return json.dumps(
            {
                "follow_ups": [
                    "压机真空曲线与升温速率是否正常？",
                    "异常集中在板边四角还是整板随机分布？",
                    "切片确认分层位于铜面结合处还是介质层内部？",
                ]
            },
            ensure_ascii=False,
        )

    is_tags_task = ("generate 1-3 broad tags" in combined or '"tags":' in combined) and "json" in combined
    if is_tags_task:
        return json.dumps({"tags": ["PCB压合", "工艺排查"]}, ensure_ascii=False)

    is_title_task = any(
        kw in combined
        for kw in (
            "concise title",
            "brief title",
            "3-5 word title",
            "generate a title",
            "生成一个简短",
            "生成简短标题",
            "对话标题",
            "总结为标题",
        )
    )
    if is_title_task:
        # Extract from the first real user message or inside the prompt
        seed = ""
        for m in messages[:-1]:
            if isinstance(m, dict) and m.get("role") == "user":
                t, _, _ = _extract_message_text_and_media(m.get("content"))
                if t:
                    seed = t
                    break
        if not seed:
            lines = [ln.strip() for ln in last_text.splitlines() if ln.strip() and not ln.strip().startswith("#")]
            seed = lines[-1] if lines else "PCB压合排查"
        clean_title = re.sub(r"[\r\n\t#\"'`*]+", " ", seed).strip()[:22] or "PCB压合排查"
        if '"title"' in combined and "json" in combined:
            return json.dumps({"title": clean_title}, ensure_ascii=False)
        return clean_title
    return None


def parse_chat_completion_request(body: dict) -> dict:
    """Validate and normalize an OpenAI /v1/chat/completions JSON body."""
    raw_messages = body.get("messages")
    if not isinstance(raw_messages, list) or not raw_messages:
        raise CatalogError("messages_required")

    model = str(body.get("model") or MODEL_AGENT).strip()
    mode = "local" if model == MODEL_LOCAL or model.endswith("-local") else "agent"
    stream = bool(body.get("stream", False))
    include_reasoning = body.get("include_reasoning", True) is not False

    meta_reply = _detect_client_meta_task(raw_messages)
    if meta_reply is not None:
        return {
            "meta_reply": meta_reply,
            "model": model or MODEL_AGENT,
            "mode": mode,
            "stream": stream,
            "include_reasoning": False,
        }

    history: list[dict[str, str]] = []
    for msg in raw_messages[:-1]:
        if not isinstance(msg, dict):
            continue
        role = str(msg.get("role") or "").lower()
        if role not in ("user", "assistant"):
            continue
        txt, prev_media, _ = _extract_message_text_and_media(msg.get("content"))
        if role == "assistant":
            txt = _strip_appended_footer(txt)
        for m_name, m_ocr in prev_media:
            if m_ocr:
                txt = (txt + f"\n[历史附件 {m_name} 提取文本]\n{m_ocr[:1500]}").strip()
        if txt:
            history.append({"role": role, "content": txt[:2800]})

    last_msg = raw_messages[-1] if isinstance(raw_messages[-1], dict) else {}
    question, latest_media, media_count = _extract_message_text_and_media(last_msg.get("content"))

    media_notes: list[str] = []
    ocr_blocks: list[str] = []
    for m_name, m_ocr in latest_media:
        if m_ocr:
            ocr_blocks.append(f"【现场上传照片/附件本地解析：{m_name}】\n{m_ocr}")
            media_notes.append(f"已在本机离线 OCR 解析 {m_name}（提取 {len(m_ocr)} 字符，原图不出本机）")
        else:
            media_notes.append(f"已接收图片 {m_name}（未检出清晰文字或未安装 RapidOCR，原图严格保留本机）")

    if ocr_blocks:
        history.append({
            "role": "user",
            "content": "以下为当前会话手机/客户端上传现场照片或文件的本机离线提取内容（未独立核验，仅供排查对照）：\n"
            + "\n\n".join(ocr_blocks),
        })
        if not question:
            question = "请结合上传现场照片提取的参数/现象排查 PCB 压合异常原因与核实方向：" + ocr_blocks[0][:300]
    elif media_count > 0 and not question:
        question = "现场上传了一张压合异常图片但暂未提取出文字，请提示压合外观异常通用排查需要补充哪些关键信息？"

    if not question:
        raise CatalogError("question_required")

    return {
        "meta_reply": None,
        "question": question,
        "history": history[-16:],
        "media_notes": media_notes,
        "model": model or MODEL_AGENT,
        "mode": mode,
        "stream": stream,
        "include_reasoning": include_reasoning,
    }


def format_rich_markdown_reply(
    sanitized_result: dict,
    *,
    recalled_experience: list[dict] | None = None,
) -> tuple[str, list[dict]]:
    """Format the verified answer + experience callout + clean numbered citations for mobile/portal clients."""
    blocks: list[str] = []

    recalled = list(recalled_experience or [])
    if recalled:
        exp_lines = ["> 💡 **本机已验证实战经验提示**："]
        for item in recalled[:2]:
            exp_lines.append(f"> - **{item.get('title') or item.get('ref_id')}**：{item.get('summary') or ''}")
        blocks.append("\n".join(exp_lines))

    polished_body, polished_cits = presentation.polish_answer_for_ui(
        str(sanitized_result.get("answer") or ""),
        sanitized_result.get("citations") or [],
        answer_mode=sanitized_result.get("answer_mode"),
    )
    numbered_body, used_cits = presentation.replace_exc_with_numbered_badges(polished_body, polished_cits)
    if numbered_body:
        blocks.append(numbered_body)

    clarifying = [str(q).strip() for q in (sanitized_result.get("clarifying_questions") or []) if str(q).strip()]
    if clarifying and "建议补充" not in numbered_body and "待核实" not in numbered_body and "需要你确认" not in numbered_body:
        c_lines = ["### 🔍 建议现场补充核实"]
        for q in clarifying[:4]:
            c_lines.append(f"- {q}")
        blocks.append("\n".join(c_lines))

    citations_out: list[dict] = []
    for idx, item in enumerate(used_cits, start=1):
        cid = str(item.get("excerpt_id") or item.get("citation_id") or "").strip()
        if not cid:
            continue
        num = int(item.get("ref_num") or idx)
        disp_title = str(item.get("display_title") or item.get("title") or "本地资料")
        disp_text = str(item.get("display_text") or item.get("text") or "")[:600]
        citations_out.append({
            "ref_num": num,
            "excerpt_id": cid,
            "doc_id": str(item.get("doc_id") or ""),
            "title": disp_title,
            "source_type": str(item.get("source_type") or ""),
            "text": disp_text,
        })

    if citations_out:
        cit_lines = [_FOOTER_MARKER.strip()]
        for c in citations_out[:6]:
            snippet = re.sub(r"\s+", " ", c["text"]).strip()
            if len(snippet) > 120:
                snippet = snippet[:120] + "…"
            cit_lines.append(f"- **`[{c['ref_num']}]`** **{c['title']}**" + (f"：{snippet}" if snippet else ""))
        blocks.append("\n".join(cit_lines))

    return ("\n\n".join(blocks).strip(), citations_out)


def build_non_streaming_response(
    *,
    completion_id: str,
    model: str,
    content: str,
    reasoning_content: str = "",
    citations: list[dict] | None = None,
) -> dict:
    msg: dict = {"role": "assistant", "content": content}
    if reasoning_content:
        msg["reasoning_content"] = reasoning_content
    prompt_est = max(1, len(reasoning_content) // 4)
    comp_est = max(1, len(content) // 3)
    payload: dict = {
        "id": completion_id,
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": msg,
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": prompt_est,
            "completion_tokens": comp_est,
            "total_tokens": prompt_est + comp_est,
        },
    }
    if citations is not None:
        payload["citations"] = citations
    return payload


def run_completion(state, parsed: dict) -> tuple[str, str, list[dict]]:
    """Execute one synchronous completion against ``WorkbenchServerState``."""
    if parsed.get("meta_reply") is not None:
        return (str(parsed["meta_reply"]), "", [])

    reasoning_lines: list[str] = [f"• {note}" for note in (parsed.get("media_notes") or [])]

    def _collect_step(ev: dict):
        msg = str(ev.get("message") or ev.get("tool") or "").strip()
        if msg:
            reasoning_lines.append(f"• {msg}")

    recalled = workbench.recall_private_experience(
        parsed["question"],
        cases_dir=state.cases_dir,
        feedback_root=state.feedback_root,
    )
    if recalled:
        reasoning_lines.append(f"• 命中 {len(recalled)} 条本机已验证实战经验参考")

    with state.env_lock:
        env, _ = workbench.load_local_agent_env(state.profile_path)
        outcome = workbench._ask_once(
            parsed["question"],
            parsed["history"],
            mode=parsed["mode"],
            catalog_directory=state.catalog_directory,
            env=env,
            on_event=_collect_step,
        )

    sanitized = phase6_mcp.sanitize_payload(outcome.result)
    content, citations = format_rich_markdown_reply(sanitized, recalled_experience=recalled)
    reasoning_text = "\n".join(reasoning_lines) if parsed.get("include_reasoning", True) else ""
    return (content, reasoning_text, citations)


def iter_streaming_chunks(state, parsed: dict):
    """Yield SSE ``data: ...\\n\\n`` strings for OpenAI ``stream=True``."""
    comp_id = "chatcmpl-" + uuid.uuid4().hex[:20]
    created = int(time.time())
    model = parsed["model"]

    def _chunk(delta: dict, finish_reason: str | None = None, extra: dict | None = None) -> str:
        obj: dict = {
            "id": comp_id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model,
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
        }
        if extra:
            obj.update(extra)
        return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"

    yield _chunk({"role": "assistant", "content": ""})

    if parsed.get("meta_reply") is not None:
        yield _chunk({"content": str(parsed["meta_reply"])})
        yield _chunk({}, finish_reason="stop")
        yield "data: [DONE]\n\n"
        return

    include_reasoning = parsed.get("include_reasoning", True)
    if include_reasoning:
        yield _chunk({"reasoning_content": "• 已连接本机 PCB 压合受控引擎，正在准备检索与校验…\n"})
    for note in (parsed.get("media_notes") or []):
        if include_reasoning:
            yield _chunk({"reasoning_content": f"• {note}\n"})

    ev_queue: queue.Queue[tuple[str, object] | None] = queue.Queue()

    def _emit_step(ev: dict):
        msg = str(ev.get("message") or ev.get("tool") or "").strip()
        if msg:
            ev_queue.put(("step", msg))

    def _worker():
        try:
            recalled = workbench.recall_private_experience(
                parsed["question"],
                cases_dir=state.cases_dir,
                feedback_root=state.feedback_root,
            )
            if recalled:
                ev_queue.put(("step", f"命中 {len(recalled)} 条本机已验证实战经验参考…"))
            with state.env_lock:
                env, _ = workbench.load_local_agent_env(state.profile_path)
                outcome = workbench._ask_once(
                    parsed["question"],
                    parsed["history"],
                    mode=parsed["mode"],
                    catalog_directory=state.catalog_directory,
                    env=env,
                    on_event=_emit_step,
                )
            sanitized = phase6_mcp.sanitize_payload(outcome.result)
            content, citations = format_rich_markdown_reply(sanitized, recalled_experience=recalled)
            ev_queue.put(("done", (content, citations)))
        except Exception as exc:
            ev_queue.put(("error", str(exc)))
        finally:
            ev_queue.put(None)

    threading.Thread(target=_worker, daemon=True).start()

    while True:
        try:
            item = ev_queue.get(timeout=2.5)
        except queue.Empty:
            yield ": ping\n\n"
            continue
        if item is None:
            break
        kind, payload = item
        if kind == "step" and include_reasoning:
            yield _chunk({"reasoning_content": f"• {payload}\n"})
        elif kind == "error":
            yield _chunk({"content": f"⚠️ 本地引擎处理异常：{payload}"})
            yield _chunk({}, finish_reason="stop")
            yield "data: [DONE]\n\n"
            return
        elif kind == "done":
            content, citations = payload  # type: ignore[misc]
            # Stream verified content in crisp ~80-char chunks for smooth mobile rendering
            step = 80
            for idx in range(0, len(content), step):
                yield _chunk({"content": content[idx:idx + step]})
            yield _chunk({}, finish_reason="stop", extra={"citations": citations})
            yield "data: [DONE]\n\n"
            return

"""
title: PCB 压合受控排查引擎 (Native Citations + Local OCR)
author: pcb-assistant
version: 1.0.0
description: 连接本机 PCB 压合排查工作台 (/v1/chat/completions)，支持手机拍照本机离线 OCR、实时查证状态流与 Open WebUI 原生点击引用弹窗。
"""
from __future__ import annotations

import json
from typing import Callable
from urllib.request import Request, urlopen
from pydantic import BaseModel, Field


class Pipe:
    class Valves(BaseModel):
        PCB_WORKBENCH_BASE_URL: str = Field(
            default="http://host.docker.internal:8765/v1",
            description="PCB 压合工作台 OpenAI 兼容地址（Docker 部署填 host.docker.internal，同机直连填 127.0.0.1）",
        )
        PCB_API_TOKEN: str = Field(
            default="",
            description="工作台「📱 手机」弹窗中的车间访问口令（仅本机 127.0.0.1 模式可留空）",
        )

    def __init__(self):
        self.valves = self.Valves()

    def pipes(self):
        return [
            {"id": "pcb-agent", "name": "PCB 压合受控排查 Agent（含本机 OCR + 引用溯源）"},
            {"id": "pcb-local", "name": "PCB 压合纯离线检索诊断（零外网）"},
        ]

    async def pipe(
        self,
        body: dict,
        __event_emitter__: Callable | None = None,
    ):
        base = self.valves.PCB_WORKBENCH_BASE_URL.rstrip("/")
        model_raw = str(body.get("model") or "pcb-agent")
        model = "pcb-local" if model_raw.endswith("pcb-local") else "pcb-agent"

        payload = {
            "model": model,
            "messages": body.get("messages") or [],
            "stream": True,
            "include_reasoning": True,
        }
        headers = {"Content-Type": "application/json"}
        if self.valves.PCB_API_TOKEN.strip():
            headers["Authorization"] = f"Bearer {self.valves.PCB_API_TOKEN.strip()}"

        req = Request(
            f"{base}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        if __event_emitter__:
            await __event_emitter__({
                "type": "status",
                "data": {"description": "正在连接本机 PCB 受控排查底座…", "done": False},
            })

        with urlopen(req, timeout=120) as resp:
            for raw_line in resp:
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line.startswith("data: "):
                    continue
                data_str = line[6:].strip()
                if data_str == "[DONE]":
                    break
                chunk = json.loads(data_str)
                choices = chunk.get("choices") or []
                delta = (choices[0].get("delta") if choices else None) or {}

                step_txt = delta.get("reasoning_content")
                if step_txt and __event_emitter__:
                    clean_step = step_txt.replace("•", "").strip()
                    if clean_step:
                        await __event_emitter__({
                            "type": "status",
                            "data": {"description": clean_step, "done": False},
                        })

                content_piece = delta.get("content")
                if content_piece:
                    yield content_piece

                citations = chunk.get("citations") or []
                if citations and __event_emitter__:
                    for cit in citations:
                        cid = cit.get("excerpt_id") or ""
                        title = cit.get("title") or cid
                        text = cit.get("text") or ""
                        await __event_emitter__({
                            "type": "citation",
                            "data": {
                                "document": [f"[{cid}] {text}"],
                                "metadata": [{"source": f"{cid} · {title}"}],
                                "source": {"name": f"{cid} · {title}"},
                            },
                        })

        if __event_emitter__:
            await __event_emitter__({
                "type": "status",
                "data": {"description": "查证与引用校验完成", "done": True},
            })

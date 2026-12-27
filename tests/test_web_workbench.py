"""Offline unit tests for the local Web workbench UI, REST API, and /mcp HTTP endpoint."""
from __future__ import annotations

import base64
import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from pcb_assistant.catalog.common import CatalogError
import pcb_assistant.interfaces.web_workbench as web_workbench
from tests.phase6_test_fixtures import SyntheticCatalogTestCase


def _http_json(url: str, *, method: str = "GET", body: dict | None = None,
               headers: dict | None = None):
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    req_headers = {"Content-Type": "application/json", **(headers or {})}
    req = Request(url, data=data, headers=req_headers, method=method)
    with urlopen(req, timeout=15) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


class WebWorkbenchTests(SyntheticCatalogTestCase):
    def _start_server(self, tmpdir: Path, *, toolset="agent", api_token=None):
        server = web_workbench.create_server(
            host="127.0.0.1",
            port=0,
            catalog_directory=self.catalog,
            cases_dir=tmpdir / "cases",
            profile_path=tmpdir / "agent_profile.json",
            feedback_root=tmpdir / "feedback",
            toolset=toolset,
            api_token=api_token,
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        host, port = server.server_address[:2]
        return server, f"http://{host}:{port}"

    def test_html_health_profile_and_secret_redaction(self):
        with tempfile.TemporaryDirectory() as tmp:
            server, base = self._start_server(Path(tmp))
            try:
                with urlopen(base + "/", timeout=10) as resp:
                    self.assertEqual(resp.status, 200)
                    html = resp.read().decode("utf-8")
                    self.assertIn("PCB 压合排查工作台", html)

                status, health = _http_json(base + "/api/health")
                self.assertEqual(status, 200)
                self.assertEqual(health["status"], "ok")
                self.assertEqual(health["catalog_version"], self.catalog_version)
                self.assertEqual(health["toolset"], "agent")

                status, saved = _http_json(
                    base + "/api/profile",
                    method="POST",
                    body={
                        "PCB_ALLOW_CLOUD_EGRESS": True,
                        "PCB_EGRESS_SCOPE": "sanitized_catalog",
                        "PCB_LLM_PROVIDER": "openai_chat_completions",
                        "PCB_LLM_BASE_URL": "https://api.example.com/v1",
                        "PCB_LLM_MODEL": "demo-model",
                        "PCB_LLM_API_KEY_ENV": "DEMO_KEY",
                        "api_key": "sk-super-secret-value-1234567890",
                    },
                )
                self.assertEqual(status, 200)
                self.assertTrue(saved["has_api_key"])
                self.assertNotIn("sk-super-secret-value-1234567890", json.dumps(saved))

                # Updating model without resending api_key must preserve saved api_key.
                status, updated = _http_json(
                    base + "/api/profile",
                    method="POST",
                    body={"PCB_LLM_MODEL": "demo-model-v2"},
                )
                self.assertEqual(status, 200)
                self.assertEqual(updated["PCB_LLM_MODEL"], "demo-model-v2")
                self.assertTrue(updated["has_api_key"])

                # Multi-profile creation, switching, doctor, mcp-config, and single-instance probe.
                status, created_p2 = _http_json(
                    base + "/api/profile",
                    method="POST",
                    body={
                        "profile_name": "local_ollama",
                        "label": "Ollama Local",
                        "PCB_ALLOW_CLOUD_EGRESS": True,
                        "PCB_ALLOW_LOCALHOST_HTTP": True,
                        "PCB_LLM_BASE_URL": "http://127.0.0.1:11434/v1",
                        "PCB_LLM_MODEL": "qwen2.5:14b",
                    },
                )
                self.assertEqual(status, 200)
                self.assertEqual(created_p2["active_profile"], "local_ollama")
                self.assertEqual(len(created_p2["profiles"]), 2)

                status, view_def = _http_json(base + "/api/profile?name=default")
                self.assertEqual(status, 200)
                self.assertEqual(view_def["PCB_LLM_MODEL"], "demo-model-v2")

                status, probe_res = _http_json(
                    base + "/api/profile/test",
                    method="POST",
                    body={"PCB_LLM_BASE_URL": "", "PCB_LLM_MODEL": ""},
                )
                self.assertEqual(status, 200)
                self.assertFalse(probe_res["ok"])

                status, doc_res = _http_json(base + "/api/doctor")
                self.assertEqual(status, 200)
                self.assertEqual(doc_res["schema"], "pcb-doctor-v1")

                status, mcp_cfg = _http_json(base + "/api/mcp-config")
                self.assertEqual(status, 200)
                self.assertIn("recommended_mcpServers_using_local_profile", mcp_cfg)
                self.assertIn("streamable_http_mcp", mcp_cfg)

                host, port = server.server_address[:2]
                self.assertTrue(web_workbench._probe_existing_workbench(host, port))
                reuse_code = web_workbench.main([
                    "--host", host,
                    "--port", str(port),
                    "--reuse-running",
                ])
                self.assertEqual(reuse_code, 0)
            finally:
                server.shutdown()
                server.server_close()

    def test_case_lifecycle_answer_notes_and_markdown_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            server, base = self._start_server(Path(tmp))
            try:
                status, created = _http_json(
                    base + "/api/cases", method="POST", body={"case_id": "WEB_CASE_01"}
                )
                self.assertEqual(status, 200)
                self.assertEqual(created["case_id"], "WEB_CASE_01")

                status, ans = _http_json(
                    base + "/api/answer",
                    method="POST",
                    body={
                        "question": "压合后板边出现白斑，真空曲线正常，怎么排查？",
                        "mode": "local",
                        "case_id": "WEB_CASE_01",
                    },
                )
                self.assertEqual(status, 200)
                self.assertEqual(ans["status"], "answered")
                self.assertEqual(ans["data_egress"], "none")
                self.assertIn("已记录的正常观测", ans["result"]["answer"])

                status, note = _http_json(
                    base + "/api/cases/WEB_CASE_01/notes",
                    method="POST",
                    body={"text": "切片确认层间有微小白点"},
                )
                self.assertEqual(status, 200)
                self.assertEqual(note["text"], "切片确认层间有微小白点")

                with urlopen(base + "/api/cases/WEB_CASE_01/report", timeout=10) as resp:
                    self.assertEqual(resp.status, 200)
                    md = resp.read().decode("utf-8")
                    self.assertIn("WEB_CASE_01", md)
                    self.assertIn("切片确认层间有微小白点", md)

                status, cleared = _http_json(
                    base + "/api/cases/WEB_CASE_01/clear", method="POST", body={}
                )
                self.assertEqual(status, 200)
                self.assertEqual(cleared["status"], "cleared")
            finally:
                server.shutdown()
                server.server_close()

    def test_sse_stream_search_document_reader_and_feedback_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            server, base = self._start_server(Path(tmp))
            try:
                # 1. SSE answer stream emits step events + done with SOP board
                req = Request(
                    base + "/api/answer/stream",
                    data=json.dumps({
                        "question": "压合后板边出现白斑，真空曲线正常，怎么排查？",
                        "mode": "local",
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urlopen(req, timeout=15) as resp:
                    self.assertEqual(resp.status, 200)
                    raw_sse = resp.read().decode("utf-8")
                self.assertIn("event: step", raw_sse)
                self.assertIn("event: done", raw_sse)
                done_payload = None
                for block in raw_sse.split("\n\n"):
                    if "event: done" in block:
                        for line in block.splitlines():
                            if line.startswith("data: "):
                                done_payload = json.loads(line[6:])
                self.assertIsNotNone(done_payload)
                self.assertIsNotNone(done_payload["sop"])
                self.assertEqual(done_payload["sop"]["defect"], "white_spot")

                # 2. Direct search + full document reader
                status, search_res = _http_json(base + "/api/search?q=%E7%99%BD%E6%96%91&limit=5")
                self.assertEqual(status, 200)
                self.assertGreater(len(search_res["results"]), 0)
                first_doc_id = search_res["results"][0]["doc_id"]

                status, doc_view = _http_json(base + "/api/documents/" + first_doc_id)
                self.assertEqual(status, 200)
                self.assertEqual(doc_view["document"]["doc_id"], first_doc_id)
                self.assertIn("text", doc_view["document"])

                # 3. Private feedback / knowledge reflow ledger
                turn_res = done_payload["result"]
                status, fb_rec = _http_json(
                    base + "/api/feedback",
                    method="POST",
                    body={
                        "kind": "other",
                        "text": "切片复核确认系板边流胶过快导致局部树脂饥饿。",
                        "turn": {
                            "result_fingerprint": turn_res["result_fingerprint"],
                            "answer_mode": turn_res["answer_mode"],
                            "evidence_status": turn_res["evidence_status"],
                            "citations": [
                                {"excerpt_id": c["excerpt_id"]}
                                for c in turn_res.get("citations", [])
                            ],
                        },
                    },
                )
                self.assertEqual(status, 200)
                self.assertEqual(fb_rec["status"], "recorded")
                self.assertFalse(fb_rec["catalog_write"])

                status, fb_list = _http_json(base + "/api/feedback")
                self.assertEqual(status, 200)
                self.assertEqual(fb_list["summary"]["total_feedback"], 1)

                # 4. Field attachment upload + text read + 8D printable HTML report + experience recall
                _http_json(base + "/api/cases", method="POST", body={"case_id": "CASE_PAST_01"})
                _http_json(
                    base + "/api/cases/CASE_PAST_01/notes",
                    method="POST",
                    body={"text": "8层板 IT-180A 板边白斑，实测为流胶过快，降低升温速率后消除。"},
                )
                _http_json(base + "/api/cases", method="POST", body={"case_id": "CASE_CURR_02"})
                csv_bytes = "Layer,Material,ResinContent,Thickness_um\nL1-L2,IT-180A 1080,62%,76\n".encode("utf-8")
                status, uploaded = _http_json(
                    base + "/api/cases/CASE_CURR_02/files",
                    method="POST",
                    body={
                        "filename": "batch_stackup.csv",
                        "content_base64": base64.b64encode(csv_bytes).decode("ascii"),
                    },
                )
                self.assertEqual(status, 200)
                self.assertEqual(uploaded["kind"], "csv")
                fid = uploaded["file_id"]

                status, file_view = _http_json(base + f"/api/cases/CASE_CURR_02/files/{fid}")
                self.assertEqual(status, 200)
                self.assertIn("IT-180A", file_view["text"])

                status, ans_with_recall = _http_json(
                    base + "/api/answer",
                    method="POST",
                    body={
                        "question": "8层板 IT-180A 压合后板边出现白斑，真空曲线正常，怎么排查？",
                        "mode": "local",
                        "case_id": "CASE_CURR_02",
                    },
                )
                self.assertEqual(status, 200)
                self.assertGreaterEqual(len(ans_with_recall["recalled_experience"]), 1)
                self.assertTrue(
                    any(item["ref_id"] == "CASE_PAST_01" for item in ans_with_recall["recalled_experience"])
                )

                with urlopen(base + "/api/cases/CASE_CURR_02/report.html", timeout=10) as resp:
                    self.assertEqual(resp.status, 200)
                    html_8d = resp.read().decode("utf-8")
                    self.assertIn("PCB 压合异常排查报告", html_8d)
                    self.assertIn("batch_stackup.csv", html_8d)
                    self.assertIn("@media print", html_8d)

                # 4b. D4 6M Fishbone + 5-Why auto-draft, save, and 8D report rendering
                status, drafted_rca = _http_json(
                    base + "/api/cases/CASE_CURR_02/rca",
                    method="POST",
                    body={"auto_draft": True},
                )
                self.assertEqual(status, 200)
                self.assertIn("fishbone", drafted_rca)
                self.assertEqual(len(drafted_rca["five_whys"]), 5)

                status, saved_rca = _http_json(
                    base + "/api/cases/CASE_CURR_02/rca",
                    method="POST",
                    body={
                        "problem": "8层板 IT-180A 板边白斑",
                        "fishbone": {
                            "material": ["1080 PP 流胶偏快"],
                            "method": ["升温速率偏高"],
                            "machine": [],
                            "environment": [],
                            "measurement": ["切片确认板边树脂饥饿"],
                            "man": [],
                        },
                        "five_whys": ["板边出现白斑", "板边树脂填充不足", "压合升温过快导致板边过度流胶"],
                        "root_cause": "板边升温速率偏高导致流胶过快引发局部树脂饥饿",
                    },
                )
                self.assertEqual(status, 200)
                self.assertEqual(saved_rca["root_cause"], "板边升温速率偏高导致流胶过快引发局部树脂饥饿")

                with urlopen(base + "/api/cases/CASE_CURR_02/report.html", timeout=10) as resp:
                    html_8d_rca = resp.read().decode("utf-8")
                    self.assertIn("D4 根因分析", html_8d_rca)
                    self.assertIn("1080 PP 流胶偏快", html_8d_rca)
                    self.assertIn("板边升温速率偏高导致流胶过快引发局部树脂饥饿", html_8d_rca)
                with urlopen(base + "/api/cases/CASE_CURR_02/report", timeout=10) as resp:
                    md_rca = resp.read().decode("utf-8")
                    self.assertIn("## D4 根因分析", md_rca)
                    self.assertIn("Why 1", md_rca)

                del_req = Request(base + f"/api/cases/CASE_CURR_02/files/{fid}", method="DELETE")
                with urlopen(del_req, timeout=10) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(json.loads(resp.read().decode("utf-8"))["status"], "deleted")

                # 5. Case inline rename, promote ephemeral turns, and case delete
                status, renamed = _http_json(
                    base + "/api/cases/CASE_CURR_02/rename",
                    method="POST",
                    body={"title": "IT-180A 板边白斑专案"},
                )
                self.assertEqual(status, 200)
                self.assertEqual(renamed["title"], "IT-180A 板边白斑专案")

                status, promoted = _http_json(
                    base + "/api/cases",
                    method="POST",
                    body={
                        "case_id": "CASE_PROMOTED_03",
                        "turns": [{"question": "什么是白斑？", "answer": "测试回答"}],
                        "history": [{"role": "user", "content": "什么是白斑？"}],
                    },
                )
                self.assertEqual(status, 200)
                self.assertEqual(len(promoted["turns"]), 1)
                self.assertEqual(promoted["title"], "什么是白斑？")

                del_case = Request(base + "/api/cases/CASE_PROMOTED_03", method="DELETE")
                with urlopen(del_case, timeout=10) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(json.loads(resp.read().decode("utf-8"))["status"], "deleted")

                # Also test POST /api/cases/<id>/delete (used by inline non-blocking UI delete)
                _http_json(base + "/api/cases", method="POST", body={"case_id": "CASE_POST_DEL_04"})
                status, post_del = _http_json(
                    base + "/api/cases/CASE_POST_DEL_04/delete", method="POST", body={}
                )
                self.assertEqual(status, 200)
                self.assertEqual(post_del["status"], "deleted")

                # 6. Heartbeat, keep-alive toggle, and client-leave lifecycle endpoints
                status, hb = _http_json(base + "/api/heartbeat", method="POST", body={})
                self.assertEqual(status, 200)
                self.assertEqual(hb["status"], "ok")
                status, ka = _http_json(base + "/api/keep-alive", method="POST", body={"keep_alive": False})
                self.assertEqual(status, 200)
                self.assertFalse(ka["keep_alive"])
                status, lv = _http_json(base + "/api/client-leave", method="POST", body={})
                self.assertEqual(status, 200)
                self.assertEqual(lv["status"], "noted")
            finally:
                server.shutdown()
                server.server_close()

    def test_mcp_streamable_http_endpoint_supports_tools_and_notifications(self):
        with tempfile.TemporaryDirectory() as tmp:
            server, base = self._start_server(Path(tmp), toolset="agent")
            try:
                status, meta = _http_json(base + "/mcp")
                self.assertEqual(status, 200)
                self.assertEqual(meta["transport"], "streamable-http")

                status, init = _http_json(
                    base + "/mcp",
                    method="POST",
                    body={
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "initialize",
                        "params": {"protocolVersion": "2025-06-18"},
                    },
                )
                self.assertEqual(status, 200)
                self.assertEqual(init["result"]["serverInfo"]["name"], "pcb-knowledge")

                status, listed = _http_json(
                    base + "/mcp",
                    method="POST",
                    body={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
                )
                self.assertEqual(status, 200)
                self.assertEqual(len(listed["result"]["tools"]), 8)

                status, called = _http_json(
                    base + "/mcp",
                    method="POST",
                    body={
                        "jsonrpc": "2.0",
                        "id": 3,
                        "method": "tools/call",
                        "params": {"name": "pcb_stats", "arguments": {}},
                    },
                )
                self.assertEqual(status, 200)
                self.assertFalse(called["result"]["isError"])
                self.assertEqual(called["result"]["structuredContent"]["status"], "ok")

                status, _ = _http_json(
                    base + "/mcp",
                    method="POST",
                    body={"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
                )
                self.assertEqual(status, 202)
            finally:
                server.shutdown()
                server.server_close()

    def test_non_loopback_requires_token_and_bearer_auth_is_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(CatalogError):
                web_workbench.create_server(
                    host="0.0.0.0",
                    port=0,
                    catalog_directory=self.catalog,
                    cases_dir=Path(tmp) / "cases",
                    profile_path=Path(tmp) / "agent_profile.json",
                    api_token="",
                )
            server, base = self._start_server(Path(tmp), api_token="secret-bearer-token")
            try:
                with self.assertRaises(HTTPError) as caught:
                    _http_json(base + "/api/health")
                self.assertEqual(caught.exception.code, 401)
                status, health = _http_json(
                    base + "/api/health",
                    headers={"Authorization": "Bearer secret-bearer-token"},
                )
                self.assertEqual(status, 200)
                self.assertEqual(health["status"], "ok")

                # PWA manifest & icon are publicly readable for Add-to-Home-Screen before login
                with urlopen(base + "/manifest.webmanifest", timeout=10) as resp:
                    self.assertEqual(resp.status, 200)
                    manifest = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(manifest["display"], "standalone")
                with urlopen(base + "/icon.svg", timeout=10) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("<svg", resp.read().decode("utf-8"))

                # /api/mobile-info reports LAN status & requires auth when token is set
                status, mob = _http_json(
                    base + "/api/mobile-info",
                    headers={"Authorization": "Bearer secret-bearer-token"},
                )
                self.assertEqual(status, 200)
                self.assertFalse(mob["lan_enabled"])
                self.assertTrue(mob["requires_token"])

                # Persistent LAN token helper creates & reuses token cleanly
                tok_file = Path(tmp) / "lan_token.txt"
                t1 = web_workbench._load_or_create_lan_token(tok_file)
                t2 = web_workbench._load_or_create_lan_token(tok_file)
                self.assertEqual(t1, t2)
                self.assertGreaterEqual(len(t1), 8)

                # In 0.0.0.0 LAN mode, local PC loopback (127.0.0.1) is never locked out by 401
                lan_srv = web_workbench.create_server(
                    host="0.0.0.0",
                    port=0,
                    catalog_directory=self.catalog,
                    cases_dir=Path(tmp) / "cases_lan",
                    profile_path=Path(tmp) / "agent_profile.json",
                    api_token="lan-only-token",
                )
                lan_port = lan_srv.server_address[1]
                threading.Thread(target=lan_srv.serve_forever, daemon=True).start()
                try:
                    st_code, h_data = _http_json(f"http://127.0.0.1:{lan_port}/api/health")
                    self.assertEqual(st_code, 200)
                    self.assertEqual(h_data["status"], "ok")
                finally:
                    lan_srv.shutdown()
                    lan_srv.server_close()
            finally:
                server.shutdown()
                server.server_close()

    def test_mobile_config_ui_api_saves_validates_and_rotates(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_file = Path(tmp) / "mobile_config.json"
            tok_file = Path(tmp) / "lan_token.txt"
            server = web_workbench.create_server(
                host="127.0.0.1",
                port=0,
                catalog_directory=self.catalog,
                cases_dir=Path(tmp) / "cases",
                profile_path=Path(tmp) / "agent_profile.json",
                feedback_root=Path(tmp) / "feedback",
                mobile_config_path=cfg_file,
                token_path=tok_file,
                toolset="single",
            )
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{port}"
            try:
                status, info = _http_json(base + "/api/mobile-info")
                self.assertEqual(status, 200)
                self.assertTrue(info["is_loopback_client"])
                self.assertFalse(info["saved_config"]["lan_enabled"])

                # Reject short custom token
                with self.assertRaises(HTTPError) as caught:
                    _http_json(
                        base + "/api/mobile-config",
                        method="POST",
                        body={"lan_enabled": True, "port": 8877, "api_token": "short"},
                    )
                self.assertEqual(caught.exception.code, 400)

                # Save valid LAN config + custom token
                status, saved = _http_json(
                    base + "/api/mobile-config",
                    method="POST",
                    body={"lan_enabled": True, "port": 8877, "api_token": "shopfloor-2026"},
                )
                self.assertEqual(status, 200)
                self.assertTrue(saved["lan_enabled"])
                self.assertEqual(saved["port"], 8877)
                self.assertEqual(saved["token"], "shopfloor-2026")
                self.assertTrue(cfg_file.is_file())
                self.assertEqual(tok_file.read_text(encoding="utf-8").strip(), "shopfloor-2026")

                # Rotate token produces a different token
                status, rotated = _http_json(
                    base + "/api/mobile-config",
                    method="POST",
                    body={"lan_enabled": True, "port": 8877, "rotate_token": True},
                )
                self.assertEqual(status, 200)
                self.assertNotEqual(rotated["token"], "shopfloor-2026")
                self.assertGreaterEqual(len(rotated["token"]), 8)

                # Disable LAN mode persists cleanly
                status, disabled = _http_json(
                    base + "/api/mobile-config",
                    method="POST",
                    body={"lan_enabled": False, "port": 8765},
                )
                self.assertEqual(status, 200)
                self.assertFalse(disabled["lan_enabled"])
                self.assertEqual(web_workbench._load_mobile_config(cfg_file)["lan_enabled"], False)

                # Smart IP classification ranks Wi-Fi > Tailscale > virtual and generates offline QR SVG
                entries = web_workbench._classify_lan_entries(
                    ["172.24.0.1", "100.88.12.3", "192.168.1.25"],
                    8765,
                    api_token="shopfloor-2026",
                    lan_enabled=True,
                )
                self.assertEqual([e["kind"] for e in entries], ["lan", "tailscale", "virtual"])
                self.assertTrue(entries[0]["recommended"])
                self.assertIn("<svg", entries[0]["qr_svg"])
                self.assertIn("#token=shopfloor-2026", entries[0]["pairing_url"])

                # Tunnel security guard: proxied Cloudflare headers MUST enforce Bearer auth & block local-only ops
                self.assertIn("tunnel", info)
                with self.assertRaises(HTTPError) as caught_tun:
                    _http_json(
                        base + "/api/mobile-tunnel/start",
                        method="POST",
                        headers={"Cf-Connecting-Ip": "203.0.113.5"},
                        body={},
                    )
                self.assertEqual(caught_tun.exception.code, 403)

                # RemoDeck-style fixed public URL + /connect/<token> HttpOnly Cookie pairing
                status, saved_pub = _http_json(
                    base + "/api/mobile-config",
                    method="POST",
                    body={"custom_public_url": "https://pcb-demo.cpolar.top"},
                )
                self.assertEqual(status, 200)
                status, info_pub = _http_json(base + "/api/mobile-info")
                self.assertEqual(info_pub["custom_public"]["url"], "https://pcb-demo.cpolar.top")
                self.assertIn("/connect/", info_pub["custom_public"]["pairing_url"])
                self.assertIn("<svg", info_pub["custom_public"]["qr_svg"])

                # /connect/<token> sets HttpOnly Cookie and redirects 302 to /
                import http.client
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                tok_val = info_pub["plain_token"]
                conn.request("GET", f"/connect/{tok_val}")
                r_conn = conn.getresponse()
                self.assertEqual(r_conn.status, 302)
                self.assertEqual(r_conn.getheader("Location"), "/")
                set_cookie = r_conn.getheader("Set-Cookie") or ""
                self.assertIn(f"pcb_wb_session={tok_val}", set_cookie)
                self.assertIn("HttpOnly", set_cookie)
                conn.close()

                # Cookie authenticates subsequent proxied API requests cleanly
                st_ck, h_ck = _http_json(
                    base + "/api/health",
                    headers={"Cookie": f"pcb_wb_session={tok_val}", "Cf-Connecting-Ip": "203.0.113.9"},
                )
                self.assertEqual(st_ck, 200)
                self.assertEqual(h_ck["status"], "ok")
            finally:
                server.shutdown()
                server.server_close()

    def test_openai_v1_gateway_supports_models_multimodal_streaming_and_meta_tasks(self):
        with tempfile.TemporaryDirectory() as tmp:
            server, base = self._start_server(Path(tmp), api_token="mobile-app-token")
            auth = {"Authorization": "Bearer mobile-app-token"}
            try:
                # 1. CORS OPTIONS preflight works without auth on /v1/chat/completions
                opt_req = Request(base + "/v1/chat/completions", method="OPTIONS")
                with urlopen(opt_req, timeout=10) as resp:
                    self.assertEqual(resp.status, 204)
                    self.assertEqual(resp.headers.get("Access-Control-Allow-Origin"), "*")

                # 2. GET /v1/models lists pcb-agent & pcb-local
                status, models = _http_json(base + "/v1/models", headers=auth)
                self.assertEqual(status, 200)
                model_ids = [m["id"] for m in models["data"]]
                self.assertIn("pcb-agent", model_ids)
                self.assertIn("pcb-local", model_ids)

                # 3. Non-streaming multi-modal completion extracts inline base64 data locally
                csv_data_uri = "data:text/csv;base64," + base64.b64encode(
                    "Material,PP,ResinContent\nIT-180A,1080,65%\n".encode("utf-8")
                ).decode("ascii")
                status, comp = _http_json(
                    base + "/v1/chat/completions",
                    method="POST",
                    headers=auth,
                    body={
                        "model": "pcb-local",
                        "stream": False,
                        "messages": [
                            {
                                "role": "user",
                                "content": [
                                    {"type": "text", "text": "8层板 IT-180A 压合后板边出现白斑，真空曲线正常，怎么排查？"},
                                    {"type": "file", "file": {"filename": "stack.csv", "file_data": csv_data_uri}},
                                ],
                            }
                        ],
                    },
                )
                self.assertEqual(status, 200)
                self.assertEqual(comp["object"], "chat.completion")
                msg = comp["choices"][0]["message"]
                self.assertIn("白斑", msg["content"])
                self.assertIn("stack.csv", msg.get("reasoning_content", ""))
                self.assertIsInstance(comp.get("citations"), list)

                # 4. Streaming SSE completion emits reasoning_content + content + [DONE]
                sse_req = Request(
                    base + "/v1/chat/completions",
                    data=json.dumps({
                        "model": "pcb-local",
                        "stream": True,
                        "messages": [{"role": "user", "content": "8层板 IT-180A 压合后板边出现白斑怎么排查？"}],
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json", **auth},
                    method="POST",
                )
                reasoning_chunks = []
                content_chunks = []
                saw_done = False
                with urlopen(sse_req, timeout=15) as resp:
                    self.assertEqual(resp.status, 200)
                    for raw in resp:
                        line = raw.decode("utf-8").strip()
                        if not line.startswith("data: "):
                            continue
                        payload = line[6:].strip()
                        if payload == "[DONE]":
                            saw_done = True
                            break
                        chunk = json.loads(payload)
                        delta = chunk["choices"][0]["delta"]
                        if delta.get("reasoning_content"):
                            reasoning_chunks.append(delta["reasoning_content"])
                        if delta.get("content"):
                            content_chunks.append(delta["content"])
                self.assertTrue(saw_done)
                self.assertGreater(len(reasoning_chunks), 0)
                self.assertIn("白斑", "".join(content_chunks))

                # 5. Client auto-title meta task fast-paths cleanly without scope-gate error
                status, title_comp = _http_json(
                    base + "/v1/chat/completions",
                    method="POST",
                    headers=auth,
                    body={
                        "model": "pcb-agent",
                        "messages": [
                            {"role": "user", "content": "8层板 IT-180A 板边白斑排查"},
                            {"role": "assistant", "content": "排查建议..."},
                            {"role": "user", "content": "Generate a concise 3-5 word title in JSON {\"title\": \"...\"}"},
                        ],
                    },
                )
                self.assertEqual(status, 200)
                parsed_title = json.loads(title_comp["choices"][0]["message"]["content"])
                self.assertIn("IT-180A", parsed_title["title"])

                # 6. Open WebUI Pipe plugin code endpoint works
                status, pipe_info = _http_json(base + "/api/openwebui-pipe", headers=auth)
                self.assertEqual(status, 200)
                self.assertIn("class Pipe", pipe_info["pipe_code"])

                # 7. Flutter Dio / Dart HttpClient compatibility: HTTP/1.1 Transfer-Encoding: chunked POST
                import http.client
                port_num = server.server_address[1]
                conn = http.client.HTTPConnection("127.0.0.1", port_num, timeout=15)
                raw_json = json.dumps({
                    "model": "pcb-local",
                    "stream": True,
                    "messages": [{"role": "user", "content": "IT-180A 板边白斑排查"}],
                }, ensure_ascii=False).encode("utf-8")
                conn.putrequest("POST", "/v1/chat/completions")
                conn.putheader("Authorization", "Bearer mobile-app-token")
                conn.putheader("Content-Type", "application/json")
                conn.putheader("Transfer-Encoding", "chunked")
                conn.endheaders()
                # Send body in 2 chunks + terminating 0 chunk
                mid = len(raw_json) // 2
                for piece in (raw_json[:mid], raw_json[mid:]):
                    conn.send(f"{len(piece):x}\r\n".encode("ascii") + piece + b"\r\n")
                conn.send(b"0\r\n\r\n")
                resp = conn.getresponse()
                self.assertEqual(resp.status, 200)
                self.assertEqual(resp.version, 11)
                sse_body = resp.read().decode("utf-8")
                conn.close()
                self.assertIn("[DONE]", sse_body)
                self.assertIn("白斑", sse_body)

                # 8. Unauthorized POST with body drains cleanly (returns 401 JSON instead of Winsock TCP RST)
                conn2 = http.client.HTTPConnection("127.0.0.1", port_num, timeout=10)
                conn2.request(
                    "POST",
                    "/v1/chat/completions",
                    body=raw_json,
                    headers={"Content-Type": "application/json", "Authorization": "Bearer wrong-key"},
                )
                resp2 = conn2.getresponse()
                self.assertEqual(resp2.status, 401)
                err_obj = json.loads(resp2.read().decode("utf-8"))
                conn2.close()
                self.assertEqual(err_obj["error"]["code"], "invalid_api_key")
            finally:
                server.shutdown()
                server.server_close()

    def test_presentation_polisher_cleans_raw_ocr_dumps_duplicates_and_machine_appendices(self):
        import pcb_assistant.interfaces.openai_gateway as openai_gateway
        import pcb_assistant.interfaces.presentation as presentation

        raw_answer = """## 资料中的解释
以下为本地资料原文，适用材料、设备和条件仍需核对。
- "3D===[实体]1)如上图分别以每组板中靶标为原点,分别量测top/bot各靶标座标" [EXC_a1fd693f2831d56822e1b27f]
- "测量方法: 3D ====> 1)如上图分别以每组板中靶标为原点,分别量测top/bot 各靶标座标" [EXC_07b3d3615e50e66ad5bb9b47]
- "分别对左右进行靶标学习→取像,分割,学习,结束→点击自动钻孔,图示变成红色后按机台" [EXC_25535a945d8360b7c77f1c55]
- "2)分别计算top/bot相对应靶[实体]移量即层偏值" [EXC_24872e16e239f3f5bf219178]
- "[实体]面靶标)" [EXC_d26da09f54cff084c8b1bd55]
- "1 组靶标" [EXC_cc2994f466db39c812dcd784]
- "工程&维护:3号金晶热熔机上下盖板错位,[实体],[实体],此邮件12/11号反馈到现在为止没有彻底修复,多次反馈没人关心,没人关,一台新机" [EXC_579af0e02db16cebce7c6c7a]

## 适用范围与缺口
摘录中的历史试验数值不作为通用工艺设定；应核对原资料版本与材料加工指南。
- 候选窗口已截断，当前结果只覆盖有界候选集，不代表全库结论（`bounded_candidate_window_truncated`）
- 有界窗口内仍有更多来源，可分页查看更多或缩小检索范围（`more_sources_available_in_bounded_window`）

## 可追溯依据
- [EXC_a1fd693f2831d56822e1b27f] ZIP 附件/压缩成员20/图片 | att_738d07c417c416379bb5469f_unit_12 | KNOWLEDGE_bfe39f85897bbca5ca36e9fa59ed0a3b | line 21396 | 原文："3D===[实体]1)如上图分别以每组板中靶标为原点,分别量测top/bot各靶标座标"
"""
        citations = [
            {"excerpt_id": "EXC_a1fd693f2831d56822e1b27f", "title": "ZIP 附件/压缩成员20/图片", "text": "3D===[实体]1)如上图分别以每组板中靶标为原点,分别量测top/bot各靶标座标"},
            {"excerpt_id": "EXC_07b3d3615e50e66ad5bb9b47", "title": "PDF 附件/第14页", "text": "测量方法: 3D ====> 1)如上图分别以每组板中靶标为原点,分别量测top/bot 各靶标座标"},
            {"excerpt_id": "EXC_25535a945d8360b7c77f1c55", "title": "ZIP 附件/压缩成员18/图片", "text": "分别对左右进行靶标学习→取像,分割,学习,结束→点击自动钻孔,图示变成红色后按机台"},
            {"excerpt_id": "EXC_24872e16e239f3f5bf219178", "title": "ZIP 附件/压缩成员20/图片", "text": "2)分别计算top/bot相对应靶[实体]移量即层偏值"},
            {"excerpt_id": "EXC_d26da09f54cff084c8b1bd55", "title": "PDF 附件/第14页", "text": "[实体]面靶标)"},
            {"excerpt_id": "EXC_cc2994f466db39c812dcd784", "title": "PDF 附件/第15页", "text": "1 组靶标"},
            {"excerpt_id": "EXC_579af0e02db16cebce7c6c7a", "title": "RE: 设备异常", "text": "工程&维护:3号金晶热熔机上下盖板错位,[实体],[实体],多次反馈没人关心,没人关,一台新机"},
        ]
        polished_md, polished_cits = presentation.polish_answer_for_ui(raw_answer, citations)
        # Redundant machine appendix & snake_case internal codes must be completely gone
        self.assertNotIn("## 可追溯依据", polished_md)
        self.assertNotIn("bounded_candidate_window_truncated", polished_md)
        self.assertNotIn("more_sources_available_in_bounded_window", polished_md)
        # Tiny fragments and complaint chatter must be filtered out
        self.assertNotIn("面靶标)", polished_md)
        self.assertNotIn("1 组靶标", polished_md)
        self.assertNotIn("没人关心", polished_md)
        # Near-duplicate 3D measurement lines merged into a single bullet citing both EXC IDs
        self.assertEqual(polished_md.count("如上图分别以每组板中靶标为原点"), 1)
        self.assertIn("[EXC_07b3d3615e50e66ad5bb9b47] [EXC_a1fd693f2831d56822e1b27f]", polished_md)
        # Citations numbered sequentially starting at 1 with humanized display_title, pruning discarded noise
        self.assertEqual(polished_cits[0]["ref_num"], 1)
        self.assertEqual(len(polished_cits), 4)
        self.assertTrue(any("图示附件（OCR 提取）" in (c.get("display_title") or "") for c in polished_cits))

        # External /v1 gateway renders compact [1], [2] badges instead of raw [EXC_<24hex>]
        v1_reply_text, v1_cits = openai_gateway.format_rich_markdown_reply(
            {"answer": raw_answer, "citations": citations}
        )
        self.assertNotIn("EXC_", v1_reply_text)
        self.assertIn("[1]", v1_reply_text)
        self.assertIn("### 📚 参考资料来源", v1_reply_text)
        self.assertEqual(len(v1_cits), 4)


if __name__ == "__main__":
    unittest.main()

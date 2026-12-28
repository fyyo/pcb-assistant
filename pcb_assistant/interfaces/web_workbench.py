"""Zero-dependency local HTTP Web workbench + SSE stream + JSON REST + MCP HTTP server.

Binds strictly to 127.0.0.1 by default. Non-loopback bindings require an
explicit Bearer token (--api-token or PCB_WEB_API_TOKEN). All case data,
feedback ledger, and optional API profiles remain strictly under ``.private/``;
the Catalog is opened read-only.
"""
from __future__ import annotations

import argparse
import atexit
import base64
import html as html_lib
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
from urllib.error import URLError
from urllib.parse import parse_qs, unquote, urlsplit
from urllib.request import urlopen
import webbrowser

from pcb_assistant.catalog.common import CatalogError, DEFAULT_CATALOG, readonly_connection_pool
import pcb_assistant.catalog.feedback as pilot_feedback
import pcb_assistant.config as runtime_config
import pcb_assistant.interfaces.mcp as phase6_mcp
import pcb_assistant.interfaces.openai_gateway as openai_gateway
import pcb_assistant.interfaces.presentation as presentation
import pcb_assistant.interfaces.qrcode_svg as qrcode_svg
import pcb_assistant.interfaces.workbench as workbench
from pcb_assistant.interfaces.workbench_ui import WORKBENCH_HTML
from pcb_assistant.paths import ROOT, python_executable


DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
MAX_REQUEST_BODY_BYTES = 1_000_000
MAX_UPLOAD_BODY_BYTES = 18_000_000
_CASE_PATH_RE = re.compile(
    r"^/api/cases/([A-Za-z0-9][A-Za-z0-9_-]{0,63})(?:/(notes|clear|rename|delete|rca|report|report\.html|files))?$"
)
_CASE_FILE_PATH_RE = re.compile(
    r"^/api/cases/([A-Za-z0-9][A-Za-z0-9_-]{0,63})/files/(FILE_[0-9a-f]{16})(?:/(delete))?$"
)
_DOC_PATH_RE = re.compile(r"^/api/documents/((?:MAIL|CASE|KNOWLEDGE|ATTACHMENT|PUBLIC)_[0-9a-f]{24,32})$")

PWA_MANIFEST = {
    "name": "PCB 压合排查工作台",
    "short_name": "压合助手",
    "start_url": "/",
    "display": "standalone",
    "background_color": "#f4f6f9",
    "theme_color": "#2563eb",
    "icons": [
        {
            "src": "/icon.svg",
            "sizes": "any",
            "type": "image/svg+xml",
            "purpose": "any maskable",
        }
    ],
}

PWA_ICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">'
    '<rect width="128" height="128" rx="26" fill="#2563eb"/>'
    '<path d="M26 42h30v14h16M26 86h22v-18h24M102 42H78M102 86H84" '
    'stroke="#bfdbfe" stroke-width="6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
    '<circle cx="26" cy="42" r="6" fill="#fff"/><circle cx="26" cy="86" r="6" fill="#fff"/>'
    '<circle cx="102" cy="42" r="6" fill="#fff"/><circle cx="102" cy="86" r="6" fill="#fff"/>'
    '<circle cx="66" cy="64" r="18" fill="#1d4ed8" stroke="#fff" stroke-width="6"/>'
    '<path d="M79 77l14 14" stroke="#fff" stroke-width="7" stroke-linecap="round"/>'
    '</svg>'
)


DEFAULT_MOBILE_CONFIG_PATH = ROOT / ".private" / "mobile_config.json"
DEFAULT_LAN_TOKEN_PATH = ROOT / ".private" / "lan_access_token.txt"


def _load_or_create_lan_token(
    token_path: Path | None = None,
    *,
    force_rotate: bool = False,
    custom_token: str | None = None,
) -> str:
    """Return a persistent local LAN access token stored under .private/."""
    target = Path(token_path) if token_path is not None else DEFAULT_LAN_TOKEN_PATH
    if custom_token is not None:
        clean = custom_token.strip()
        if len(clean) < 8:
            raise CatalogError("mobile_token_too_short")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(clean + "\n", encoding="utf-8")
        try:
            target.chmod(0o600)
        except OSError:
            pass
        return clean
    if not force_rotate and target.is_file():
        try:
            existing = target.read_text(encoding="utf-8").strip()
            if len(existing) >= 8:
                return existing
        except OSError:
            pass
    token = secrets.token_urlsafe(12)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(token + "\n", encoding="utf-8")
    try:
        target.chmod(0o600)
    except OSError:
        pass
    return token


def _load_mobile_config(config_path: Path | None = None) -> dict:
    """Load persisted mobile LAN & fixed public URL configuration from .private/mobile_config.json."""
    target = Path(config_path) if config_path is not None else DEFAULT_MOBILE_CONFIG_PATH
    defaults = {"lan_enabled": False, "port": DEFAULT_PORT, "custom_public_url": ""}
    if not target.is_file():
        return defaults
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defaults
    if not isinstance(raw, dict):
        return defaults
    lan_enabled = bool(raw.get("lan_enabled", False))
    try:
        port = int(raw.get("port", DEFAULT_PORT))
        if not (1024 <= port <= 65535):
            port = DEFAULT_PORT
    except (TypeError, ValueError):
        port = DEFAULT_PORT
    custom_url = str(raw.get("custom_public_url") or "").strip().rstrip("/")
    if custom_url and not re.match(r"^https?://", custom_url, re.IGNORECASE):
        custom_url = ""
    return {"lan_enabled": lan_enabled, "port": port, "custom_public_url": custom_url}


def _save_mobile_config(
    payload: dict,
    *,
    config_path: Path | None = None,
    token_path: Path | None = None,
) -> dict:
    """Validate and persist mobile LAN / fixed public URL settings + optional token update."""
    current = _load_mobile_config(config_path)
    lan_enabled = bool(payload.get("lan_enabled", current["lan_enabled"]))
    raw_port = payload.get("port", current["port"])
    try:
        port = int(raw_port)
    except (TypeError, ValueError) as exc:
        raise CatalogError("invalid_mobile_port") from exc
    if not (1024 <= port <= 65535):
        raise CatalogError("invalid_mobile_port")

    if "custom_public_url" in payload:
        custom_url = str(payload.get("custom_public_url") or "").strip().rstrip("/")
        if custom_url and not re.match(r"^https?://[A-Za-z0-9._:-]+", custom_url, re.IGNORECASE):
            raise CatalogError("invalid_custom_public_url")
    else:
        custom_url = current.get("custom_public_url", "")

    rotate = bool(payload.get("rotate_token", False))
    raw_token = payload.get("api_token")
    custom_token = str(raw_token).strip() if isinstance(raw_token, str) and raw_token.strip() else None

    active_token: str | None = None
    if lan_enabled or custom_url or rotate or custom_token:
        active_token = _load_or_create_lan_token(
            token_path,
            force_rotate=rotate,
            custom_token=custom_token,
        )

    target = Path(config_path) if config_path is not None else DEFAULT_MOBILE_CONFIG_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    saved = {"lan_enabled": lan_enabled, "port": port, "custom_public_url": custom_url}
    target.write_text(json.dumps(saved, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        target.chmod(0o600)
    except OSError:
        pass
    return {
        "lan_enabled": lan_enabled,
        "port": port,
        "custom_public_url": custom_url,
        "token": active_token if (lan_enabled or custom_url or rotate or custom_token) else None,
        "token_hint": (active_token[:4] + "…" + active_token[-2:])
        if (active_token and len(active_token) >= 8)
        else None,
    }


def _detect_local_ipv4_addresses() -> list[str]:
    """Discover non-loopback LAN / Tailscale IPv4 addresses without sending packets."""
    ips: list[str] = []
    for probe_target in (("10.255.255.255", 1), ("192.168.1.1", 80), ("8.8.8.8", 80)):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(probe_target)
                ip = s.getsockname()[0]
                if ip and not ip.startswith("127.") and ip not in ips:
                    ips.append(ip)
        except OSError:
            continue
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127.") and not ip.startswith("169.254.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    return ips


def _classify_lan_entries(
    ips: list[str],
    port: int,
    *,
    api_token: str | None,
    lan_enabled: bool,
) -> list[dict]:
    """Classify and rank LAN/Tailscale IPv4 endpoints with offline QR SVGs."""
    def _kind_and_priority(ip: str) -> tuple[int, str, str]:
        parts = ip.split(".")
        first = int(parts[0]) if parts and parts[0].isdigit() else 0
        second = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
        if ip.startswith("192.168.") or first == 10:
            return (0, "lan", "厂区 Wi-Fi / 局域网（推荐）")
        if first == 100 and 64 <= second <= 127:
            return (1, "tailscale", "Tailscale 跨网直连")
        if first == 172 and 16 <= second <= 31:
            return (2, "virtual", "虚拟/容器网卡（如 WSL/Docker）")
        return (2, "other", "其他网卡")

    ranked = sorted(ips, key=lambda ip: (_kind_and_priority(ip)[0], ip))
    entries: list[dict] = []
    for idx, ip in enumerate(ranked):
        prio, kind, label = _kind_and_priority(ip)
        url = f"http://{ip}:{port}/"
        pairing_url = f"{url}#token={api_token}" if (lan_enabled and api_token) else url
        qr_svg = None
        if lan_enabled:
            try:
                qr_svg = qrcode_svg.render_qr_svg(pairing_url, border=3, pixel_size=164)
            except ValueError:
                qr_svg = None
        entries.append({
            "ip": ip,
            "kind": kind,
            "label": label,
            "recommended": idx == 0 and prio <= 1,
            "url": url,
            "pairing_url": pairing_url,
            "qr_svg": qr_svg,
        })
    return entries


def _safe_profile_view(
    profile_path: Path,
    base_env: dict[str, str] | None = None,
    *,
    profile_name: str | None = None,
) -> dict:
    """Return non-secret multi-profile settings plus presets and has_api_key."""
    return runtime_config.safe_profile_view(
        profile_path,
        profile_name=profile_name,
        base_env=base_env,
    )


def _save_profile(profile_path: Path, payload: dict) -> dict:
    return runtime_config.save_profile_settings(profile_path, payload)


def _probe_existing_workbench(host: str, port: int, *, api_token: str | None = None) -> bool:
    """Return True if an existing PCB workbench server responds healthily on host:port."""
    from urllib.request import Request

    check_host = "127.0.0.1" if host in ("0.0.0.0", "::", "") else host
    headers = {"Authorization": f"Bearer {api_token}"} if api_token else {}
    req = Request(f"http://{check_host}:{port}/api/health", headers=headers, method="GET")
    try:
        with urlopen(req, timeout=0.8) as resp:
            if resp.status != 200:
                return False
            data = json.loads(resp.read(8192).decode("utf-8"))
            return isinstance(data, dict) and data.get("status") == "ok" and "toolset" in data
    except (OSError, URLError, ValueError):
        return False


def _stop_existing_workbench(host: str, port: int, *, api_token: str | None = None) -> bool:
    """Request graceful shutdown of an existing workbench on host:port."""
    from urllib.request import Request

    check_host = "127.0.0.1" if host in ("0.0.0.0", "::", "") else host
    headers = {"Content-Type": "application/json"}
    if api_token:
        headers["Authorization"] = f"Bearer {api_token}"
    req = Request(
        f"http://{check_host}:{port}/api/shutdown",
        data=b"{}",
        headers=headers,
        method="POST",
    )
    try:
        with urlopen(req, timeout=1.5) as resp:
            if resp.status != 200:
                return False
    except (OSError, URLError, ValueError):
        return False
    deadline = time.monotonic() + 3.0
    while time.monotonic() < deadline:
        if not _probe_existing_workbench(host, port):
            return True
        time.sleep(0.15)
    return True


def _show_startup_error(message: str) -> None:
    """Log startup failure to .private/workbench_startup.log and show native dialog on pythonw."""
    log_path = ROOT / ".private" / "workbench_startup.log"
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(f"[{stamp}] {message}\n")
    except OSError:
        pass
    if os.name == "nt" and Path(sys.executable).name.lower() == "pythonw.exe":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(
                0,
                f"PCB 压合排查工作台启动失败：\n\n{message}\n\n详情已写入：{log_path}",
                "PCB 压合排查工作台",
                0x10,
            )
        except Exception:
            pass


def _find_chromium_app_browser() -> str | None:
    """Find Microsoft Edge or Google Chrome on Windows/macOS/Linux for chromeless --app mode."""
    if os.name == "nt":
        candidates = [
            shutil.which("msedge"),
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            shutil.which("chrome"),
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ]
        for item in candidates:
            if item and Path(item).is_file():
                return str(item)
    elif sys.platform == "darwin":
        candidates = [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
        ]
        for item in candidates:
            if Path(item).is_file():
                return item
    else:
        for name in ("microsoft-edge", "google-chrome", "chromium", "chromium-browser"):
            found = shutil.which(name)
            if found:
                return found
    return None


def open_workbench_window(url: str, *, desktop_mode: bool = False) -> str:
    """Open workbench either in a chromeless desktop app window or default browser."""
    if desktop_mode:
        browser_bin = _find_chromium_app_browser()
        if browser_bin:
            try:
                kwargs = {
                    "stdout": subprocess.DEVNULL,
                    "stderr": subprocess.DEVNULL,
                }
                if os.name == "nt":
                    kwargs["creationflags"] = (
                        getattr(subprocess, "DETACHED_PROCESS", 0)
                        | getattr(subprocess, "CREATE_NO_WINDOW", 0)
                    )
                else:
                    kwargs["start_new_session"] = True
                subprocess.Popen(
                    [browser_bin, f"--app={url}", "--window-size=1380,880"],
                    **kwargs,
                )
                return "desktop_app"
            except OSError:
                pass
    webbrowser.open(url)
    return "browser"


def create_desktop_shortcut(target_dir: Path | None = None) -> dict:
    """Create a cross-platform desktop launcher shortcut (Windows .lnk / macOS .command / Linux .desktop)."""
    if target_dir is not None:
        desktop = Path(target_dir).expanduser().resolve()
    else:
        desktop = Path(os.path.expanduser("~/Desktop")).resolve()

    if os.name == "nt":
        if not desktop.is_dir():
            raise CatalogError("desktop_directory_not_found")
        exe_path = (ROOT / "PCB压合工作台.exe").resolve()
        if not exe_path.is_file():
            build_ps1 = (ROOT / "scripts" / "launcher" / "build_exe.ps1").resolve()
            if build_ps1.is_file():
                subprocess.run(
                    ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(build_ps1)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
        shortcut_path = desktop / "PCB 压合排查工作台.lnk"
        use_exe = exe_path.is_file()
        py = Path(python_executable())
        pyw = py.with_name("pythonw.exe")
        fallback_py = str(pyw if pyw.is_file() else py)
        fallback_args = f'-X utf8 -B "{(ROOT / "knowledge_catalog.py").resolve()}" web --desktop --reuse-running --auto-port --auto-exit-on-close'
        ps_script = (
            "$ws = New-Object -ComObject WScript.Shell; "
            "$sc = $ws.CreateShortcut($env:PCB_LNK_PATH); "
            "if ($env:PCB_USE_EXE -eq '1') { "
            "  $sc.TargetPath = $env:PCB_EXE_PATH; $sc.Arguments = ''; "
            "} else { "
            "  $sc.TargetPath = $env:PCB_PY_PATH; $sc.Arguments = $env:PCB_PY_ARGS; "
            "} "
            "$sc.WorkingDirectory = $env:PCB_ROOT_DIR; "
            "$sc.Description = 'PCB 压合知识库与受控排查工作台'; "
            "$edge = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe'; "
            "if (Test-Path $edge) { $sc.IconLocation = \"$edge,0\" }; "
            "$sc.Save()"
        )
        env = dict(os.environ)
        env["PCB_LNK_PATH"] = str(shortcut_path)
        env["PCB_USE_EXE"] = "1" if use_exe else "0"
        env["PCB_EXE_PATH"] = str(exe_path)
        env["PCB_PY_PATH"] = fallback_py
        env["PCB_PY_ARGS"] = fallback_args
        env["PCB_ROOT_DIR"] = str(ROOT)
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
        )
        if completed.returncode != 0 or not shortcut_path.is_file():
            raise CatalogError("shortcut_creation_failed")
        return {"status": "created", "platform": "windows", "shortcut_path": str(shortcut_path)}

    sh_path = (ROOT / "start_workbench.sh").resolve()
    if not sh_path.is_file():
        raise CatalogError("launcher_missing")

    if sys.platform == "darwin":
        if not desktop.is_dir():
            raise CatalogError("desktop_directory_not_found")
        cmd_path = desktop / "PCB-Workbench.command"
        cmd_path.write_text(f'#!/usr/bin/env bash\nexec "{sh_path}"\n', encoding="utf-8")
        cmd_path.chmod(0o755)
        return {"status": "created", "platform": "macos", "shortcut_path": str(cmd_path)}

    # Linux XDG .desktop launcher
    apps_dir = desktop if desktop.is_dir() else Path(os.path.expanduser("~/.local/share/applications")).resolve()
    apps_dir.mkdir(parents=True, exist_ok=True)
    desk_path = apps_dir / "pcb-workbench.desktop"
    desk_path.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=PCB Lamination Workbench\n"
        f"Exec=\"{sh_path}\"\n"
        f"Path={ROOT}\n"
        "Terminal=false\n"
        "Categories=Utility;Development;\n",
        encoding="utf-8",
    )
    desk_path.chmod(0o755)
    return {"status": "created", "platform": "linux", "shortcut_path": str(desk_path)}


def _render_case_markdown_text(case_data: dict) -> str:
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
    rca = case_data.get("rca") if isinstance(case_data.get("rca"), dict) else None
    if rca:
        fb = rca.get("fishbone") or {}
        whys = [w for w in (rca.get("five_whys") or []) if str(w or "").strip()]
        if any(fb.get(k) for k in ("machine", "material", "method", "environment", "measurement", "man")) or whys or rca.get("root_cause"):
            lines.append("## D4 根因分析（6M 鱼骨图 & 5-Why）")
            if rca.get("problem"):
                lines.append(f"- 聚焦问题：{rca['problem']}")
            for key, label in (
                ("machine", "机 Machine"), ("material", "料 Material"), ("method", "法 Method"),
                ("environment", "环 Environment"), ("measurement", "测 Measurement"), ("man", "人 Man"),
            ):
                items = fb.get(key) or []
                if items:
                    lines.append(f"- **{label}**：" + "；".join(str(x) for x in items))
            if whys:
                lines.append("")
                lines.append("### 5-Why 追问链")
                for idx, w in enumerate(whys, start=1):
                    lines.append(f"{idx}. Why {idx}：{w}")
            if rca.get("root_cause"):
                lines.append(f"\n**确认根因**：{rca['root_cause']}")
            lines.append("")
    turns = case_data.get("turns") or []
    lines.append("## 排查回合记录")
    for idx, turn in enumerate(turns, start=1):
        cits = turn.get("citations") or []
        ans_md, _ = presentation.replace_exc_with_numbered_badges(str(turn.get("answer") or ""), cits)
        lines.extend([
            f"### 第 {idx} 轮（{turn.get('route') or 'unknown'} / {turn.get('answer_mode') or 'unknown'}）",
            f"**问题**：{turn.get('question', '')}",
            "",
            ans_md,
            "",
        ])
        if cits:
            lines.append("**引用清单**：")
            for c_idx, cit in enumerate(cits, start=1):
                num = cit.get("ref_num") or c_idx
                title = cit.get("display_title") or presentation.clean_source_title(str(cit.get("title") or ""))
                lines.append(
                    f"- **[{num}]** {title} · {cit.get('source_type') or ''} (`{cit.get('excerpt_id')}`)"
                )
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _render_case_8d_html(case_data: dict) -> str:
    """Render a print-ready A4 8D / PCB lamination troubleshooting report HTML."""
    esc = html_lib.escape
    turns = case_data.get("turns") or []
    notes = case_data.get("notes") or []
    attachments = case_data.get("attachments") or []
    last_sop = next(
        (t.get("sop") for t in reversed(turns) if isinstance(t, dict) and t.get("sop")),
        None,
    )

    facts_rows = ""
    hyp_rows = ""
    if isinstance(last_sop, dict):
        facts = last_sop.get("facts") or {}
        if last_sop.get("defect_label"):
            facts_rows += f"<tr><th>识别缺陷</th><td><strong>{esc(str(last_sop['defect_label']))}</strong></td></tr>"
        for key, label in (
            ("material", "板材型号"), ("stackup", "层数/叠构"), ("stage", "工序阶段"),
            ("location", "发生位置"), ("equipment", "压机/设备"), ("batch", "批次范围"),
        ):
            if facts.get(key):
                facts_rows += f"<tr><th>{label}</th><td>{esc(str(facts[key]))}</td></tr>"
        normals = facts.get("normal_observations") or []
        if normals:
            facts_rows += (
                "<tr><th>已确认正常观测（排除项）</th><td>"
                + "；".join(esc(str(n)) for n in normals)
                + "</td></tr>"
            )
        for h in last_sop.get("hypotheses") or []:
            contra = "；".join(esc(str(c)) for c in (h.get("contradicting") or []))
            status_txt = f"已反证降权（{contra}）" if contra else esc(str(h.get("evidence_strength") or "待验证"))
            steps = "；".join(esc(str(s)) for s in (h.get("verification_steps") or []))
            hyp_rows += (
                f"<tr><td>#{esc(str(h.get('rank') or '-'))}</td>"
                f"<td>{esc(str(h.get('cause_label') or h.get('cause_id') or ''))}</td>"
                f"<td>{status_txt}</td><td>{steps or '-'}</td></tr>"
            )

    att_rows = "".join(
        f"<tr><td>{esc(str(a.get('filename') or ''))}</td>"
        f"<td>{esc(str(a.get('kind') or ''))}</td>"
        f"<td>{esc(str(a.get('chars') or 0))} 字符</td>"
        f"<td>{esc(str(a.get('preview') or '')[:120])}</td></tr>"
        for a in attachments
    )
    note_items = "".join(
        f"<li><span class='muted'>[{esc(str(n.get('timestamp') or ''))}]</span> {esc(str(n.get('text') or ''))}</li>"
        for n in notes
    )
    turn_blocks = []
    for idx, t in enumerate(turns, start=1):
        turn_cits = t.get("citations") or []
        ans_clean, _ = presentation.replace_exc_with_numbered_badges(str(t.get("answer") or ""), turn_cits)
        cits = "".join(
            f"<li><strong>[{esc(str(c.get('ref_num') or i))}]</strong> "
            f"{esc(str(c.get('display_title') or presentation.clean_source_title(str(c.get('title') or ''))))} · "
            f"{esc(str(c.get('source_type') or ''))} <code>({esc(str(c.get('excerpt_id') or ''))})</code></li>"
            for i, c in enumerate(turn_cits, start=1)
        )
        turn_blocks.append(
            f"<div class='turn-box'>"
            f"<h4>第 {idx} 轮（{esc(str(t.get('route') or '-'))} / {esc(str(t.get('answer_mode') or '-'))}）</h4>"
            f"<p><strong>现场提问：</strong>{esc(str(t.get('question') or ''))}</p>"
            f"<pre class='ans-pre'>{esc(ans_clean)}</pre>"
            + (f"<div><strong>证据引用清单：</strong><ul>{cits}</ul></div>" if cits else "")
            + "</div>"
        )

    rca = case_data.get("rca") if isinstance(case_data.get("rca"), dict) else None
    rca_html = ""
    if rca:
        fb = rca.get("fishbone") or {}
        whys = [str(w).strip() for w in (rca.get("five_whys") or []) if str(w or "").strip()]
        has_fb = any(fb.get(k) for k in ("machine", "material", "method", "environment", "measurement", "man"))
        if has_fb or whys or rca.get("root_cause"):
            fb_cells = []
            for key, label in (
                ("machine", "机 · Machine"), ("material", "料 · Material"), ("method", "法 · Method"),
                ("environment", "环 · Environment"), ("measurement", "测 · Measurement"), ("man", "人 · Man"),
            ):
                items = fb.get(key) or []
                body_li = "".join(f"<li>{esc(str(x))}</li>" for x in items) or "<li class='muted'>（暂无）</li>"
                fb_cells.append(f"<td><strong>{label}</strong><ul style='margin:4px 0 0 16px;padding:0;'>{body_li}</ul></td>")
            fb_table = (
                "<table>"
                f"<tr>{''.join(fb_cells[:3])}</tr>"
                f"<tr>{''.join(fb_cells[3:])}</tr>"
                "</table>"
            )
            why_rows = "".join(
                f"<tr><th style='width:14%;'>Why {i}</th><td>{esc(w)}</td></tr>"
                for i, w in enumerate(whys, start=1)
            )
            rc_box = (
                f"<div class='warn-box' style='background:#ecfdf5;border-color:#10b981;'>"
                f"<strong>确认根因（D4 Root Cause）：</strong>{esc(str(rca.get('root_cause')))}</div>"
                if rca.get("root_cause") else ""
            )
            rca_html = (
                "<h2>D4 根因分析（6M 鱼骨图 &amp; 5-Why 追问链）</h2>"
                + (f"<p><strong>聚焦异常问题：</strong>{esc(str(rca.get('problem')))}</p>" if rca.get("problem") else "")
                + fb_table
                + (f"<table>{why_rows}</table>" if why_rows else "")
                + rc_box
            )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>PCB 压合异常排查报告 - {esc(str(case_data.get('case_id') or ''))}</title>
<style>
  body {{ font-family: "Microsoft YaHei", "PingFang SC", sans-serif; color: #0f172a; margin: 24px auto; max-width: 920px; line-height: 1.6; font-size: 13.5px; }}
  .toolbar {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; padding: 10px 14px; background: #eff6ff; border: 1px solid #bfdbfe; border-radius: 8px; }}
  .toolbar button {{ background: #2563eb; color: #fff; border: none; padding: 7px 16px; border-radius: 6px; cursor: pointer; font-size: 13px; }}
  h1 {{ font-size: 20px; margin: 0 0 6px 0; border-bottom: 2px solid #1e293b; padding-bottom: 8px; }}
  h2 {{ font-size: 15px; margin: 20px 0 8px 0; padding: 4px 10px; background: #f1f5f9; border-left: 4px solid #2563eb; }}
  table {{ width: 100%; border-collapse: collapse; margin-bottom: 12px; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 7px 9px; text-align: left; vertical-align: top; }}
  th {{ background: #f8fafc; width: 20%; }}
  .warn-box {{ background: #fef3c7; border: 1px solid #f59e0b; padding: 9px 12px; border-radius: 6px; font-size: 12.5px; margin: 10px 0; }}
  .turn-box {{ border: 1px solid #cbd5e1; border-radius: 8px; padding: 10px 14px; margin-bottom: 12px; page-break-inside: avoid; }}
  .turn-box h4 {{ margin: 0 0 6px 0; color: #1d4ed8; }}
  .ans-pre {{ white-space: pre-wrap; font-family: inherit; background: #f8fafc; padding: 8px 10px; border-radius: 6px; margin: 6px 0; }}
  .muted {{ color: #64748b; font-size: 12px; }}
  .sign-table th {{ width: 16%; }}
  @media print {{
    .toolbar {{ display: none !important; }}
    body {{ margin: 0; max-width: none; }}
  }}
</style>
</head>
<body>
  <div class="toolbar">
    <span>此页面已按 A4 纸张优化排版，点击右侧按钮可直接打印或另存为 PDF。</span>
    <button onclick="window.print()">🖨 打印 / 另存为 PDF</button>
  </div>
  <h1>PCB 压合异常排查报告（8D 辅助草稿）</h1>
  <table>
    <tr><th>病例编号</th><td>{esc(str(case_data.get('case_id') or ''))}</td><th>知识库版本</th><td>{esc(str(case_data.get('catalog_version') or 'unknown'))}</td></tr>
    <tr><th>异常主题</th><td colspan="3">{esc(str(case_data.get('title') or ''))}</td></tr>
    <tr><th>创建时间</th><td>{esc(str(case_data.get('created_at') or ''))}</td><th>更新时间</th><td>{esc(str(case_data.get('updated_at') or ''))}</td></tr>
  </table>
  <div class="warn-box">
    <strong>工程边界声明：</strong>本报告由本机只读知识库与受控排查工作台辅助生成，引用的历史邮件、附件及 OCR 数值均未独立实验复核，<strong>严禁直接作为量产工艺配方或放行依据</strong>，须经现场切片、压机曲线与工程师签核确认。
  </div>
  <h2>1. 锁定病例事实与排除项（SOP 状态）</h2>
  <table>{facts_rows or '<tr><td colspan="2">暂无结构化缺陷事实记录。</td></tr>'}</table>
  <h2>2. 候选原因评估与验证方向</h2>
  <table>
    <tr><th style="width:8%;">排序</th><th style="width:28%;">候选原因</th><th style="width:28%;">证据强度 / 反证状态</th><th>建议验证动作</th></tr>
    {hyp_rows or '<tr><td colspan="4">暂无候选原因排序记录。</td></tr>'}
  </table>
  {rca_html}
  {f'<h2>3. 现场上传对比附件（{len(attachments)} 份）</h2><table><tr><th>文件名</th><th style="width:12%;">类型</th><th style="width:14%;">提取字数</th><th>内容预览</th></tr>{att_rows}</table>' if attachments else ''}
  <h2>{'4' if attachments else '3'}. 现场补充观测与工程师备注</h2>
  {f'<ul>{note_items}</ul>' if note_items else '<p class="muted">暂无现场备注。</p>'}
  <h2>{'5' if attachments else '4'}. 多轮排查记录与可溯源引用</h2>
  {''.join(turn_blocks) or '<p class="muted">暂无排查回合记录。</p>'}
  <h2>{'6' if attachments else '5'}. 工程师复核与签核确认</h2>
  <table class="sign-table">
    <tr><th>排查工程师</th><td></td><th>工艺审核</th><td></td><th>品质确认</th><td></td></tr>
    <tr><th>最终确认根因</th><td colspan="3" style="height:44px;"></td><th>确认日期</th><td></td></tr>
  </table>
</body>
</html>
"""


def _build_answer_response(outcome, elapsed_ms: int, *, recalled_experience: list[dict] | None = None) -> dict:
    sanitized_result = phase6_mcp.sanitize_payload(outcome.result)
    polished_answer, polished_citations = presentation.polish_answer_for_ui(
        str(sanitized_result.get("answer") or ""),
        sanitized_result.get("citations") or [],
        answer_mode=sanitized_result.get("answer_mode"),
    )
    sanitized_result["answer"] = polished_answer
    sanitized_result["citations"] = polished_citations
    return {
        "status": outcome.status,
        "external_services": outcome.external_services,
        "data_egress": outcome.data_egress,
        "warnings": list(outcome.warnings),
        "errors": list(outcome.errors),
        "elapsed_ms": elapsed_ms,
        "sop": workbench._compact_sop_summary(outcome.result),
        "recalled_experience": list(recalled_experience or []),
        "result": sanitized_result,
    }


_TUNNEL_URL_RE = re.compile(
    r"https://[a-z0-9.-]+\.(?:lhr\.life|trycloudflare\.com|pinggy\.link|pinggy\.io)",
    re.IGNORECASE,
)


def _find_cloudflared_binary() -> str | None:
    found = shutil.which("cloudflared")
    if found:
        return found
    if os.name == "nt":
        for candidate in (
            Path(r"C:\Program Files (x86)\cloudflared\cloudflared.exe"),
            Path(r"C:\Program Files\cloudflared\cloudflared.exe"),
            Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Links" / "cloudflared.exe",
        ):
            if candidate.is_file():
                return str(candidate)
    return None


def _find_ssh_binary() -> str | None:
    found = shutil.which("ssh")
    if found:
        return found
    if os.name == "nt":
        win_ssh = Path(r"C:\Windows\System32\OpenSSH\ssh.exe")
        if win_ssh.is_file():
            return str(win_ssh)
    return None


def _find_tailscale_binary() -> str | None:
    found = shutil.which("tailscale")
    if found:
        return found
    if os.name == "nt":
        for candidate in (
            Path(r"C:\Program Files\Tailscale\tailscale.exe"),
            Path(r"C:\Program Files (x86)\Tailscale\tailscale.exe"),
        ):
            if candidate.is_file():
                return str(candidate)
    return None


def _build_pairing_info(base_url: str, *, api_token: str | None, include_secret: bool) -> dict:
    clean = (base_url or "").strip().rstrip("/")
    if not clean:
        return {"url": None, "pairing_url": None, "v1_base_url": None, "qr_svg": None}
    pairing_url = f"{clean}/connect/{api_token}" if (include_secret and api_token) else f"{clean}/"
    qr_svg = None
    try:
        qr_svg = qrcode_svg.render_qr_svg(pairing_url, border=3, pixel_size=172)
    except ValueError:
        qr_svg = None
    return {
        "url": clean,
        "pairing_url": pairing_url,
        "v1_base_url": f"{clean}/v1",
        "qr_svg": qr_svg,
    }


class CloudflareTunnelManager:
    """Manages a 1-click HTTPS reverse tunnel (auto-cascade: localhost.run SSH -> cloudflared)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: subprocess.Popen | None = None
        self._url: str | None = None
        self._provider: str | None = None
        self._error: str | None = None
        self._ready_ev = threading.Event()
        atexit.register(self.stop)

    def is_running(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    def _spawn_provider(self, provider: str, cmd: list[str], *, wait_seconds: float) -> tuple[str | None, str | None]:
        with self._lock:
            self._stop_locked()
            self._url = None
            self._provider = provider
            self._error = None
            self._ready_ev = threading.Event()
            kwargs: dict = {
                "stdin": subprocess.PIPE,
                "stdout": subprocess.PIPE,
                "stderr": subprocess.STDOUT,
                "text": True,
                "encoding": "utf-8",
                "errors": "replace",
                "bufsize": 1,
            }
            if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW"):
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            proc = subprocess.Popen(cmd, **kwargs)
            self._proc = proc
            ev = self._ready_ev

            def _reader():
                assert proc.stdout is not None
                last_lines: list[str] = []
                try:
                    for raw_line in proc.stdout:
                        line = raw_line.strip()
                        if line:
                            last_lines.append(line)
                            if len(last_lines) > 12:
                                last_lines.pop(0)
                        m = _TUNNEL_URL_RE.search(line)
                        if m:
                            with self._lock:
                                if self._proc is proc:
                                    self._url = m.group(0).rstrip("/")
                                    ev.set()
                finally:
                    with self._lock:
                        if self._proc is proc and not self._url:
                            self._error = " | ".join(last_lines[-2:]) or f"{provider}_exited"
                            ev.set()

            threading.Thread(target=_reader, daemon=True).start()

        ev.wait(timeout=wait_seconds)
        with self._lock:
            if self._url and self._proc is not None and self._proc.poll() is None:
                return (self._url, None)
            err = self._error or f"{provider}_timeout"
            self._stop_locked()
            return (None, err)

    def start(self, local_port: int, *, provider: str = "auto", wait_seconds: float = 12.0) -> dict:
        req_prov = (provider or "auto").strip().lower()
        if req_prov == "tailscale_funnel":
            return self._start_tailscale_funnel(local_port)

        with self._lock:
            if self._proc is not None and self._proc.poll() is None and self._url:
                return {"url": self._url, "provider": self._provider, "running": True}

        candidates: list[tuple[str, list[str]]] = []
        ssh_exe = _find_ssh_binary()
        cf_exe = _find_cloudflared_binary()

        if req_prov in ("auto", "cloudflared") and cf_exe:
            candidates.append((
                "cloudflared",
                [cf_exe, "tunnel", "--url", f"http://127.0.0.1:{int(local_port)}", "--no-autoupdate"],
            ))
        if req_prov in ("auto", "localhost.run") and ssh_exe:
            candidates.append((
                "localhost.run",
                [
                    ssh_exe,
                    "-o", "StrictHostKeyChecking=no",
                    "-o", "UserKnownHostsFile=/dev/null" if os.name != "nt" else "UserKnownHostsFile=NUL",
                    "-o", "ConnectTimeout=8",
                    "-o", "ServerAliveInterval=30",
                    "-o", "ServerAliveCountMax=3",
                    "-o", "BatchMode=yes",
                    "-R", f"80:127.0.0.1:{int(local_port)}",
                    "nokey@localhost.run",
                ],
            ))
        if not candidates:
            raise CatalogError("no_tunnel_tool_installed")

        errors: list[str] = []
        for prov_name, cmd in candidates:
            url, err = self._spawn_provider(prov_name, cmd, wait_seconds=wait_seconds)
            if url:
                return {"url": url, "provider": prov_name, "running": True}
            errors.append(f"{prov_name}: {err}")
        raise CatalogError(f"tunnel_start_failed:{' ; '.join(errors)[:180]}")

    def _start_tailscale_funnel(self, local_port: int) -> dict:
        ts_exe = _find_tailscale_binary()
        if not ts_exe:
            raise CatalogError("tailscale_not_installed")
        kwargs: dict = {"capture_output": True, "text": True, "encoding": "utf-8", "errors": "replace", "timeout": 15}
        if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW"):
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        res = subprocess.run([ts_exe, "funnel", "--bg", str(int(local_port))], **kwargs)
        out = ((res.stdout or "") + "\n" + (res.stderr or "")).strip()
        m = re.search(r"https://[a-z0-9.-]+\.ts\.net", out, re.IGNORECASE)
        if res.returncode == 0 and m:
            url = m.group(0).rstrip("/")
            with self._lock:
                self._stop_locked()
                self._url = url
                self._provider = "tailscale_funnel"
                self._error = None
            return {"url": url, "provider": "tailscale_funnel", "running": True}
        auth_m = re.search(r"https://login\.tailscale\.com/\S+", out)
        if auth_m:
            raise CatalogError(f"tailscale_funnel_auth_required:{auth_m.group(0)}")
        raise CatalogError(f"tailscale_funnel_failed:{out[:180] or 'unknown_error'}")

    def _stop_locked(self) -> None:
        proc = self._proc
        self._proc = None
        self._url = None
        self._provider = None
        if proc is not None:
            try:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=3.0)
                    except subprocess.TimeoutExpired:
                        proc.kill()
            except OSError:
                pass

    def stop(self) -> None:
        with self._lock:
            self._stop_locked()

    def status(self, *, api_token: str | None = None, include_secret: bool = False) -> dict:
        installed = bool(_find_ssh_binary() or _find_cloudflared_binary())
        with self._lock:
            is_ts = self._provider == "tailscale_funnel" and bool(self._url)
            running = is_ts or (self._proc is not None and self._proc.poll() is None)
            url = self._url if running else None
            provider = self._provider if running else None
            err = self._error
        pair = _build_pairing_info(url or "", api_token=api_token, include_secret=include_secret)
        return {
            "installed": installed,
            "tailscale_installed": bool(_find_tailscale_binary()),
            "cloudflared_installed": bool(_find_cloudflared_binary()),
            "running": running,
            "provider": provider,
            "url": pair["url"],
            "pairing_url": pair["pairing_url"],
            "v1_base_url": pair["v1_base_url"],
            "qr_svg": pair["qr_svg"],
            "error": err,
        }


class WorkbenchServerState:
    def __init__(
        self,
        *,
        catalog_directory: Path = DEFAULT_CATALOG,
        cases_dir: Path = workbench.DEFAULT_CASES_DIR,
        profile_path: Path = workbench.DEFAULT_PROFILE_PATH,
        feedback_root: Path = pilot_feedback.DEFAULT_FEEDBACK_ROOT,
        mobile_config_path: Path = DEFAULT_MOBILE_CONFIG_PATH,
        token_path: Path = DEFAULT_LAN_TOKEN_PATH,
        toolset: str = "agent",
        api_token: str | None = None,
        auto_exit_on_close: bool = False,
        idle_grace_seconds: float = 7200.0,
        supports_rebind: bool = False,
    ):
        self.catalog_directory = Path(catalog_directory).expanduser().resolve()
        self.cases_dir = Path(cases_dir).expanduser().resolve()
        self.profile_path = Path(profile_path).expanduser().resolve()
        self.feedback_root = Path(feedback_root).expanduser().resolve()
        self.mobile_config_path = Path(mobile_config_path).expanduser().resolve()
        self.token_path = Path(token_path).expanduser().resolve()
        self.toolset = "agent" if toolset == "agent" else "single"
        self.api_token = (api_token or "").strip() or None
        self.workspace = workbench.CaseWorkspace(
            self.cases_dir, catalog_directory=self.catalog_directory)
        self.env_lock = threading.Lock()
        self.auto_exit_on_close = bool(auto_exit_on_close)
        self.keep_alive = not self.auto_exit_on_close
        self.idle_grace_seconds = max(3.0, float(idle_grace_seconds))
        self.client_seen = False
        self.last_heartbeat = time.monotonic()
        self.client_left_at: float | None = None
        self.supports_rebind = bool(supports_rebind)
        self.rebind_request: dict | None = None
        self.tunnel = CloudflareTunnelManager()


def create_server(
    *,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    catalog_directory: Path = DEFAULT_CATALOG,
    cases_dir: Path = workbench.DEFAULT_CASES_DIR,
    profile_path: Path = workbench.DEFAULT_PROFILE_PATH,
    feedback_root: Path = pilot_feedback.DEFAULT_FEEDBACK_ROOT,
    mobile_config_path: Path = DEFAULT_MOBILE_CONFIG_PATH,
    token_path: Path = DEFAULT_LAN_TOKEN_PATH,
    toolset: str = "agent",
    api_token: str | None = None,
    auto_exit_on_close: bool = False,
    idle_grace_seconds: float = 7200.0,
    supports_rebind: bool = False,
) -> ThreadingHTTPServer:
    clean_host = (host or DEFAULT_HOST).strip()
    token = (api_token if api_token is not None else os.environ.get("PCB_WEB_API_TOKEN", "")).strip() or None
    if clean_host not in LOOPBACK_HOSTS and not token:
        raise CatalogError("non_loopback_requires_api_token")

    state = WorkbenchServerState(
        catalog_directory=catalog_directory,
        cases_dir=cases_dir,
        profile_path=profile_path,
        feedback_root=feedback_root,
        mobile_config_path=mobile_config_path,
        token_path=token_path,
        toolset=toolset,
        api_token=token,
        auto_exit_on_close=auto_exit_on_close,
        idle_grace_seconds=idle_grace_seconds,
        supports_rebind=supports_rebind,
    )

    class Handler(BaseHTTPRequestHandler):
        server_version = "pcb-workbench/2.0"
        protocol_version = "HTTP/1.1"

        def log_message(self, format, *args):  # noqa: A002
            return

        def _external_cors_headers(self) -> dict[str, str]:
            path = unquote(urlsplit(self.path).path)
            if path.startswith("/v1/") or path in ("/v1", "/mcp"):
                return {
                    "Access-Control-Allow-Origin": "*",
                    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                    "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept, Mcp-Session-Id",
                }
            return {}

        def _send_bytes(self, status: int, content_type: str, body: bytes, extra_headers=None):
            self.close_connection = True
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Connection", "close")
            merged_headers = {**self._external_cors_headers(), **(extra_headers or {})}
            for k, v in merged_headers.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)
            self.wfile.flush()

        def do_OPTIONS(self):
            cors = self._external_cors_headers()
            if not cors:
                self._send_json(HTTPStatus.METHOD_NOT_ALLOWED, {"error": "method_not_allowed"})
                return
            self._send_bytes(HTTPStatus.NO_CONTENT, "text/plain; charset=utf-8", b"", extra_headers=cors)

        def _send_json(self, status: int, payload: dict):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self._send_bytes(status, "application/json; charset=utf-8", body)

        def _is_direct_local(self) -> bool:
            """True only for genuine local PC requests, never for tunneled/proxied traffic."""
            if self.client_address[0] not in LOOPBACK_HOSTS:
                return False
            for h in ("Cf-Connecting-Ip", "Cf-Ray", "X-Forwarded-For", "X-Forwarded-Host", "X-Real-Ip"):
                if self.headers.get(h):
                    return False
            host_hdr = (self.headers.get("Host") or "").strip().lower()
            if host_hdr:
                host_only = host_hdr.split(":", 1)[0]
                if host_only not in ("127.0.0.1", "localhost", "[::1]", "::1"):
                    return False
            return True

        def _cookie_token(self) -> str:
            raw_cookie = self.headers.get("Cookie") or ""
            for part in raw_cookie.split(";"):
                kv = part.strip().split("=", 1)
                if len(kv) == 2 and kv[0].strip() == "pcb_wb_session":
                    return unquote(kv[1].strip())
            return ""

        def _authorized(self) -> bool:
            if not state.api_token:
                return True
            bound_host = self.server.server_address[0]
            tunnel_active = state.tunnel.is_running()
            custom_url_active = bool(_load_mobile_config(state.mobile_config_path).get("custom_public_url"))
            if (bound_host not in LOOPBACK_HOSTS or tunnel_active or custom_url_active) and self._is_direct_local():
                return True
            header = self.headers.get("Authorization", "")
            if header == f"Bearer {state.api_token}":
                return True
            cookie_tok = self._cookie_token()
            if cookie_tok and secrets.compare_digest(cookie_tok, state.api_token):
                return True
            parsed = urlsplit(self.path)
            if parsed.path.endswith(("/report", "/report.html")):
                tok = (parse_qs(parsed.query).get("token") or [""])[0]
                return bool(tok and tok == state.api_token)
            return False

        def _read_chunked_body(self, *, max_bytes: int) -> bytes:
            chunks: list[bytes] = []
            total = 0
            while True:
                size_line = self.rfile.readline(65536)
                if not size_line:
                    break
                head = size_line.split(b";", 1)[0].strip()
                if not head:
                    continue
                try:
                    chunk_size = int(head, 16)
                except ValueError as exc:
                    raise CatalogError("invalid_chunked_encoding") from exc
                if chunk_size == 0:
                    while True:
                        trailer = self.rfile.readline(65536)
                        if not trailer or trailer in (b"\r\n", b"\n"):
                            break
                    break
                if total + chunk_size > max_bytes:
                    raise CatalogError("request_body_too_large")
                data = self.rfile.read(chunk_size)
                chunks.append(data)
                total += len(data)
                self.rfile.readline(16)
            return b"".join(chunks)

        def _drain_request_body(self, limit: int = 262_144) -> None:
            """Drain unread POST/DELETE bytes before sending 401/403 so Winsock sends FIN instead of TCP RST."""
            try:
                prev_timeout = self.connection.gettimeout()
                self.connection.settimeout(0.4)
                try:
                    te = (self.headers.get("Transfer-Encoding") or "").lower()
                    if "chunked" in te:
                        self._read_chunked_body(max_bytes=limit)
                    else:
                        raw_len = self.headers.get("Content-Length")
                        length = int(raw_len) if raw_len is not None else 0
                        if 0 < length <= limit:
                            self.rfile.read(length)
                finally:
                    self.connection.settimeout(prev_timeout)
            except Exception:
                pass

        def _send_auth_error(self, path: str) -> None:
            if path.startswith("/v1/") or path == "/v1":
                self._send_json(HTTPStatus.UNAUTHORIZED, {
                    "error": {
                        "message": "鉴权失败：请在客户端 API Key 中填入电脑工作台「📱 手机」弹窗显示的车间访问口令。",
                        "type": "invalid_request_error",
                        "code": "invalid_api_key",
                    }
                })
            else:
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "unauthorized"})

        def _read_json(self, *, max_bytes: int = MAX_REQUEST_BODY_BYTES) -> dict:
            te = (self.headers.get("Transfer-Encoding") or "").lower()
            if "chunked" in te:
                raw = self._read_chunked_body(max_bytes=max_bytes) or b"{}"
            else:
                raw_len = self.headers.get("Content-Length")
                try:
                    length = int(raw_len) if raw_len is not None else 0
                except ValueError as exc:
                    raise CatalogError("invalid_content_length") from exc
                if length < 0 or length > max_bytes:
                    raise CatalogError("request_body_too_large")
                raw = self.rfile.read(length) if length else b"{}"
            try:
                parsed = json.loads(raw.decode("utf-8"))
            except (UnicodeError, ValueError) as exc:
                raise CatalogError("invalid_json_body") from exc
            if not isinstance(parsed, dict):
                raise CatalogError("json_body_must_be_object")
            return parsed

        def _parse_answer_inputs(self, body: dict):
            question = str(body.get("question") or "").strip()
            if not question:
                raise CatalogError("question_required")
            mode = body.get("mode", "agent")
            if mode not in ("agent", "local"):
                raise CatalogError("invalid_mode")
            case_id = body.get("case_id")
            active_case = None
            if case_id:
                active_case = state.workspace.open_or_create(str(case_id))
                history = list(active_case.get("history") or [])
                att_ctx = state.workspace.build_attachment_context(active_case, question)
                if att_ctx:
                    history.append({"role": "user", "content": att_ctx})
            else:
                raw_hist = body.get("history") or []
                history = list(raw_hist) if isinstance(raw_hist, list) else []
            filters = {
                k: body[k]
                for k in ("doc_type", "source", "tags", "version", "content_status")
                if body.get(k)
            }
            return question, mode, active_case, history, filters

        def do_GET(self):
            parsed_url = urlsplit(self.path)
            path = unquote(parsed_url.path)
            query_params = parse_qs(parsed_url.query)
            if path.startswith("/connect/"):
                cand_tok = path[len("/connect/"):].strip().strip("/")
                expected = state.api_token
                if expected and not secrets.compare_digest(cand_tok, expected):
                    err_html = (
                        "<!DOCTYPE html><html lang='zh-CN'><meta charset='utf-8'/>"
                        "<meta name='viewport' content='width=device-width,initial-scale=1'/>"
                        "<body style='font-family:sans-serif;padding:36px 20px;text-align:center;color:#0f172a;'>"
                        "<h3>配对链接已失效或已重置</h3>"
                        "<p style='color:#64748b;font-size:14px;'>请返回电脑端「手机端连接中心」重新扫描最新二维码。</p>"
                        "</body></html>"
                    ).encode("utf-8")
                    self._send_bytes(HTTPStatus.UNAUTHORIZED, "text/html; charset=utf-8", err_html)
                    return
                is_https = (self.headers.get("X-Forwarded-Proto") or "").lower() == "https"
                cookie_val = f"pcb_wb_session={cand_tok or expected or ''}; HttpOnly; Path=/; SameSite=Lax; Max-Age=2592000"
                if is_https:
                    cookie_val += "; Secure"
                self.close_connection = True
                self.send_response(HTTPStatus.FOUND)
                self.send_header("Set-Cookie", cookie_val)
                self.send_header("Location", "/")
                self.send_header("Content-Length", "0")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self.end_headers()
                return
            if path in ("/", "/index.html"):
                self._send_bytes(
                    HTTPStatus.OK,
                    "text/html; charset=utf-8",
                    WORKBENCH_HTML.encode("utf-8"),
                )
                return
            if path == "/manifest.webmanifest":
                self._send_bytes(
                    HTTPStatus.OK,
                    "application/manifest+json; charset=utf-8",
                    json.dumps(PWA_MANIFEST, ensure_ascii=False).encode("utf-8"),
                )
                return
            if path == "/icon.svg":
                self._send_bytes(
                    HTTPStatus.OK,
                    "image/svg+xml; charset=utf-8",
                    PWA_ICON_SVG.encode("utf-8"),
                )
                return
            if not self._authorized():
                self._send_auth_error(path)
                return
            try:
                if path == "/api/health":
                    profile = _safe_profile_view(state.profile_path)
                    self._send_json(HTTPStatus.OK, {
                        "status": "ok",
                        "pid": os.getpid(),
                        "catalog_version": phase6_mcp.catalog_version(state.catalog_directory),
                        "toolset": state.toolset,
                        "active_profile": profile.get("active_profile", "default"),
                        "keep_alive": state.keep_alive,
                        "auto_exit_on_close": state.auto_exit_on_close,
                        "profile_configured": bool(
                            profile["PCB_ALLOW_CLOUD_EGRESS"]
                            and (profile["has_api_key"] or profile["PCB_ALLOW_LOCALHOST_HTTP"])
                            and profile["PCB_LLM_MODEL"]
                        ),
                    })
                    return
                if path == "/api/profile":
                    req_name = (query_params.get("name") or [None])[0]
                    self._send_json(
                        HTTPStatus.OK,
                        _safe_profile_view(state.profile_path, profile_name=req_name),
                    )
                    return
                if path == "/api/doctor":
                    report = runtime_config.run_doctor(
                        catalog_directory=state.catalog_directory,
                        profile_path=state.profile_path,
                        probe_llm=(query_params.get("probe") or [""])[0] in ("1", "true"),
                    )
                    self._send_json(HTTPStatus.OK, report)
                    return
                if path == "/api/mcp-config":
                    host_hdr = self.headers.get("Host") or f"{DEFAULT_HOST}:{DEFAULT_PORT}"
                    origin = f"http://{host_hdr}"
                    self._send_json(
                        HTTPStatus.OK,
                        workbench.mcp_client_config(
                            state.catalog_directory,
                            toolset=state.toolset,
                            http_origin=origin,
                        ),
                    )
                    return
                if path == "/api/search":
                    q = (query_params.get("q") or [""])[0].strip()
                    doc_type = (query_params.get("doc_type") or [None])[0]
                    source = (query_params.get("source") or [None])[0]
                    try:
                        limit = max(1, min(50, int((query_params.get("limit") or ["20"])[0])))
                    except ValueError:
                        limit = 20
                    args: dict = {"query": q, "limit": limit}
                    if doc_type:
                        args["doc_type"] = doc_type
                    if source:
                        args["source"] = source
                    with phase6_mcp._catalog_context(state.catalog_directory), \
                            phase6_mcp._toolset_context("agent"):
                        envelope, is_err = phase6_mcp.call_tool("pcb_search", args, "REQ_WEB_SEARCH")
                    if is_err:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"error": "search_failed", "details": envelope["errors"]})
                    else:
                        self._send_json(HTTPStatus.OK, envelope["result"])
                    return
                doc_match = _DOC_PATH_RE.fullmatch(path)
                if doc_match:
                    doc_id = doc_match.group(1)
                    with phase6_mcp._catalog_context(state.catalog_directory), \
                            phase6_mcp._toolset_context("agent"):
                        doc_env, doc_err = phase6_mcp.call_tool(
                            "pcb_get_document",
                            {
                                "doc_id": doc_id,
                                "include_text": True,
                                "max_chars": 10000,
                                "include_attachments": True,
                                "attachment_limit": 5,
                                "attachment_max_chars": 2500,
                            },
                            "REQ_WEB_DOC",
                        )
                        if doc_err:
                            self._send_json(HTTPStatus.NOT_FOUND, {"error": "document_not_found"})
                            return
                        rel_env, _ = phase6_mcp.call_tool(
                            "pcb_related", {"doc_id": doc_id, "limit": 20}, "REQ_WEB_REL"
                        )
                        sim_env, _ = phase6_mcp.call_tool(
                            "pcb_similar_cases", {"doc_id": doc_id, "limit": 6}, "REQ_WEB_SIM"
                        )
                    self._send_json(HTTPStatus.OK, {
                        "document": doc_env["result"],
                        "related": rel_env.get("result") or {},
                        "similar_cases": sim_env.get("result") or {},
                    })
                    return
                if path == "/api/feedback":
                    summary = pilot_feedback.feedback_status(root=state.feedback_root)
                    recent = pilot_feedback.list_feedback(root=state.feedback_root, status="all", limit=15)
                    self._send_json(HTTPStatus.OK, {"summary": summary, "items": recent.get("items", [])})
                    return
                if path == "/api/storage-status":
                    import pcb_assistant.catalog.delta as catalog_delta
                    import pcb_assistant.catalog.lance_store as lance_store
                    import pcb_assistant.catalog.reranker as catalog_reranker
                    import pcb_assistant.catalog.vectors as catalog_vectors
                    base_db = state.catalog_directory / "catalog.sqlite3"
                    lance_st = lance_store.lance_status(state.catalog_directory)
                    lance_st["reranker_ready"] = catalog_reranker.reranker_model_available()
                    self._send_json(HTTPStatus.OK, {
                        "base_catalog": {
                            "catalog_version": phase6_mcp.catalog_version(state.catalog_directory),
                            "bytes": base_db.stat().st_size if base_db.is_file() else 0,
                        },
                        "lancedb": lance_st,
                        "sidecar_vectors": catalog_vectors.sidecar_status(state.catalog_directory),
                        "delta_overlay": catalog_delta.delta_status(state.catalog_directory),
                    })
                    return
                if path == "/api/lance/docs":
                    import pcb_assistant.catalog.lance_store as lance_store
                    self._send_json(HTTPStatus.OK, {
                        "docs": lance_store.lance_list_delta_docs(state.catalog_directory),
                    })
                    return
                if path == "/api/mobile-info":
                    bound_host, bound_port = self.server.server_address[:2]
                    lan_enabled = bound_host not in LOOPBACK_HOSTS
                    ips = _detect_local_ipv4_addresses()
                    lan_entries = _classify_lan_entries(
                        ips, bound_port, api_token=state.api_token, lan_enabled=lan_enabled
                    )
                    lan_urls = [e["url"] for e in lan_entries]
                    pairing_urls = [e["pairing_url"] for e in lan_entries]
                    saved_cfg = _load_mobile_config(state.mobile_config_path)
                    custom_url = saved_cfg.get("custom_public_url") or ""
                    if custom_url and not state.api_token:
                        state.api_token = _load_or_create_lan_token(state.token_path)
                    is_loopback_client = self._is_direct_local()
                    tunnel_st = state.tunnel.status(
                        api_token=state.api_token,
                        include_secret=is_loopback_client,
                    )
                    custom_pair = _build_pairing_info(
                        custom_url,
                        api_token=state.api_token,
                        include_secret=is_loopback_client,
                    )
                    fw_hint = (
                        f'New-NetFirewallRule -DisplayName "PCB Workbench {bound_port}" '
                        f'-Direction Inbound -Protocol TCP -LocalPort {bound_port} -Action Allow'
                        if os.name == "nt"
                        else f"sudo ufw allow {bound_port}/tcp"
                    )
                    preferred_ip = lan_entries[0]["ip"] if lan_entries else "127.0.0.1"
                    show_token = is_loopback_client and (lan_enabled or tunnel_st["running"] or bool(custom_url))
                    self._send_json(HTTPStatus.OK, {
                        "lan_enabled": lan_enabled,
                        "bound_host": bound_host,
                        "port": bound_port,
                        "requires_token": bool(state.api_token),
                        "token_hint": (state.api_token[:4] + "…" + state.api_token[-2:])
                        if (state.api_token and len(state.api_token) >= 8)
                        else None,
                        "plain_token": state.api_token if show_token else None,
                        "lan_ips": [e["ip"] for e in lan_entries],
                        "lan_urls": lan_urls,
                        "pairing_urls": pairing_urls,
                        "lan_entries": lan_entries,
                        "tunnel": tunnel_st,
                        "custom_public": custom_pair,
                        "openai_base_url": custom_pair["v1_base_url"]
                        or tunnel_st["v1_base_url"]
                        or (f"http://{preferred_ip}:{bound_port}/v1" if lan_enabled else f"http://127.0.0.1:{bound_port}/v1"),
                        "openai_models": [openai_gateway.MODEL_AGENT, openai_gateway.MODEL_LOCAL],
                        "tailscale_ips": [e["ip"] for e in lan_entries if e["kind"] == "tailscale"],
                        "enable_command": "PCB压合工作台.exe --lan" if os.name == "nt" else "./start_workbench.sh --lan",
                        "firewall_hint": fw_hint,
                        "saved_config": saved_cfg,
                        "is_loopback_client": is_loopback_client,
                        "supports_rebind": state.supports_rebind,
                    })
                    return
                if path == "/v1/models":
                    self._send_json(HTTPStatus.OK, openai_gateway.list_models_payload())
                    return
                if path == "/api/openwebui-pipe":
                    pipe_file = ROOT / "integrations" / "open_webui_pcb_pipe.py"
                    compose_file = ROOT / "integrations" / "docker-compose.team-portal.yml"
                    self._send_json(HTTPStatus.OK, {
                        "pipe_code": pipe_file.read_text(encoding="utf-8") if pipe_file.is_file() else "",
                        "docker_compose": compose_file.read_text(encoding="utf-8") if compose_file.is_file() else "",
                    })
                    return
                if path == "/api/cases":
                    self._send_json(HTTPStatus.OK, {"cases": state.workspace.list_cases()})
                    return
                if path == "/mcp":
                    self._send_json(HTTPStatus.OK, {
                        "server": phase6_mcp.SERVER_NAME,
                        "version": phase6_mcp.SERVER_VERSION,
                        "transport": "streamable-http",
                        "toolset": state.toolset,
                    })
                    return
                file_match = _CASE_FILE_PATH_RE.fullmatch(path)
                if file_match and file_match.group(3) is None:
                    case_id, file_id = file_match.group(1), file_match.group(2)
                    case_data = state.workspace.open_or_create(case_id)
                    self._send_json(HTTPStatus.OK, state.workspace.read_attachment_text(case_data, file_id))
                    return
                file_match = _CASE_FILE_PATH_RE.fullmatch(path)
                if file_match and file_match.group(3) == "delete":
                    case_id, file_id = file_match.group(1), file_match.group(2)
                    case_data = state.workspace.open_or_create(case_id)
                    self._send_json(HTTPStatus.OK, state.workspace.remove_attachment(case_data, file_id))
                    return

                match = _CASE_PATH_RE.fullmatch(path)
                if match:
                    case_id, action = match.group(1), match.group(2)
                    if action == "delete":
                        self._send_json(HTTPStatus.OK, state.workspace.delete_case(case_id))
                        return
                    case_data = state.workspace.open_or_create(case_id)
                    if action == "report":
                        md = _render_case_markdown_text(case_data).encode("utf-8")
                        self._send_bytes(
                            HTTPStatus.OK,
                            "text/markdown; charset=utf-8",
                            md,
                            extra_headers={
                                "Content-Disposition": f'attachment; filename="{case_id}_report.md"',
                            },
                        )
                        return
                    if action == "report.html":
                        html_bytes = _render_case_8d_html(case_data).encode("utf-8")
                        self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", html_bytes)
                        return
                    if action is None:
                        self._send_json(HTTPStatus.OK, case_data)
                        return
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                return
            except CatalogError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except Exception:
                try:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "internal_error"})
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    return

        def do_DELETE(self):
            path = unquote(urlsplit(self.path).path)
            if not self._authorized():
                self._drain_request_body()
                self._send_auth_error(path)
                return
            try:
                file_match = _CASE_FILE_PATH_RE.fullmatch(path)
                if file_match and file_match.group(3) is None:
                    case_id, file_id = file_match.group(1), file_match.group(2)
                    case_data = state.workspace.open_or_create(case_id)
                    self._send_json(HTTPStatus.OK, state.workspace.remove_attachment(case_data, file_id))
                    return
                case_match = _CASE_PATH_RE.fullmatch(path)
                if case_match and case_match.group(2) is None:
                    self._send_json(HTTPStatus.OK, state.workspace.delete_case(case_match.group(1)))
                    return
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                return
            except CatalogError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except Exception:
                try:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "internal_error"})
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    return

        def do_POST(self):
            path = unquote(urlsplit(self.path).path)
            if not self._authorized():
                self._drain_request_body()
                self._send_auth_error(path)
                return
            try:
                is_upload = bool(
                    (_CASE_PATH_RE.fullmatch(path) and path.endswith("/files"))
                    or path in ("/api/delta/import", "/api/lance/import", "/api/vision/analyze", "/v1/chat/completions")
                )
                body = self._read_json(
                    max_bytes=MAX_UPLOAD_BODY_BYTES if is_upload else MAX_REQUEST_BODY_BYTES
                )
                if path == "/v1/chat/completions":
                    parsed = openai_gateway.parse_chat_completion_request(body)
                    if not parsed["stream"]:
                        content, reasoning, citations = openai_gateway.run_completion(state, parsed)
                        resp_obj = openai_gateway.build_non_streaming_response(
                            completion_id="chatcmpl-" + secrets.token_hex(10),
                            model=parsed["model"],
                            content=content,
                            reasoning_content=reasoning,
                            citations=citations,
                        )
                        self._send_json(HTTPStatus.OK, resp_obj)
                        return
                    self.close_connection = True
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-cache, no-store")
                    self.send_header("X-Accel-Buffering", "no")
                    self.send_header("Connection", "close")
                    for hk, hv in self._external_cors_headers().items():
                        self.send_header(hk, hv)
                    self.end_headers()
                    try:
                        for sse_chunk in openai_gateway.iter_streaming_chunks(state, parsed):
                            self.wfile.write(sse_chunk.encode("utf-8"))
                            self.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError, OSError):
                        pass
                    return
                if path == "/api/profile":
                    saved = _save_profile(state.profile_path, body)
                    self._send_json(HTTPStatus.OK, saved)
                    return
                if path == "/api/profile/test":
                    probe = runtime_config.probe_llm_connection(
                        state.profile_path,
                        overrides=body,
                    )
                    self._send_json(HTTPStatus.OK, probe)
                    return
                if path == "/api/profile/models":
                    models_res = runtime_config.fetch_available_models(
                        state.profile_path,
                        overrides=body,
                    )
                    self._send_json(HTTPStatus.OK, models_res)
                    return
                if path == "/api/desktop-shortcut":
                    receipt = create_desktop_shortcut()
                    self._send_json(HTTPStatus.OK, receipt)
                    return
                if path == "/api/shutdown":
                    state.tunnel.stop()
                    self._send_json(HTTPStatus.OK, {"status": "shutting_down"})
                    threading.Timer(0.15, self.server.shutdown).start()
                    return
                if path == "/api/heartbeat":
                    state.client_seen = True
                    state.last_heartbeat = time.monotonic()
                    state.client_left_at = None
                    self._send_json(HTTPStatus.OK, {"status": "ok", "keep_alive": state.keep_alive})
                    return
                if path == "/api/client-leave":
                    state.client_seen = True
                    state.client_left_at = time.monotonic()
                    self._send_json(HTTPStatus.OK, {"status": "noted", "keep_alive": state.keep_alive})
                    return
                if path == "/api/keep-alive":
                    state.keep_alive = bool(body.get("keep_alive", True))
                    if state.keep_alive:
                        state.client_left_at = None
                    self._send_json(HTTPStatus.OK, {"status": "ok", "keep_alive": state.keep_alive})
                    return
                if path == "/api/mobile-tunnel/start":
                    if not self._is_direct_local():
                        self._send_json(HTTPStatus.FORBIDDEN, {"error": "mobile_config_loopback_only"})
                        return
                    if not state.api_token:
                        state.api_token = _load_or_create_lan_token(state.token_path)
                    state.keep_alive = True
                    bound_port = self.server.server_address[1]
                    req_provider = str(body.get("provider") or "auto")
                    state.tunnel.start(bound_port, provider=req_provider)
                    self._send_json(HTTPStatus.OK, {
                        "status": "started",
                        "plain_token": state.api_token,
                        "tunnel": state.tunnel.status(api_token=state.api_token, include_secret=True),
                    })
                    return
                if path == "/api/mobile-tunnel/stop":
                    if not self._is_direct_local():
                        self._send_json(HTTPStatus.FORBIDDEN, {"error": "mobile_config_loopback_only"})
                        return
                    state.tunnel.stop()
                    self._send_json(HTTPStatus.OK, {
                        "status": "stopped",
                        "tunnel": state.tunnel.status(api_token=state.api_token, include_secret=True),
                    })
                    return
                if path == "/api/mobile-config":
                    if not self._is_direct_local():
                        self._send_json(HTTPStatus.FORBIDDEN, {"error": "mobile_config_loopback_only"})
                        return
                    saved = _save_mobile_config(
                        body,
                        config_path=state.mobile_config_path,
                        token_path=state.token_path,
                    )
                    bound_host, bound_port = self.server.server_address[:2]
                    cur_lan = bound_host not in LOOPBACK_HOSTS
                    new_lan = bool(saved["lan_enabled"])
                    new_port = int(saved["port"])
                    new_token = saved.get("token")
                    needs_rebind = (new_lan != cur_lan) or (new_port != bound_port)

                    if not needs_rebind and new_token:
                        state.api_token = new_token

                    restarting = False
                    if needs_rebind and state.supports_rebind:
                        state.rebind_request = {
                            "host": "0.0.0.0" if new_lan else DEFAULT_HOST,
                            "port": new_port,
                            "api_token": new_token if new_lan else None,
                            "keep_alive": True if new_lan else state.keep_alive,
                        }
                        restarting = True
                        threading.Timer(0.2, self.server.shutdown).start()

                    ips = _detect_local_ipv4_addresses()
                    lan_urls = [f"http://{ip}:{new_port}/" for ip in ips]
                    pairing_urls = (
                        [f"{u}#token={new_token}" for u in lan_urls]
                        if (new_lan and new_token)
                        else lan_urls
                    )
                    self._send_json(HTTPStatus.OK, {
                        "status": "ok",
                        "lan_enabled": new_lan,
                        "port": new_port,
                        "token": new_token if new_lan else None,
                        "token_hint": saved.get("token_hint"),
                        "restarting": restarting,
                        "port_changed": new_port != bound_port,
                        "new_url": f"http://127.0.0.1:{new_port}/",
                        "pairing_urls": pairing_urls,
                    })
                    return
                if path == "/api/vision/analyze":
                    from urllib.request import Request as UrlReq
                    raw_b64 = str(body.get("image_base64") or "").strip()
                    mime = str(body.get("mime_type") or "image/jpeg").strip()
                    prompt_hint = str(body.get("prompt") or "").strip()
                    if not raw_b64 or not mime.startswith("image/"):
                        raise CatalogError("invalid_vision_image")
                    prof_env = runtime_config.load_effective_env(state.profile_path)
                    base_url = (prof_env.get("PCB_LLM_BASE_URL") or "").strip().rstrip("/")
                    model_id = (prof_env.get("PCB_LLM_MODEL") or "").strip()
                    api_key = (prof_env.get("PCB_PROFILE_API_KEY") or prof_env.get(prof_env.get("PCB_LLM_API_KEY_ENV") or "") or "").strip()
                    if not base_url or not model_id:
                        raise CatalogError("vision_requires_configured_model")
                    endpoint = base_url if base_url.endswith("/chat/completions") else (base_url + "/chat/completions")
                    sys_prompt = (
                        "你是 PCB 压合工艺与失效分析视觉助手。请客观描述上传图片中可见的板面缺陷或金相切片形态"
                        "（如白斑、起泡、分层、织纹显露、空洞、孔壁分离 ICD、粉红圈、层偏、或压机曲线读数），"
                        "用简明中文要点输出：1) 可见现象特征；2) 疑似关联压合机理；3) 建议现场进一步核实项。"
                        "严禁编造看不清的数值，明确标注仅作视觉初筛参考。"
                    )
                    user_text = prompt_hint or "请识别这张 PCB 现场/切片图片中的关键外观特征或参数读数，以便结合知识库继续排查："
                    req_payload = {
                        "model": model_id,
                        "temperature": 0.2,
                        "max_tokens": 600,
                        "messages": [
                            {"role": "system", "content": sys_prompt},
                            {
                                "role": "user",
                                "content": [
                                    {"type": "text", "text": user_text},
                                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{raw_b64}"}},
                                ],
                            },
                        ],
                    }
                    hdrs = {"Content-Type": "application/json", "Accept": "application/json"}
                    if api_key:
                        hdrs["Authorization"] = f"Bearer {api_key}"
                    vreq = UrlReq(endpoint, data=json.dumps(req_payload, ensure_ascii=False).encode("utf-8"), headers=hdrs, method="POST")
                    try:
                        with urlopen(vreq, timeout=45) as vresp:
                            vdata = json.loads(vresp.read().decode("utf-8"))
                        vtext = str(((vdata.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
                    except Exception as exc:
                        raise CatalogError(f"vision_model_error:{str(exc)[:140]}") from exc
                    if not vtext:
                        raise CatalogError("vision_empty_response")
                    self._send_json(HTTPStatus.OK, {"status": "ok", "model": model_id, "analysis": vtext})
                    return
                if path.startswith("/api/lance/docs/") and path.endswith("/delete"):
                    import pcb_assistant.catalog.lance_store as lance_store
                    doc_id = path[len("/api/lance/docs/") : -len("/delete")].strip("/")
                    receipt = lance_store.lance_delete_delta_doc(state.catalog_directory, doc_id)
                    self._send_json(HTTPStatus.OK, receipt)
                    return
                if path in ("/api/delta/import", "/api/lance/import"):
                    import pcb_assistant.catalog.lance_store as lance_store
                    filename = str(body.get("filename") or "").strip()
                    raw_b64 = body.get("content_base64")
                    if not filename or not isinstance(raw_b64, str) or not raw_b64.strip():
                        raise CatalogError("invalid_delta_payload")
                    try:
                        raw_bytes = base64.b64decode(raw_b64, validate=True)
                    except (ValueError, TypeError) as exc:
                        raise CatalogError("invalid_delta_base64") from exc
                    receipt = lance_store.lance_ingest_bytes(
                        state.catalog_directory,
                        filename=filename,
                        raw_bytes=raw_bytes,
                        title=body.get("title"),
                        doc_type=str(body.get("doc_type") or "KNOWLEDGE"),
                    )
                    self._send_json(HTTPStatus.OK, receipt)
                    return
                if path in ("/api/vectors/build", "/api/lance/build"):
                    import pcb_assistant.catalog.lance_store as lance_store
                    backend = str(body.get("backend") or "auto")
                    limit = body.get("limit")
                    receipt = lance_store.build_lance_index(
                        state.catalog_directory,
                        backend=backend,
                        max_docs=int(limit) if isinstance(limit, int) and limit > 0 else None,
                    )
                    self._send_json(HTTPStatus.OK, receipt)
                    return
                if path == "/api/feedback":
                    turn_payload = body.get("turn")
                    text = str(body.get("text") or "").strip()
                    kind = str(body.get("kind") or "other").strip()
                    citation_ids = body.get("citation_ids")
                    receipt = pilot_feedback.record_feedback(
                        turn_payload,
                        text,
                        kind=kind,
                        citation_ids=citation_ids,
                        root=state.feedback_root,
                    )
                    self._send_json(HTTPStatus.OK, receipt)
                    return
                if path == "/api/cases":
                    case_id = body.get("case_id", "")
                    title = str(body.get("title") or "")
                    data = state.workspace.open_or_create(case_id, title=title)
                    turns = body.get("turns")
                    history = body.get("history")
                    if isinstance(turns, list) and turns and not data.get("turns"):
                        data["turns"] = [t for t in turns if isinstance(t, dict)][:50]
                        if isinstance(history, list):
                            data["history"] = [h for h in history if isinstance(h, dict)][-16:]
                        if data.get("title") == data.get("case_id"):
                            first_q = str(data["turns"][0].get("question") or "").strip()
                            if first_q:
                                data["title"] = first_q[:60]
                        state.workspace.save(data)
                    self._send_json(HTTPStatus.OK, data)
                    return
                if path == "/api/answer":
                    question, mode, active_case, history, filters = self._parse_answer_inputs(body)
                    recalled = workbench.recall_private_experience(
                        question,
                        cases_dir=state.cases_dir,
                        feedback_root=state.feedback_root,
                        exclude_case_id=active_case.get("case_id") if active_case else None,
                    )
                    started = time.monotonic()
                    with state.env_lock:
                        env, _ = workbench.load_local_agent_env(state.profile_path)
                        outcome = workbench._ask_once(
                            question,
                            history,
                            mode=mode,
                            catalog_directory=state.catalog_directory,
                            env=env,
                            filters=filters,
                        )
                    elapsed_ms = int((time.monotonic() - started) * 1000)
                    if active_case is not None:
                        state.workspace.append_turn(active_case, question, outcome)
                    self._send_json(
                        HTTPStatus.OK,
                        _build_answer_response(outcome, elapsed_ms, recalled_experience=recalled),
                    )
                    return
                if path == "/api/answer/stream":
                    question, mode, active_case, history, filters = self._parse_answer_inputs(body)
                    self.close_connection = True
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-cache, no-store")
                    self.send_header("X-Accel-Buffering", "no")
                    self.send_header("Connection", "close")
                    self.end_headers()

                    ev_queue: queue.Queue[tuple[str, dict] | None] = queue.Queue()

                    def _emit_step(ev: dict):
                        ev_queue.put(("step", ev))

                    def _worker():
                        started = time.monotonic()
                        try:
                            recalled = workbench.recall_private_experience(
                                question,
                                cases_dir=state.cases_dir,
                                feedback_root=state.feedback_root,
                                exclude_case_id=active_case.get("case_id") if active_case else None,
                            )
                            if recalled:
                                _emit_step({
                                    "type": "step",
                                    "stage": "experience_recall",
                                    "message": f"命中 {len(recalled)} 条本机已验证历史经验参考…",
                                })
                            with state.env_lock:
                                env, _ = workbench.load_local_agent_env(state.profile_path)
                                outcome = workbench._ask_once(
                                    question,
                                    history,
                                    mode=mode,
                                    catalog_directory=state.catalog_directory,
                                    env=env,
                                    filters=filters,
                                    on_event=_emit_step,
                                )
                            elapsed_ms = int((time.monotonic() - started) * 1000)
                            if active_case is not None:
                                state.workspace.append_turn(active_case, question, outcome)
                            ev_queue.put((
                                "done",
                                _build_answer_response(outcome, elapsed_ms, recalled_experience=recalled),
                            ))
                        except CatalogError as exc:
                            ev_queue.put(("error", {"error": str(exc)}))
                        except Exception:
                            ev_queue.put(("error", {"error": "internal_error"}))
                        finally:
                            ev_queue.put(None)

                    threading.Thread(target=_worker, daemon=True).start()
                    while True:
                        item = ev_queue.get()
                        if item is None:
                            break
                        event_name, payload = item
                        chunk = f"event: {event_name}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
                        try:
                            self.wfile.write(chunk.encode("utf-8"))
                            self.wfile.flush()
                        except OSError:
                            break
                    return
                if path == "/mcp":
                    with state.env_lock:
                        env, _ = workbench.load_local_agent_env(state.profile_path)
                        saved_env = {k: os.environ.get(k) for k in env}
                        try:
                            for k, v in env.items():
                                os.environ[k] = v
                            with phase6_mcp._catalog_context(state.catalog_directory), \
                                    phase6_mcp._toolset_context(state.toolset):
                                try:
                                    response = phase6_mcp.dispatch(body)
                                except phase6_mcp.RpcError as exc:
                                    response = phase6_mcp._rpc_error(body.get("id"), exc)
                        finally:
                            for k, old in saved_env.items():
                                if old is None:
                                    os.environ.pop(k, None)
                                else:
                                    os.environ[k] = old
                    if response is None:
                        self._send_bytes(HTTPStatus.ACCEPTED, "application/json; charset=utf-8", b"{}")
                    else:
                        self._send_json(HTTPStatus.OK, response)
                    return

                file_match = _CASE_FILE_PATH_RE.fullmatch(path)
                if file_match and file_match.group(3) == "delete":
                    case_id, file_id = file_match.group(1), file_match.group(2)
                    case_data = state.workspace.open_or_create(case_id)
                    self._send_json(HTTPStatus.OK, state.workspace.remove_attachment(case_data, file_id))
                    return

                match = _CASE_PATH_RE.fullmatch(path)
                if match:
                    case_id, action = match.group(1), match.group(2)
                    if action == "delete":
                        self._send_json(HTTPStatus.OK, state.workspace.delete_case(case_id))
                        return
                    case_data = state.workspace.open_or_create(case_id)
                    if action == "notes":
                        entry = state.workspace.append_note(case_data, body.get("text", ""))
                        self._send_json(HTTPStatus.OK, entry)
                        return
                    if action == "clear":
                        case_data["history"] = []
                        state.workspace.save(case_data)
                        self._send_json(HTTPStatus.OK, {"status": "cleared", "case_id": case_id})
                        return
                    if action == "rename":
                        updated = state.workspace.rename_case(case_id, str(body.get("title") or ""))
                        self._send_json(HTTPStatus.OK, updated)
                        return
                    if action == "rca":
                        if body.get("auto_draft"):
                            rca = state.workspace.auto_draft_rca(case_data)
                        else:
                            rca = state.workspace.update_rca(case_data, body)
                        self._send_json(HTTPStatus.OK, rca)
                        return
                    if action == "files":
                        filename = str(body.get("filename") or "").strip()
                        raw_b64 = body.get("content_base64")
                        if not filename or not isinstance(raw_b64, str) or not raw_b64.strip():
                            raise CatalogError("invalid_attachment_payload")
                        try:
                            raw_bytes = base64.b64decode(raw_b64, validate=True)
                        except (ValueError, TypeError) as exc:
                            raise CatalogError("invalid_attachment_base64") from exc
                        entry = state.workspace.attach_file(case_data, filename, raw_bytes)
                        self._send_json(HTTPStatus.OK, entry)
                        return
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                return
            except CatalogError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except Exception:
                try:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "internal_error"})
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    return

    server = ThreadingHTTPServer((clean_host, int(port)), Handler)
    server.workbench_state = state  # type: ignore[attr-defined]
    return server


def main(argv=None) -> int:
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    parser = argparse.ArgumentParser(
        description="PCB 压合本机 Web 工作台 + JSON API + MCP Streamable HTTP 服务",
    )
    parser.add_argument("--catalog", type=Path, default=None)
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--cases-dir", type=Path, default=workbench.DEFAULT_CASES_DIR)
    parser.add_argument("--agent-config", type=Path, default=workbench.DEFAULT_PROFILE_PATH)
    parser.add_argument("--profile", default=None, help="启动时切换激活的命名模型渠道")
    parser.add_argument("--toolset", choices=("single", "agent"), default="agent")
    parser.add_argument("--api-token", default=None, help="非本机地址监听时必须提供 Bearer Token")
    parser.add_argument("--lan", action="store_true", help="开启车间局域网手机安全接入（自动绑定 0.0.0.0 + 自动生成口令 + 后台常驻）")
    parser.add_argument("--open", action="store_true", dest="open_browser", help="启动后打开浏览器")
    parser.add_argument("--desktop", action="store_true", help="使用独立无地址栏桌面应用窗口打开")
    parser.add_argument("--auto-exit-on-close", action="store_true", help="关闭全部工作台窗口后自动优雅退出后台服务")
    parser.add_argument("--keep-alive", action="store_true", help="关闭窗口后保持后台常驻（供 MCP / Dify 持续调用）")
    parser.add_argument("--restart", action="store_true", help="若同端口已有工作台运行则先安全停止再重启")
    parser.add_argument("--create-shortcut", action="store_true", help="在 Windows 桌面创建无黑框快捷方式后退出")
    parser.add_argument("--reuse-running", action="store_true", help="若同端口已有本工作台运行则直接打开并退出")
    parser.add_argument("--auto-port", action="store_true", help="若首选端口被其他程序占用则自动顺延空闲端口")
    args = parser.parse_args(argv)

    if args.create_shortcut:
        try:
            receipt = create_desktop_shortcut()
            print(json.dumps(receipt, ensure_ascii=False, indent=2))
            return 0
        except CatalogError as exc:
            print(f"创建桌面快捷方式失败：{exc}", file=sys.stderr)
            return 2

    env, _ = runtime_config.load_runtime_env(
        args.agent_config,
        profile_name=args.profile,
        include_default_dotenv=(args.agent_config == workbench.DEFAULT_PROFILE_PATH),
    )
    catalog_dir = args.catalog
    if catalog_dir is None:
        env_cat = env.get("PCB_CATALOG", "").strip()
        catalog_dir = Path(env_cat) if env_cat else DEFAULT_CATALOG
    mobile_cfg = _load_mobile_config()
    host = (args.host or env.get("PCB_WEB_HOST") or DEFAULT_HOST).strip()
    api_token = args.api_token
    keep_alive_flag = args.keep_alive
    effective_lan = bool(args.lan or (args.host is None and not env.get("PCB_WEB_HOST") and mobile_cfg.get("lan_enabled")))
    if effective_lan:
        host = "0.0.0.0"
        keep_alive_flag = True
        if not (api_token or os.environ.get("PCB_WEB_API_TOKEN", "").strip()):
            api_token = _load_or_create_lan_token()
    if args.port is not None:
        preferred_port = int(args.port)
    elif env.get("PCB_WEB_PORT"):
        try:
            preferred_port = int(env.get("PCB_WEB_PORT") or DEFAULT_PORT)
        except ValueError:
            preferred_port = DEFAULT_PORT
    else:
        preferred_port = int(mobile_cfg.get("port") or DEFAULT_PORT)

    if args.profile:
        try:
            runtime_config.save_profile_settings(
                args.agent_config,
                {"action": "activate", "profile_name": args.profile},
            )
        except CatalogError:
            pass

    if args.restart and preferred_port > 0 and _probe_existing_workbench(host, preferred_port, api_token=api_token):
        _stop_existing_workbench(host, preferred_port, api_token=api_token)

    should_open = args.open_browser or args.desktop
    if (
        args.reuse_running
        and not args.restart
        and preferred_port > 0
        and _probe_existing_workbench(host, preferred_port, api_token=api_token)
    ):
        open_host = "127.0.0.1" if host in ("0.0.0.0", "::", "") else host
        url = f"http://{open_host}:{preferred_port}/"
        open_url = f"{url}#token={api_token}" if api_token else url
        print(f"检测到 PCB 压合排查工作台已在运行：{url}")
        if should_open:
            open_workbench_window(open_url, desktop_mode=args.desktop)
        return 0

    auto_exit = bool(args.auto_exit_on_close and not keep_alive_flag)

    def _bind_server(bind_host: str, bind_port: int, bind_token: str | None, bind_auto_exit: bool, allow_auto_port: bool):
        candidates = (
            [bind_port, *range(bind_port + 1, bind_port + 11)]
            if (allow_auto_port and bind_port > 0)
            else [bind_port]
        )
        last_exc: Exception | None = None
        for candidate_port in candidates:
            try:
                return create_server(
                    host=bind_host,
                    port=candidate_port,
                    catalog_directory=catalog_dir,
                    cases_dir=args.cases_dir,
                    profile_path=args.agent_config,
                    toolset=args.toolset,
                    api_token=bind_token,
                    auto_exit_on_close=bind_auto_exit,
                    supports_rebind=True,
                )
            except OSError as exc:
                last_exc = exc
        raise last_exc or RuntimeError("port_bind_failed")

    try:
        phase6_mcp._check_catalog(catalog_dir)
        server = _bind_server(host, preferred_port, api_token, auto_exit, args.auto_port)
    except Exception as exc:
        msg = f"启动失败：{exc}"
        print(msg, file=sys.stderr)
        _show_startup_error(msg)
        return 2

    runtime_file = ROOT / ".private" / "workbench_runtime.json"

    def _write_runtime_info(srv: ThreadingHTTPServer, cur_auto_exit: bool) -> tuple[str, str]:
        actual_host, actual_port = srv.server_address[:2]
        open_host = "127.0.0.1" if actual_host in ("0.0.0.0", "::", "") else actual_host
        base_url = f"http://{open_host}:{actual_port}/"
        st_tok = srv.workbench_state.api_token  # type: ignore[attr-defined]
        open_url = f"{base_url}#token={st_tok}" if st_tok else base_url
        try:
            runtime_file.parent.mkdir(parents=True, exist_ok=True)
            runtime_file.write_text(
                json.dumps({
                    "pid": os.getpid(),
                    "url": base_url,
                    "bound_host": actual_host,
                    "port": actual_port,
                    "toolset": args.toolset,
                    "auto_exit_on_close": cur_auto_exit,
                    "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                }, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        except OSError:
            pass
        return base_url, open_url

    url, open_url = _write_runtime_info(server, auto_exit)
    print(f"PCB 压合排查工作台已启动：{url}")
    print(f"MCP Streamable HTTP 端点：{url}mcp (toolset={args.toolset})")
    print("按 Ctrl+C 或关闭工作台窗口即可停止服务。")
    if should_open:
        threading.Timer(0.4, lambda: open_workbench_window(open_url, desktop_mode=args.desktop)).start()

    def _warmup_caches():
        try:
            import jieba
            jieba.initialize()
        except Exception:
            pass
        try:
            import pcb_assistant.catalog.embeddings as catalog_embeddings
            import pcb_assistant.catalog.lance_store as lance_store
            import pcb_assistant.catalog.reranker as catalog_reranker
            if lance_store.lance_path(catalog_dir).is_dir():
                lance_store.lance_status(catalog_dir)
            if catalog_embeddings.onnx_model_available():
                catalog_embeddings.get_onnx_encoder()
            if catalog_reranker.reranker_model_available():
                catalog_reranker.get_onnx_reranker()
        except Exception:
            pass
        try:
            import pcb_assistant.catalog.vectors as catalog_vectors
            sp = catalog_vectors.sidecar_path(catalog_dir)
            if sp.is_file():
                catalog_vectors._load_sidecar_matrix(sp)
        except Exception:
            pass

    threading.Thread(target=_warmup_caches, daemon=True).start()

    try:
        with readonly_connection_pool():
            while True:
                stop_watchdog = threading.Event()
                st = server.workbench_state  # type: ignore[attr-defined]
                if st.auto_exit_on_close:
                    def _idle_watchdog(cur_srv=server, cur_st=st, stop_ev=stop_watchdog):
                        while not stop_ev.wait(2.0):
                            if cur_st.keep_alive or not cur_st.client_seen:
                                continue
                            now = time.monotonic()
                            if (
                                (cur_st.client_left_at is not None and now - cur_st.client_left_at >= 6.0)
                                or (now - cur_st.last_heartbeat >= cur_st.idle_grace_seconds)
                            ):
                                cur_srv.shutdown()
                                return

                    threading.Thread(target=_idle_watchdog, daemon=True).start()
                try:
                    server.serve_forever()
                finally:
                    stop_watchdog.set()
                    rebind_req = st.rebind_request
                    server.server_close()

                if not rebind_req:
                    break
                next_host = str(rebind_req.get("host") or DEFAULT_HOST)
                next_port = int(rebind_req.get("port") or preferred_port)
                next_token = rebind_req.get("api_token")
                next_keep_alive = bool(rebind_req.get("keep_alive", True))
                next_auto_exit = bool(args.auto_exit_on_close and not next_keep_alive)
                try:
                    server = _bind_server(next_host, next_port, next_token, next_auto_exit, False)
                except OSError as exc:
                    print(f"切换监听地址失败（{next_host}:{next_port}）：{exc}，正在回退原监听…", file=sys.stderr)
                    server = _bind_server(host, preferred_port, api_token, auto_exit, True)
                host, preferred_port, api_token, auto_exit = next_host, next_port, next_token, next_auto_exit
                url, _ = _write_runtime_info(server, auto_exit)
                print(f"工作台监听已热切换：{url} (host={host})")
    except KeyboardInterrupt:
        print("\n服务已停止。")
    finally:
        try:
            if runtime_file.is_file():
                info = json.loads(runtime_file.read_text(encoding="utf-8"))
                if info.get("pid") == os.getpid():
                    runtime_file.unlink()
        except (OSError, ValueError):
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

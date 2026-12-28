"""Self-contained offline HTML/CSS/JS template for PCB Workbench 2.0 (UX refined)."""
from __future__ import annotations

WORKBENCH_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
<meta name="theme-color" content="#2563eb" />
<meta name="apple-mobile-web-app-capable" content="yes" />
<meta name="apple-mobile-web-app-status-bar-style" content="default" />
<meta name="apple-mobile-web-app-title" content="压合助手" />
<link rel="manifest" href="/manifest.webmanifest" />
<link rel="icon" href="/icon.svg" type="image/svg+xml" />
<title>PCB 压合排查工作台</title>
<style>
  :root {
    --bg: #ffffff;
    --sidebar-bg: #f8fafc;
    --panel: #ffffff;
    --panel-alt: #f8fafc;
    --panel-2: #f1f5f9;
    --border: #e2e8f0;
    --border-subtle: #eef2f6;
    --border-strong: #cbd5e1;
    --text: #0f172a;
    --text-secondary: #334155;
    --muted: #64748b;
    --muted-light: #94a3b8;
    --accent: #2563eb;
    --accent-soft: #eff6ff;
    --accent-hover: #1d4ed8;
    --ok: #15803d;
    --ok-bg: #ecfdf5;
    --warn: #b45309;
    --warn-bg: #fffbeb;
    --danger: #dc2626;
    --danger-bg: #fef2f2;
    --shadow-xs: 0 1px 2px rgba(15, 23, 42, .03);
    --shadow-sm: 0 2px 8px rgba(15, 23, 42, .04);
    --shadow-md: 0 8px 28px rgba(15, 23, 42, .07);
    --shadow-pop: 0 12px 32px rgba(15, 23, 42, .12);
  }
  * { box-sizing: border-box; }
  ::-webkit-scrollbar { width: 5px; height: 5px; }
  ::-webkit-scrollbar-track { background: transparent; }
  ::-webkit-scrollbar-thumb { background: rgba(148, 163, 184, .35); border-radius: 99px; }
  ::-webkit-scrollbar-thumb:hover { background: rgba(100, 116, 139, .55); }
  html, body {
    margin: 0; padding: 0; height: 100%;
    font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
    background: var(--bg); color: var(--text); font-size: 14px; line-height: 1.6;
    -webkit-font-smoothing: antialiased;
  }
  svg.ico { width: 15px; height: 15px; stroke: currentColor; stroke-width: 1.8; fill: none; stroke-linecap: round; stroke-linejoin: round; flex-shrink: 0; }
  svg.ico-lg { width: 20px; height: 20px; }

  .app {
    display: grid;
    grid-template-columns: 252px 1fr 388px;
    height: 100vh;
    overflow: hidden;
    transition: grid-template-columns .22s cubic-bezier(.16, 1, .3, 1);
  }
  .app.inspector-collapsed {
    grid-template-columns: 252px 1fr 0px;
  }
  .sidebar {
    background: var(--sidebar-bg);
    border-right: 1px solid var(--border);
    display: flex; flex-direction: column;
    overflow: hidden;
    position: relative;
  }
  .inspector {
    background: var(--sidebar-bg);
    border-left: 1px solid var(--border);
    display: flex; flex-direction: column;
    overflow: hidden;
  }
  .app.inspector-collapsed .inspector { border-left: none; }

  /* Sidebar Brand & Actions */
  .brand {
    padding: 16px 16px 12px 16px;
  }
  .brand-row {
    display: flex; align-items: center; gap: 9px;
  }
  .brand-logo {
    width: 28px; height: 28px; border-radius: 8px;
    background: linear-gradient(135deg, #2563eb 0%, #1e40af 100%);
    color: #fff; display: inline-flex; align-items: center; justify-content: center;
    box-shadow: 0 2px 6px rgba(37, 99, 235, .25); flex-shrink: 0;
  }
  .brand h1 {
    margin: 0; font-size: 14.5px; font-weight: 700; color: var(--text); letter-spacing: -0.01em;
  }
  .brand .sub {
    margin-top: 6px; font-size: 11.5px; color: var(--muted);
    display: flex; align-items: center; gap: 6px;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .status-dot {
    width: 6px; height: 6px; border-radius: 50%; background: #10b981; flex-shrink: 0;
  }
  .side-actions {
    padding: 0 12px 10px 12px; display: flex; flex-direction: column; gap: 8px;
  }
  .new-case-btn {
    width: 100%; justify-content: flex-start; padding: 8px 12px; font-weight: 600;
    background: var(--panel); border: 1px solid var(--border); border-radius: 9px;
    color: var(--text); box-shadow: var(--shadow-xs); gap: 8px;
  }
  .new-case-btn:hover { border-color: #93c5fd; background: #fff; color: var(--accent); }
  .side-search-wrap {
    position: relative; display: flex; align-items: center;
  }
  .side-search-wrap svg {
    position: absolute; left: 9px; color: var(--muted-light); pointer-events: none; width: 13.5px; height: 13.5px;
  }
  .side-search {
    width: 100%; padding: 6px 28px 6px 28px; border: 1px solid transparent; border-radius: 8px;
    font-size: 12px; background: rgba(226, 232, 240, .55); color: var(--text);
    outline: none; transition: all .15s;
  }
  .side-search::placeholder { color: var(--muted-light); }
  .side-search:focus { border-color: var(--border-strong); background: var(--panel); box-shadow: var(--shadow-xs); }
  .side-refresh-btn {
    position: absolute; right: 4px; border: none; background: transparent; color: var(--muted-light);
    cursor: pointer; padding: 3px; border-radius: 5px; display: inline-flex; align-items: center;
  }
  .side-refresh-btn:hover { color: var(--text); background: rgba(148, 163, 184, .16); }

  /* Buttons */
  .btn {
    border: 1px solid var(--border); background: var(--panel); color: var(--text-secondary);
    padding: 6px 11px; border-radius: 8px; cursor: pointer; font-size: 12.5px; font-weight: 500;
    transition: background .15s, border-color .15s, color .15s, box-shadow .15s;
    display: inline-flex; align-items: center; justify-content: center; gap: 5px;
    line-height: 1.2; white-space: nowrap; flex-shrink: 0;
  }
  .btn:hover { background: var(--panel-alt); border-color: var(--border-strong); color: var(--text); }
  .btn.ghost {
    border-color: transparent; background: transparent; box-shadow: none; color: var(--muted);
  }
  .btn.ghost:hover { background: var(--panel-2); color: var(--text); border-color: transparent; }
  .btn.primary {
    background: var(--accent); color: #fff; border-color: var(--accent); font-weight: 600;
    box-shadow: 0 1px 2px rgba(37, 99, 235, .18);
  }
  .btn.primary:hover { background: var(--accent-hover); border-color: var(--accent-hover); color: #fff; }
  .btn.danger { color: var(--danger); border-color: #fecaca; background: #fff; }
  .btn.danger:hover { background: var(--danger-bg); }
  .btn.sm { padding: 5px 9px; font-size: 12px; border-radius: 7px; }
  .btn:disabled { opacity: 0.45; cursor: not-allowed; }

  /* Case List */
  .case-list { flex: 1; overflow-y: auto; padding: 4px 10px 10px 10px; }
  .case-section-label {
    font-size: 11px; font-weight: 600; color: var(--muted-light);
    padding: 10px 8px 4px 8px; letter-spacing: 0.02em;
  }
  .case-item {
    padding: 8px 10px; border-radius: 8px; cursor: pointer; margin-bottom: 2px;
    border: 1px solid transparent; position: relative; transition: background .12s;
  }
  .case-item:hover { background: rgba(226, 232, 240, .55); }
  .case-item.active {
    background: var(--panel); border-color: var(--border);
    box-shadow: var(--shadow-xs);
  }
  .case-item .cid {
    font-weight: 600; font-size: 12.5px; color: var(--text);
    display: flex; justify-content: space-between; align-items: center; gap: 6px;
  }
  .case-item.active .cid { color: var(--accent); }
  .case-item .ctitle {
    font-size: 11.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-top: 1px;
  }
  .case-del-btn {
    opacity: 0; border: none; background: transparent; color: var(--muted-light); cursor: pointer;
    font-size: 13px; line-height: 1; padding: 2px 5px; border-radius: 5px; transition: opacity .12s;
  }
  .case-item:hover .case-del-btn, .case-item.active .case-del-btn { opacity: 1; }
  @media (hover: none) { .case-del-btn { opacity: 0.85; } }
  .case-del-btn:hover, .case-del-btn.arm { color: var(--danger); background: var(--danger-bg); opacity: 1; font-weight: 700; }

  /* Minimalist Sidebar Footer & Popover Menu */
  .side-footer {
    padding: 10px 12px; border-top: 1px solid var(--border);
    display: flex; align-items: center; gap: 6px; background: var(--sidebar-bg);
    position: relative;
  }
  .side-model-btn {
    flex: 1; min-width: 0; display: flex; align-items: center; gap: 7px;
    padding: 7px 10px; border-radius: 8px; border: 1px solid transparent;
    background: transparent; cursor: pointer; text-align: left; color: var(--text-secondary);
    font-size: 12px; font-weight: 500; transition: background .15s;
  }
  .side-model-btn:hover { background: rgba(226, 232, 240, .65); color: var(--text); }
  .side-model-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; }
  .icon-btn {
    width: 32px; height: 32px; padding: 0; border-radius: 8px; border: 1px solid transparent;
    background: transparent; color: var(--muted); cursor: pointer;
    display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
    transition: background .15s, color .15s;
  }
  .icon-btn:hover { background: rgba(226, 232, 240, .65); color: var(--text); }
  .more-popover {
    position: absolute; left: 10px; right: 10px; bottom: 54px; z-index: 45;
    background: var(--panel); border: 1px solid var(--border); border-radius: 11px;
    box-shadow: var(--shadow-pop); padding: 6px; display: none; flex-direction: column; gap: 2px;
  }
  .more-popover.open { display: flex; animation: fadeIn .14s ease; }
  .menu-item {
    border: none; background: transparent; width: 100%; padding: 7px 10px; border-radius: 7px;
    font-size: 12.5px; color: var(--text-secondary); cursor: pointer;
    display: flex; align-items: center; gap: 8px; text-align: left; font-family: inherit;
  }
  .menu-item:hover { background: var(--panel-alt); color: var(--text); }
  .menu-item.danger { color: var(--danger); }
  .menu-item.danger:hover { background: var(--danger-bg); }
  .menu-divider { height: 1px; background: var(--border-subtle); margin: 4px 2px; }

  /* Main Workspace & Topbar */
  .main { display: flex; flex-direction: column; overflow: hidden; background: var(--bg); min-width: 0; }
  .topbar {
    background: rgba(255, 255, 255, .94); backdrop-filter: blur(8px);
    border-bottom: 1px solid var(--border-subtle);
    height: 52px; padding: 0 16px; position: relative; z-index: 25;
    display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-shrink: 0;
  }
  .topbar-left {
    display: flex; align-items: center; gap: 8px; flex: 1; min-width: 0; overflow: hidden;
  }
  .topbar-right {
    display: flex; align-items: center; gap: 6px; flex-shrink: 0; position: relative;
  }
  .topbar-sep { color: var(--border-strong); font-size: 15px; user-select: none; flex-shrink: 0; }
  .topbar-title-input {
    flex: 1; min-width: 60px; width: 0; max-width: 300px;
    font-weight: 600; font-size: 13.5px; border: 1px solid transparent; background: transparent;
    padding: 4px 8px; border-radius: 6px; color: var(--text);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    transition: background .15s, border-color .15s;
  }
  .topbar-title-input:not([readonly]):hover { background: var(--panel-alt); border-color: var(--border); }
  .topbar-title-input:focus { border-color: var(--accent); background: var(--panel); outline: none; }
  .top-popover {
    position: absolute; right: 0; top: 40px; min-width: 176px; z-index: 45;
    background: var(--panel); border: 1px solid var(--border); border-radius: 11px;
    box-shadow: var(--shadow-pop); padding: 5px; display: none; flex-direction: column; gap: 2px;
  }
  .top-popover.open { display: flex; animation: fadeIn .14s ease; }

  .badge {
    display: inline-flex; align-items: center; gap: 4px;
    padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 500;
    background: var(--panel-2); color: var(--muted); border: 1px solid transparent;
    white-space: nowrap; flex-shrink: 0;
  }
  .badge.ok { background: var(--ok-bg); color: var(--ok); border-color: #bbf7d0; }
  .badge.warn { background: var(--warn-bg); color: var(--warn); border-color: #fde68a; }
  .badge.danger { background: var(--danger-bg); color: var(--danger); border-color: #fecaca; }

  .seg {
    display: inline-flex; background: var(--panel-2);
    border-radius: 8px; padding: 2.5px; gap: 2px; flex-shrink: 0; white-space: nowrap;
  }
  .seg button {
    border: none; background: transparent; padding: 4px 10px; border-radius: 6px;
    cursor: pointer; font-size: 12px; color: var(--muted); font-weight: 600;
    display: inline-flex; align-items: center; gap: 5px; transition: all .14s;
    white-space: nowrap; flex-shrink: 0;
  }
  .seg button:hover { color: var(--text); }
  .seg button.active {
    background: var(--panel); color: var(--text); box-shadow: 0 1px 2px rgba(15, 23, 42, .08);
  }
  .kbd-hint {
    font-size: 10px; font-weight: 500; color: var(--muted-light);
    background: rgba(148, 163, 184, .16); padding: 0 4px; border-radius: 4px;
  }

  /* Chat & Direct Search Areas */
  .chat-scroll, .search-pane { flex: 1; overflow-y: auto; padding: 24px 28px 16px 28px; }
  .search-pane { display: none; background: var(--bg); }
  .search-bar {
    max-width: 780px; margin: 0 auto 18px auto; display: flex; gap: 8px; flex-wrap: wrap;
    background: var(--panel); padding: 8px; border-radius: 12px;
    border: 1px solid var(--border-strong); box-shadow: var(--shadow-sm);
  }
  .search-bar input {
    flex: 1; min-width: 220px; padding: 8px 12px; border: none; border-radius: 8px;
    font-size: 13.5px; outline: none; background: transparent;
  }
  .search-bar select {
    padding: 7px 10px; border: 1px solid var(--border); border-radius: 8px;
    font-size: 12.5px; background: var(--panel-alt); color: var(--text-secondary); outline: none;
  }
  .search-results { max-width: 780px; margin: 0 auto; }
  .search-hit {
    background: var(--panel); border: 1px solid var(--border); border-radius: 11px;
    padding: 13px 16px; margin-bottom: 10px; transition: border-color .15s, box-shadow .15s;
  }
  .search-hit:hover { border-color: #93c5fd; box-shadow: var(--shadow-xs); }

  /* Centered Empty Hero */
  .empty-state {
    max-width: 680px; margin: 7vh auto 24px auto; text-align: center; padding: 0 12px;
  }
  .hero-icon {
    width: 44px; height: 44px; border-radius: 12px; margin: 0 auto 14px auto;
    background: var(--accent-soft); color: var(--accent); border: 1px solid #dbeafe;
    display: flex; align-items: center; justify-content: center;
  }
  .empty-state h2 {
    margin: 0 0 6px 0; font-size: 20px; font-weight: 700; letter-spacing: -0.02em; color: var(--text);
  }
  .empty-state p { margin: 0 0 24px 0; color: var(--muted); font-size: 13.5px; }
  .sample-grid {
    display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; text-align: left;
  }
  .sample-chip {
    background: var(--panel); border: 1px solid var(--border); border-radius: 11px;
    padding: 12px 14px; cursor: pointer; color: var(--text); text-align: left;
    transition: border-color .15s, background .15s, box-shadow .15s;
    display: flex; flex-direction: column; gap: 4px;
  }
  .sample-chip:hover {
    border-color: #93c5fd; background: #fafcff; box-shadow: var(--shadow-sm);
  }
  .sample-tag { font-size: 11px; font-weight: 600; color: var(--accent); }
  .sample-text { font-size: 12.5px; color: var(--text-secondary); line-height: 1.45; }

  .quick-chip {
    background: var(--panel); border: 1px solid var(--border); border-radius: 999px;
    padding: 4px 11px; cursor: pointer; font-size: 12px; color: var(--text-secondary);
    transition: all .14s;
  }
  .quick-chip:hover { border-color: var(--accent); background: var(--accent-soft); color: var(--accent); }

  /* Editorial Chat Messages */
  .msg { max-width: 780px; margin: 0 auto 22px auto; display: flex; flex-direction: column; }
  .msg.user { align-items: flex-end; }
  .msg.assistant { align-items: flex-start; }
  .bubble { max-width: 100%; word-break: break-word; }
  .msg.user .bubble {
    background: var(--panel-2); color: var(--text);
    padding: 10px 16px; border-radius: 18px 18px 4px 18px;
    max-width: 78%; white-space: pre-wrap; font-size: 14px;
  }
  .msg.assistant .bubble {
    background: transparent; width: 100%; padding: 2px 4px;
  }
  .ans-header {
    display: flex; align-items: center; gap: 7px; margin-bottom: 6px;
    font-size: 12px; font-weight: 600; color: var(--text-secondary);
  }
  .ans-avatar {
    width: 22px; height: 22px; border-radius: 6px; background: var(--accent-soft);
    color: var(--accent); display: inline-flex; align-items: center; justify-content: center;
    border: 1px solid #dbeafe;
  }
  .md { font-size: 14px; line-height: 1.7; color: var(--text); }
  .md h2 {
    margin: 14px 0 8px 0; font-size: 15px; font-weight: 700;
    color: var(--text); letter-spacing: -0.01em;
  }
  .md h3 {
    margin: 12px 0 6px 0; font-size: 13.5px; font-weight: 600; color: var(--text-secondary);
  }
  .md h2:first-child, .md h3:first-child { margin-top: 0; }
  .md p { margin: 7px 0; }
  .md ul, .md ol { margin: 7px 0; padding-left: 20px; }
  .md li { margin: 5px 0; }
  .md blockquote {
    margin: 10px 0 6px 0; padding: 8px 12px; border-left: 3px solid #cbd5e1;
    background: var(--panel-alt); border-radius: 0 8px 8px 0; font-size: 12.5px; color: var(--muted);
  }
  .cite-pill {
    display: inline-flex; align-items: center; justify-content: center;
    min-width: 20px; padding: 0 5px; height: 18px; margin: 0 2px; border-radius: 5px;
    background: var(--accent-soft); color: var(--accent); border: 1px solid #dbeafe;
    font-weight: 600; font-size: 11px; cursor: pointer; vertical-align: baseline;
    transition: all .14s;
  }
  .cite-pill:hover { background: var(--accent); color: #fff; border-color: var(--accent); }

  /* Quiet Message Footer */
  .meta-bar {
    margin-top: 10px; padding-top: 6px;
    font-size: 12px; color: var(--muted-light);
    display: flex; flex-wrap: wrap; gap: 8px; align-items: center; justify-content: space-between;
  }
  .meta-info { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; font-size: 11.5px; color: var(--muted); }
  .meta-actions {
    display: flex; gap: 2px; opacity: 0.65; transition: opacity .15s;
  }
  .msg.assistant:hover .meta-actions { opacity: 1; }
  .ghost-act {
    border: none; background: transparent; color: var(--muted); cursor: pointer;
    padding: 3px 8px; border-radius: 6px; font-size: 11.5px; display: inline-flex; align-items: center; gap: 4px;
  }
  .ghost-act:hover { background: var(--panel-2); color: var(--text); }

  .trace-box {
    margin-top: 8px; background: var(--panel-alt); border: 1px solid var(--border);
    border-radius: 8px; padding: 8px 10px; font-size: 11.5px; color: var(--text-secondary);
    font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
  }
  .live-steps { margin-top: 8px; display: flex; flex-direction: column; gap: 4px; font-size: 12.5px; color: var(--muted); }
  .live-step { display: flex; align-items: center; gap: 7px; }
  .live-step .dot { width: 6px; height: 6px; border-radius: 50%; background: var(--accent); display: inline-block; }

  /* Unified Floating Composer Card */
  .composer {
    background: linear-gradient(180deg, rgba(255,255,255,0) 0%, #ffffff 24%);
    padding: 6px 24px 16px 24px; flex-shrink: 0;
  }
  .composer-wrap { max-width: 780px; margin: 0 auto; }
  .shop-chips {
    display: flex; gap: 6px; overflow-x: auto; padding-bottom: 8px; scrollbar-width: none;
  }
  .shop-chips::-webkit-scrollbar { display: none; }
  .shop-chip {
    flex-shrink: 0; border: 1px solid var(--border); background: var(--panel);
    color: var(--muted); border-radius: 999px; padding: 3px 10px; font-size: 11.5px;
    cursor: pointer; transition: all .14s;
  }
  .shop-chip:hover { border-color: #93c5fd; color: var(--accent); background: var(--accent-soft); }

  .composer-card {
    background: var(--panel); border: 1px solid var(--border-strong); border-radius: 15px;
    box-shadow: var(--shadow-sm); padding: 8px 10px 8px 12px;
    transition: border-color .16s, box-shadow .16s;
  }
  .composer-card:focus-within {
    border-color: var(--accent);
    box-shadow: 0 4px 20px rgba(37, 99, 235, .09), 0 0 0 3px rgba(37, 99, 235, .08);
  }
  .composer-card textarea {
    width: 100%; resize: none; min-height: 40px; max-height: 168px; padding: 4px 2px;
    border: none; background: transparent; font-family: inherit; font-size: 14px;
    color: var(--text); outline: none; overflow-y: auto; line-height: 1.55;
  }
  .composer-card textarea::placeholder { color: var(--muted-light); }
  .composer-toolbar {
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    margin-top: 4px; padding-top: 4px;
  }
  .composer-tools-left { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; min-width: 0; }
  .tool-divider { width: 1px; height: 16px; background: var(--border); margin: 0 3px; }
  .send-pill {
    height: 32px; padding: 0 13px; border-radius: 9px; font-size: 12.5px;
  }

  /* Right Inspector */
  .insp-header {
    display: flex; align-items: center; justify-content: space-between;
    border-bottom: 1px solid var(--border); background: var(--sidebar-bg);
    padding: 0 8px 0 4px; height: 52px; flex-shrink: 0;
  }
  .tabs { display: flex; align-items: center; gap: 2px; flex: 1; min-width: 0; }
  .tabs button {
    padding: 6px 8px; border: none; background: transparent; cursor: pointer;
    font-size: 12px; font-weight: 500; color: var(--muted); border-radius: 7px;
    white-space: nowrap; transition: all .14s;
  }
  .tabs button:hover { color: var(--text); background: rgba(226, 232, 240, .5); }
  .tabs button.active {
    color: var(--text); font-weight: 600; background: var(--panel);
    box-shadow: var(--shadow-xs);
  }
  .tab-count {
    font-size: 10.5px; color: var(--muted); background: var(--panel-2);
    padding: 0 5px; border-radius: 99px; margin-left: 2px;
  }
  .tabs button.active .tab-count { background: var(--accent-soft); color: var(--accent); }

  .insp-body { flex: 1; overflow-y: auto; padding: 14px; }
  .sop-section {
    border: 1px solid var(--border); border-radius: 11px; padding: 12px;
    margin-bottom: 11px; background: var(--panel); box-shadow: var(--shadow-xs);
  }
  .sop-section h4 {
    margin: 0 0 8px 0; font-size: 12.5px; font-weight: 600; color: var(--text);
    display: flex; justify-content: space-between; align-items: center;
  }
  .fact-grid { display: flex; flex-wrap: wrap; gap: 5px; }
  .hyp-row {
    background: var(--panel-alt); border: 1px solid var(--border-subtle);
    border-radius: 8px; padding: 8px 10px; margin-bottom: 7px;
  }
  .hyp-bar-bg { height: 4px; background: #e2e8f0; border-radius: 99px; margin-top: 6px; overflow: hidden; }
  .hyp-bar-fill { height: 100%; background: var(--accent); border-radius: 99px; }
  .hyp-row.damped { opacity: 0.76; border-style: dashed; }
  .hyp-row.damped .hyp-bar-fill { background: var(--warn); }

  .cite-card {
    border: 1px solid var(--border); border-radius: 10px; padding: 11px 12px;
    margin-bottom: 9px; background: var(--panel); box-shadow: var(--shadow-xs);
    transition: border-color .15s, background .15s;
  }
  .cite-card.highlight { border-color: var(--accent); background: #f8fbff; box-shadow: 0 0 0 2px rgba(37,99,235,.12); }
  .cite-card .chead {
    font-size: 12px; font-weight: 600; color: var(--text);
    display: flex; justify-content: space-between; align-items: flex-start; gap: 8px;
  }
  .cite-num-badge {
    display: inline-flex; align-items: center; justify-content: center;
    background: var(--accent-soft); color: var(--accent); border-radius: 5px;
    padding: 0 6px; height: 18px; font-size: 11px; font-weight: 700; margin-right: 5px; flex-shrink: 0;
  }
  .cite-card .ctext { font-size: 12.5px; white-space: pre-wrap; color: var(--text-secondary); line-height: 1.6; }
  .reader-box {
    background: var(--panel-alt); border: 1px solid var(--border); border-radius: 8px;
    padding: 11px; font-size: 12.5px; white-space: pre-wrap; max-height: 380px; overflow-y: auto;
    color: var(--text-secondary); line-height: 1.65;
  }
  .note-form { display: flex; gap: 6px; margin-bottom: 10px; }
  .note-form input {
    flex: 1; padding: 7px 10px; border: 1px solid var(--border); border-radius: 8px;
    font-size: 12.5px; background: var(--panel); outline: none;
  }
  .note-form input:focus { border-color: var(--accent); }
  .note-item {
    padding: 9px 11px; border: 1px solid var(--border); border-radius: 9px; margin-bottom: 7px;
    background: var(--panel); font-size: 12.5px;
  }
  .note-item .ts { font-size: 11px; color: var(--muted-light); margin-bottom: 2px; }

  .qr-card {
    display: flex; gap: 14px; align-items: center; flex-wrap: wrap;
    background: linear-gradient(135deg, #f8fafc 0%, #eff6ff 100%);
    border: 1px solid #bfdbfe; border-radius: 12px; padding: 14px; margin-top: 8px;
  }
  .qr-box {
    background: #fff; padding: 8px; border-radius: 10px; border: 1px solid var(--border);
    box-shadow: var(--shadow-xs); line-height: 0; flex-shrink: 0;
  }
  .net-pills { display: flex; gap: 6px; flex-wrap: wrap; margin: 8px 0 4px 0; }
  .net-pill {
    border: 1px solid var(--border); background: var(--panel); color: var(--muted);
    border-radius: 999px; padding: 4px 10px; font-size: 11.5px; font-weight: 600; cursor: pointer;
  }
  .net-pill.active { background: var(--accent); color: #fff; border-color: var(--accent); }

  /* Modals */
  .modal-mask {
    position: fixed; inset: 0; background: rgba(15, 23, 42, 0.42); backdrop-filter: blur(3px);
    display: none; align-items: center; justify-content: center; z-index: 50;
  }
  .modal-mask.open { display: flex; }
  .modal {
    background: var(--panel); border-radius: 15px; width: 580px; max-width: 94vw;
    max-height: 90vh; overflow-y: auto; padding: 22px 24px;
    box-shadow: 0 24px 60px rgba(15,23,42,.20); border: 1px solid var(--border);
  }
  .modal h3 { margin: 0 0 12px 0; font-size: 16px; font-weight: 700; letter-spacing: -0.01em; }
  .field { margin-bottom: 12px; }
  .field label { display: block; font-size: 12px; font-weight: 600; color: var(--text-secondary); margin-bottom: 5px; }
  .field input[type="text"], .field input[type="password"], .field input[type="number"], .field select, .field textarea {
    width: 100%; padding: 8px 11px; border: 1px solid var(--border); border-radius: 8px;
    font-size: 13px; font-family: inherit; outline: none; transition: border-color .15s;
  }
  .field input:focus, .field select:focus, .field textarea:focus { border-color: var(--accent); }
  .key-masked { -webkit-text-security: disc; text-security: disc; }
  .field.row { display: flex; align-items: center; gap: 8px; }
  .field.row label { margin: 0; color: var(--text); font-weight: 500; }
  .modal-foot { display: flex; justify-content: flex-end; gap: 8px; margin-top: 16px; }
  .hint { font-size: 12px; color: var(--muted); margin-top: 4px; line-height: 1.5; }
  .spinner {
    display: inline-block; width: 13px; height: 13px; border: 2px solid #cbd5e1;
    border-top-color: var(--accent); border-radius: 50%; animation: spin .7s linear infinite;
    vertical-align: middle; margin-right: 6px;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
  .drop-overlay {
    position: fixed; inset: 0; background: rgba(37, 99, 235, 0.10); backdrop-filter: blur(2px);
    display: none; align-items: center; justify-content: center; z-index: 80; pointer-events: none;
  }
  .drop-overlay.active { display: flex; }
  .drop-box {
    background: var(--panel); border: 2px dashed var(--accent); border-radius: 16px;
    padding: 36px 52px; text-align: center; box-shadow: var(--shadow-pop);
  }
  .toast-wrap {
    position: fixed; right: 20px; bottom: 20px; z-index: 90;
    display: flex; flex-direction: column; gap: 8px; pointer-events: none;
  }
  .toast {
    background: #0f172a; color: #fff; padding: 9px 14px; border-radius: 9px;
    font-size: 12.5px; box-shadow: 0 8px 24px rgba(0,0,0,.18); max-width: 360px;
    animation: fadeIn .16s ease;
  }
  .toast.ok { background: #15803d; }
  .toast.error { background: #dc2626; }
  @keyframes fadeIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }

  .mobile-nav {
    display: none;
    position: fixed; left: 0; right: 0; bottom: 0; z-index: 40;
    background: rgba(255,255,255,.96); backdrop-filter: blur(8px); border-top: 1px solid var(--border);
    padding: 5px 6px calc(5px + env(safe-area-inset-bottom, 0px)) 6px;
    grid-template-columns: repeat(4, 1fr); gap: 4px;
  }
  .mobile-nav button {
    border: none; background: transparent; color: var(--muted);
    font-size: 11px; font-weight: 600; padding: 6px 4px; border-radius: 8px;
    display: flex; flex-direction: column; align-items: center; gap: 3px; cursor: pointer;
  }
  .mobile-nav button.active { color: var(--accent); background: var(--accent-soft); }

  @media (max-width: 1120px) and (min-width: 901px) {
    .app { grid-template-columns: 232px 1fr 340px; }
    .app.inspector-collapsed { grid-template-columns: 232px 1fr 0px; }
  }
  @media (max-width: 900px) {
    .app { display: block; height: calc(100vh - 58px - env(safe-area-inset-bottom, 0px)); }
    .sidebar, .main, .inspector { display: none; height: 100%; width: 100%; border: none; }
    .app[data-mobile-pane="chat"] .main { display: flex; }
    .app[data-mobile-pane="search"] .main { display: flex; }
    .app[data-mobile-pane="inspector"] .inspector { display: flex; }
    .app[data-mobile-pane="cases"] .sidebar { display: flex; }
    .mobile-nav { display: grid; }
    .topbar { padding: 0 12px; height: 48px; }
    .chat-scroll, .search-pane { padding: 14px 12px; }
    .composer { padding: 6px 10px 10px 10px; }
    .composer-card textarea, .search-bar input { font-size: 16px; }
    .icon-btn { width: 38px; height: 38px; }
    .sample-grid { grid-template-columns: 1fr; }
    #toggleInspectorBtn { display: none; }
    #openCalcBtn span { display: none; }
  }
</style>
</head>
<body>
<div class="drop-overlay" id="dropOverlay">
  <div class="drop-box">
    <div style="color:var(--accent);margin-bottom:8px;">
      <svg class="ico ico-lg" style="width:32px;height:32px;" viewBox="0 0 24 24"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
    </div>
    <div style="font-size:15.5px;font-weight:700;color:var(--text);">松开鼠标，解析并挂载到当前专案</div>
    <div class="hint" style="margin-top:5px;">支持 Excel 叠构表 (.xlsx/.xls)、PDF 规格书、Word、CSV 与现场照片</div>
  </div>
</div>
<div class="toast-wrap" id="toastWrap"></div>

<div class="app inspector-collapsed" id="appRoot" data-mobile-pane="chat">
  <aside class="sidebar">
    <div class="brand">
      <div class="brand-row">
        <span class="brand-logo">
          <svg class="ico" viewBox="0 0 24 24"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/></svg>
        </span>
        <h1>PCB 压合排查工作台</h1>
      </div>
      <div class="sub"><span class="status-dot"></span><span id="catalogInfo">正在连接本机服务…</span></div>
    </div>

    <div class="side-actions">
      <button class="btn new-case-btn" id="newCaseBtn">
        <svg class="ico" viewBox="0 0 24 24"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
        <span>新建排查专案</span>
      </button>
      <div class="side-search-wrap">
        <svg class="ico" viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
        <input type="text" class="side-search" id="caseFilterInput" placeholder="筛选专案…" />
        <button type="button" class="side-refresh-btn" id="refreshCasesBtn" title="刷新列表">
          <svg class="ico" style="width:13px;height:13px;" viewBox="0 0 24 24"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
        </button>
      </div>
    </div>

    <div class="case-list" id="caseList"></div>

    <!-- Clean Popover Menu for Low-Frequency System Operations -->
    <div class="more-popover" id="sideMoreMenu">
      <button type="button" class="menu-item" id="openDoctorBtn">
        <svg class="ico" viewBox="0 0 24 24"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>
        <span>运行自检与索引管理</span>
      </button>
      <button type="button" class="menu-item" id="openMcpInfoBtn">
        <svg class="ico" viewBox="0 0 24 24"><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/></svg>
        <span>MCP 客户端接入配置</span>
      </button>
      <button type="button" class="menu-item" id="createShortcutBtn">
        <svg class="ico" viewBox="0 0 24 24"><rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>
        <span>生成桌面快捷图标</span>
      </button>
      <div class="menu-divider"></div>
      <label class="menu-item" style="cursor:pointer;" title="勾选后关闭窗口仍保持本机 HTTP / MCP 端点在线">
        <input type="checkbox" id="keepAliveChk" style="margin:0;" />
        <span>关窗后保持后台常驻</span>
      </label>
      <div class="menu-divider"></div>
      <button type="button" class="menu-item danger" id="shutdownBtn">
        <svg class="ico" viewBox="0 0 24 24"><path d="M18.36 6.64a9 9 0 1 1-12.73 0"/><line x1="12" y1="2" x2="12" y2="12"/></svg>
        <span>停止本机后台服务</span>
      </button>
    </div>

    <div class="side-footer">
      <button type="button" class="side-model-btn" id="openSettingsBtn" title="配置模型网关与脱敏策略">
        <span class="status-dot" id="sideModelDot"></span>
        <span class="side-model-name" id="sideModelLabel">模型网关配置</span>
      </button>
      <button type="button" class="icon-btn" id="openMobileBtn" title="车间手机 / 平板扫码接入">
        <svg class="ico" viewBox="0 0 24 24"><rect x="5" y="2" width="14" height="20" rx="2"/><line x1="12" y1="18" x2="12.01" y2="18"/></svg>
      </button>
      <button type="button" class="icon-btn" id="moreMenuBtn" title="更多系统工具与服务管理">
        <svg class="ico" viewBox="0 0 24 24"><circle cx="12" cy="12" r="1.5"/><circle cx="19" cy="12" r="1.5"/><circle cx="5" cy="12" r="1.5"/></svg>
      </button>
    </div>
  </aside>

  <main class="main">
    <header class="topbar">
      <div class="topbar-left">
        <div class="seg" role="group" aria-label="工作台视图">
          <button id="viewChatBtn" class="active">
            <svg class="ico" style="width:13.5px;height:13.5px;" viewBox="0 0 24 24"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
            <span>排查</span>
          </button>
          <button id="viewSearchBtn" title="毫秒级知识库直查（快捷键 Ctrl+K）">
            <svg class="ico" style="width:13.5px;height:13.5px;" viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
            <span>直查</span>
          </button>
        </div>
        <span class="topbar-sep">/</span>
        <input type="text" class="topbar-title-input" id="activeCaseTitleInput" value="当前临时对话" readonly title="选中专案后点击此处可直接改名" />
      </div>
      <div class="topbar-right">
        <button class="btn sm ghost" id="openCalcBtn" title="压后介质厚估算、叠构对称性检查与同板材参数直查">
          <svg class="ico" viewBox="0 0 24 24"><rect x="4" y="2" width="16" height="20" rx="2"/><line x1="8" y1="6" x2="16" y2="6"/><line x1="8" y1="11" x2="10" y2="11"/><line x1="14" y1="11" x2="16" y2="11"/><line x1="8" y1="16" x2="10" y2="16"/><line x1="14" y1="16" x2="16" y2="16"/></svg>
          <span>计算</span>
        </button>
        <button class="btn sm primary" id="promoteCaseBtn" style="display:none;" title="把当前临时对话保存为正式排查专案">存为专案</button>
        <button class="btn sm" id="print8dBtn" style="display:none;" title="打开 A4 打印级 8D 异常排查报告">
          <svg class="ico" style="width:14px;height:14px;" viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
          <span>8D 报告</span>
        </button>
        <button class="btn sm ghost" id="toggleInspectorBtn" title="展开/收起右侧排查看板与引用原文">
          <svg class="ico" viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="2"/><line x1="15" y1="3" x2="15" y2="21"/></svg>
          <span>看板</span>
        </button>
        <button type="button" class="icon-btn" id="topMoreBtn" style="display:none;" title="导出与会话操作">
          <svg class="ico" viewBox="0 0 24 24"><circle cx="12" cy="12" r="1.5"/><circle cx="19" cy="12" r="1.5"/><circle cx="5" cy="12" r="1.5"/></svg>
        </button>
        <div class="top-popover" id="topMoreMenu">
          <button type="button" class="menu-item" id="exportReportBtn" style="display:none;">
            <svg class="ico" viewBox="0 0 24 24"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
            <span>导出 Markdown 记录</span>
          </button>
          <button type="button" class="menu-item" id="clearHistoryBtn" style="display:none;">
            <svg class="ico" viewBox="0 0 24 24"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/></svg>
            <span>清空多轮记忆上下文</span>
          </button>
        </div>
      </div>
    </header>

    <section class="chat-scroll" id="chatScroll"></section>

    <section class="search-pane" id="searchPane">
      <form class="search-bar" id="searchForm">
        <input type="text" id="searchInput" placeholder="输入关键词毫秒级直查 7.8 万篇本地邮件、案例、叠构表、附件（Ctrl+K 切换）…" />
        <select id="searchDocType">
          <option value="">全部类型</option>
          <option value="CASE">CASE 案例</option>
          <option value="MAIL">MAIL 邮件</option>
          <option value="ATTACHMENT">ATTACHMENT 附件</option>
          <option value="KNOWLEDGE">KNOWLEDGE 知识单元</option>
          <option value="PUBLIC">PUBLIC 公开参考</option>
        </select>
        <button class="btn primary" type="submit">检索</button>
      </form>
      <div class="search-results" id="searchResults">
        <div class="hint" style="text-align:center; padding:36px;">不经过大模型，毫秒级直查本机只读 Catalog；点击任意结果可在右侧阅读完整原文与关联附件。</div>
      </div>
    </section>

    <footer class="composer" id="composerBar">
      <div class="composer-wrap">
        <div class="shop-chips" id="shopChips">
          <button type="button" class="shop-chip" data-insert="压合后板边出现白斑，">+ 板边白斑</button>
          <button type="button" class="shop-chip" data-insert="压合后出现分层起泡，">+ 分层起泡</button>
          <button type="button" class="shop-chip" data-insert="真空曲线正常，">+ 真空正常</button>
          <button type="button" class="shop-chip" data-insert="局部缺胶流胶异常，">+ 缺胶/流胶</button>
          <button type="button" class="shop-chip" data-insert="板件翘曲超标，">+ 翘曲变形</button>
          <button type="button" class="shop-chip" data-insert="怎么排查？">+ 怎么排查？</button>
        </div>
        <div class="composer-card">
          <div id="caseFilesBar" style="margin:0 0 6px 0;padding-bottom:6px;border-bottom:1px solid var(--border-subtle);display:none;flex-wrap:wrap;gap:6px;align-items:center;"></div>
          <textarea id="questionInput" rows="1" placeholder="描述压合异常现象、工艺参数，或直接拖入叠构表 / PDF 规格书…"></textarea>
          <div class="composer-toolbar">
            <div class="composer-tools-left">
              <input type="file" id="caseFileInput" style="display:none;" accept=".xlsx,.xlsm,.xls,.pdf,.docx,.pptx,.csv,.txt,.md,.png,.jpg,.jpeg" />
              <input type="file" id="cameraSnapInput" style="display:none;" accept="image/*" capture="environment" />
              <input type="file" id="visionFileInput" style="display:none;" accept="image/*" capture="environment" />
              <button type="button" class="icon-btn" id="uploadFileBtn" title="上传或拖拽 Excel 叠构表 / PDF 规格书 / 截图（本机离线解析）">
                <svg class="ico" viewBox="0 0 24 24"><path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"/></svg>
              </button>
              <button type="button" class="icon-btn" id="cameraSnapBtn" title="现场拍照离线 OCR（原图不出本机，适合拍压机屏 / 叠构单）">
                <svg class="ico" viewBox="0 0 24 24"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>
              </button>
              <button type="button" class="icon-btn" id="visionSnapBtn" title="可选 AI 视觉识图（适合无文字的金相切片 / 板面缺陷图，建议先裁剪遮挡厂标料号）">
                <svg class="ico" viewBox="0 0 24 24"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
              </button>
              <button type="button" class="icon-btn" id="voiceInputBtn" title="车间语音提问（点击开始/停止普通话语音转文字）">
                <svg class="ico" viewBox="0 0 24 24"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/><line x1="8" y1="23" x2="16" y2="23"/></svg>
              </button>
              <span class="tool-divider"></span>
              <div class="seg" id="chatModeControls" role="group" aria-label="引擎模式">
                <button type="button" id="modeAgentBtn" class="active">脱敏推理</button>
                <button type="button" id="modeLocalBtn">纯本地</button>
              </div>
              <span class="badge" id="profileBadge" style="cursor:pointer;" title="点击配置或切换模型网关">检测中…</span>
            </div>
            <button type="button" class="btn primary send-pill" id="sendBtn">
              <span>发送</span>
              <svg class="ico" style="width:13.5px;height:13.5px;" viewBox="0 0 24 24"><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>
            </button>
          </div>
        </div>
      </div>
    </footer>
  </main>

  <aside class="inspector">
    <div class="insp-header">
      <div class="tabs">
        <button class="active" id="tabSop">看板</button>
        <button id="tabCitations">引用<span class="tab-count" id="citeCount">0</span></button>
        <button id="tabReader">原文</button>
        <button id="tabRca">D4 根因</button>
        <button id="tabNotes">备注<span class="tab-count" id="noteCount">0</span></button>
      </div>
      <button type="button" class="icon-btn" id="closeInspectorBtn" title="收起侧栏">
        <svg class="ico" viewBox="0 0 24 24"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
      </button>
    </div>
    <div class="insp-body" id="inspectorBody"></div>
  </aside>
</div>

<!-- Mobile Bottom Navigation -->
<nav class="mobile-nav" id="mobileNav">
  <button type="button" class="active" data-mpane="chat">
    <svg class="ico" viewBox="0 0 24 24"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
    <span>排查</span>
  </button>
  <button type="button" data-mpane="inspector">
    <svg class="ico" viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="2"/><line x1="9" y1="9" x2="15" y2="9"/><line x1="9" y1="13" x2="15" y2="13"/></svg>
    <span>看板/依据</span>
  </button>
  <button type="button" data-mpane="search">
    <svg class="ico" viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
    <span>直查</span>
  </button>
  <button type="button" data-mpane="cases">
    <svg class="ico" viewBox="0 0 24 24"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>
    <span>专案</span>
  </button>
</nav>

<!-- Lamination & Stackup Calculator Modal -->
<div class="modal-mask" id="calcModal">
  <div class="modal" style="width:660px;">
    <h3>🧮 PCB 压合工艺计算与叠构对比工具</h3>
    <div class="seg" style="margin:8px 0 12px 0;" role="group">
      <button type="button" id="calcTabPress" class="active">压后介质厚 &amp; 填胶估算</button>
      <button type="button" id="calcTabSym">叠构对称性 / 翘曲检查</button>
      <button type="button" id="calcTabMat">库内同板材参数直查</button>
    </div>

    <div id="calcPanePress">
      <div style="display:flex; gap:10px; flex-wrap:wrap;">
        <div class="field" style="flex:1; min-width:190px;">
          <label>PP 型号预设（可自动填充厚度与 RC%）</label>
          <select id="calcPpPreset">
            <option value="106|50|72">106（标称 ~50μm · RC 72%）</option>
            <option value="1080|76|65" selected>1080（标称 ~76μm · RC 65%）</option>
            <option value="1080H|82|70">1080 High-RC（标称 ~82μm · RC 70%）</option>
            <option value="3313|102|58">3313（标称 ~102μm · RC 58%）</option>
            <option value="2116|118|54">2116（标称 ~118μm · RC 54%）</option>
            <option value="7628|185|47">7628（标称 ~185μm · RC 47%）</option>
            <option value="custom">自定义规格…</option>
          </select>
        </div>
        <div class="field" style="width:86px;">
          <label>PP 张数</label>
          <input type="number" id="calcPpCount" min="1" max="8" value="2" />
        </div>
        <div class="field" style="width:110px;">
          <label>单张标称(μm)</label>
          <input type="number" id="calcPpThick" min="20" max="400" value="76" />
        </div>
        <div class="field" style="width:92px;">
          <label>RC (%)</label>
          <input type="number" id="calcPpRc" min="35" max="85" value="65" />
        </div>
      </div>
      <div style="display:flex; gap:10px; flex-wrap:wrap;">
        <div class="field" style="flex:1; min-width:130px;">
          <label>上邻内层铜厚 (oz)</label>
          <input type="number" id="calcTopCuOz" step="0.5" min="0" max="6" value="1" />
        </div>
        <div class="field" style="flex:1; min-width:130px;">
          <label>上邻残铜率 (%)</label>
          <input type="number" id="calcTopRc" min="0" max="100" value="55" />
        </div>
        <div class="field" style="flex:1; min-width:130px;">
          <label>下邻内层铜厚 (oz)</label>
          <input type="number" id="calcBotCuOz" step="0.5" min="0" max="6" value="1" />
        </div>
        <div class="field" style="flex:1; min-width:130px;">
          <label>下邻残铜率 (%)</label>
          <input type="number" id="calcBotRc" min="0" max="100" value="65" />
        </div>
      </div>
      <div id="calcPressResult" class="note-item" style="margin-top:6px;"></div>
    </div>

    <div id="calcPaneSym" style="display:none;">
      <div style="display:flex; gap:6px; flex-wrap:wrap; margin-bottom:8px;">
        <button type="button" class="btn sm sym-preset" data-cu="1,1,1,1" data-dk="100,1200,100">4层对称模板</button>
        <button type="button" class="btn sm sym-preset" data-cu="1,0.5,1,1,0.5,1" data-dk="76,400,152,400,76">6层对称模板</button>
        <button type="button" class="btn sm sym-preset" data-cu="1,1,0.5,1,1,0.5,1,1" data-dk="76,200,118,200,118,200,76">8层对称模板</button>
        <button type="button" class="btn sm sym-preset" data-cu="1,1,0.5,1,2,0.5,1,1" data-dk="76,200,118,200,150,200,76">8层不对称示例</button>
      </div>
      <div class="field">
        <label>各层铜厚（从 Top 到 Bottom，逗号分隔，单位 oz）</label>
        <input type="text" id="calcSymCu" value="1, 1, 0.5, 1, 1, 0.5, 1, 1" />
      </div>
      <div class="field">
        <label>各介质层厚度（Core/PP，从顶到底，逗号分隔，单位 μm）</label>
        <input type="text" id="calcSymDk" value="76, 200, 118, 200, 118, 200, 76" />
      </div>
      <div id="calcSymResult" class="note-item" style="margin-top:6px;"></div>
    </div>

    <div id="calcPaneMat" style="display:none;">
      <div style="display:flex; gap:8px; margin-bottom:10px;">
        <input type="text" id="calcMatInput" placeholder="输入板材或型号，例如：IT-180A、S1000-2M、M6、TU-872…" style="flex:1;padding:7px 10px;border:1px solid var(--border);border-radius:8px;font-size:13px;" />
        <button type="button" class="btn primary" id="calcMatSearchBtn">检索历史参数</button>
      </div>
      <div id="calcMatResults" class="hint">输入板材名称，直接从本机只读 Catalog 检索历史压合温度、压力、升温速率与叠构案例。</div>
    </div>

    <div class="hint" style="margin-top:8px;">工程说明：公式估算仅作压合排查与叠构预评估参考（1 oz ≈ 35 μm），量产工艺参数请以板材规格书（TDS）及切片实测为准。</div>
    <div class="modal-foot" style="justify-content:space-between;">
      <div style="display:flex; gap:6px;">
        <button class="btn sm" type="button" id="calcToNoteBtn">📝 写入当前病例备注</button>
        <button class="btn sm" type="button" id="calcToChatBtn">💬 带入对话追问</button>
      </div>
      <button class="btn primary" type="button" id="closeCalcBtn">关闭</button>
    </div>
  </div>
</div>

<!-- Mobile Pairing & Config Modal -->
<div class="modal-mask" id="mobileModal">
  <div class="modal" style="width:650px;">
    <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:12px;flex-wrap:wrap;">
      <h3 style="margin:0;">手机端连接中心</h3>
      <div class="seg" role="group">
        <button type="button" id="mobTabTunnel" class="active">固定链接 / 穿透（推荐）</button>
        <button type="button" id="mobTabLan">局域网 / 端口</button>
      </div>
    </div>

    <!-- Tab 1: RemoDeck-style Fixed URL (cpolar/CF Named/FRP) + Tailscale Funnel + Quick Tunnel -->
    <div id="mobPaneTunnel">
      <div id="mobTunnelBody"></div>
    </div>

    <!-- Tab 2: LAN / Tailscale & Token Settings -->
    <div id="mobPaneLan" style="display:none;">
      <div id="mobileStatusBanner" class="hint" style="margin-bottom:10px;">正在检测局域网状态…</div>
      <div id="mobileConfigForm">
        <div class="field row" style="margin-bottom:10px;">
          <input type="checkbox" id="mobLanEnabledChk" />
          <label for="mobLanEnabledChk">开启厂区局域网 / Tailscale 监听（绑定 0.0.0.0 + 口令保护 + 后台常驻）</label>
        </div>
        <div style="display:flex; gap:10px; flex-wrap:wrap;">
          <div class="field" style="flex:0 0 120px;">
            <label>监听端口</label>
            <input type="number" id="mobPortInput" min="1024" max="65535" value="8765" />
          </div>
          <div class="field" style="flex:1; min-width:220px;">
            <label>自定义访问口令（≥8位；留空保持原口令）</label>
            <div style="display:flex; gap:6px;">
              <input type="password" id="mobTokenInput" placeholder="留空自动生成或保持原口令" autocomplete="off" style="flex:1;" />
              <button class="btn sm" type="button" id="mobRotateTokenBtn" title="立即生成新的随机访问口令">重置口令</button>
            </div>
          </div>
        </div>
        <div class="hint" id="mobConfigHint" style="margin-bottom:10px;">
          配置保存在本机 <code>.private/mobile_config.json</code>，下次启动自动生效。
        </div>
      </div>
      <div id="mobileInfoBody" style="margin-bottom:10px;"></div>
    </div>

    <div class="modal-foot" style="justify-content:space-between;">
      <button class="btn" type="button" id="closeMobileBtn">关闭</button>
      <button class="btn primary" type="button" id="saveMobileCfgBtn" style="display:none;">保存局域网配置</button>
    </div>
  </div>
</div>

<!-- LAN Token Auth Modal -->
<div class="modal-mask" id="authModal">
  <div class="modal" style="width:420px;">
    <h3>🔐 车间移动端安全口令验证</h3>
    <div class="hint" style="margin-bottom:12px;">当前工作台已开启局域网口令保护，请输入电脑端生成的访问口令（仅保存在本机浏览器）：</div>
    <div class="field">
      <input type="password" id="authTokenInput" placeholder="输入访问口令" autocomplete="off" />
    </div>
    <div class="modal-foot">
      <button class="btn primary" type="button" id="saveAuthTokenBtn">登录并连接</button>
    </div>
  </div>
</div>

<!-- Settings Modal -->
<div class="modal-mask" id="settingsModal">
  <div class="modal" style="width:520px;">
    <h3>⚙ 模型网关配置</h3>
    <div class="hint" style="margin-bottom:12px;">支持任意 OpenAI 兼容接口（DeepSeek / NewAPI / OneAPI / 通义 / Ollama）；调用前自动执行本机二次脱敏。</div>
    <div class="field">
      <label>当前渠道</label>
      <div style="display:flex; gap:6px;">
        <select id="cfgProfileSelect" style="flex:1;"></select>
        <button class="btn sm" type="button" id="newProfileBtn">+ 新建</button>
        <button class="btn sm danger" type="button" id="deleteProfileBtn">删除</button>
      </div>
    </div>
    <div class="field" id="newProfileRow" style="display:none;">
      <div style="display:flex; gap:6px;">
        <input type="text" id="newProfileNameInput" placeholder="输入新渠道标识（如 newapi / ollama）" />
        <button class="btn sm primary" type="button" id="confirmNewProfileBtn">确定</button>
      </div>
    </div>
    <div class="field">
      <label>API 地址 (Base URL)</label>
      <input type="text" id="cfgBaseUrl" placeholder="例如 https://api.deepseek.com/v1 或 http://127.0.0.1:11434/v1" autocomplete="off" spellcheck="false" />
    </div>
    <div class="field">
      <label>API Key（留空保持已存密钥；本机 Ollama 免填）</label>
      <div style="display:flex; gap:6px;">
        <input type="text" id="cfgApiKey" class="key-masked" placeholder="填入 sk-... 密钥" autocomplete="off" data-1p-ignore="true" data-lpignore="true" spellcheck="false" style="flex:1;" />
        <button class="btn sm" type="button" id="toggleCfgKeyBtn">👁 显示</button>
      </div>
      <div class="hint" id="cfgKeyStatus"></div>
    </div>
    <div class="field">
      <label>模型名称 (Model)</label>
      <div style="display:flex; gap:6px;">
        <input type="text" id="cfgModel" placeholder="点击右侧按钮自动获取，或手动输入模型 ID" autocomplete="off" spellcheck="false" style="flex:1;" />
        <button class="btn sm primary" type="button" id="fetchModelsBtn">🔄 获取模型</button>
      </div>
      <select id="cfgModelPicker" style="display:none; margin-top:6px;"></select>
    </div>
    <details style="margin:8px 0 6px 0; font-size:12px; color:var(--muted);">
      <summary style="cursor:pointer; user-select:none;">高级选项（默认无需修改）</summary>
      <div style="margin-top:8px; padding:10px; background:var(--panel-alt); border:1px solid var(--border); border-radius:8px;">
        <div class="field">
          <label>接口协议</label>
          <select id="cfgProvider">
            <option value="openai_chat_completions">OpenAI Chat Completions（通用标准，99% 网关选此项）</option>
            <option value="openai_responses">OpenAI Responses API（仅官方新协议）</option>
          </select>
        </div>
        <div class="field" style="margin-bottom:0;">
          <label>脱敏出境范围</label>
          <select id="cfgScope">
            <option value="sanitized_catalog">允许发送经二次脱敏零残留校验的知识库摘录（推荐）</option>
            <option value="public_only">仅发送公开参考资料</option>
          </select>
        </div>
      </div>
    </details>
    <div id="probeResultBox" class="trace-box" style="display:none; margin-top:8px;"></div>
    <div class="modal-foot" style="justify-content:space-between;">
      <button class="btn" type="button" id="testConnBtn">⚡ 测试连接</button>
      <div style="display:flex; gap:8px;">
        <button class="btn" type="button" id="closeSettingsBtn">取消</button>
        <button class="btn primary" type="button" id="saveSettingsBtn">保存并启用</button>
      </div>
    </div>
  </div>
</div>

<!-- Feedback Modal -->
<div class="modal-mask" id="feedbackModal">
  <div class="modal">
    <h3>📝 现场结论沉淀 / 回答纠错回流</h3>
    <div class="hint" style="margin-bottom:12px;">
      记录将绑定本轮回答指纹写入本机 <code>.private/internal_pilot_feedback/</code>（绝不修改只读知识库），下次遇到同类板材/缺陷时将自动置顶提示。
    </div>
    <div class="field">
      <label>反馈类型</label>
      <select id="fbKind">
        <option value="other">经验回流：记录现场确认根因与有效对策</option>
        <option value="wrong_conclusion">结论纠偏：候选原因排序或判断有偏差</option>
        <option value="missing_context">条件补充：遗漏了关键设备/叠构/工艺前提</option>
        <option value="wrong_citation">引用纠错：引用的摘录上下文不匹配</option>
        <option value="wrong_retrieval">检索漏召：未查到库内已知相关邮件/表格</option>
      </select>
    </div>
    <div class="field">
      <label>工程师核实结论 / 纠错说明</label>
      <textarea id="fbText" rows="4" placeholder="例如：8层板 IT-180A 经切片与压机曲线复核，实测为板边流胶过快，降低升温速率后消除。"></textarea>
    </div>
    <div class="modal-foot">
      <button class="btn" type="button" id="closeFbBtn">取消</button>
      <button class="btn primary" type="button" id="submitFbBtn">写入私有经验账本</button>
    </div>
  </div>
</div>

<!-- Doctor & Storage Modal -->
<div class="modal-mask" id="doctorModal">
  <div class="modal">
    <h3>运行自检与 LanceDB 混合索引管理</h3>
    <div id="doctorBody" style="margin-top:10px;">正在检测…</div>
    <div class="sop-section" style="margin-top:12px;">
      <h4><span>LanceDB 父子分块 · 稠密向量 · 热导入引擎</span></h4>
      <div id="storageStatusText" class="hint" style="margin-bottom:8px;">正在读取存储层状态…</div>
      <div style="display:flex; gap:8px; flex-wrap:wrap;">
        <button class="btn sm" type="button" id="buildVectorsBtn">构建/刷新 LanceDB 混合索引</button>
        <input type="file" id="deltaFileInput" style="display:none;" accept=".xlsx,.xlsm,.xls,.pdf,.docx,.pptx,.csv,.txt,.md" />
        <button class="btn sm primary" type="button" id="importDeltaBtn">热导入新文档到 LanceDB</button>
      </div>
      <div id="lanceDocsList" style="margin-top:10px;"></div>
    </div>
    <div class="modal-foot">
      <button class="btn" type="button" id="doctorProbeBtn">含模型连通性实测</button>
      <button class="btn primary" type="button" id="closeDoctorBtn">关闭</button>
    </div>
  </div>
</div>

<!-- MCP Modal -->
<div class="modal-mask" id="mcpModal">
  <div class="modal">
    <h3>MCP / 数字员工一键接入配置</h3>
    <div class="hint" style="margin-bottom:10px;">
      <code>phase6_mcp.py</code> 已自动共享本机保存的模型渠道配置，外部客户端<strong>无需写入明文 API Key</strong>：
    </div>
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
      <strong style="font-size:12px;">推荐：本地 stdio MCP（免密钥配置）</strong>
      <button class="btn sm" type="button" id="copyStdioMcpBtn">复制 JSON</button>
    </div>
    <pre class="trace-box" id="mcpStdioPre" style="white-space:pre-wrap; user-select:all; margin-bottom:12px;"></pre>
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
      <strong style="font-size:12px;">HTTP 平台：Streamable HTTP MCP（Dify / FastGPT / MaxKB）</strong>
      <button class="btn sm" type="button" id="copyHttpMcpBtn">复制 JSON</button>
    </div>
    <pre class="trace-box" id="mcpInfoPre" style="white-space:pre-wrap; user-select:all;"></pre>
    <div class="modal-foot">
      <button class="btn primary" id="closeMcpBtn">关闭</button>
    </div>
  </div>
</div>

<script>
const state = {
  view: 'chat',
  mode: 'agent',
  allCases: [],
  caseFilter: '',
  activeCaseId: null,
  activeCase: null,
  ephemeralTurns: [],
  ephemeralHistory: [],
  lastCitations: [],
  lastMissing: [],
  lastClarifying: [],
  lastSop: null,
  readerDoc: null,
  readerLoading: false,
  feedbackStats: null,
  feedbackTargetTurn: null,
  activeTab: 'sop',
  highlightedCite: null,
  sending: false,
  abortCtrl: null,
  liveEvents: [],
  health: null,
  profile: null,
};

const SAMPLES = [
  { tag: '缺陷排查', text: '8层板 IT-180A 压合后板边出现白斑，真空曲线正常，怎么排查？' },
  { tag: '现象辨析', text: '压合后板边分层和起泡怎么区分排查方向？' },
  { tag: '材料规范', text: 'Tg 和 Td 在材料表里分别指什么？Tg 能否直接当作卸压温度？' },
  { tag: '知识库概览', text: '本地知识库有多少文档？' },
];

const ROUTE_LABELS = {
  diagnosis: '异常诊断',
  defect_diagnosis: '异常诊断',
  knowledge: '工艺问答',
  knowledge_qa: '工艺问答',
  selection: '材料选型',
  material_selection: '材料选型',
  stats: '库内统计',
  catalog_stats: '库内统计',
  document: '档案调阅',
  document_lookup: '档案调阅',
  out_of_scope: '范围提示',
};

const MODE_LABELS = {
  managed_agent: '受控脱敏推理',
  llm_synthesized: '受控脱敏推理',
  agent_loop: '多步查证推理',
  local_model_synthesis: '本机模型归纳',
  extractive_only: '本地确定性回答',
  deterministic: '本地确定性回答',
  deterministic_fallback: '离线原文直出',
  request_gate: '范围拦截',
};

const FACT_LABELS = {
  stage: '工序阶段', location: '发生位置', material: '板材型号', stackup: '层数/叠构',
  equipment: '压机/设备', batch: '批次范围', timing: '发生时机',
};

function esc(s) {
  return String(s || '')
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function showToast(message, kind = 'info') {
  const wrap = document.getElementById('toastWrap');
  const el = document.createElement('div');
  el.className = 'toast' + (kind === 'ok' ? ' ok' : (kind === 'error' ? ' error' : ''));
  el.textContent = message;
  wrap.appendChild(el);
  setTimeout(() => { el.style.opacity = '0'; el.style.transition = 'opacity .25s'; }, 2400);
  setTimeout(() => el.remove(), 2700);
}

async function copyText(text, okMessage = '已复制到剪贴板') {
  const val = String(text || '');
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(val);
      if (okMessage) showToast(okMessage, 'ok');
      return true;
    }
  } catch (_) {}
  try {
    const ta = document.createElement('textarea');
    ta.value = val;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.top = '-9999px';
    document.body.appendChild(ta);
    ta.select();
    ta.setSelectionRange(0, val.length);
    document.execCommand('copy');
    ta.remove();
    if (okMessage) showToast(okMessage, 'ok');
    return true;
  } catch (err) {
    showToast('复制失败，请手动长按或框选复制', 'error');
    return false;
  }
}

function autoResizeInput() {
  const el = document.getElementById('questionInput');
  el.style.height = 'auto';
  el.style.height = Math.min(168, Math.max(44, el.scrollHeight)) + 'px';
}

function newCaseId() {
  const d = new Date();
  const pad = n => String(n).padStart(2, '0');
  return `CASE_${d.getFullYear()}${pad(d.getMonth()+1)}${pad(d.getDate())}_${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}`;
}

function normalizeTurnCitations(turn) {
  if (!turn || !Array.isArray(turn.citations) || !turn.citations.length) return [];
  const rawAns = String(turn.answer || '');
  const seen = [];
  const re = /EXC_[0-9a-f]{24}/g;
  let m;
  while ((m = re.exec(rawAns)) !== null) {
    if (!seen.includes(m[0])) seen.push(m[0]);
  }
  if (!seen.length) return turn.citations;
  const byId = {};
  turn.citations.forEach(c => {
    const cid = c.excerpt_id || c.citation_id;
    if (cid) byId[cid] = c;
  });
  const ordered = [];
  seen.forEach((cid) => {
    if (byId[cid]) {
      byId[cid].ref_num = ordered.length + 1;
      ordered.push(byId[cid]);
      delete byId[cid];
    }
  });
  turn.citations.forEach(c => {
    const cid = c.excerpt_id || c.citation_id;
    if (cid && byId[cid]) {
      c.ref_num = ordered.length + 1;
      ordered.push(c);
      delete byId[cid];
    }
  });
  turn.citations = ordered;
  return ordered;
}

function renderMarkdown(text, citations = []) {
  const citeMap = {};
  (citations || []).forEach((c, i) => {
    const id = c.excerpt_id || c.citation_id;
    if (id) {
      citeMap[id] = {
        num: c.ref_num || (i + 1),
        tip: `${c.display_title || c.title || '来源'}：${String(c.display_text || c.text || '').slice(0, 110)}`,
      };
    }
  });
  let nextAutoNum = Object.keys(citeMap).length + 1;
  const lines = String(text || '').replace(/\r\n/g, '\n').split('\n');
  let html = '';
  let listTag = '';
  const closeList = () => {
    if (listTag) { html += `</${listTag}>`; listTag = ''; }
  };
  // Also support comma-separated [EXC_a, EXC_b] in historical saved turns
  const formatInline = (raw) => {
    let s = esc(raw);
    s = s.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    s = s.replace(/\[((?:EXC_[0-9a-f]{24})(?:\s*,\s*EXC_[0-9a-f]{24})*)\]/g, (_m, grp) => {
      return grp.split(/\s*,\s*/).map(cid => {
        if (!citeMap[cid]) citeMap[cid] = { num: nextAutoNum++, tip: cid };
        const info = citeMap[cid];
        return `<button type="button" class="cite-pill" data-cite="${cid}" title="${esc(info.tip)}">[${info.num}]</button>`;
      }).join('');
    });
    return s;
  };
  for (const line of lines) {
    const t = line.trim();
    if (!t) {
      closeList();
      continue;
    }
    if (t.startsWith('## ')) {
      closeList();
      html += '<h2>' + formatInline(t.slice(3)) + '</h2>';
    } else if (t.startsWith('### ')) {
      closeList();
      html += '<h3>' + formatInline(t.slice(4)) + '</h3>';
    } else if (t.startsWith('> ')) {
      closeList();
      html += '<blockquote>' + formatInline(t.slice(2)) + '</blockquote>';
    } else if (t.startsWith('- ')) {
      if (listTag !== 'ul') { closeList(); html += '<ul>'; listTag = 'ul'; }
      html += '<li>' + formatInline(t.slice(2)) + '</li>';
    } else if (/^\d+\.\s+/.test(t)) {
      if (listTag !== 'ol') { closeList(); html += '<ol>'; listTag = 'ol'; }
      html += '<li>' + formatInline(t.replace(/^\d+\.\s+/, '')) + '</li>';
    } else {
      closeList();
      html += '<p>' + formatInline(t) + '</p>';
    }
  }
  closeList();
  return '<div class="md">' + html + '</div>';
}

// Capture one-click #token=... from mobile pairing URL fragment without leaking to server logs
(function captureFragmentToken() {
  if (window.location.hash && window.location.hash.startsWith('#token=')) {
    const tok = decodeURIComponent(window.location.hash.slice(7)).trim();
    if (tok) {
      localStorage.setItem('pcb_wb_token', tok);
      history.replaceState(null, '', window.location.pathname + window.location.search);
    }
  }
})();

function authHeaders() {
  const tok = (localStorage.getItem('pcb_wb_token') || '').trim();
  return tok ? { 'Authorization': 'Bearer ' + tok } : {};
}

function setMobilePane(pane) {
  document.getElementById('appRoot').setAttribute('data-mobile-pane', pane);
  document.querySelectorAll('#mobileNav button').forEach(b => {
    b.className = b.dataset.mpane === pane ? 'active' : '';
  });
  if (pane === 'search') switchView('search');
  else if (pane === 'chat') switchView('chat');
}

async function api(path, opts = {}) {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...authHeaders(), ...(opts.headers || {}) },
    ...opts,
  });
  if (res.status === 401) {
    document.getElementById('authModal').classList.add('open');
    throw new Error('需要输入车间访问口令');
  }
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || ('HTTP ' + res.status));
  return data;
}

async function loadHealthAndProfile() {
  try {
    state.health = await api('/api/health');
    const infoEl = document.getElementById('catalogInfo');
    infoEl.textContent = '7.8万+ 本地知识库就绪';
    infoEl.title = `Catalog ${state.health.catalog_version || 'unknown'} · toolset=${state.health.toolset}`;
    const ka = document.getElementById('keepAliveChk');
    if (ka) ka.checked = !!state.health.keep_alive;
    state.profile = await api('/api/profile');
    updateProfileBadge();
    state.feedbackStats = await api('/api/feedback').catch(() => null);
  } catch (e) {
    document.getElementById('catalogInfo').textContent = '连接失败: ' + e.message;
  }
}

function updateProfileBadge() {
  const badge = document.getElementById('profileBadge');
  const sideLabel = document.getElementById('sideModelLabel');
  const sideDot = document.getElementById('sideModelDot');
  const p = state.profile || {};
  const ch = p.active_profile || 'default';
  const online = Boolean(p.PCB_ALLOW_CLOUD_EGRESS && (p.has_api_key || p.PCB_ALLOW_LOCALHOST_HTTP) && p.PCB_LLM_MODEL);
  if (online) {
    badge.className = 'badge ok';
    badge.textContent = p.PCB_LLM_MODEL;
    badge.title = `当前渠道: ${ch} · 模型: ${p.PCB_LLM_MODEL}（点击修改）`;
    if (sideLabel) sideLabel.textContent = `${p.PCB_LLM_MODEL}`;
    if (sideDot) sideDot.style.background = '#10b981';
  } else {
    badge.className = 'badge';
    badge.textContent = '纯本地离线';
    badge.title = `当前渠道 [${ch}] 未配置外部模型，运行于 100% 本地模式（点击配置）`;
    if (sideLabel) sideLabel.textContent = '配置模型网关';
    if (sideDot) sideDot.style.background = '#f59e0b';
  }
}

function switchView(view) {
  state.view = view;
  document.getElementById('viewChatBtn').className = view === 'chat' ? 'active' : '';
  document.getElementById('viewSearchBtn').className = view === 'search' ? 'active' : '';
  document.getElementById('chatScroll').style.display = view === 'chat' ? 'block' : 'none';
  document.getElementById('composerBar').style.display = view === 'chat' ? 'block' : 'none';
  document.getElementById('chatModeControls').style.display = view === 'chat' ? 'inline-flex' : 'none';
  document.getElementById('searchPane').style.display = view === 'search' ? 'block' : 'none';
  if (view === 'search') document.getElementById('searchInput').focus();
  else document.getElementById('questionInput').focus();
}

async function openDocumentReader(docId) {
  if (!docId) return;
  document.getElementById('appRoot').classList.remove('inspector-collapsed');
  if (window.innerWidth <= 900) setMobilePane('inspector');
  state.activeTab = 'reader';
  state.readerLoading = true;
  renderInspector();
  try {
    state.readerDoc = await api('/api/documents/' + encodeURIComponent(docId));
  } catch (e) {
    state.readerDoc = { error: e.message, doc_id: docId };
  } finally {
    state.readerLoading = false;
    renderInspector();
  }
}

function prefillFollowup(promptText) {
  switchView('chat');
  const inp = document.getElementById('questionInput');
  const clean = String(promptText || '').replace(/[？?]$/, '');
  inp.value = `补充现场情况（关于「${clean}」）：`;
  autoResizeInput();
  inp.focus();
}

function renderCaseList() {
  const list = document.getElementById('caseList');
  list.innerHTML = '';
  const kw = state.caseFilter.trim().toLowerCase();

  if (!kw || '当前临时对话 临时会话'.includes(kw)) {
    const ep = document.createElement('div');
    ep.className = 'case-item' + (!state.activeCaseId ? ' active' : '');
    const epCount = state.ephemeralTurns.length ? `<span style="font-weight:400;color:var(--muted);font-size:11px;">${state.ephemeralTurns.length} 轮</span>` : '';
    ep.innerHTML = `<div class="cid"><span>当前临时对话</span>${epCount}</div>
                    <div class="ctitle">快速问答，可随时转存为专案</div>`;
    ep.onclick = () => selectCase(null);
    list.appendChild(ep);
  }

  const filtered = state.allCases.filter(item => {
    const hay = `${item.case_id} ${item.title || ''}`.toLowerCase();
    return !kw || hay.includes(kw);
  });

  if (filtered.length) {
    const sec = document.createElement('div');
    sec.className = 'case-section-label';
    sec.textContent = `历史排查专案 (${filtered.length})`;
    list.appendChild(sec);
  }

  for (const item of filtered) {
    const el = document.createElement('div');
    el.className = 'case-item' + (state.activeCaseId === item.case_id ? ' active' : '');
    const primaryTitle = (item.title && item.title !== item.case_id) ? item.title : item.case_id;
    const metaParts = [`${item.turns || 0} 轮`];
    if (item.attachments) metaParts.push(`${item.attachments} 附件`);
    el.innerHTML = `<div class="cid">
        <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="${esc(primaryTitle)}">${esc(primaryTitle)}</span>
        <button type="button" class="case-del-btn" data-del="${esc(item.case_id)}" title="删除专案">×</button>
      </div>
      <div class="ctitle">${esc(metaParts.join(' · '))}</div>`;
    el.onclick = (e) => {
      if (e.target.closest('.case-del-btn')) return;
      selectCase(item.case_id);
    };
    const delBtn = el.querySelector('.case-del-btn');
    delBtn.addEventListener('mousedown', (e) => {
      e.preventDefault();
      e.stopPropagation();
    });
    delBtn.onclick = async (e) => {
      e.stopPropagation();
      if (!delBtn.classList.contains('arm')) {
        delBtn.classList.add('arm');
        delBtn.textContent = '删?';
        setTimeout(() => {
          if (delBtn.isConnected) {
            delBtn.classList.remove('arm');
            delBtn.textContent = '×';
          }
        }, 3000);
        return;
      }
      state.deletingCaseId = item.case_id;
      delBtn.disabled = true;
      try {
        await api(`/api/cases/${encodeURIComponent(item.case_id)}/delete`, { method: 'POST', body: '{}' });
        showToast(`已删除专案 ${primaryTitle}`, 'ok');
        if (state.activeCaseId === item.case_id) await selectCase(null);
        else await loadCases();
      } catch (err) {
        showToast('删除失败：' + err.message, 'error');
      } finally {
        state.deletingCaseId = null;
      }
    };
    list.appendChild(el);
  }
}

async function loadCases() {
  const data = await api('/api/cases');
  state.allCases = data.cases || [];
  renderCaseList();
}

function syncTopbarActions() {
  const titleInput = document.getElementById('activeCaseTitleInput');
  const hasCase = !!state.activeCaseId;
  const turnsCount = currentTurns().length;
  document.getElementById('exportReportBtn').style.display = hasCase ? 'flex' : 'none';
  document.getElementById('print8dBtn').style.display = hasCase ? 'inline-flex' : 'none';
  document.getElementById('promoteCaseBtn').style.display = (!hasCase && state.ephemeralTurns.length > 0) ? 'inline-flex' : 'none';
  document.getElementById('clearHistoryBtn').style.display = turnsCount > 0 ? 'flex' : 'none';
  document.getElementById('topMoreBtn').style.display = (hasCase || turnsCount > 0) ? 'inline-flex' : 'none';
  const chips = document.getElementById('shopChips');
  if (chips) chips.style.display = turnsCount === 0 ? 'flex' : 'none';
  titleInput.readOnly = !hasCase;
  titleInput.value = hasCase ? (state.activeCase.title || state.activeCase.case_id) : '当前临时对话';
}

async function selectCase(caseId) {
  state.activeCaseId = caseId;
  state.highlightedCite = null;
  if (!caseId) {
    state.activeCase = null;
  } else {
    state.activeCase = await api('/api/cases/' + encodeURIComponent(caseId));
  }
  syncTopbarActions();
  renderCaseFilesBar();
  syncLastTurnInspector();
  await loadCases();
  renderChat();
  renderInspector();
}

function renderCaseFilesBar() {
  const bar = document.getElementById('caseFilesBar');
  const atts = state.activeCase ? (state.activeCase.attachments || []) : [];
  if (!atts.length) {
    bar.style.display = 'none';
    bar.innerHTML = '';
    return;
  }
  bar.style.display = 'flex';
  bar.innerHTML = '<span style="font-size:11.5px;color:var(--muted);">本病例现场文件：</span>'
    + atts.map(a => `<span class="badge ok" style="gap:6px;">
        <span style="cursor:pointer;" class="view-case-file" data-fid="${esc(a.file_id)}" title="点击查看提取文本">📎 ${esc(a.filename)} (${a.chars || 0}字)</span>
        <span style="cursor:pointer;color:var(--danger);font-weight:700;" class="del-case-file" data-fid="${esc(a.file_id)}" title="移除">×</span>
      </span>`).join('');
  bar.querySelectorAll('.view-case-file').forEach(el => {
    el.onclick = async () => {
      try {
        const doc = await api(`/api/cases/${encodeURIComponent(state.activeCaseId)}/files/${encodeURIComponent(el.dataset.fid)}`);
        document.getElementById('appRoot').classList.remove('inspector-collapsed');
        state.readerDoc = {
          document: { doc_id: doc.file_id, type: 'FIELD_FILE', title: doc.filename, text: doc.text || '' },
          related: { relationships: [] },
          similar_cases: { results: [] },
        };
        state.activeTab = 'reader';
        renderInspector();
      } catch (e) {
        showToast('读取附件失败：' + e.message, 'error');
      }
    };
  });
  bar.querySelectorAll('.del-case-file').forEach(el => {
    el.onclick = async () => {
      await api(`/api/cases/${encodeURIComponent(state.activeCaseId)}/files/${encodeURIComponent(el.dataset.fid)}/delete`, { method: 'POST', body: '{}' });
      state.activeCase = await api('/api/cases/' + encodeURIComponent(state.activeCaseId));
      renderCaseFilesBar();
      await loadCases();
      showToast('已移除现场附件', 'ok');
    };
  });
}

function currentTurns() {
  return state.activeCase ? (state.activeCase.turns || []) : state.ephemeralTurns;
}

function syncLastTurnInspector() {
  const turns = currentTurns();
  if (turns.length) {
    const last = turns[turns.length - 1];
    normalizeTurnCitations(last);
    state.lastCitations = last.citations || [];
    state.lastMissing = last.missing_information || [];
    state.lastClarifying = last.clarifying_questions || [];
    state.lastSop = last.sop || null;
  } else {
    state.lastCitations = [];
    state.lastMissing = [];
    state.lastClarifying = [];
    state.lastSop = null;
  }
}

function renderChat() {
  const box = document.getElementById('chatScroll');
  const turns = currentTurns();
  const chips = document.getElementById('shopChips');
  if (chips) chips.style.display = (!turns.length && !state.sending) ? 'flex' : 'none';

  if (!turns.length && !state.sending) {
    box.innerHTML = `
      <div class="empty-state">
        <div class="hero-icon">
          <svg class="ico ico-lg" viewBox="0 0 24 24"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/></svg>
        </div>
        <h2>压合工艺智能排障与知识检索</h2>
        <p>基于 7.8 万+ 本机离线工艺档案，支持拖入叠构表 / PDF 规格书，每条依据均可溯源原文</p>
        <div class="sample-grid">
          ${SAMPLES.map(item => `<button type="button" class="sample-chip" data-sample="${esc(item.text)}">
            <span class="sample-tag">${esc(item.tag)}</span>
            <span class="sample-text">${esc(item.text)}</span>
          </button>`).join('')}
        </div>
      </div>`;
    box.querySelectorAll('.sample-chip').forEach(btn => {
      btn.onclick = () => {
        document.getElementById('questionInput').value = btn.dataset.sample;
        autoResizeInput();
        sendQuestion();
      };
    });
    return;
  }
  box.innerHTML = '';
  turns.forEach((turn, idx) => {
    normalizeTurnCitations(turn);
    const u = document.createElement('div');
    u.className = 'msg user';
    u.innerHTML = `<div class="bubble">${esc(turn.question)}</div>`;
    box.appendChild(u);

    const a = document.createElement('div');
    a.className = 'msg assistant';
    const trace = turn.agent_trace || [];
    const traceHtml = trace.length
      ? `<details style="margin-top:8px;"><summary style="cursor:pointer;font-size:11.5px;color:var(--muted-light);user-select:none;">查看检索与核验轨迹（${trace.length} 步）</summary>
         <div class="trace-box">${trace.map(t => `${esc(t.tool)} · ${esc(t.status)} · +${t.evidence_added || 0} 条摘录 · ${t.elapsed_ms || 0}ms`).join('<br/>')}</div></details>`
      : '';

    const ansText = String(turn.answer || '');
    const quickPrompts = [
      ...(turn.clarifying_questions || []),
      ...(turn.missing_information || []).map(m => typeof m === 'string' ? m : (m.prompt || '')),
    ].filter(p => p && !ansText.includes(String(p).slice(0, 10))).slice(0, 4);
    const chipsHtml = (idx === turns.length - 1 && quickPrompts.length)
      ? `<div style="margin-top:12px;display:flex;flex-wrap:wrap;gap:6px;align-items:center;">
           <span style="font-size:11.5px;color:var(--muted);">补充现场观测：</span>
           ${quickPrompts.map(p => `<button type="button" class="quick-chip" data-followup="${esc(p)}">+ ${esc(p.slice(0, 28))}${p.length > 28 ? '…' : ''}</button>`).join('')}
         </div>`
      : '';

    const metaParts = [];
    if (turn.route) metaParts.push(ROUTE_LABELS[turn.route] || turn.route);
    if (turn.answer_mode) metaParts.push(MODE_LABELS[turn.answer_mode] || turn.answer_mode);
    const citLen = (turn.citations || []).length;
    if (citLen > 0) metaParts.push(`${citLen} 条原文依据`);
    if (turn.elapsed_ms) metaParts.push(`${(turn.elapsed_ms / 1000).toFixed(1)}s`);

    const recalled = turn.recalled_experience || [];
    const recallHtml = recalled.length
      ? `<div style="margin-bottom:12px;padding:10px 12px;border-radius:10px;background:var(--warn-bg);border:1px solid #fde68a;font-size:12.5px;">
           <div style="font-weight:600;color:var(--warn);margin-bottom:4px;">已匹配本机历史实战经验（${recalled.length} 条）</div>
           ${recalled.map(rec => `<div style="margin-top:4px;color:var(--text-secondary);">
             <strong>${rec.source === 'case_note' ? '专案 ' + esc(rec.ref_id) : esc(rec.title)}</strong>：${esc(rec.summary)}
             ${rec.source === 'case_note' ? ` <button type="button" class="btn sm open-recalled-case" data-cid="${esc(rec.ref_id)}">查看专案</button>` : ''}
           </div>`).join('')}
         </div>`
      : '';

    const canFeedback = /^[0-9a-f]{64}$/.test(turn.result_fingerprint || '');
    a.innerHTML = `<div class="bubble">
        <div class="ans-header">
          <span class="ans-avatar">
            <svg class="ico" style="width:12.5px;height:12.5px;" viewBox="0 0 24 24"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/></svg>
          </span>
          <span>压合工艺助手</span>
        </div>
        ${recallHtml}
        ${renderMarkdown(turn.answer, turn.citations)}
        ${chipsHtml}
        ${traceHtml}
        <div class="meta-bar">
          <div class="meta-info">${esc(metaParts.join(' · '))}</div>
          <div class="meta-actions">
            <button type="button" class="ghost-act copy-ans-btn" data-turn-idx="${idx}">复制</button>
            <button type="button" class="ghost-act retry-ans-btn" data-turn-idx="${idx}">重试</button>
            ${canFeedback ? `<button type="button" class="ghost-act fb-trigger" data-turn-idx="${idx}">沉淀经验</button>` : ''}
          </div>
        </div>
      </div>`;
    a.querySelectorAll('.open-recalled-case').forEach(btn => {
      btn.onclick = () => selectCase(btn.dataset.cid);
    });
    a.querySelectorAll('.cite-pill').forEach(pill => {
      pill.onclick = () => {
        document.getElementById('appRoot').classList.remove('inspector-collapsed');
        if (window.innerWidth <= 900) setMobilePane('inspector');
        state.lastCitations = turn.citations || state.lastCitations;
        state.activeTab = 'citations';
        state.highlightedCite = pill.dataset.cite;
        renderInspector();
      };
    });
    a.querySelectorAll('.quick-chip').forEach(chip => {
      chip.onclick = () => prefillFollowup(chip.dataset.followup);
    });
    a.querySelectorAll('.copy-ans-btn').forEach(btn => {
      btn.onclick = () => copyText(turns[Number(btn.dataset.turnIdx)].answer || '', '已复制回答内容');
    });
    a.querySelectorAll('.retry-ans-btn').forEach(btn => {
      btn.onclick = () => {
        const q = turns[Number(btn.dataset.turnIdx)].question || '';
        document.getElementById('questionInput').value = q;
        autoResizeInput();
        sendQuestion();
      };
    });
    a.querySelectorAll('.fb-trigger').forEach(btn => {
      btn.onclick = () => openFeedbackModal(turns[Number(btn.dataset.turnIdx)]);
    });
    box.appendChild(a);
  });

  if (state.sending) {
    const wait = document.createElement('div');
    wait.className = 'msg assistant';
    const stepsHtml = state.liveEvents.map(ev =>
      `<div class="live-step"><span class="dot"></span><span>${esc(ev.message || ev.tool || '')}</span></div>`
    ).join('');
    wait.innerHTML = `<div class="bubble">
      <div class="ans-header">
        <span class="ans-avatar"><span class="spinner" style="margin:0;width:11px;height:11px;"></span></span>
        <span>正在检索本机知识库并核验依据…</span>
      </div>
      <div class="live-steps" id="liveStepBox">${stepsHtml}</div>
    </div>`;
    box.appendChild(wait);
  }
  box.scrollTop = box.scrollHeight;
}

function renderInspector() {
  const cLen = state.lastCitations.length;
  document.getElementById('citeCount').textContent = cLen;
  const togSpan = document.querySelector('#toggleInspectorBtn span');
  if (togSpan) togSpan.textContent = cLen > 0 ? `看板 (${cLen})` : '看板';
  const notes = state.activeCase ? (state.activeCase.notes || []) : [];
  const fbTotal = ((state.feedbackStats || {}).summary || {}).total_feedback || 0;
  document.getElementById('noteCount').textContent = notes.length + fbTotal;

  for (const [id, tab] of [['tabSop','sop'],['tabRca','rca'],['tabCitations','citations'],['tabReader','reader'],['tabNotes','notes']]) {
    document.getElementById(id).className = state.activeTab === tab ? 'active' : '';
  }
  const body = document.getElementById('inspectorBody');

  if (state.activeTab === 'rca') {
    const rca = (state.activeCase && state.activeCase.rca) || {
      problem: (state.activeCase && state.activeCase.title) || '',
      fishbone: { machine: [], material: [], method: [], environment: [], measurement: [], man: [] },
      five_whys: ['', '', '', '', ''],
      root_cause: '',
    };
    const fb = rca.fishbone || {};
    const whys = Array.isArray(rca.five_whys) ? rca.five_whys.slice(0, 5) : [];
    while (whys.length < 5) whys.push('');
    const branches = [
      ['machine', '机 · Machine'],
      ['material', '料 · Material'],
      ['method', '法 · Method'],
      ['environment', '环 · Environment'],
      ['measurement', '测 · Measurement'],
      ['man', '人 · Man'],
    ];

    let rcaHtml = `<div class="sop-section">
      <h4><span>D4 根因分析（6M 鱼骨图 &amp; 5-Why）</span></h4>
      <div style="display:flex; gap:6px; flex-wrap:wrap; margin-bottom:8px;">
        <button type="button" class="btn sm" id="rcaAutoDraftBtn">✨ 从当前排查一键生成初稿</button>
        <button type="button" class="btn sm primary" id="rcaSaveBtn">💾 保存并同步 8D 报告</button>
      </div>
      <div class="field" style="margin-bottom:8px;">
        <label>聚焦异常问题（鱼头）</label>
        <input type="text" id="rcaProblemInput" value="${esc(rca.problem || '')}" placeholder="例如：8层板 IT-180A 压合后板边白斑" />
      </div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px;">`;

    for (const [key, label] of branches) {
      const items = Array.isArray(fb[key]) ? fb[key] : [];
      rcaHtml += `<div class="note-item" style="margin:0;padding:8px;">
        <div style="font-weight:700;font-size:12px;margin-bottom:5px;color:var(--accent);">${label}</div>
        <div style="display:flex;flex-direction:column;gap:4px;margin-bottom:6px;">
          ${items.map((it, idx) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:4px;background:var(--panel-2);padding:3px 6px;border-radius:6px;font-size:11.5px;">
            <span style="word-break:break-word;">${esc(it)}</span>
            <button type="button" class="case-del-btn rca-del-item" data-branch="${key}" data-idx="${idx}" title="移除">×</button>
          </div>`).join('') || '<span class="hint">暂无条目</span>'}
        </div>
        <div style="display:flex;gap:4px;">
          <input type="text" class="rca-add-input" data-branch="${key}" placeholder="添加要因…" style="flex:1;min-width:0;padding:4px 6px;border:1px solid var(--border);border-radius:6px;font-size:11.5px;" />
          <button type="button" class="btn sm rca-add-btn" data-branch="${key}" style="padding:3px 7px;">+</button>
        </div>
      </div>`;
    }

    rcaHtml += `</div></div>
    <div class="sop-section">
      <h4><span>5-Why 逐层追问链</span></h4>
      ${whys.map((w, i) => `<div class="field" style="margin-bottom:6px;">
        <label>Why ${i + 1}</label>
        <input type="text" class="rca-why-input" data-widx="${i}" value="${esc(w)}" placeholder="第 ${i + 1} 层为什么发生？" />
      </div>`).join('')}
      <div class="field" style="margin-top:8px;">
        <label>最终确认根因（D4 Root Cause，自动写入打印版 8D 报告）</label>
        <textarea id="rcaRootCauseInput" rows="2" placeholder="经切片/压机曲线复核确认的根本原因…">${esc(rca.root_cause || '')}</textarea>
      </div>
    </div>`;

    body.innerHTML = rcaHtml;

    const ensureCaseForRca = async () => {
      if (state.activeCaseId) return state.activeCaseId;
      const cid = newCaseId();
      const created = await api('/api/cases', {
        method: 'POST',
        body: JSON.stringify({
          case_id: cid,
          turns: state.ephemeralTurns,
          history: state.ephemeralHistory,
        }),
      });
      state.ephemeralTurns = [];
      state.ephemeralHistory = [];
      state.activeCaseId = created.case_id;
      state.activeCase = created;
      await loadCases();
      syncTopbarActions();
      return cid;
    };

    const collectRcaFromDom = () => {
      const curFb = {};
      for (const [k] of branches) curFb[k] = Array.isArray(fb[k]) ? fb[k].slice() : [];
      const curWhys = Array.from(body.querySelectorAll('.rca-why-input')).map(el => el.value.trim());
      return {
        problem: document.getElementById('rcaProblemInput').value.trim(),
        fishbone: curFb,
        five_whys: curWhys,
        root_cause: document.getElementById('rcaRootCauseInput').value.trim(),
      };
    };

    const persistRca = async (payload, toastMsg = 'D4 根因分析已保存（已同步 8D 报告）') => {
      try {
        const cid = await ensureCaseForRca();
        const saved = await api(`/api/cases/${encodeURIComponent(cid)}/rca`, {
          method: 'POST',
          body: JSON.stringify(payload),
        });
        state.activeCase.rca = saved;
        showToast(toastMsg, 'ok');
        renderInspector();
      } catch (err) {
        showToast('保存 D4 根因失败：' + err.message, 'error');
      }
    };

    body.querySelectorAll('.rca-del-item').forEach(btn => {
      btn.onclick = () => {
        const p = collectRcaFromDom();
        p.fishbone[btn.dataset.branch].splice(parseInt(btn.dataset.idx, 10), 1);
        persistRca(p, '已移除鱼骨图条目');
      };
    });
    body.querySelectorAll('.rca-add-btn').forEach(btn => {
      btn.onclick = () => {
        const br = btn.dataset.branch;
        const inp = body.querySelector(`.rca-add-input[data-branch="${br}"]`);
        const val = (inp && inp.value || '').trim();
        if (!val) return;
        const p = collectRcaFromDom();
        p.fishbone[br].push(val);
        persistRca(p, '已添加到鱼骨图');
      };
    });
    body.querySelectorAll('.rca-add-input').forEach(inp => {
      inp.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          const btn = body.querySelector(`.rca-add-btn[data-branch="${inp.dataset.branch}"]`);
          if (btn) btn.click();
        }
      });
    });
    document.getElementById('rcaAutoDraftBtn').onclick = () => {
      if (!currentTurns().length) {
        showToast('请先在左侧发起一次异常排查提问，再一键生成初稿（也可直接在下方手动添加要因）', 'error');
        return;
      }
      persistRca({ auto_draft: true }, '已根据最新排查自动生成 6M 鱼骨图与 5-Why 初稿');
    };
    document.getElementById('rcaSaveBtn').onclick = () => persistRca(collectRcaFromDom());
    return;
  }

  if (state.activeTab === 'sop') {
    let html = '';
    const sop = state.lastSop;
    if (sop) {
      const facts = sop.facts || {};
      const factBadges = [];
      if (sop.defect_label) factBadges.push(`<span class="badge danger">缺陷: ${esc(sop.defect_label)}</span>`);
      for (const [k, label] of Object.entries(FACT_LABELS)) {
        if (facts[k]) factBadges.push(`<span class="badge">${esc(label)}: ${esc(typeof facts[k] === 'object' ? JSON.stringify(facts[k]) : facts[k])}</span>`);
      }
      for (const obs of (facts.normal_observations || [])) {
        factBadges.push(`<span class="badge ok">已排除/正常: ${esc(obs)}</span>`);
      }
      html += `<div class="sop-section">
        <h4><span>已提取病例事实</span><span class="badge">SOP</span></h4>
        <div class="fact-grid">${factBadges.join('') || '<span class="hint">待补充批次与材料条件</span>'}</div>
      </div>`;

      if (sop.hypotheses && sop.hypotheses.length) {
        const maxScore = Math.max(...sop.hypotheses.map(h => Number(h.score) || 1), 1);
        html += `<div class="sop-section"><h4><span>候选原因评估（非最终定论）</span></h4>`;
        for (const h of sop.hypotheses) {
          const damped = h.contradicting && h.contradicting.length > 0;
          const pct = Math.max(12, Math.min(100, Math.round(((Number(h.score) || 0.3) / maxScore) * 100)));
          html += `<div class="hyp-row${damped ? ' damped' : ''}">
            <div style="display:flex;justify-content:space-between;font-size:12.5px;font-weight:600;">
              <span>#${esc(h.rank)} ${esc(h.cause_label || h.cause_id)}</span>
              <span class="badge ${damped ? 'warn' : ''}">${damped ? '已被正常观测降权' : esc(h.evidence_strength || '')}</span>
            </div>
            ${damped ? `<div class="hint" style="color:var(--warn);">反证阻尼：${esc(h.contradicting.join('；'))}</div>` : ''}
            <div class="hyp-bar-bg"><div class="hyp-bar-fill" style="width:${pct}%"></div></div>
          </div>`;
        }
        html += `</div>`;
      }
    }
    const missingList = [
      ...(state.lastClarifying || []),
      ...(state.lastMissing || []).map(m => typeof m === 'string' ? m : (m.prompt || m.code || '')),
    ].filter(Boolean);
    if (missingList.length) {
      html += `<div class="sop-section">
        <h4><span>待核实 SOP 清单（点击快速补录）</span></h4>
        <div style="display:flex;flex-direction:column;gap:6px;">
          ${missingList.map(m => `<button type="button" class="quick-chip" data-sop-fill="${esc(m)}">+ ${esc(m)}</button>`).join('')}
        </div>
      </div>`;
    }
    body.innerHTML = html || '<div class="hint" style="padding:20px;text-align:center;">发起缺陷排查提问后，此处实时展示锁定板材事实、反证降权候选条与一键补录清单。</div>';
    body.querySelectorAll('[data-sop-fill]').forEach(btn => {
      btn.onclick = () => prefillFollowup(btn.dataset.sopFill);
    });
    return;
  }

  if (state.activeTab === 'citations') {
    if (!state.lastCitations.length) {
      body.innerHTML = '<div class="hint" style="padding:20px;text-align:center;">暂无引用摘录。点击回答中的 [1]、[2] 角标可在此定位原文。</div>';
      return;
    }
    body.innerHTML = state.lastCitations.map((c, idx) => {
      const id = c.excerpt_id || c.citation_id || '';
      const num = c.ref_num || (idx + 1);
      const hl = state.highlightedCite === id ? ' highlight' : '';
      const docBtn = c.doc_id
        ? `<button type="button" class="btn sm ghost open-doc-btn" data-doc="${esc(c.doc_id)}">查看完整原文 →</button>`
        : '';
      const dispTitle = c.display_title || c.title || '本地资料';
      const dispText = c.display_text || c.text || '（点击下方按钮读取完整正文）';
      return `<div class="cite-card${hl}" id="card_${esc(id)}">
        <div class="chead">
          <span style="display:flex;align-items:center;min-width:0;"><span class="cite-num-badge">${num}</span><span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(dispTitle)}</span></span>
          <span style="font-weight:400;color:var(--muted-light);font-size:10.5px;flex-shrink:0;">${esc(c.source_type || '')}</span>
        </div>
        <div class="ctext" style="margin-top:6px;">${esc(dispText)}</div>
        ${docBtn ? `<div style="margin-top:6px;display:flex;justify-content:flex-end;">${docBtn}</div>` : ''}
      </div>`;
    }).join('');
    body.querySelectorAll('.open-doc-btn').forEach(btn => {
      btn.onclick = () => openDocumentReader(btn.dataset.doc);
    });
    if (state.highlightedCite) {
      const target = document.getElementById('card_' + state.highlightedCite);
      if (target) target.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
    return;
  }

  if (state.activeTab === 'reader') {
    if (state.readerLoading) {
      body.innerHTML = '<div style="padding:20px;"><span class="spinner"></span>正在读取只读文档全文、关联附件与相似案例…</div>';
      return;
    }
    if (!state.readerDoc) {
      body.innerHTML = '<div class="hint" style="padding:20px;text-align:center;">在「引用」卡片或「🔍 直查」结果中点击「📖 全文与附件」，即可在此阅读完整文档、附件解析内容与关系链。</div>';
      return;
    }
    if (state.readerDoc.error) {
      body.innerHTML = `<div class="note-item" style="color:var(--danger);">读取失败：${esc(state.readerDoc.error)}</div>`;
      return;
    }
    const d = state.readerDoc.document || {};
    const atts = d.attachments || [];
    const rels = ((state.readerDoc.related || {}).relationships) || [];
    const sims = ((state.readerDoc.similar_cases || {}).results) || [];
    let html = `<div class="sop-section">
      <div style="font-size:11px;font-family:monospace;color:var(--accent);">${esc(d.doc_id)} · ${esc(d.type || '')}</div>
      <div style="font-weight:700;margin:4px 0 8px 0;">${esc(d.title || '无标题文档')}</div>
      <div class="reader-box">${esc(d.text || '（无正文文本）')}</div>
    </div>`;
    if (atts.length) {
      html += `<div class="sop-section"><h4><span>关联附件解析 (${atts.length})</span></h4>`;
      for (const att of atts) {
        html += `<details style="margin-bottom:6px;"><summary style="cursor:pointer;font-size:12px;font-weight:600;">📎 ${esc(att.title || att.doc_id)}</summary>
          <div class="reader-box" style="margin-top:5px;">${esc(att.text || '（无文本）')}</div></details>`;
      }
      html += `</div>`;
    }
    if (sims.length) {
      html += `<div class="sop-section"><h4><span>相似历史案例 (${sims.length})</span></h4>`;
      for (const s of sims) {
        html += `<div class="note-item" style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
          <div style="min-width:0;"><div style="font-weight:600;font-size:12px;">${esc(s.title || s.doc_id)}</div></div>
          <button type="button" class="btn sm jump-doc-btn" data-doc="${esc(s.doc_id)}">查看</button>
        </div>`;
      }
      html += `</div>`;
    }
    if (rels.length) {
      html += `<div class="sop-section"><h4><span>上下游关系链 (${rels.length})</span></h4>`;
      for (const r of rels.slice(0, 10)) {
        const otherId = r.from_id === d.doc_id ? r.to_id : r.from_id;
        html += `<div class="note-item" style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
          <span style="font-size:11.5px;font-family:monospace;">${esc(r.relation)} → ${esc(otherId.slice(0, 20))}…</span>
          <button type="button" class="btn sm jump-doc-btn" data-doc="${esc(otherId)}">跳转</button>
        </div>`;
      }
      html += `</div>`;
    }
    body.innerHTML = html;
    body.querySelectorAll('.jump-doc-btn').forEach(btn => {
      btn.onclick = () => openDocumentReader(btn.dataset.doc);
    });
    return;
  }

  let html = '';
  if (state.activeCase) {
    html += `<form class="note-form" id="noteForm">
      <input type="text" id="noteInput" placeholder="记录现场观测、切片或批次备注…" />
      <button class="btn primary sm" type="submit">添加</button>
    </form>`;
    if (notes.length) {
      html += '<div style="font-size:12px;font-weight:600;color:var(--muted);margin-bottom:6px;">当前病例现场备注</div>';
      html += notes.map(n => `<div class="note-item"><div class="ts">${esc(n.timestamp)}</div><div>${esc(n.text)}</div></div>`).join('');
    }
  } else {
    html += '<div class="hint" style="margin-bottom:12px;">点击顶栏「💾 存为病例」或左侧「+ 新建病例」后可记录现场备注并导出 8D 报告。</div>';
  }
  const fbSummary = (state.feedbackStats || {}).summary || {};
  const fbItems = (state.feedbackStats || {}).items || [];
  html += `<div class="sop-section" style="margin-top:10px;">
    <h4><span>本机私有经验回流账本</span><span class="badge ok">${fbSummary.total_feedback || 0} 条</span></h4>
    <div class="hint">在任意回答右下角点击「📝 纠错/沉淀」记入本机待审账本，后续同类问题自动置顶召回。</div>
    ${fbItems.slice(0, 5).map(item => `<div class="note-item" style="margin-top:6px;">
      <div class="ts">${esc(item.created_at || '')} · ${esc(item.kind)}</div>
      <div style="font-family:monospace;font-size:11.5px;">${esc(item.feedback_id)}</div>
    </div>`).join('')}
  </div>`;
  body.innerHTML = html;
  const form = document.getElementById('noteForm');
  if (form) {
    form.onsubmit = async (e) => {
      e.preventDefault();
      const inp = document.getElementById('noteInput');
      const text = inp.value.trim();
      if (!text) return;
      await api(`/api/cases/${encodeURIComponent(state.activeCaseId)}/notes`, {
        method: 'POST', body: JSON.stringify({ text }),
      });
      state.activeCase = await api('/api/cases/' + encodeURIComponent(state.activeCaseId));
      renderInspector();
      showToast('已保存现场备注', 'ok');
    };
  }
}

function setSendingUi(active) {
  state.sending = active;
  const btn = document.getElementById('sendBtn');
  if (active) {
    btn.innerHTML = '<span>停止</span>';
    btn.className = 'btn danger send-pill';
    btn.disabled = false;
  } else {
    btn.innerHTML = '<span>发送</span><svg class="ico" style="width:13.5px;height:13.5px;" viewBox="0 0 24 24"><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>';
    btn.className = 'btn primary send-pill';
    btn.disabled = false;
  }
}

async function sendQuestion() {
  if (state.sending) {
    if (state.abortCtrl) state.abortCtrl.abort();
    return;
  }
  const input = document.getElementById('questionInput');
  const q = input.value.trim();
  if (!q) return;
  input.value = '';
  autoResizeInput();
  state.liveEvents = [{ message: '提交问题至本机工作台…' }];
  state.abortCtrl = new AbortController();
  setSendingUi(true);
  renderChat();

  const payload = {
    question: q,
    mode: state.mode,
    case_id: state.activeCaseId,
    history: state.activeCaseId ? undefined : state.ephemeralHistory.slice(-8),
  };

  try {
    const res = await fetch('/api/answer/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify(payload),
      signal: state.abortCtrl.signal,
    });
    if (res.status === 401) {
      document.getElementById('authModal').classList.add('open');
      throw new Error('需要输入车间访问口令');
    }
    if (!res.ok) {
      const errJson = await res.json().catch(() => ({}));
      throw new Error(errJson.error || ('HTTP ' + res.status));
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';
    let finalResp = null;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let sepIdx;
      while ((sepIdx = buffer.indexOf('\n\n')) !== -1) {
        const block = buffer.slice(0, sepIdx);
        buffer = buffer.slice(sepIdx + 2);
        let evName = 'message';
        let dataStr = '';
        for (const line of block.split('\n')) {
          if (line.startsWith('event:')) evName = line.slice(6).trim();
          else if (line.startsWith('data:')) dataStr += line.slice(5).trim();
        }
        if (!dataStr) continue;
        const parsed = JSON.parse(dataStr);
        if (evName === 'step') {
          state.liveEvents.push(parsed);
          const stepBox = document.getElementById('liveStepBox');
          if (stepBox) {
            stepBox.innerHTML = state.liveEvents.map(ev =>
              `<div class="live-step"><span class="dot"></span><span>${esc(ev.message || ev.tool || '')}</span></div>`
            ).join('');
          }
        } else if (evName === 'done') {
          finalResp = parsed;
        } else if (evName === 'error') {
          throw new Error(parsed.error || 'stream_error');
        }
      }
    }

    if (!finalResp) throw new Error('empty_stream_response');
    const r = finalResp.result || {};
    const turn = {
      question: q,
      status: finalResp.status,
      route: (r.workflow || {}).route,
      answer_mode: r.answer_mode,
      evidence_status: r.evidence_status,
      data_egress: finalResp.data_egress,
      answer: r.answer || '',
      citations: r.citations || [],
      missing_information: r.missing_information || [],
      clarifying_questions: r.clarifying_questions || [],
      sop: finalResp.sop || null,
      recalled_experience: finalResp.recalled_experience || [],
      agent_trace: r.agent_trace || [],
      result_fingerprint: r.result_fingerprint || null,
      elapsed_ms: finalResp.elapsed_ms,
      total_tokens: ((r.model || {}).usage || {}).total_tokens || 0,
      fallback_reason: (r.model || {}).fallback_reason || null,
    };
    if (state.activeCaseId) {
      state.activeCase = await api('/api/cases/' + encodeURIComponent(state.activeCaseId));
      if (state.activeCase.turns && state.activeCase.turns.length) {
        const last = state.activeCase.turns[state.activeCase.turns.length - 1];
        last.answer = turn.answer;
        last.citations = turn.citations;
        last.recalled_experience = turn.recalled_experience;
        last.elapsed_ms = turn.elapsed_ms;
        last.total_tokens = turn.total_tokens;
        last.fallback_reason = turn.fallback_reason;
      }
      syncTopbarActions();
      await loadCases();
    } else {
      state.ephemeralTurns.push(turn);
      state.ephemeralHistory.push({ role: 'user', content: q });
      state.ephemeralHistory.push({ role: 'assistant', content: turn.answer.slice(0, 2800) });
      syncTopbarActions();
      await loadCases();
    }
    state.lastCitations = turn.citations;
    state.lastMissing = turn.missing_information;
    state.lastClarifying = turn.clarifying_questions;
    state.lastSop = turn.sop;
    if (turn.sop && turn.sop.hypotheses && turn.sop.hypotheses.length) {
      state.activeTab = 'sop';
      document.getElementById('appRoot').classList.remove('inspector-collapsed');
    } else if (turn.citations && turn.citations.length) {
      state.activeTab = 'citations';
    }
    state.highlightedCite = null;
  } catch (e) {
    if (e.name === 'AbortError') {
      input.value = q;
      autoResizeInput();
      showToast('已停止生成，原问题已回填输入框');
    } else {
      showToast('请求失败：' + e.message, 'error');
    }
  } finally {
    state.abortCtrl = null;
    state.liveEvents = [];
    setSendingUi(false);
    renderChat();
    renderInspector();
  }
}

async function uploadCaseFile(file) {
  if (!file) return;
  if (file.size > 12 * 1024 * 1024) { showToast('单个文件不能超过 12 MB', 'error'); return; }
  if (!state.activeCaseId) {
    const cid = newCaseId();
    await api('/api/cases', { method: 'POST', body: JSON.stringify({ case_id: cid, title: file.name }) });
    await selectCase(cid);
  }
  const btn = document.getElementById('uploadFileBtn');
  const camBtn = document.getElementById('cameraSnapBtn');
  const origHtml = btn.innerHTML;
  btn.disabled = true;
  if (camBtn) camBtn.disabled = true;
  btn.innerHTML = '<span class="spinner" style="margin:0;"></span>';
  try {
    const buf = await file.arrayBuffer();
    let binary = '';
    const bytes = new Uint8Array(buf);
    for (let i = 0; i < bytes.length; i += 8192) {
      binary += String.fromCharCode(...bytes.subarray(i, i + 8192));
    }
    const entry = await api(`/api/cases/${encodeURIComponent(state.activeCaseId)}/files`, {
      method: 'POST',
      body: JSON.stringify({ filename: file.name, content_base64: btoa(binary) }),
    });
    state.activeCase = await api('/api/cases/' + encodeURIComponent(state.activeCaseId));
    renderCaseFilesBar();
    await loadCases();
    showToast(`已解析并挂载 ${entry.filename}（${entry.chars} 字）`, 'ok');
  } catch (err) {
    showToast('文件解析失败：' + err.message, 'error');
  } finally {
    btn.disabled = false;
    if (camBtn) camBtn.disabled = false;
    btn.innerHTML = origHtml;
  }
}

// Drag & Drop anywhere on window
let dragDepth = 0;
window.addEventListener('dragenter', (e) => {
  if (e.dataTransfer && Array.from(e.dataTransfer.types || []).includes('Files')) {
    e.preventDefault();
    dragDepth++;
    document.getElementById('dropOverlay').classList.add('active');
  }
});
window.addEventListener('dragover', (e) => {
  if (dragDepth > 0) e.preventDefault();
});
window.addEventListener('dragleave', () => {
  if (dragDepth > 0) dragDepth--;
  if (dragDepth === 0) document.getElementById('dropOverlay').classList.remove('active');
});
window.addEventListener('drop', async (e) => {
  e.preventDefault();
  dragDepth = 0;
  document.getElementById('dropOverlay').classList.remove('active');
  const files = e.dataTransfer && e.dataTransfer.files;
  if (files && files.length) {
    switchView('chat');
    for (const f of Array.from(files).slice(0, 4)) {
      await uploadCaseFile(f);
    }
  }
});

// Direct search pane
document.getElementById('searchForm').onsubmit = async (e) => {
  e.preventDefault();
  const q = document.getElementById('searchInput').value.trim();
  const dt = document.getElementById('searchDocType').value;
  const box = document.getElementById('searchResults');
  box.innerHTML = '<div style="padding:20px;"><span class="spinner"></span>正在检索本地 Catalog…</div>';
  try {
    const params = new URLSearchParams({ q, limit: '25' });
    if (dt) params.set('doc_type', dt);
    const data = await api('/api/search?' + params.toString());
    const items = data.results || [];
    if (!items.length) {
      box.innerHTML = '<div class="hint" style="padding:24px;text-align:center;">未找到匹配记录，请尝试放宽关键词或切换文档类型。</div>';
      return;
    }
    box.innerHTML = `<div class="hint" style="margin-bottom:10px;">共命中 ${data.total || items.length} 篇文档（展示前 ${items.length} 条）：</div>`
      + items.map(it => `<div class="search-hit">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <div>
            <span class="badge">${esc(it.type || '')}</span>
            <strong style="margin-left:6px;">${esc(it.title || it.doc_id)}</strong>
          </div>
          <div style="display:flex;gap:6px;">
            <button type="button" class="btn sm hit-read-btn" data-doc="${esc(it.doc_id)}">📖 阅读全文与附件</button>
            <button type="button" class="btn sm hit-ask-btn" data-doc="${esc(it.doc_id)}">💬 追问此文档</button>
          </div>
        </div>
        <div style="font-size:12px;color:var(--muted);margin-top:6px;">${esc(it.preview || it.snippet || it.summary || it.doc_id)}</div>
      </div>`).join('');
    box.querySelectorAll('.hit-read-btn').forEach(btn => {
      btn.onclick = () => openDocumentReader(btn.dataset.doc);
    });
    box.querySelectorAll('.hit-ask-btn').forEach(btn => {
      btn.onclick = () => {
        switchView('chat');
        document.getElementById('questionInput').value = `读取文档及附件 ${btn.dataset.doc}`;
        autoResizeInput();
        sendQuestion();
      };
    });
  } catch (err) {
    box.innerHTML = `<div style="color:var(--danger);padding:16px;">检索失败：${esc(err.message)}</div>`;
  }
};

// Feedback modal
function openFeedbackModal(turn) {
  state.feedbackTargetTurn = turn;
  document.getElementById('fbText').value = '';
  document.getElementById('feedbackModal').classList.add('open');
  document.getElementById('fbText').focus();
}
document.getElementById('closeFbBtn').onclick = () => document.getElementById('feedbackModal').classList.remove('open');
document.getElementById('submitFbBtn').onclick = async () => {
  const turn = state.feedbackTargetTurn;
  if (!turn) return;
  const text = document.getElementById('fbText').value.trim();
  if (!text) { showToast('请填写核实结论或纠错说明', 'error'); return; }
  try {
    const receipt = await api('/api/feedback', {
      method: 'POST',
      body: JSON.stringify({
        kind: document.getElementById('fbKind').value,
        text,
        turn: {
          result_fingerprint: turn.result_fingerprint,
          answer_mode: turn.answer_mode,
          evidence_status: turn.evidence_status,
          citations: (turn.citations || []).map(c => ({ excerpt_id: c.excerpt_id || c.citation_id })),
        },
      }),
    });
    state.feedbackStats = await api('/api/feedback').catch(() => state.feedbackStats);
    document.getElementById('feedbackModal').classList.remove('open');
    state.activeTab = 'notes';
    renderInspector();
    showToast(`已写入私有回流账本：${receipt.feedback_id}`, 'ok');
  } catch (e) {
    showToast('提交失败：' + e.message, 'error');
  }
};

// Case inline rename, instant create, promote ephemeral session
document.getElementById('newCaseBtn').onclick = async () => {
  const cid = newCaseId();
  try {
    await api('/api/cases', { method: 'POST', body: JSON.stringify({ case_id: cid }) });
    await selectCase(cid);
    switchView('chat');
    showToast(`已新建病例 ${cid}`, 'ok');
  } catch (e) {
    showToast('创建失败：' + e.message, 'error');
  }
};
document.getElementById('promoteCaseBtn').onclick = async () => {
  if (!state.ephemeralTurns.length) return;
  const cid = newCaseId();
  try {
    await api('/api/cases', {
      method: 'POST',
      body: JSON.stringify({
        case_id: cid,
        turns: state.ephemeralTurns,
        history: state.ephemeralHistory,
      }),
    });
    state.ephemeralTurns = [];
    state.ephemeralHistory = [];
    await selectCase(cid);
    showToast(`已将临时会话存为病例 ${cid}`, 'ok');
  } catch (e) {
    showToast('保存失败：' + e.message, 'error');
  }
};
const titleInputEl = document.getElementById('activeCaseTitleInput');
async function commitTitleRename() {
  if (!state.activeCaseId || state.deletingCaseId === state.activeCaseId) return;
  const newTitle = titleInputEl.value.trim();
  if (!newTitle || newTitle === (state.activeCase.title || '')) return;
  try {
    state.activeCase = await api(`/api/cases/${encodeURIComponent(state.activeCaseId)}/rename`, {
      method: 'POST', body: JSON.stringify({ title: newTitle }),
    });
    await loadCases();
    showToast('病例标题已更新', 'ok');
  } catch (e) {
    showToast('改名失败：' + e.message, 'error');
  }
}
titleInputEl.addEventListener('blur', commitTitleRename);
titleInputEl.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') { e.preventDefault(); titleInputEl.blur(); }
});

document.getElementById('caseFilterInput').addEventListener('input', (e) => {
  state.caseFilter = e.target.value;
  renderCaseList();
});

// Topbar & sidebar actions
document.getElementById('toggleInspectorBtn').onclick = () => {
  document.getElementById('appRoot').classList.toggle('inspector-collapsed');
};
document.getElementById('closeInspectorBtn').onclick = () => {
  document.getElementById('appRoot').classList.add('inspector-collapsed');
};
const moreMenuEl = document.getElementById('sideMoreMenu');
const topMoreMenuEl = document.getElementById('topMoreMenu');
document.getElementById('moreMenuBtn').onclick = (e) => {
  e.stopPropagation();
  topMoreMenuEl.classList.remove('open');
  moreMenuEl.classList.toggle('open');
};
document.getElementById('topMoreBtn').onclick = (e) => {
  e.stopPropagation();
  moreMenuEl.classList.remove('open');
  topMoreMenuEl.classList.toggle('open');
};
document.addEventListener('click', (e) => {
  if (moreMenuEl.classList.contains('open') && !moreMenuEl.contains(e.target) && !e.target.closest('#moreMenuBtn')) {
    moreMenuEl.classList.remove('open');
  }
  if (topMoreMenuEl.classList.contains('open') && !topMoreMenuEl.contains(e.target) && !e.target.closest('#topMoreBtn')) {
    topMoreMenuEl.classList.remove('open');
  }
});
['openDoctorBtn', 'openMcpInfoBtn', 'createShortcutBtn', 'shutdownBtn'].forEach(id => {
  document.getElementById(id).addEventListener('click', () => moreMenuEl.classList.remove('open'));
});
['exportReportBtn', 'clearHistoryBtn'].forEach(id => {
  document.getElementById(id).addEventListener('click', () => topMoreMenuEl.classList.remove('open'));
});
document.getElementById('createShortcutBtn').onclick = async () => {
  try {
    const res = await api('/api/desktop-shortcut', { method: 'POST', body: '{}' });
    showToast('桌面快捷方式已创建：' + res.shortcut_path, 'ok');
  } catch (e) {
    showToast('创建快捷方式失败：' + e.message, 'error');
  }
};
document.getElementById('shutdownBtn').onclick = async () => {
  if (!confirm('确定停止本机后台工作台服务吗？')) return;
  try {
    await api('/api/shutdown', { method: 'POST', body: '{}' });
    document.body.innerHTML = '<div style="display:flex;height:100vh;align-items:center;justify-content:center;font-family:sans-serif;color:#475569;"><h2>PCB 压合排查工作台服务已安全停止，可直接关闭此窗口。</h2></div>';
    window.close();
  } catch (e) {
    showToast('停止失败：' + e.message, 'error');
  }
};

document.getElementById('viewChatBtn').onclick = () => switchView('chat');
document.getElementById('viewSearchBtn').onclick = () => switchView('search');
document.getElementById('sendBtn').onclick = sendQuestion;
document.getElementById('questionInput').addEventListener('input', autoResizeInput);
document.getElementById('questionInput').addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    sendQuestion();
  }
});
document.getElementById('modeAgentBtn').onclick = () => {
  state.mode = 'agent';
  document.getElementById('modeAgentBtn').className = 'active';
  document.getElementById('modeLocalBtn').className = '';
};
document.getElementById('modeLocalBtn').onclick = () => {
  state.mode = 'local';
  document.getElementById('modeLocalBtn').className = 'active';
  document.getElementById('modeAgentBtn').className = '';
};
document.getElementById('tabSop').onclick = () => { state.activeTab = 'sop'; renderInspector(); };
document.getElementById('tabRca').onclick = () => { state.activeTab = 'rca'; renderInspector(); };
document.getElementById('tabCitations').onclick = () => { state.activeTab = 'citations'; renderInspector(); };
document.getElementById('tabReader').onclick = () => { state.activeTab = 'reader'; renderInspector(); };
document.getElementById('tabNotes').onclick = () => { state.activeTab = 'notes'; renderInspector(); };

// Lamination & Stackup Calculator Modal
let calcActiveTab = 'press';
let lastCalcSummary = '';

function switchCalcTab(tab) {
  calcActiveTab = tab;
  document.getElementById('calcTabPress').className = tab === 'press' ? 'active' : '';
  document.getElementById('calcTabSym').className = tab === 'sym' ? 'active' : '';
  document.getElementById('calcTabMat').className = tab === 'mat' ? 'active' : '';
  document.getElementById('calcPanePress').style.display = tab === 'press' ? 'block' : 'none';
  document.getElementById('calcPaneSym').style.display = tab === 'sym' ? 'block' : 'none';
  document.getElementById('calcPaneMat').style.display = tab === 'mat' ? 'block' : 'none';
  if (tab === 'press') computePressOut();
  if (tab === 'sym') computeSymmetry();
}

function computePressOut() {
  const n = Math.max(1, parseInt(document.getElementById('calcPpCount').value, 10) || 1);
  const tPp = Math.max(10, parseFloat(document.getElementById('calcPpThick').value) || 76);
  const rc = Math.max(30, Math.min(90, parseFloat(document.getElementById('calcPpRc').value) || 65));
  const topOz = Math.max(0, parseFloat(document.getElementById('calcTopCuOz').value) || 0);
  const botOz = Math.max(0, parseFloat(document.getElementById('calcBotCuOz').value) || 0);
  const topRc = Math.max(0, Math.min(100, parseFloat(document.getElementById('calcTopRc').value) || 0));
  const botRc = Math.max(0, Math.min(100, parseFloat(document.getElementById('calcBotRc').value) || 0));

  const topCuUm = topOz * 35.0;
  const botCuUm = botOz * 35.0;
  const fillTop = topCuUm * (1 - topRc / 100.0);
  const fillBot = botCuUm * (1 - botRc / 100.0);
  const fillLoss = fillTop + fillBot;
  const nominalTotal = n * tPp;
  const pressedUm = Math.max(0, nominalTotal - fillLoss);
  const pressedMil = pressedUm / 25.4;
  const fillRatio = nominalTotal > 0 ? (fillLoss / nominalTotal) * 100.0 : 0;

  let statusHtml = '<span class="badge ok">✅ 树脂填充裕量正常</span>';
  let advice = '压后介质厚与填胶占比处于常规安全区间。';
  if (pressedUm < 50 || fillRatio > 38) {
    statusHtml = '<span class="badge danger">⚠️ 缺胶 / 白斑 / 织布显露高风险</span>';
    advice = '填铜消耗占比偏高或剩余介质厚 < 50μm，建议增加 PP 张数或改用高 RC% 规格（如 1080/106）。';
  } else if (fillRatio < 10 && rc >= 68 && n >= 2) {
    statusHtml = '<span class="badge warn">💡 注意板边流胶过快与厚度偏薄风险</span>';
    advice = '相邻残铜率较高且 PP 含胶量高，压合升温/加压窗口需关注板边流胶与厚薄不均。';
  }

  lastCalcSummary = `【压合介质厚估算】${n}×PP(${tPp}μm, RC ${rc}%)，上下内层 ${topOz}oz(残铜${topRc}%) / ${botOz}oz(残铜${botRc}%) → 填铜损耗 ${fillLoss.toFixed(1)}μm，估算压后介质厚 ${pressedUm.toFixed(1)}μm (${pressedMil.toFixed(2)} mil)，填胶占比 ${fillRatio.toFixed(1)}%（${advice}）`;
  document.getElementById('calcPressResult').innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
      <strong>估算压后介质厚度：${pressedUm.toFixed(1)} μm（${pressedMil.toFixed(2)} mil）</strong>
      ${statusHtml}
    </div>
    <div class="hint">
      标称总厚：${nominalTotal.toFixed(1)} μm ｜ 填铜消耗：${fillLoss.toFixed(1)} μm（上 ${fillTop.toFixed(1)} + 下 ${fillBot.toFixed(1)}）｜ 填胶占比：${fillRatio.toFixed(1)}%<br/>
      ${esc(advice)}
    </div>`;
}

function computeSymmetry() {
  const parseNums = (raw) => String(raw || '').split(/[,，\s]+/).map(s => parseFloat(s)).filter(v => !Number.isNaN(v) && v >= 0);
  const cu = parseNums(document.getElementById('calcSymCu').value);
  const dk = parseNums(document.getElementById('calcSymDk').value);
  const cuIssues = [];
  const dkIssues = [];
  for (let i = 0; i < Math.floor(cu.length / 2); i++) {
    const j = cu.length - 1 - i;
    if (Math.abs(cu[i] - cu[j]) > 0.01) cuIssues.push(`L${i + 1}(${cu[i]}oz) ≠ L${j + 1}(${cu[j]}oz)`);
  }
  for (let i = 0; i < Math.floor(dk.length / 2); i++) {
    const j = dk.length - 1 - i;
    if (Math.abs(dk[i] - dk[j]) > 5) dkIssues.push(`D${i + 1}(${dk[i]}μm) ≠ D${j + 1}(${dk[j]}μm)`);
  }
  const totalUm = cu.reduce((a, b) => a + b * 35.0, 0) + dk.reduce((a, b) => a + b, 0);
  const totalMm = totalUm / 1000.0;
  const ok = cuIssues.length === 0 && dkIssues.length === 0 && cu.length >= 2;

  lastCalcSummary = `【叠构对称性检查】${cu.length}层板，估算总厚 ${totalMm.toFixed(3)}mm (${(totalUm / 25.4).toFixed(1)}mil)：${ok ? '铜厚与介质首尾完全对称' : ('存在不对称项：' + [...cuIssues, ...dkIssues].join('；'))}`;
  document.getElementById('calcSymResult').innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
      <strong>${cu.length} 层板 · 估算总厚 ${totalMm.toFixed(3)} mm（${(totalUm / 25.4).toFixed(1)} mil）</strong>
      <span class="badge ${ok ? 'ok' : 'danger'}">${ok ? '✅ 叠构首尾对称' : '⚠️ 存在不对称（板弯板翘风险）'}</span>
    </div>
    <div class="hint">
      ${ok
        ? '上下对称层铜厚与介质厚一致，热膨胀应力平衡良好。'
        : ('不对称明细：' + esc([...cuIssues, ...dkIssues].join(' ； ')))}
    </div>`;
}

document.getElementById('openCalcBtn').onclick = () => {
  document.getElementById('calcModal').classList.add('open');
  switchCalcTab(calcActiveTab);
};
document.getElementById('closeCalcBtn').onclick = () => document.getElementById('calcModal').classList.remove('open');
document.getElementById('calcTabPress').onclick = () => switchCalcTab('press');
document.getElementById('calcTabSym').onclick = () => switchCalcTab('sym');
document.getElementById('calcTabMat').onclick = () => switchCalcTab('mat');

document.getElementById('calcPpPreset').onchange = (e) => {
  if (e.target.value !== 'custom') {
    const [, th, rc] = e.target.value.split('|');
    document.getElementById('calcPpThick').value = th;
    document.getElementById('calcPpRc').value = rc;
  }
  computePressOut();
};
['calcPpCount','calcPpThick','calcPpRc','calcTopCuOz','calcTopRc','calcBotCuOz','calcBotRc'].forEach(id => {
  document.getElementById(id).addEventListener('input', computePressOut);
});
['calcSymCu','calcSymDk'].forEach(id => {
  document.getElementById(id).addEventListener('input', computeSymmetry);
});
document.querySelectorAll('.sym-preset').forEach(btn => {
  btn.onclick = () => {
    document.getElementById('calcSymCu').value = btn.dataset.cu;
    document.getElementById('calcSymDk').value = btn.dataset.dk;
    computeSymmetry();
  };
});
document.getElementById('calcMatSearchBtn').onclick = async () => {
  const mat = document.getElementById('calcMatInput').value.trim();
  if (!mat) { showToast('请输入板材型号', 'error'); return; }
  const box = document.getElementById('calcMatResults');
  box.innerHTML = '<span class="spinner"></span>正在检索本机只读 Catalog…';
  try {
    const data = await api('/api/search?' + new URLSearchParams({ q: `${mat} 压合 温度 压力 升温`, limit: '8' }).toString());
    const hits = data.results || [];
    if (!hits.length) {
      box.innerHTML = `<div class="hint">库内暂未匹配到「${esc(mat)}」的压合参数记录。</div>`;
      return;
    }
    lastCalcSummary = `【历史板材压合参考】检索「${mat}」命中 ${hits.length} 篇记录（首选：${hits[0].title || hits[0].doc_id}）`;
    box.innerHTML = hits.map(it => `<div class="note-item" style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;">
      <div style="min-width:0;">
        <div style="font-weight:600;font-size:12px;">${esc(it.title || it.doc_id)}</div>
        <div class="hint" style="margin-top:3px;">${esc((it.preview || it.snippet || it.summary || '').slice(0, 140))}</div>
      </div>
      <button type="button" class="btn sm calc-open-doc" data-doc="${esc(it.doc_id)}" style="flex-shrink:0;">📖 原文</button>
    </div>`).join('');
    box.querySelectorAll('.calc-open-doc').forEach(b => {
      b.onclick = () => {
        document.getElementById('calcModal').classList.remove('open');
        openDocumentReader(b.dataset.doc);
      };
    });
  } catch (err) {
    box.innerHTML = `<div style="color:var(--danger);">检索失败：${esc(err.message)}</div>`;
  }
};
document.getElementById('calcToNoteBtn').onclick = async () => {
  if (!lastCalcSummary) return;
  try {
    let cid = state.activeCaseId;
    if (!cid) {
      cid = newCaseId();
      await api('/api/cases', { method: 'POST', body: JSON.stringify({ case_id: cid, title: '压合叠构计算记录' }) });
      await selectCase(cid);
    }
    await api(`/api/cases/${encodeURIComponent(cid)}/notes`, { method: 'POST', body: JSON.stringify({ text: lastCalcSummary }) });
    state.activeCase = await api('/api/cases/' + encodeURIComponent(cid));
    renderInspector();
    showToast('计算结果已写入当前病例备注', 'ok');
  } catch (e) {
    showToast('写入失败：' + e.message, 'error');
  }
};
document.getElementById('calcToChatBtn').onclick = () => {
  if (!lastCalcSummary) return;
  document.getElementById('calcModal').classList.remove('open');
  switchView('chat');
  const inp = document.getElementById('questionInput');
  inp.value = `${lastCalcSummary}\n请结合以上叠构/填胶估算结果分析潜在压合异常风险与排查方向：`;
  autoResizeInput();
  inp.focus();
};
document.getElementById('refreshCasesBtn').onclick = async () => { await loadCases(); showToast('病例列表已刷新'); };
document.getElementById('clearHistoryBtn').onclick = async () => {
  if (state.activeCaseId) {
    await api(`/api/cases/${encodeURIComponent(state.activeCaseId)}/clear`, { method: 'POST', body: '{}' });
    state.activeCase = await api('/api/cases/' + encodeURIComponent(state.activeCaseId));
  } else {
    state.ephemeralHistory = [];
  }
  showToast('对话上下文已清空（展示记录保留）', 'ok');
};
document.getElementById('exportReportBtn').onclick = () => {
  if (!state.activeCaseId) return;
  const tok = (localStorage.getItem('pcb_wb_token') || '').trim();
  const qs = tok ? ('?token=' + encodeURIComponent(tok)) : '';
  window.location.href = `/api/cases/${encodeURIComponent(state.activeCaseId)}/report${qs}`;
};
document.getElementById('print8dBtn').onclick = () => {
  if (!state.activeCaseId) return;
  const tok = (localStorage.getItem('pcb_wb_token') || '').trim();
  const qs = tok ? ('?token=' + encodeURIComponent(tok)) : '';
  window.open(`/api/cases/${encodeURIComponent(state.activeCaseId)}/report.html${qs}`, '_blank');
};
document.getElementById('cameraSnapBtn').onclick = () => document.getElementById('cameraSnapInput').click();
document.getElementById('cameraSnapInput').onchange = async (e) => {
  const file = e.target.files && e.target.files[0];
  e.target.value = '';
  if (file) await uploadCaseFile(file);
};

// Optional Vision defect / microsection analysis (explicit opt-in per photo)
document.getElementById('visionSnapBtn').onclick = () => {
  document.getElementById('visionFileInput').click();
};
document.getElementById('visionFileInput').onchange = async (e) => {
  const file = e.target.files && e.target.files[0];
  e.target.value = '';
  if (!file) return;
  if (file.size > 8 * 1024 * 1024) { showToast('视觉识图单张图片不能超过 8 MB', 'error'); return; }
  const btn = document.getElementById('visionSnapBtn');
  const origHtml = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner" style="margin:0;"></span>';
  try {
    const buf = await file.arrayBuffer();
    let bin = '';
    const bytes = new Uint8Array(buf);
    for (let i = 0; i < bytes.length; i += 8192) bin += String.fromCharCode(...bytes.subarray(i, i + 8192));
    const curPrompt = document.getElementById('questionInput').value.trim();
    const res = await api('/api/vision/analyze', {
      method: 'POST',
      body: JSON.stringify({
        image_base64: btoa(bin),
        mime_type: file.type || 'image/jpeg',
        prompt: curPrompt,
      }),
    });
    const inp = document.getElementById('questionInput');
    inp.value = `【现场照片视觉初筛（${file.name}）】\n${res.analysis}\n\n请结合本机 PCB 压合知识库，进一步排查上述现象的根因与核实方向：`;
    autoResizeInput();
    inp.focus();
    showToast(`视觉初筛完成（${res.model}），已填入输入框，确认后可发送查证`, 'ok');
  } catch (err) {
    showToast('视觉识图失败：' + err.message, 'error');
  } finally {
    btn.disabled = false;
    btn.innerHTML = origHtml;
  }
};

// Shop-floor hands-free Voice Input (Web Speech API zh-CN)
let voiceRecog = null;
let voiceListening = false;
document.getElementById('voiceInputBtn').onclick = () => {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) {
    showToast('当前浏览器不支持内置语音识别，建议使用 Chrome / Edge 浏览器', 'error');
    return;
  }
  const btn = document.getElementById('voiceInputBtn');
  if (voiceListening && voiceRecog) {
    voiceRecog.stop();
    return;
  }
  const inp = document.getElementById('questionInput');
  const baseText = inp.value;
  voiceRecog = new SR();
  voiceRecog.lang = 'zh-CN';
  voiceRecog.interimResults = true;
  voiceRecog.continuous = false;
  voiceRecog.onstart = () => {
    voiceListening = true;
    btn.style.color = 'var(--danger)';
    btn.style.background = 'var(--danger-bg)';
    showToast('正在聆听普通话语音…说完自动停止');
  };
  voiceRecog.onresult = (ev) => {
    let spoken = '';
    for (let i = 0; i < ev.results.length; i++) spoken += ev.results[i][0].transcript;
    inp.value = (baseText ? baseText + ' ' : '') + spoken;
    autoResizeInput();
  };
  voiceRecog.onerror = (ev) => {
    showToast('语音识别提示：' + (ev.error || '未检测到声音'), 'error');
  };
  voiceRecog.onend = () => {
    voiceListening = false;
    btn.style.color = '';
    btn.style.background = '';
    inp.focus();
  };
  voiceRecog.start();
};
document.querySelectorAll('#shopChips .shop-chip').forEach(btn => {
  btn.onclick = () => {
    const inp = document.getElementById('questionInput');
    inp.value = (inp.value ? inp.value + '' : '') + btn.dataset.insert;
    autoResizeInput();
    inp.focus();
  };
});
document.querySelectorAll('#mobileNav button').forEach(btn => {
  btn.onclick = () => setMobilePane(btn.dataset.mpane);
});
document.getElementById('saveAuthTokenBtn').onclick = async () => {
  const tok = document.getElementById('authTokenInput').value.trim();
  if (!tok) { showToast('请输入访问口令', 'error'); return; }
  localStorage.setItem('pcb_wb_token', tok);
  document.getElementById('authModal').classList.remove('open');
  await loadHealthAndProfile();
  await loadCases();
  showToast('口令验证成功', 'ok');
};
let mobActiveTab = 'tunnel';
let mobShowPlainToken = false;

function switchMobTab(tab) {
  mobActiveTab = tab;
  document.getElementById('mobTabTunnel').className = tab === 'tunnel' ? 'active' : '';
  document.getElementById('mobTabLan').className = tab === 'lan' ? 'active' : '';
  document.getElementById('mobPaneTunnel').style.display = tab === 'tunnel' ? 'block' : 'none';
  document.getElementById('mobPaneLan').style.display = tab === 'lan' ? 'block' : 'none';
  const saveBtn = document.getElementById('saveMobileCfgBtn');
  if (saveBtn) saveBtn.style.display = (tab === 'lan' && saveBtn.dataset.canEdit === '1') ? 'inline-flex' : 'none';
}
document.getElementById('mobTabTunnel').onclick = () => switchMobTab('tunnel');
document.getElementById('mobTabLan').onclick = () => switchMobTab('lan');

function renderMobTunnelPane(info) {
  const box = document.getElementById('mobTunnelBody');
  const t = info.tunnel || {};
  const cp = info.custom_public || {};
  const canEdit = !!info.is_loopback_client;
  const tok = info.plain_token || '';
  const maskedTok = mobShowPlainToken ? tok : (info.token_hint || '••••••••');

  const activeObj = (t.running && t.url) ? {
    kind: 'tunnel',
    label: t.provider === 'tailscale_funnel' ? 'Tailscale Funnel 永久固定域名在线' : `临时公网通道在线 (${t.provider || 'HTTPS'})`,
    url: t.url,
    pairing_url: t.pairing_url,
    v1_base_url: t.v1_base_url,
    qr_svg: t.qr_svg,
  } : (cp.url ? {
    kind: 'custom',
    label: '固定公网域名已绑定（扫码自动写入 HttpOnly Cookie）',
    url: cp.url,
    pairing_url: cp.pairing_url,
    v1_base_url: cp.v1_base_url,
    qr_svg: cp.qr_svg,
  } : null);

  let activeCardHtml = '';
  if (activeObj) {
    const fullSummary = `API 地址 (Base URL): ${activeObj.v1_base_url}\nAPI Key: ${tok}\n模型 ID: pcb-agent\n手机扫码免密入口: ${activeObj.pairing_url}`;
    activeCardHtml = `
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:9px 12px;border-radius:9px;background:var(--ok-bg);border:1px solid #bbf7d0;margin-bottom:10px;">
        <div style="font-size:12.5px;color:var(--ok);font-weight:600;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">
          ${esc(activeObj.label)} · ${esc(activeObj.url)}
        </div>
        <div style="display:flex;gap:5px;flex-shrink:0;">
          ${canEdit ? '<button type="button" class="btn sm" id="revokeMobTokBtn" title="重新生成配对码，已登录旧手机将立即失效">重置配对码</button>' : ''}
          ${(canEdit && activeObj.kind === 'tunnel') ? '<button type="button" class="btn sm danger" id="stopTunnelBtn">停止通道</button>' : ''}
        </div>
      </div>
      <div class="qr-card" style="margin-top:0;margin-bottom:10px;">
        ${activeObj.qr_svg ? `<div class="qr-box">${activeObj.qr_svg}</div>` : ''}
        <div style="flex:1;min-width:210px;">
          <div style="font-weight:700;font-size:13.5px;margin-bottom:4px;">手机浏览器扫码免密直连（HttpOnly Cookie）</div>
          <div class="hint" style="margin:0 0 9px 0;line-height:1.55;">
            1. 手机自带相机/浏览器扫码 <code>/connect/…</code> 即自动写入免密会话<br/>
            2. 点「添加到主屏幕」即变车间 App；刷新、下报告不掉登录
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;">
            <button type="button" class="btn sm primary" id="copyTunPairBtn">复制免密扫码链接</button>
            <button type="button" class="btn sm" id="copyTunAllBtn">复制 Kelivo 全部参数</button>
          </div>
        </div>
      </div>
      <div class="sop-section" style="margin-bottom:10px;">
        <h4><span>Kelivo / RikkaHub / Chatbox 手机 App 接入参数</span><span class="badge ok">OpenAI /v1</span></h4>
        <div style="display:flex;flex-direction:column;gap:5px;font-size:12px;">
          <div class="trace-box" style="margin:0;display:flex;justify-content:space-between;align-items:center;gap:8px;">
            <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;"><strong>Base URL：</strong>${esc(activeObj.v1_base_url)}</span>
            <button type="button" class="btn sm" id="copyTunV1Btn">复制</button>
          </div>
          <div class="trace-box" style="margin:0;display:flex;justify-content:space-between;align-items:center;gap:8px;">
            <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;"><strong>API Key：</strong>${esc(maskedTok)}</span>
            <div style="display:flex;gap:4px;flex-shrink:0;">
              <button type="button" class="btn sm" id="toggleTunTokBtn">${mobShowPlainToken ? '隐藏' : '显示'}</button>
              <button type="button" class="btn sm" id="copyTunKeyBtn">复制</button>
            </div>
          </div>
          <div class="trace-box" style="margin:0;display:flex;justify-content:space-between;align-items:center;gap:8px;">
            <span><strong>模型 ID：</strong><code>pcb-agent</code>（脱敏推理） / <code>pcb-local</code>（纯离线）</span>
            <button type="button" class="btn sm" id="copyTunModelBtn">复制</button>
          </div>
        </div>
      </div>`;
    box.dataset.fullSummary = fullSummary;
  }

  const errNote = (t.error && !t.running)
    ? `<div class="note-item" style="background:var(--danger-bg);border-color:#fecaca;color:var(--danger);margin-bottom:10px;word-break:break-all;">
         隧道提示：${esc(t.error)}
       </div>`
    : '';

  box.innerHTML = `
    ${activeCardHtml}
    ${errNote}
    <div class="sop-section" style="margin-bottom:10px;">
      <h4><span>方式 A：绑定固定公网地址（国内推荐 · cpolar / Cloudflare / FRP / 厂内反代）</span></h4>
      <div class="hint" style="margin:0 0 8px 0;">
        适合中国大陆 4G/5G 秒开：将 <code>cpolar</code>（国内节点）、<code>Cloudflare Named Tunnel</code> 或反代指向 <code>127.0.0.1:${esc(info.port)}</code> 后，把 HTTPS 域名填在下方即可自动生成受控扫码二维码：
      </div>
      <div style="display:flex;gap:6px;">
        <input type="text" id="customPublicUrlInput" value="${esc(cp.url || '')}" placeholder="例如 https://xxxx.r12.cpolar.top 或 https://pcb.yourdomain.com" style="flex:1;padding:7px 10px;border:1px solid var(--border);border-radius:8px;font-size:12.5px;" ${!canEdit ? 'disabled' : ''} />
        <button type="button" class="btn sm primary" id="saveCustomUrlBtn" ${!canEdit ? 'disabled' : ''}>保存并出码</button>
      </div>
    </div>

    <div class="sop-section" style="margin-bottom:0;">
      <h4><span>方式 B：一键托管隧道（免自备域名）</span></h4>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:6px;">
        <button type="button" class="btn sm primary" id="startTsFunnelBtn" ${(!t.tailscale_installed || !canEdit) ? 'disabled' : ''} title="需先安装并登录 Tailscale（免费永久 *.ts.net 固定域名）">
          ${t.tailscale_installed ? '开启 Tailscale Funnel（永久固定域名）' : 'Tailscale Funnel（未安装）'}
        </button>
        <button type="button" class="btn sm" id="startTunnelBtn" ${(!t.installed || !canEdit) ? 'disabled' : ''} title="自动尝试 Cloudflare Quick Tunnel / localhost.run（海外免费临时节点）">
          开启免费临时隧道（海外节点）
        </button>
      </div>
      <div class="hint" style="margin-top:6px;">
        提示：免费海外临时节点在国内部分 4G/5G 网络下可能受限，国内高频使用建议优先用方式 A（如国内 <code>cpolar</code>）或安装 <code>Tailscale</code>。
      </div>
    </div>`;

  const saveCustomBtn = document.getElementById('saveCustomUrlBtn');
  if (saveCustomBtn) {
    saveCustomBtn.onclick = async () => {
      const val = (document.getElementById('customPublicUrlInput').value || '').trim();
      saveCustomBtn.disabled = true;
      try {
        await api('/api/mobile-config', {
          method: 'POST',
          body: JSON.stringify({ custom_public_url: val }),
        });
        showToast(val ? '固定公网域名已绑定，扫码二维码已生成' : '已清除固定公网域名', 'ok');
        await loadMobileModal();
      } catch (err) {
        showToast('保存失败：' + err.message, 'error');
        saveCustomBtn.disabled = false;
      }
    };
  }
  const revokeBtn = document.getElementById('revokeMobTokBtn');
  if (revokeBtn) {
    revokeBtn.onclick = async () => {
      revokeBtn.disabled = true;
      try {
        await api('/api/mobile-config', { method: 'POST', body: JSON.stringify({ rotate_token: true }) });
        showToast('配对码已重置，旧手机会话已立即失效', 'ok');
        await loadMobileModal();
      } catch (err) {
        showToast('重置失败：' + err.message, 'error');
        revokeBtn.disabled = false;
      }
    };
  }
  const startWithProv = async (btn, provider, label) => {
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner"></span>正在启动 ${label}…`;
    try {
      await api('/api/mobile-tunnel/start', { method: 'POST', body: JSON.stringify({ provider }) });
      showToast(`${label} 已开启，扫码即可免密登录`, 'ok');
      await loadMobileModal();
    } catch (err) {
      showToast('启动失败：' + err.message, 'error');
      await loadMobileModal();
    }
  };
  const startTsBtn = document.getElementById('startTsFunnelBtn');
  if (startTsBtn) startTsBtn.onclick = () => startWithProv(startTsBtn, 'tailscale_funnel', 'Tailscale Funnel');
  const startBtn = document.getElementById('startTunnelBtn');
  if (startBtn) startBtn.onclick = () => startWithProv(startBtn, 'auto', '临时公网隧道');

  const stopBtn = document.getElementById('stopTunnelBtn');
  if (stopBtn) {
    stopBtn.onclick = async () => {
      stopBtn.disabled = true;
      await api('/api/mobile-tunnel/stop', { method: 'POST', body: '{}' });
      showToast('已关闭公网通道', 'ok');
      await loadMobileModal();
    };
  }
  if (activeObj) {
    const bPair = document.getElementById('copyTunPairBtn');
    if (bPair) bPair.onclick = () => copyText(activeObj.pairing_url || activeObj.url, '已复制免密扫码链接');
    const bV1 = document.getElementById('copyTunV1Btn');
    if (bV1) bV1.onclick = () => copyText(activeObj.v1_base_url, '已复制 Base URL');
    const bKey = document.getElementById('copyTunKeyBtn');
    if (bKey) bKey.onclick = () => copyText(tok, '已复制 API Key 访问口令');
    const bMod = document.getElementById('copyTunModelBtn');
    if (bMod) bMod.onclick = () => copyText('pcb-agent', '已复制模型 ID: pcb-agent');
    const bAll = document.getElementById('copyTunAllBtn');
    if (bAll) bAll.onclick = () => copyText(box.dataset.fullSummary || '', '已复制全部接入参数');
    const bTog = document.getElementById('toggleTunTokBtn');
    if (bTog) bTog.onclick = () => { mobShowPlainToken = !mobShowPlainToken; renderMobTunnelPane(info); };
  }
}

async function loadMobileModal() {
  const banner = document.getElementById('mobileStatusBanner');
  const box = document.getElementById('mobileInfoBody');
  const form = document.getElementById('mobileConfigForm');
  const saveBtn = document.getElementById('saveMobileCfgBtn');
  banner.textContent = '正在检测网络状态…';
  box.innerHTML = '';
  try {
    const info = await api('/api/mobile-info');
    renderMobTunnelPane(info);
    const saved = info.saved_config || {};
    document.getElementById('mobLanEnabledChk').checked = !!info.lan_enabled;
    document.getElementById('mobPortInput').value = info.port || saved.port || 8765;
    document.getElementById('mobTokenInput').value = '';

    const canEdit = !!info.is_loopback_client;
    saveBtn.dataset.canEdit = canEdit ? '1' : '0';
    switchMobTab(mobActiveTab);
    form.style.opacity = canEdit ? '1' : '0.6';
    document.getElementById('mobLanEnabledChk').disabled = !canEdit;
    document.getElementById('mobPortInput').disabled = !canEdit;
    document.getElementById('mobTokenInput').disabled = !canEdit;
    document.getElementById('mobRotateTokenBtn').disabled = !canEdit;
    document.getElementById('mobConfigHint').innerHTML = canEdit
      ? '配置保存在本机 <code>.private/mobile_config.json</code>，保存后自动热切换监听且下次启动自动生效。'
      : '当前为手机/远端访问；为防误操作，局域网开关、端口与口令仅限在电脑本机界面修改。';

    if (!info.lan_enabled) {
      banner.innerHTML = `<div class="note-item" style="border-color:#f59e0b;background:var(--warn-bg);color:var(--warn);">
        当前仅监听本机 <code>127.0.0.1:${esc(info.port)}</code>。若在云电脑或跨网段环境，推荐直接使用左侧「公网加密直连」标签，无需开启局域网绑定。
      </div>`;
      box.innerHTML = '';
      return;
    }

    banner.innerHTML = `<div class="note-item" style="background:var(--ok-bg);color:var(--ok);border-color:#bbf7d0;">
      局域网监听已开启（<code>0.0.0.0:${esc(info.port)}</code> · 口令前缀：<code>${esc(info.token_hint || '已启用')}</code>）
    </div>`;
    const entries = info.lan_entries || [];
    if (!entries.length) {
      box.innerHTML = '<div class="hint">未检测到非回环 IPv4 地址，请确认电脑已连入厂区 Wi-Fi 或 Tailscale。</div>';
      return;
    }

    let selectedIdx = 0;
    let showPlainToken = false;

    const renderQrArea = () => {
      const cur = entries[selectedIdx] || entries[0];
      const pills = entries.map((e, i) => {
        const tag = e.kind === 'lan' ? 'Wi-Fi' : (e.kind === 'tailscale' ? 'Tailscale' : '虚拟网卡');
        return `<button type="button" class="net-pill${i === selectedIdx ? ' active' : ''}" data-nidx="${i}">${tag} · ${esc(e.ip)}</button>`;
      }).join('');
      const tokRow = info.plain_token
        ? `<div style="margin-top:6px;display:flex;align-items:center;gap:6px;flex-wrap:wrap;font-size:12px;">
            <span class="muted">访问口令：</span>
            <code>${esc(showPlainToken ? info.plain_token : (info.token_hint || '••••••••'))}</code>
            <button type="button" class="btn sm" id="toggleMobTokBtn">${showPlainToken ? '隐藏' : '显示口令'}</button>
            <button type="button" class="btn sm" id="copyMobTokBtn">复制口令</button>
          </div>`
        : '';
      box.innerHTML = `
        <div style="font-size:12px;font-weight:600;color:var(--text);">选择本机网卡（若为云电脑私有 IP，手机无法直连请切回「公网加密直连」）：</div>
        <div class="net-pills">${pills}</div>
        <div class="qr-card">
          ${cur.qr_svg ? `<div class="qr-box">${cur.qr_svg}</div>` : ''}
          <div style="flex:1;min-width:210px;">
            <div style="font-weight:700;font-size:13px;margin-bottom:4px;">局域网扫码直连</div>
            <div style="font-size:11.5px;color:var(--muted);word-break:break-all;margin-bottom:8px;">
              <strong>${esc(cur.label)}</strong>：<code>${esc(cur.url)}</code>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;">
              <button type="button" class="btn sm primary" id="copyPairUrlBtn">复制免密链接</button>
              <button type="button" class="btn sm" id="copyShortUrlBtn">复制短网址</button>
            </div>
            ${tokRow}
          </div>
        </div>
        <div class="sop-section" style="margin-top:10px;margin-bottom:0;">
          <h4>
            <span>局域网 OpenAI /v1 与 Open WebUI 门户接入</span>
            <button type="button" class="btn sm primary" id="copyOwuiPipeBtn">复制 Open WebUI 插件</button>
          </h4>
          <div class="trace-box" style="margin-top:4px;display:flex;justify-content:space-between;align-items:center;gap:8px;word-break:break-all;">
            <span><strong>Base URL：</strong>${esc(cur.url.replace(/\/$/, '') + '/v1')}</span>
            <button type="button" class="btn sm" id="copyOaiUrlBtn">复制</button>
          </div>
        </div>
        ${info.firewall_hint ? `<details style="margin-top:8px;font-size:12px;color:var(--muted);">
          <summary style="cursor:pointer;">局域网打不开？查看本机防火墙放行命令</summary>
          <div class="trace-box" style="margin-top:5px;display:flex;justify-content:space-between;align-items:center;gap:8px;word-break:break-all;">
            <span>${esc(info.firewall_hint)}</span>
            <button type="button" class="btn sm" id="copyFwBtn">复制</button>
          </div>
        </details>` : ''}`;

      box.querySelectorAll('.net-pill').forEach(p => {
        p.onclick = () => { selectedIdx = parseInt(p.dataset.nidx, 10) || 0; renderQrArea(); };
      });
      const oaiUrlBtn = document.getElementById('copyOaiUrlBtn');
      if (oaiUrlBtn) oaiUrlBtn.onclick = () => copyText(cur.url.replace(/\/$/, '') + '/v1', '已复制局域网 Base URL');
      const owuiBtn = document.getElementById('copyOwuiPipeBtn');
      if (owuiBtn) owuiBtn.onclick = async () => {
        try {
          const data = await api('/api/openwebui-pipe');
          await copyText(data.pipe_code || '', '已复制 Open WebUI 原生引用 Pipe 插件代码');
        } catch (err) {
          showToast('获取插件失败：' + err.message, 'error');
        }
      };
      const pairBtn = document.getElementById('copyPairUrlBtn');
      if (pairBtn) pairBtn.onclick = () => copyText(cur.pairing_url, '已复制免密配对链接');
      const shortBtn = document.getElementById('copyShortUrlBtn');
      if (shortBtn) shortBtn.onclick = () => copyText(cur.url, '已复制短网址');
      const togBtn = document.getElementById('toggleMobTokBtn');
      if (togBtn) togBtn.onclick = () => { showPlainToken = !showPlainToken; renderQrArea(); };
      const cpTok = document.getElementById('copyMobTokBtn');
      if (cpTok && info.plain_token) cpTok.onclick = () => copyText(info.plain_token, '已复制访问口令');
      const fwBtn = document.getElementById('copyFwBtn');
      if (fwBtn && info.firewall_hint) fwBtn.onclick = () => copyText(info.firewall_hint, '已复制防火墙放行命令');
    };
    renderQrArea();
  } catch (e) {
    banner.innerHTML = `<div style="color:var(--danger);">检测失败：${esc(e.message)}</div>`;
  }
}

async function applyMobileConfig(rotateToken = false) {
  const lanEnabled = document.getElementById('mobLanEnabledChk').checked;
  const port = parseInt(document.getElementById('mobPortInput').value, 10) || 8765;
  const customToken = document.getElementById('mobTokenInput').value.trim();
  if (customToken && customToken.length < 8) {
    showToast('自定义访问口令至少需要 8 位字符', 'error');
    return;
  }
  const btn = document.getElementById('saveMobileCfgBtn');
  const rotBtn = document.getElementById('mobRotateTokenBtn');
  btn.disabled = true;
  rotBtn.disabled = true;
  btn.textContent = '应用中…';
  try {
    const payload = { lan_enabled: lanEnabled, port, rotate_token: !!rotateToken };
    if (customToken) payload.api_token = customToken;
    const res = await api('/api/mobile-config', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    if (res.lan_enabled && res.token) {
      localStorage.setItem('pcb_wb_token', res.token);
    } else if (!res.lan_enabled) {
      localStorage.removeItem('pcb_wb_token');
    }
    if (res.restarting && res.port_changed && res.new_url) {
      showToast(`端口已切换至 ${res.port}，正在跳转…`, 'ok');
      setTimeout(() => {
        const hash = (res.lan_enabled && res.token) ? ('#token=' + encodeURIComponent(res.token)) : '';
        window.location.href = res.new_url + hash;
      }, 650);
      return;
    }
    if (res.restarting) {
      showToast(res.lan_enabled ? '正在开启局域网手机接入…' : '正在切回纯本机安全模式…');
      await new Promise(r => setTimeout(r, 550));
    } else {
      showToast(rotateToken ? '已重置车间访问口令并立即生效' : '手机接入配置已保存并生效', 'ok');
    }
    await loadHealthAndProfile();
    await loadMobileModal();
  } catch (e) {
    showToast('保存失败：' + e.message, 'error');
  } finally {
    btn.disabled = false;
    rotBtn.disabled = false;
    btn.textContent = '保存并立即生效';
  }
}

document.getElementById('openMobileBtn').onclick = () => {
  document.getElementById('mobileModal').classList.add('open');
  loadMobileModal();
};
document.getElementById('saveMobileCfgBtn').onclick = () => applyMobileConfig(false);
document.getElementById('mobRotateTokenBtn').onclick = () => {
  document.getElementById('mobLanEnabledChk').checked = true;
  applyMobileConfig(true);
};
document.getElementById('closeMobileBtn').onclick = () => document.getElementById('mobileModal').classList.remove('open');
document.getElementById('uploadFileBtn').onclick = () => document.getElementById('caseFileInput').click();
document.getElementById('caseFileInput').onchange = async (e) => {
  const file = e.target.files && e.target.files[0];
  e.target.value = '';
  if (file) await uploadCaseFile(file);
};

// Settings modal (streamlined 3-field UX + live model picker)
let editingProfileName = 'default';
function fillSettingsForm(p) {
  editingProfileName = p.active_profile || 'default';
  document.getElementById('newProfileRow').style.display = 'none';
  const sel = document.getElementById('cfgProfileSelect');
  sel.innerHTML = '';
  const profiles = (p.profiles && p.profiles.length)
    ? p.profiles
    : [{ name: editingProfileName, label: editingProfileName }];
  for (const item of profiles) {
    const opt = document.createElement('option');
    opt.value = item.name;
    opt.textContent = item.name;
    if (item.name === editingProfileName) opt.selected = true;
    sel.appendChild(opt);
  }
  document.getElementById('cfgScope').value = p.PCB_EGRESS_SCOPE || 'sanitized_catalog';
  document.getElementById('cfgProvider').value = p.PCB_LLM_PROVIDER || 'openai_chat_completions';
  document.getElementById('cfgBaseUrl').value = p.PCB_LLM_BASE_URL || '';
  document.getElementById('cfgModel').value = p.PCB_LLM_MODEL || '';
  const keyInput = document.getElementById('cfgApiKey');
  keyInput.value = '';
  keyInput.classList.add('key-masked');
  document.getElementById('toggleCfgKeyBtn').textContent = '👁 显示';
  document.getElementById('cfgKeyStatus').textContent = p.has_api_key
    ? `已保存密钥（留空则保持不变；重新粘贴新密钥可覆盖更新）`
    : `当前渠道尚未保存密钥`;
  const picker = document.getElementById('cfgModelPicker');
  picker.style.display = 'none';
  picker.innerHTML = '';
  const probeBox = document.getElementById('probeResultBox');
  probeBox.style.display = 'none';
  probeBox.textContent = '';
}
function collectSettingsPayload() {
  const baseUrl = document.getElementById('cfgBaseUrl').value.trim();
  let model = document.getElementById('cfgModel').value.trim();
  let key = document.getElementById('cfgApiKey').value.trim();
  if (model.startsWith('sk-') && model.length >= 24 && !key) {
    key = model;
    model = '';
    document.getElementById('cfgApiKey').value = key;
    document.getElementById('cfgModel').value = '';
    showToast('检测到将 sk- 密钥填入了模型框，已自动移至 API Key！请点「🔄 获取模型」选择模型。', 'info');
  }
  const isLocalHttp = /^http:\/\/(127\.0\.0\.1|localhost)(:\d+)?(\/|$)/i.test(baseUrl);
  const enableCloud = Boolean(baseUrl && model);
  const payload = {
    profile_name: editingProfileName,
    label: editingProfileName,
    PCB_ALLOW_CLOUD_EGRESS: enableCloud,
    PCB_AGENT_LOOP: true,
    PCB_ALLOW_LOCALHOST_HTTP: isLocalHttp,
    PCB_EGRESS_SCOPE: document.getElementById('cfgScope').value,
    PCB_LLM_PROVIDER: document.getElementById('cfgProvider').value,
    PCB_LLM_BASE_URL: baseUrl,
    PCB_LLM_MODEL: model,
    PCB_LLM_API_KEY_ENV: key ? 'PCB_PROFILE_API_KEY' : ((state.profile && state.profile.PCB_LLM_API_KEY_ENV) || 'PCB_PROFILE_API_KEY'),
  };
  if (key) payload.api_key = key;
  return payload;
}
async function openSettingsModal() {
  state.profile = await api('/api/profile');
  fillSettingsForm(state.profile);
  document.getElementById('settingsModal').classList.add('open');
}
document.getElementById('openSettingsBtn').onclick = openSettingsModal;
document.getElementById('profileBadge').onclick = openSettingsModal;
document.getElementById('cfgProfileSelect').onchange = async (e) => {
  const view = await api('/api/profile?name=' + encodeURIComponent(e.target.value));
  state.profile = view;
  fillSettingsForm(view);
};
document.getElementById('toggleCfgKeyBtn').onclick = () => {
  const inp = document.getElementById('cfgApiKey');
  const btn = document.getElementById('toggleCfgKeyBtn');
  const masked = inp.classList.toggle('key-masked');
  btn.textContent = masked ? '👁 显示' : '🙈 隐藏';
};
document.getElementById('cfgModel').addEventListener('input', (e) => {
  const v = e.target.value.trim();
  if (v.startsWith('sk-') && v.length >= 24 && !document.getElementById('cfgApiKey').value.trim()) {
    document.getElementById('cfgApiKey').value = v;
    e.target.value = '';
    showToast('已自动将 sk- 密钥移入 API Key 输入框，请点「🔄 获取模型」选择模型', 'ok');
  }
});
document.getElementById('fetchModelsBtn').onclick = async () => {
  const btn = document.getElementById('fetchModelsBtn');
  const picker = document.getElementById('cfgModelPicker');
  const box = document.getElementById('probeResultBox');
  btn.disabled = true;
  btn.textContent = '获取中…';
  try {
    const res = await api('/api/profile/models', { method: 'POST', body: JSON.stringify(collectSettingsPayload()) });
    if (!res.ok || !res.models || !res.models.length) {
      box.style.display = 'block';
      box.style.color = 'var(--danger)';
      box.textContent = '❌ ' + (res.message || '未获取到模型列表');
      return;
    }
    if (res.base_url) document.getElementById('cfgBaseUrl').value = res.base_url;
    const curModel = document.getElementById('cfgModel').value.trim();
    picker.innerHTML = `<option value="">-- 从网关返回的 ${res.models.length} 个模型中点选 --</option>`
      + res.models.map(m => `<option value="${esc(m)}"${m === curModel ? ' selected' : ''}>${esc(m)}</option>`).join('');
    picker.style.display = 'block';
    if (!curModel || curModel.startsWith('sk-')) {
      document.getElementById('cfgModel').value = res.models[0];
      picker.value = res.models[0];
    }
    box.style.display = 'block';
    box.style.color = 'var(--ok)';
    box.textContent = `✅ ${res.message}，已在上方下拉框列出`;
  } catch (e) {
    box.style.display = 'block';
    box.style.color = 'var(--danger)';
    box.textContent = '❌ 获取失败：' + e.message;
  } finally {
    btn.disabled = false;
    btn.textContent = '🔄 获取模型';
  }
};
document.getElementById('cfgModelPicker').onchange = (e) => {
  if (e.target.value) document.getElementById('cfgModel').value = e.target.value;
};
document.getElementById('newProfileBtn').onclick = () => {
  const row = document.getElementById('newProfileRow');
  row.style.display = row.style.display === 'none' ? 'block' : 'none';
  document.getElementById('newProfileNameInput').focus();
};
document.getElementById('confirmNewProfileBtn').onclick = () => {
  const raw = document.getElementById('newProfileNameInput').value.trim();
  if (!/^[A-Za-z0-9][A-Za-z0-9_-]{0,47}$/.test(raw)) {
    showToast('渠道标识须为字母/数字/下划线/短横线', 'error');
    return;
  }
  editingProfileName = raw;
  const sel = document.getElementById('cfgProfileSelect');
  const opt = document.createElement('option');
  opt.value = editingProfileName;
  opt.textContent = editingProfileName + '（新建）';
  opt.selected = true;
  sel.appendChild(opt);
  document.getElementById('cfgApiKey').value = '';
  document.getElementById('newProfileRow').style.display = 'none';
  document.getElementById('newProfileNameInput').value = '';
};
document.getElementById('deleteProfileBtn').onclick = async () => {
  if (!confirm(`确定删除渠道 [${editingProfileName}] 吗？`)) return;
  state.profile = await api('/api/profile', {
    method: 'POST', body: JSON.stringify({ action: 'delete', profile_name: editingProfileName }),
  });
  updateProfileBadge();
  fillSettingsForm(state.profile);
  showToast('渠道已删除', 'ok');
};
document.getElementById('testConnBtn').onclick = async () => {
  const box = document.getElementById('probeResultBox');
  const btn = document.getElementById('testConnBtn');
  box.style.display = 'block';
  box.style.color = 'var(--muted)';
  box.textContent = '正在测试模型网关连通性…';
  btn.disabled = true;
  try {
    const res = await api('/api/profile/test', { method: 'POST', body: JSON.stringify(collectSettingsPayload()) });
    box.style.color = res.ok ? 'var(--ok)' : 'var(--danger)';
    box.textContent = (res.ok ? '✅ ' : '❌ ') + (res.message || '');
  } catch (e) {
    box.style.color = 'var(--danger)';
    box.textContent = '❌ 测试失败：' + e.message;
  } finally {
    btn.disabled = false;
  }
};
document.getElementById('closeSettingsBtn').onclick = () => document.getElementById('settingsModal').classList.remove('open');
document.getElementById('saveSettingsBtn').onclick = async () => {
  try {
    state.profile = await api('/api/profile', { method: 'POST', body: JSON.stringify(collectSettingsPayload()) });
    updateProfileBadge();
    document.getElementById('settingsModal').classList.remove('open');
    showToast(`渠道 [${state.profile.active_profile}] 已保存并激活`, 'ok');
  } catch (e) {
    showToast('保存失败：' + e.message, 'error');
  }
};

// Doctor modal
async function loadDoctor(probe = false) {
  const body = document.getElementById('doctorBody');
  body.innerHTML = '<span class="spinner"></span>正在运行本机环境自检…';
  try {
    const rep = await api('/api/doctor' + (probe ? '?probe=1' : ''));
    let html = (rep.checks || []).map(c => {
      const cls = c.status === 'ok' ? 'ok' : (c.status === 'warn' ? 'warn' : '');
      return `<div class="note-item" style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
        <div><strong>${esc(c.name)}</strong><div style="font-size:12px;color:var(--muted);">${esc(c.summary)}</div></div>
        <span class="badge ${cls}">${esc(c.status)}</span>
      </div>`;
    }).join('');
    if (rep.recommendations && rep.recommendations.length) {
      html += '<div class="hint" style="margin-top:8px;"><strong>建议：</strong><br/>'
        + rep.recommendations.map(r => '• ' + esc(r)).join('<br/>') + '</div>';
    }
    body.innerHTML = html;
  } catch (e) {
    body.innerHTML = `<div style="color:var(--danger);">自检失败：${esc(e.message)}</div>`;
  }
}
async function loadLanceDocsList() {
  const box = document.getElementById('lanceDocsList');
  if (!box) return;
  try {
    const data = await api('/api/lance/docs');
    const docs = data.docs || [];
    if (!docs.length) {
      box.innerHTML = '<div class="hint">暂无热导入的增量资料。点击上方按钮即可秒级导入 PDF / Excel / Word / Markdown。</div>';
      return;
    }
    box.innerHTML = `<div style="font-size:12px;font-weight:600;color:var(--text-secondary);margin-bottom:6px;">已热导入的增量资料 (${docs.length} 份)</div>
      <div style="max-height:210px;overflow-y:auto;display:flex;flex-direction:column;gap:5px;">`
      + docs.map(d => `<div class="note-item" style="margin:0;padding:7px 9px;display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <div style="min-width:0;flex:1;">
            <div style="font-weight:600;font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="${esc(d.title)}">${esc(d.title)}</div>
            <div style="font-size:11px;color:var(--muted);">${esc(d.type)} · ${esc(d.format)} · ${d.chars || 0} 字</div>
          </div>
          <div style="display:flex;gap:4px;flex-shrink:0;">
            <button type="button" class="btn sm ghost lance-doc-view" data-doc="${esc(d.doc_id)}">原文</button>
            <button type="button" class="btn sm danger lance-doc-del" data-doc="${esc(d.doc_id)}">删除</button>
          </div>
        </div>`).join('')
      + '</div>';
    box.querySelectorAll('.lance-doc-view').forEach(btn => {
      btn.onclick = () => {
        document.getElementById('doctorModal').classList.remove('open');
        openDocumentReader(btn.dataset.doc);
      };
    });
    box.querySelectorAll('.lance-doc-del').forEach(btn => {
      btn.onclick = async () => {
        if (!btn.classList.contains('arm')) {
          btn.classList.add('arm');
          btn.textContent = '确认?';
          setTimeout(() => { if (btn.isConnected) { btn.classList.remove('arm'); btn.textContent = '删除'; } }, 3000);
          return;
        }
        btn.disabled = true;
        try {
          await api(`/api/lance/docs/${encodeURIComponent(btn.dataset.doc)}/delete`, { method: 'POST', body: '{}' });
          showToast('已从 LanceDB 删除该增量文档', 'ok');
          await loadStorageStatus();
        } catch (err) {
          showToast('删除失败：' + err.message, 'error');
        }
      };
    });
  } catch (e) {
    box.innerHTML = `<div class="hint" style="color:var(--danger);">加载增量文档列表失败：${esc(e.message)}</div>`;
  }
}

async function loadStorageStatus() {
  const el = document.getElementById('storageStatusText');
  try {
    const st = await api('/api/storage-status');
    const l = st.lancedb || {};
    const v = st.sidecar_vectors || {};
    const onnxTag = l.onnx_ready ? 'BGE-small-zh ONNX 就绪' : '轻量哈希回退';
    const rrTag = l.reranker_ready ? ' · BGE-Reranker 精排就绪' : ' · 工艺降噪精排';
    if (l.present) {
      el.innerHTML =
        `• <strong>LanceDB 统一分块与向量引擎</strong>：已就绪 · <strong>${l.chunks}</strong> 语义块 / ${l.documents} 基线文档 + <strong>${l.delta_documents}</strong> 增量文档（${(l.bytes/1024/1024).toFixed(1)} MB · ${esc(l.model || l.backend)} · ${l.dim}维${rrTag}）<br/>` +
        `• SQLite 只读关系图谱：${((st.base_catalog || {}).bytes / 1024 / 1024).toFixed(1)} MB（只读零篡改）`;
    } else {
      el.innerHTML =
        `• <strong>LanceDB 统一分块与向量引擎</strong>：尚未构建（${onnxTag}，点击下方一键构建）<br/>` +
        `• 旧版外挂向量：${v.present ? `${v.documents} 篇 (${(v.bytes/1024/1024).toFixed(1)} MB)` : '未启用'}`;
    }
    await loadLanceDocsList();
  } catch (e) {
    el.textContent = '读取存储状态失败：' + e.message;
  }
}
document.getElementById('openDoctorBtn').onclick = () => {
  document.getElementById('doctorModal').classList.add('open');
  loadDoctor(false);
  loadStorageStatus();
};
document.getElementById('buildVectorsBtn').onclick = async () => {
  const btn = document.getElementById('buildVectorsBtn');
  btn.disabled = true;
  btn.textContent = '构建 LanceDB 索引中…';
  try {
    const res = await api('/api/lance/build', { method: 'POST', body: JSON.stringify({ backend: 'auto' }) });
    showToast(`LanceDB 统一索引已就绪（${res.chunks} 语义块 · ${res.model}）`, 'ok');
    await loadStorageStatus();
  } catch (e) {
    showToast('构建失败：' + e.message, 'error');
  } finally {
    btn.disabled = false;
    btn.textContent = '构建/刷新 LanceDB 混合索引';
  }
};
document.getElementById('importDeltaBtn').onclick = () => document.getElementById('deltaFileInput').click();
document.getElementById('deltaFileInput').onchange = async (e) => {
  const file = e.target.files && e.target.files[0];
  e.target.value = '';
  if (!file) return;
  const btn = document.getElementById('importDeltaBtn');
  btn.disabled = true;
  btn.textContent = '导入中…';
  try {
    const buf = await file.arrayBuffer();
    let bin = '';
    const bytes = new Uint8Array(buf);
    for (let i = 0; i < bytes.length; i += 8192) bin += String.fromCharCode(...bytes.subarray(i, i + 8192));
    const rec = await api('/api/lance/import', {
      method: 'POST',
      body: JSON.stringify({ filename: file.name, title: file.name, content_base64: btoa(bin) }),
    });
    showToast(`已热导入 LanceDB：${rec.title}（${rec.chunks_added || 1} 语义块 · ${rec.chars} 字）`, 'ok');
    await loadStorageStatus();
  } catch (err) {
    showToast('导入失败：' + err.message, 'error');
  } finally {
    btn.disabled = false;
    btn.textContent = '热导入新文档到 LanceDB';
  }
};
document.getElementById('doctorProbeBtn').onclick = () => loadDoctor(true);
document.getElementById('closeDoctorBtn').onclick = () => document.getElementById('doctorModal').classList.remove('open');

// MCP modal
document.getElementById('openMcpInfoBtn').onclick = async () => {
  try {
    const cfg = await api('/api/mcp-config');
    document.getElementById('mcpStdioPre').textContent = JSON.stringify(
      cfg.recommended_mcpServers_using_local_profile || { mcpServers: cfg.mcpServers }, null, 2
    );
    document.getElementById('mcpInfoPre').textContent = JSON.stringify(cfg.streamable_http_mcp || {}, null, 2);
  } catch (e) {
    document.getElementById('mcpInfoPre').textContent = '获取配置失败：' + e.message;
  }
  document.getElementById('mcpModal').classList.add('open');
};
document.getElementById('copyStdioMcpBtn').onclick = () =>
  copyText(document.getElementById('mcpStdioPre').textContent, '已复制 stdio MCP 免密钥配置');
document.getElementById('copyHttpMcpBtn').onclick = () =>
  copyText(document.getElementById('mcpInfoPre').textContent, '已复制 Streamable HTTP MCP 配置');
document.getElementById('closeMcpBtn').onclick = () => document.getElementById('mcpModal').classList.remove('open');

// Global keyboard shortcuts & backdrop click to close modals
document.querySelectorAll('.modal-mask').forEach(mask => {
  mask.addEventListener('click', (e) => {
    if (e.target === mask) mask.classList.remove('open');
  });
});
window.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    document.querySelectorAll('.modal-mask.open').forEach(m => m.classList.remove('open'));
  }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault();
    switchView(state.view === 'search' ? 'chat' : 'search');
  }
});

// Heartbeat & keep-alive lifecycle for desktop auto-exit mode
function sendHeartbeat() {
  fetch('/api/heartbeat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    body: '{}',
  }).catch(() => {});
}
document.getElementById('keepAliveChk').onchange = async (e) => {
  try {
    const res = await api('/api/keep-alive', {
      method: 'POST',
      body: JSON.stringify({ keep_alive: e.target.checked }),
    });
    showToast(res.keep_alive ? '已开启关窗后后台常驻（MCP 持续在线）' : '已切换为关窗后自动退出后台服务', 'ok');
  } catch (err) {
    showToast('切换失败：' + err.message, 'error');
  }
};
window.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible') sendHeartbeat();
});
window.addEventListener('focus', sendHeartbeat);
window.addEventListener('pagehide', () => {
  if (navigator.sendBeacon) {
    navigator.sendBeacon('/api/client-leave', new Blob(['{}'], { type: 'application/json' }));
  }
});

(async () => {
  sendHeartbeat();
  setInterval(sendHeartbeat, 5000);
  await loadHealthAndProfile();
  await loadCases();
  syncTopbarActions();
  renderChat();
  renderInspector();
})();
</script>
</body>
</html>
"""

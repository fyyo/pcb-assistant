<div align="center">

# PCB 压合助手 (PCB Lamination Assistant)

**面向 PCB 压合工艺的本地只读知识库、受控排查工作台与双协议 MCP 数字员工底座**

*每一条排查结论可追回原文偏移 · 每一条出境摘录经二次脱敏零残留校验 · 证据不足只列缺口绝不瞎猜*

[![CI](https://github.com/fyyo/pcb-assistant/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/fyyo/pcb-assistant/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![License](https://img.shields.io/badge/license-Apache--2.0-green)
![Core](https://img.shields.io/badge/core-zero%20external%20deps-teal)
![MCP](https://img.shields.io/badge/MCP-stdio%20%2B%20Streamable%20HTTP-purple)

</div>

---

## 为什么做这个项目？

在 PCB 压合现场，排查白斑、分层、缺胶、空洞、翘曲或核对叠构表时，常见三个死结：

| 常见做法 | 现场痛点 | PCB 压合助手的解法 |
| --- | --- | --- |
| **翻邮件 / 共享盘** | 资料散落在上万封历史邮件、Excel 叠构表和扫描 PDF 里，找一份记录要先想起是谁发的 | 离线构建本机只读 SQLite Catalog（全文索引 + `CASE ↔ MAIL ↔ ATTACHMENT ↔ KNOWLEDGE` 关系图谱），**0.1 秒直查原文** |
| **直接问通用大模型** | 答得头头是道，却说不清哪句出自哪份文件，甚至编造温度、压力和标准号 | **强制引用白名单 + 数值依据核验**：所有判断必须挂真实 `[EXC_...]` 摘录，严禁编造摘录外数字，证据不足明确列缺口 |
| **把工厂资料传云端 RAG** | 邮件含客户名、料号、人名、邮箱等敏感信息，无法直接上传公有云 | **默认 100% 纯本地离线**；显式开启外部模型时，先经本机 NER + 敏感词 **二次脱敏零残留守卫（`EgressGuard`）**，校验不过自动回退本地确定性回答 |

---

## 核心能力与工作台 2.0

### 1. 零依赖跨平台桌面与手机工作台（Windows / macOS / Linux）
Windows 直接双击根目录 `PCB压合工作台.exe`（由 [build_exe.ps1](scripts/launcher/build_exe.ps1) 编译的无黑框原生启动器），macOS / Linux 运行 [start_workbench.sh](start_workbench.sh)，自动以独立应用窗口打开（支持一键生成桌面图标、关窗自动退出后台，以及在顶部 **「📱 手机端」** 界面一键开启车间手机 PWA 拍照直连）：

- **SSE 实时查证轨迹**：不再干等转圈，气泡内实时滚动推送执行步骤（`提取板材事实 → 反证排除 → 检索证据 → 两跳追查附件 → 脱敏与引用核验`）。
- **结构化 SOP 病例看板**：自动提取板材、层数、发生位置与绿色「已排除/正常」观测标签；对与现场正常数据矛盾的候选原因自动施加**反证阻尼降权**，并将待核实项渲染为**一键点选追问芯片**。
- **NotebookLM 式原文与附件阅读器**：点击任意 `[EXC_...]` 引用或检索命中，在右侧直接展开完整邮件正文、关联解析附件、相似历史案例与上下游关系链。
- **双模顶栏 + 私有经验回流**：一键在 **「💬 智能排查」** 与 **「🔍 知识库直查」** 间切换；支持持久化病例管理、导出 Markdown 排查草稿，以及绑定回答指纹的私有纠错/经验回流账本（写入 `.private/`，绝不污染只读主库）。
- **多渠道网关管理与连通实测**：图形化保存多套渠道（DeepSeek / NewAPI 兼容网关 / 本机 Ollama / OpenAI Responses / 纯离线），支持保存前 **「⚡ 测试连接」** 与 **「🩺 环境自检」**。

### 2. 有界受控 Agent 与双协议 MCP 数字员工底座
- **两跳证据深挖**：不仅搜邮件正文，还能沿 `CASE_ → MAIL_ → ATTACHMENT_ → KNOWLEDGE_` 关系链自动追查关联附件与叠构表摘录。
- **双协议开箱即用**：同时提供本地 **stdio MCP**（[phase6_mcp.py](phase6_mcp.py)）与 **Streamable HTTP MCP**（`POST /mcp`）及 JSON REST API（`POST /api/answer`），可直接接入 Claude Desktop、Cursor、Cherry Studio、Dify、MaxKB、FastGPT、Open WebUI 及企业 IM 机器人。
- **免密钥外部接入**：`phase6_mcp.py` 自动共享本机 `.private/agent_profile.json` 与 `.env` 配置，外部 MCP 客户端 JSON 中无需写入明文 API Key。

---

## 系统架构与安全闭环

```mermaid
flowchart LR
    U["工程师 / 外部 Agent<br/>桌面工作台 · CLI · MCP"] --> G["范围门禁 & 病例事实提取<br/>(正常观测反证阻尼)"]
    G --> DB[("本机只读 SQLite Catalog<br/>全文索引 + 附件两跳关系链")]
    DB --> L["本地确定性回答 / 诊断<br/>(默认零网络 · 零模型依赖)"]
    L -. "可选显式开启外部模型" .-> E["EgressGuard 二次脱敏守卫<br/>(NER + 敏感词零残留 + 预算上限)"]
    E --> LLM["受控有界 Agent 循环<br/>DeepSeek / NewAPI / Ollama / OpenAI"]
    LLM --> V["确定性输出校验<br/>EXC_ 引用白名单 · 数值依据 · 零残留"]
    V -- "通过" --> OUT["结构化排查结论 + 可溯源引用"]
    V -- "任一失败自动回退" --> L
    OUT --> FB[("本机私有病例 & 经验回流账本<br/>.private/（绝不回写主库）")]
```

---

## 排查效果示意

> **提问**：`8层板 IT-180A 压合后板边出现白斑，真空曲线正常，怎么排查？`

系统会自动完成本地事实抽取、正常观测排除、证据检索与引用核验，输出结构化草稿：

- **SOP 看板自动锁定**：`缺陷: 白斑` · `板材: IT-180A` · `叠构: 8层板` · `位置: 板边` · `已排除/正常: 真空曲线正常`
- **候选原因排序**：自动将「真空系统失压/抽真空不足」标记为 **反证阻尼降权**，优先呈现「板边流胶过快导致局部树脂饥饿 / 压合升温与加压窗口偏离 / 半固化片吸湿或老化」等有库内 `[EXC_...]` 摘录支撑的方向
- **交互式待补项**：自动生成可点击追问芯片（如切片分层位置、板边与板中介质厚度差异、压机压力曲线及 PP 烘烤/存储记录），并明确标注**仅作排查辅助，不作为已批准生产工艺参数**

---

## 快速开始

> **说明**：本仓库仅包含源码、接口契约与合成测试，**不包含任何真实邮件、附件、数据库或模型权重**。首次使用需用自有资料构建 Catalog（见 [资料处理指南](docs/DATA_PIPELINE.md)），或指定已有 Catalog 目录。

### 方式一：一键启动工作台（Windows / macOS / Linux）

```bash
git clone https://github.com/fyyo/pcb-assistant.git
cd pcb-assistant

# Windows：运行一次脚本生成根目录无黑框 PCB压合工作台.exe 后直接双击启动
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/launcher/build_exe.ps1

# macOS / Linux：使用 ./start_workbench.sh
./start_workbench.sh --init-venv   # 可选：初始化 .venv 并安装核心中文分词
./start_workbench.sh --doctor      # 一键环境与知识库体检
./start_workbench.sh               # 打开独立桌面工作台窗口（关窗自动退出）
```

> 工作台顶部 **「📱 手机端」** 支持直接在界面一键开关局域网/Tailscale 手机接入、修改端口与重置访问口令；左下角 **「🖥 图标」** 支持跨平台一键生成桌面快捷方式。

### 方式二：标准 Python 包安装与命令行

支持 Python 3.11 / 3.12 / 3.13（Windows / Linux）：

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[core]"

# 环境与知识库自检（加 --probe-llm 可同步实测当前激活模型渠道）
pcb-assistant --catalog data/my_catalog doctor

# 启动本机 Web 工作台 + /mcp HTTP 端点
pcb-assistant --catalog data/my_catalog web --desktop --reuse-running --auto-port

# 纯本地命令行确定性问答（零外部请求、零模型依赖）
pcb-assistant --catalog data/my_catalog chat "压合后板边出现白斑，先核对什么？" --model off
```

### 配置外部模型（可选）

配置遵循统一优先级：**命令行参数 > 环境变量 > 本机 `.env`（参考 [.env.example](.env.example)）> `.private/agent_profile.json` 激活渠道 > 默认纯本地离线**。最简单的方式是直接在工作台点击 **「⚙ 模型渠道与脱敏配置」** 套用预设模板并点击 **「⚡ 测试连接」**。

---

## 接入外部 Agent 与数字员工平台

1. **本地 stdio MCP**（Claude Desktop / Cursor / Cherry Studio 等，自动复用本机渠道配置，**无需在客户端写明文 Key**）：
   ```powershell
   # 默认仅暴露单入口 pcb_answer；加 --toolset agent 开放全部 8 个只读工具
   pcb-mcp --catalog data/my_catalog --toolset agent
   ```
   也可在工作台侧边栏点击 **「🔌 MCP / 数字员工接入」** 一键复制即用 JSON。
2. **HTTP / 数字员工平台**（Dify / MaxKB / FastGPT / Open WebUI / 飞书 / 钉钉）：
   启动 `web` 服务后，同时暴露 `POST /mcp`（MCP Streamable HTTP）、`POST /api/answer` 与 `POST /api/answer/stream`（SSE）。非本机地址监听强制要求 `--api-token` Bearer 鉴权。详见 [MCP 与工作台指南](docs/UNIFIED_PCB_ASSISTANT.md)。

---

## 工程边界与安全红线

- **只读隔离**：查询与 Agent 运行全程使用 SQLite 只读连接；邮件、附件和 OCR 正文严格视为不可信数据，不能改配置或触发工具越权。
- **非工艺放行依据**：历史邮件讨论、OCR 数值与候选原因均未经过独立实验复核，**不可直接作为量产工艺参数或放行依据**。
- **诚实评测**：仓库内置 150 条合成评测骨架与 748 项回归测试（覆盖引用完整性、敏感外发、提示注入与工作台全链路），CI 在 `Windows / Linux × Python 3.11 / 3.12 / 3.13` 六矩阵运行；因尚未建立专家标注 gold，系统不对外宣称准确率或发布就绪结论。

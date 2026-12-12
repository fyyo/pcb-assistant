<div align="center">

# PCB Lamination Workbench · 压合工艺智能排障工作台

**面向电子制造现场的私有知识图谱、反证诊断 Agent 与 8D 闭环系统（支持桌面 / 手机扫码 / MCP & OpenAI `/v1`）**

*每一条排查结论可追回原文偏移 · 每一张现场照片不出本机 · 每一条出境摘录经二次脱敏零残留校验*

[![CI](https://github.com/fyyo/pcb-assistant/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/fyyo/pcb-assistant/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![License](https://img.shields.io/badge/license-Apache--2.0-green)
![Core](https://img.shields.io/badge/core-zero%20external%20deps-teal)
![Protocols](https://img.shields.io/badge/API-MCP%20%2B%20OpenAI%20%2Fv1%20%2B%20SSE-purple)

</div>

---

## 为什么做这个项目？

在 PCB 压合现场，排查白斑、分层、缺胶、空洞、翘曲或核对叠构表时，常见三个死结：

| 常见做法 | 现场痛点 | 本工作台的解法 |
| --- | --- | --- |
| **翻邮件 / 共享盘** | 资料散落在上万封历史邮件、Excel 叠构表和扫描 PDF 里，找一份记录要先想起是谁发的 | 只读 SQLite FTS5 + 外挂语义向量 **RRF 双路混合检索** + Delta 增量叠层库 + `CASE ↔ MAIL ↔ ATTACHMENT ↔ KNOWLEDGE` 关系图谱，**毫秒级直查原文与关联附件** |
| **直接问通用大模型** | 答得头头是道，却说不清哪句出自哪份文件，甚至编造温度、压力和标准号 | **强制引用白名单 + 数值依据核验**：所有判断必须挂真实 `[EXC_...]` 摘录，严禁编造摘录外数字，证据不足明确列缺口 |
| **把工厂资料传云端 RAG** | 邮件含客户名、料号、人名、邮箱等敏感信息，无法直接上传公有云 | **默认 100% 纯本地离线**；显式开启外部模型时，先经本机 NER + 敏感词 **二次脱敏零残留守卫（`EgressGuard`）**，校验不过自动回退本地确定性回答 |

---

## 核心能力与工作台 2.0

### 1. 零依赖跨平台桌面与手机工作台（Windows / macOS / Linux）
Windows 直接双击根目录 `PCB压合工作台.exe`（由 [build_exe.ps1](scripts/launcher/build_exe.ps1) 编译的无黑框原生启动器），macOS / Linux 运行 [start_workbench.sh](start_workbench.sh)，自动以独立应用窗口打开（支持一键生成桌面图标、关窗自动退出后台，以及在顶部 **「📱 手机端」** 界面一键开启车间手机 PWA 拍照直连）：

- **SSE 实时查证轨迹**：不再干等转圈，气泡内实时滚动推送执行步骤（`提取板材事实 → 反证排除 → 检索证据 → 两跳追查附件 → 脱敏与引用核验`）。
- **结构化 SOP 看板 + D4 6M 鱼骨图 / 5-Why / A4 8D 报告**：自动提取板材、层数、发生位置与绿色「已排除/正常」观测标签；对与现场正常数据矛盾的候选原因自动施加**反证阻尼降权**，支持一键生成 **6M（机/料/法/环/测/人）鱼骨图与 5-Why 追问链**，并直出打印级 A4 8D HTML 报告。
- **内嵌 PCB 压合工艺与叠构对称计算器**：内置常用 PP 规格（`106 / 1080 / 2116 / 3313 / 7628`）压后介质厚度与填胶风险估算、多层板首尾对称性/板弯板翘校验及库内同板材历史参数直查。
- **NotebookLM 式原文与附件阅读器**：点击任意 `[EXC_...]` 引用或检索命中，在右侧直接展开完整邮件正文、关联解析附件、相似历史案例与上下游关系链。
- **极简三项模型网关与经验回流**：仅需填写 `API 地址 + API Key + 一键拉取模型列表` 即可接入 DeepSeek / NewAPI / Ollama 等兼容接口，支持连通性实测与私有经验回流账本（写入 `.private/`，绝不污染只读主库）。

### 2. 「一核三端」多模态网关与双协议 MCP 接入
- **两跳证据深挖**：不仅搜邮件正文，还能沿 `CASE_ → MAIL_ → ATTACHMENT_ → KNOWLEDGE_` 关系链自动追查关联附件与叠构表摘录。
- **双协议 MCP + 标准 OpenAI `/v1` 多模态网关**：单进程同时暴露本地 **stdio MCP**（[phase6_mcp.py](phase6_mcp.py)）、**Streamable HTTP MCP**（`POST /mcp`）与 **OpenAI 兼容接口**（`GET /v1/models`、`POST /v1/chat/completions`）。
- **手机端拍照本机 OCR 零出境**：通过内置离线二维码扫码连接手机 PWA，或使用 **Kelivo / RikkaHub / Chatbox / Open WebUI / Dify** 直连 `/v1`——手机现场拍照自动在本机内存完成离线 RapidOCR 提取并推送原生「思考链」查证进度，**现场涉密原图绝不外发公有云**。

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

配置遵循统一优先级：**命令行参数 > 环境变量 > 本机 `.env`（参考 [.env.example](.env.example)）> `.private/agent_profile.json` 激活渠道 > 默认纯本地离线**。最简单的方式是直接在工作台点击 **「⚙ 模型网关配置」** 填入地址与密钥后点 **「🔄 获取模型」** 与 **「⚡ 测试连接」**。

---

## 接入手机原生 App、团队门户与外部 Agent

1. **原生手机 App（Kelivo / RikkaHub / Chatbox）与团队门户（Open WebUI / Dify）**：
   在工作台点击 **「📱 手机」** 一键开启局域网接入，即可扫码直连手机 PWA，或复制 `http://<IP>:8765/v1`（模型选 `pcb-agent` / `pcb-local`）接入任意 OpenAI 兼容客户端；仓库还提供开箱即用的 [Open WebUI 原生引用角标插件](integrations/open_webui_pcb_pipe.py) 与 [团队门户 Compose 模板](integrations/docker-compose.team-portal.yml)。
2. **本地 stdio MCP**（Claude Desktop / Cursor / Cherry Studio 等，自动复用本机渠道配置，**无需在客户端写明文 Key**）：
   ```powershell
   # 默认仅暴露单入口 pcb_answer；加 --toolset agent 开放全部 8 个只读工具
   pcb-mcp --catalog data/my_catalog --toolset agent
   ```
3. **HTTP MCP & REST / SSE API**（Dify / MaxKB / FastGPT / 企业 IM 机器人）：
   启动 `web` 服务后，同时暴露 `POST /mcp`（MCP Streamable HTTP）、`POST /api/answer` 与 `POST /api/answer/stream`（SSE）。详见 [MCP 与工作台指南](docs/UNIFIED_PCB_ASSISTANT.md)。

---

## 工程边界与安全红线

- **只读隔离**：查询与 Agent 运行全程使用 SQLite 只读连接；邮件、附件和 OCR 正文严格视为不可信数据，不能改配置或触发工具越权。
- **非工艺放行依据**：历史邮件讨论、OCR 数值与候选原因均未经过独立实验复核，**不可直接作为量产工艺参数或放行依据**。
- **诚实评测**：仓库内置 150 条合成评测骨架与 748 项回归测试（覆盖引用完整性、敏感外发、提示注入与工作台全链路），CI 在 `Windows / Linux × Python 3.11 / 3.12 / 3.13` 六矩阵运行；因尚未建立专家标注 gold，系统不对外宣称准确率或发布就绪结论。

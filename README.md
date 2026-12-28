<div align="center">

# PCB Lamination Workbench · 压合工艺智能排障工作台

**面向电子制造现场的私有知识图谱、LanceDB + ONNX 混合检索 Agent 与 8D 闭环工作台**

*桌面极简工作台 · 手机 `/connect` 扫码即用 · 本机拍照离线 OCR · MCP & OpenAI `/v1` 一核多端*

[![CI](https://github.com/fyyo/pcb-assistant/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/fyyo/pcb-assistant/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![Engine](https://img.shields.io/badge/hybrid%20RAG-LanceDB%20%2B%20ONNX%20BGE%20%2B%20SQLite-0ea5e9)
![Protocols](https://img.shields.io/badge/API-MCP%20%2B%20OpenAI%20%2Fv1%20%2B%20SSE-8b5cf6)
![License](https://img.shields.io/badge/license-Apache--2.0-22c55e)

<br /><br />
<img src="docs/assets/workbench-preview.png" alt="PCB Lamination Workbench 极简三栏工作台界面" width="840" />

</div>

---

> [!IMPORTANT]
> **制造现场数据安全与可信底线**
> - **100% 离线优先 & 只读隔离**：核心知识库全程以 SQLite 只读模式挂载，默认零网络、零模型依赖即可完成检索与诊断；涉密原图与现场附件严禁上传公有云。
> - **二次脱敏零残留守卫（`EgressGuard`）**：显式启用外部模型时，先经本机 NER + 敏感词零残留校验与预算门禁；任一引用或安全校验失败，自动静默回退本地确定性回答。
> - **强制原文偏移溯源**：每一条关键判断绑定真实原文摘录（正文展示为简洁 `[1]`、`[2]` 可点击角标，底层保留字符偏移与 SHA-256 指纹），严禁编造摘录外工艺参数。

---

## 为什么做这个项目？

在 PCB 压合车间排查白斑、分层、爆板、缺胶、翘曲、层偏或核对叠构表时，传统方案往往卡在三个死结：

| 常见做法 | 现场痛点 | 本工作台的解法 |
| --- | --- | --- |
| **翻历史邮件 / 共享盘** | 数万封邮件、扫描 PDF 与 Excel 叠构表分散难查，长邮件和碎裂 OCR 混杂 | **LanceDB 父子分块 + 本机 ONNX `BGE-small-zh` 512 维稠密向量 + Tantivy BM25 + SQLite 关系图谱**，自动剔除短 OCR 残片、为表格块注入首行表头、按板材/PP/层数结构化加权，**~200ms 精准定位原文与两跳关联附件** |
| **直接问通用大模型** | 回答看似流畅却无法溯源，甚至编造升温速率、压合压力与 IPC 标准号 | **强制引用白名单 + 数值依据核验 + 展示层自动去重清洗**：正文直出结构化要点与 `[1]`、`[2]` 交互角标，点击直达右侧原文阅读器，证据不足明确列出缺口 |
| **公有云 RAG / 现场传图** | 邮件含客户名、料号、压机屏参数，涉密数据不能上云 | **纯本地离线优先**；手机现场拍照经 `/v1` 或 PWA 传至本机内存完成离线 RapidOCR（原图不出本机），外部模型调用强制过 `EgressGuard` 零残留脱敏 |

---

## 核心能力一览

### 1. 双引擎混合检索引擎（LanceDB + SQLite 关系图谱）
- **LanceDB 统一父子分块与热导入**：基于 Apache Arrow 列式存储，将超长邮件/案例切分为语义父子块（保留精确原文偏移），自动过滤 `<20` 字 OCR 碎屑、为多行表格强制绑定 `[表头]`，并自动抽取 **板材型号（如 `IT-180A` / `S1000-2M` / `M6`）、PP 规格（`1080` / `2116` / `7628`）、层数、缺陷类型** 作为结构化列。新文档（PDF / Excel / Word / Markdown / TXT）支持**秒级热导入**，不动只读基线主库。
- **本机纯 CPU 稠密语义向量**：直接复用 `onnxruntime` 运行 INT8 量化版 `BAAI/bge-small-zh-v1.5`（512 维，零 PyTorch/CUDA 依赖），让车间大白话（如“烤完板边一层层鼓起来”）直接命中专业术语（“吸湿爆板 / 分层”）；无模型环境自动回退零依赖哈希向量。
- **SQLite 只读关系图谱**：保留 SQLite 专职负责 `CASE ↔ MAIL ↔ ATTACHMENT ↔ KNOWLEDGE` 多跳关系链毫秒级 Join 与完整原文点查。

### 2. 极简现代桌面工作台（Windows / macOS / Linux）
- **零干扰三栏呼吸感布局**：单色线性 SVG 图标 + 浅灰侧栏/纯白画布 + 悬浮一体化输入框；默认收起空白右栏，在生成 SOP 看板、点击 `[1]` 引用角标或阅读全文时按需滑出。
- **反证诊断 SOP 看板 + D4 6M 鱼骨图 / 5-Why / 打印级 8D 报告**：自动提取板材、层数、发生位置与「已排除/正常」观测标签，对与现场正常观测矛盾的候选原因自动施加**反证阻尼降权**，一键生成 6M 鱼骨图、5-Why 追问链与 A4 打印级 8D HTML 报告。
- **内置 PCB 压合工艺计算器**：支持常用 PP（`106 / 1080 / 2116 / 3313 / 7628`）压后介质厚度与填胶风险估算、多层板叠构对称性/板弯板翘校验及库内同板材历史参数直查。
- **极简三项模型网关**：仅需填写 `Base URL + API Key + 一键拉取模型列表` 即可对接 DeepSeek / NewAPI / Ollama 等兼容接口，配套私有经验回流账本（写入 `.private/`，后续同类异常自动置顶召回）。

### 3. 手机远程接入与「一核多端」开放协议
- **扫码即用（`/connect/<token>` + `HttpOnly Cookie`）**：手机浏览器扫码一次自动写入 30 天安全会话（支持添加到主屏幕变车间 App、刷新与导出报告不掉登录）；支持**一键重置配对码**立即吊销旧设备。
- **四种手机远程方案自由切换**（在左下角「手机端连接中心」统一管理）：

| 方案 | 费用 | 域名是否固定 | 适用场景 |
| --- | --- | :---: | --- |
| **固定公网域名绑定**（推荐国内） | 视通道而定 | **固定** | 接入国内 `cpolar` / Cloudflare Named Tunnel / SakuraFRP / 厂内反代，国内 4G/5G 秒开，自动出 `/connect` 扫码二维码与 `/v1` 参数 |
| **Tailscale Funnel** | **0 元** | **永久固定**（`*.ts.net`） | 免费个人版即送固定 HTTPS 域名，界面一键开启，手机免装 App |
| **一键免费临时 HTTPS 隧道** | **0 元** | 临时随机 | 免注册 3 秒出码，内置 `cloudflared` / `localhost.run` 自动容灾级联 |
| **厂区局域网直连** | **0 元** | 局域网 IP | 内网 Wi-Fi 直接扫码，不经任何外部中转 |

- **原生手机 App 与双协议 MCP**：单进程同时暴露标准 **OpenAI `/v1/chat/completions`**（支持 **Kelivo / RikkaHub / Chatbox / Open WebUI / Dify** 直连，实时推送思考链与本机离线拍照 OCR）、**stdio MCP** 与 **Streamable HTTP MCP（`POST /mcp`）**，底层封装 8 个有界只读工具。

---

## 系统架构与安全闭环

```mermaid
flowchart LR
    U["桌面工作台 · 手机 PWA<br/>Kelivo / Open WebUI · MCP"] --> G["范围门禁 & 病例事实提取<br/>(正常观测反证阻尼)"]
    G --> LDB[("LanceDB 统一分块引擎<br/>ONNX BGE 512维 + BM25 + 工艺列 + 热导入")]
    G --> SQL[("SQLite 只读关系图谱<br/>全文索引 + 两跳附件追溯")]
    LDB --> L["本地确定性回答 / 诊断<br/>(默认纯离线 · 零模型依赖)"]
    SQL --> L
    L -. "可选显式开启外部模型" .-> E["EgressGuard 二次脱敏守卫<br/>(NER + 敏感词零残留 + 预算上限)"]
    E --> LLM["受控有界 Agent 循环<br/>DeepSeek / NewAPI / Ollama / OpenAI"]
    LLM --> V["确定性校验 & 展示层清洗<br/>引用白名单 · 数值核验 · [1][2] 编号去重"]
    V -- "通过" --> OUT["结构化结论 + 可点击溯源原文 + 8D 报告"]
    V -- "任一失败自动回退" --> L
    OUT --> FB[("私有专案 & 经验回流账本<br/>.private/（绝不回写主库）")]
```

---

## 快速开始

> **说明**：本仓库仅包含源码、接口契约与合成测试，**不包含任何真实邮件、附件、数据库或模型权重**。首次使用请参考 [资料处理指南](docs/DATA_PIPELINE.md) 用自有资料构建 Catalog，或直接指定已有 Catalog 目录。

### 方式一：一键启动桌面工作台（Windows / macOS / Linux）

```bash
git clone https://github.com/fyyo/pcb-assistant.git
cd pcb-assistant

# Windows：运行一次脚本生成根目录无黑框 PCB压合工作台.exe，后续直接双击启动
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/launcher/build_exe.ps1

# macOS / Linux：使用 ./start_workbench.sh
./start_workbench.sh --init-venv   # 初始化虚拟环境与核心依赖
./start_workbench.sh --doctor      # 环境与知识库自检
./start_workbench.sh               # 打开独立桌面工作台窗口
```

### 方式二：Python 包安装与命令行

支持 Python 3.11 / 3.12 / 3.13（Windows / Linux / macOS）：

```powershell
python -m venv .venv
# 基础只读版（零重型依赖）
.venv\Scripts\python.exe -m pip install -e ".[core]"
# 完整混合检索版（含 LanceDB + ONNXRuntime）
.venv\Scripts\python.exe -m pip install -e ".[core,lancedb]"

# 构建 LanceDB 父子分块 + ONNX 向量混合索引
pcb-assistant --catalog data/my_catalog lance-build

# 秒级热导入新资料（PDF / Excel / Word / Markdown / TXT）
pcb-assistant --catalog data/my_catalog lance-add docs/my_sop.pdf

# 启动工作台 + /mcp + /v1 多模态网关
pcb-assistant --catalog data/my_catalog web --desktop --reuse-running --auto-port

# 纯本地命令行确定性问答（零外部请求、零模型依赖）
pcb-assistant --catalog data/my_catalog chat "8层板 IT-180A 压合后板边出现白斑，真空曲线正常，怎么排查？" --model off
```

### 接入外部客户端（MCP / Open WebUI / 手机 App）

1. **手机 App（Kelivo / RikkaHub / Chatbox）与团队门户（Open WebUI / Dify）**：
   点击工作台左下角 **手机图标**，选择固定公网域名 / Tailscale Funnel / 局域网任一方式，一键复制 `Base URL (…/v1)`、`API Key` 与模型 ID（`pcb-agent` / `pcb-local`）；仓库内置 [Open WebUI 原生引用角标插件](integrations/open_webui_pcb_pipe.py) 与 [团队门户 Compose 模板](integrations/docker-compose.team-portal.yml)。
2. **本地 stdio MCP**（Cursor / Claude Desktop / Cherry Studio，自动复用本机渠道配置，**无需写入明文 Key**）：
   ```powershell
   # 默认暴露单入口 pcb_answer；加 --toolset agent 开放全部 8 个只读工具
   pcb-mcp --catalog data/my_catalog --toolset agent
   ```
3. **HTTP MCP & REST / SSE**：`web` 服务同时提供 `POST /mcp`（Streamable HTTP MCP）、`POST /api/answer` 与 `POST /api/answer/stream`。详见 [MCP 与工作台指南](docs/UNIFIED_PCB_ASSISTANT.md)。

---

## 工程边界与诚实声明

- **只读与不可信源隔离**：基线知识库全程只读；历史邮件、附件与 OCR 文本严格作为不可信数据隔离，无法篡改配置或触发工具越权。
- **非量产工艺放行依据**：历史邮件讨论、OCR 数值与候选原因均未经过独立实验复核，**不可直接作为量产工艺配方或放行依据**，须经切片、压机曲线与工艺工程师签核确认。
- **工程验证**：内置 150 条合成评测骨架与 750+ 项回归测试（覆盖父子分块、引用白名单、脱敏零残留、提示注入、`/connect` 鉴权与工作台全链路），CI 覆盖 `Windows / Linux × Python 3.11 / 3.12 / 3.13` 六矩阵；因尚未建立专家标注 gold，系统不对外宣称准确率或发布就绪结论。

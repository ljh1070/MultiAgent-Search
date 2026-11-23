<p align="center">
  <h1 align="center">🤖 MultiAgent-Search</h1>
  <p align="center"><b>轻量级多智能体协作系统 —— AI Agent 开发入门实战项目</b></p>
  <p align="center">
    <img src="https://img.shields.io/badge/Python-3.10+-blue.svg" alt="Python">
    <img src="https://img.shields.io/badge/FastAPI-0.129-green.svg" alt="FastAPI">
    <img src="https://img.shields.io/badge/LangGraph-1.0-orange.svg" alt="LangGraph">
    <img src="https://img.shields.io/badge/deepagents-0.4-purple.svg" alt="deepagents">
    <img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License">
    <img src="https://img.shields.io/badge/适合-学习练手-brightgreen.svg" alt="learning">
  </p>
</p>

---

## 🎯 这是什么

一个 **不到 1000 行代码** 的 AI Agent 学习项目。用最精简的方式展示如何基于 LangChain 生态构建**多智能体协作系统** — 一个"主智能体"像团队负责人一样调度三个"子智能体"（网络搜索、数据库查询、知识库检索）协同完成复杂任务。

**如果你是这样的人，这项目就是为你准备的 👇**

- 正在学 LangChain / LangGraph，想找一个**完整、能跑**的实战项目
- 对"多智能体编排"感兴趣，但不想一上来就看复杂的 AutoGPT / CrewAI 源码
- 想理解 **FastAPI + WebSocket + Agent** 怎么组合成一个真实可用的系统
- 面试前需要一个 AI Agent 项目充实简历，并且能讲清楚每个设计决策

---

## 🏗️ 架构

### 整体架构图

```mermaid
graph TD
    U[👤 用户浏览器] -->|POST /api/task| S[FastAPI Server]
    U <-->|WebSocket /ws/:id| S
    S -->|asyncio.create_task| MA[主智能体 Orchestrator]
    MA -->|调度| SA1[子智能体 1<br/>网络搜索]
    MA -->|调度| SA2[子智能体 2<br/>数据库查询]
    MA -->|调度| SA3[子智能体 3<br/>RAG知识库]
    SA1 -->|Tavily API| W[🌐 互联网]
    SA2 -->|PostgreSQL| D[(数据库)]
    SA3 -->|RAGFlow SDK| R[📚 知识库]
    MA -->|生成| MD[Markdown 报告]
    MD -->|转换| PDF[PDF 文件]
    S -->|实时推送进度| U

    style MA fill:#e1f5fe,stroke:#0288d1,stroke-width:2px
    style SA1 fill:#fff3e0,stroke:#f57c00
    style SA2 fill:#e8f5e9,stroke:#388e3c
    style SA3 fill:#fce4ec,stroke:#c62828
```

### 请求流程图

```mermaid
sequenceDiagram
    participant U as 用户
    participant S as Server (FastAPI)
    participant M as Monitor (WebSocket)
    participant A as 主智能体
    participant T1 as 子智能体 (搜索)
    participant T2 as 子智能体 (数据库)

    U->>S: POST /api/task {query}
    S->>S: 生成 thread_id
    S-->>U: {status:"started", thread_id}
    S->>A: asyncio.create_task(agent)

    U->>M: WebSocket 连接 /ws/{thread_id}

    A->>M: "正在分析需求..."
    M-->>U: 实时推送

    A->>T1: "搜索最新AI动态"
    T1->>M: "调用网络搜索工具..."
    M-->>U: 实时推送
    T1-->>A: 搜索结果

    A->>T2: "查询历史数据"
    T2->>M: "执行SQL查询..."
    M-->>U: 实时推送
    T2-->>A: 查询结果

    A->>M: "正在生成Markdown报告..."
    M-->>U: 实时推送
    A-->>S: 任务完成
    M-->>U: "✅ 报告已生成"
```

### 数据流

1. 用户 `POST /api/task` 发自然语言请求
2. 主智能体分析需求，决定调用哪些子智能体
3. 子智能体各司其职 — 搜网络 / 查数据库 / 翻知识库
4. 主智能体汇总信息，生成 Markdown 报告（可转 PDF）
5. 全过程经 WebSocket 实时推送前端

---

## 🚀 快速开始（Windows + 本机 PostgreSQL）

> 零基础详细版请看：[本地运行指南.md](本地运行指南.md)

### 环境要求

- **Python 3.10+**（推荐 3.12）
- **本机已安装 PostgreSQL**（默认端口 5432）
- **DeepSeek API Key**（[申请地址](https://platform.deepseek.com/api_keys)）
- **Tavily API Key**（[免费注册](https://tavily.com)，每月 1000 次）

> 📌 RAGFlow 知识库是可选的，不配也能跑 — 主智能体会自动跳过没有的服务。

### 1. 创建虚拟环境并安装依赖

```powershell
cd work11\MultiAgent-Search
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

如果 PowerShell 提示“禁止运行脚本”，先执行一次：

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

### 2. 配置环境变量

```powershell
Copy-Item .env.example .env
notepad .env
```

最少填这 3 项（其余保持默认即可）：

```env
DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxx
PGPASSWORD=你的PostgreSQL密码
TAVILY_API_KEY=tvly-xxxxxxxxxxxxxxxx
```

模型默认使用 DeepSeek 最新版 **`deepseek-flash`**。想用更强的
**`deepseek-v4-pro`**，把 `LLM_MODEL` 改成 `deepseek-v4-pro` 即可。

### 3. 初始化 PostgreSQL 数据库

```powershell
python scripts/init_db.py
```

脚本会自动：

1. 创建 `deep_search` 数据库；
2. 执行 `sql/init.sql`，创建 7 张业务表；
3. 清空演示表并生成 1000 行模拟数据；
4. 打印各表行数。

数据规模：`customers` 80 行、`products` 100 行、`orders` 600 行、`order_items` 100 行、`inventory` 60 行、`campaigns` 30 行、`reviews` 30 行，合计 1000 行。

> 如果提示密码错误，请检查 `.env` 里的 `PGPASSWORD` 是否就是安装 PostgreSQL 时设置的密码。

### 4. 环境自检

```powershell
python scripts/check_setup.py
```

想顺便真实调用一次 DeepSeek 测试连通性（会消耗极少量 token）：

```powershell
python scripts/check_setup.py --live
```

### 5. 启动

```powershell
python api/server.py
```

打开浏览器访问 `http://localhost:8000` — 内置调试页面，支持多会话标签页。

或者访问 `http://localhost:8000/docs` 用 Swagger 直接调 API。

### 6. 试一试

在网页输入框里试这些任务：

- `查询 orders 表里各品类的总销售额，并给出分析`
- `搜索最近 AI Agent 领域的最新进展`
- `写一份 2026 年 AI Agent 行业分析报告，并生成 PDF`

也可以直接用 API：

```powershell
curl -X POST http://localhost:8000/api/task `
  -H "Content-Type: application/json" `
  -d '{"query": "查询 orders 表里各品类的总销售额"}'
```

WebSocket 实时进度：`ws://localhost:8000/ws/{返回的 thread_id}`

### 🎬 Demo

<!-- TODO: 替换为你的 Demo GIF -->
![Demo](docs/demo.gif)

---

## 📖 你能学到什么

| 知识点 | 项目中的体现 |
|--------|------------|
| **Orchestrator 多智能体模式** | `agent/main_agent.py` — 主智能体调度 3 个子智能体 |
| **Prompt Engineering** | `prompt/prompts.yml` — system_prompt 约束 Agent 行为 |
| **LangChain @tool 自定义工具** | `tools/` — 8 个工具函数的完整写法 |
| **FastAPI 异步后台任务** | `api/server.py` — `asyncio.create_task` 非阻塞执行 |
| **WebSocket 实时推送** | `api/monitor.py` — 工具调用进度实时推前端 |
| **ContextVar 协程隔离** | `api/context.py` — 多用户并发数据不串台 |
| **文件操作安全** | `utils/path_utils.py` — 12 种路径场景防护 |
| **RAG 知识库对接** | `tools/ragflow_tools.py` — RAGFlow SDK 实战 |
| **NL2SQL 自然语言查库** | `tools/db_tools.py` — Agent 自动写 SQL 执行 |
| **对话持久化** | `agent/main_agent.py` — SqliteSaver checkpointer |

---

## 📁 项目结构

```
MultiAgent-Search/
│
├── agent/                          # 🤖 智能体层（核心）
│   ├── llm.py                      # DeepSeek 模型初始化
│   ├── prompts.py                  # YAML 提示词加载器
│   ├── main_agent.py               # ★ 主智能体 + 异步执行引擎
│   └── subagents/
│       ├── network_search_agent.py # 网络搜索子智能体
│       ├── database_query_agent.py # 数据库查询子智能体
│       └── knowledge_base_agent.py # 知识库子智能体
│
├── api/                            # 🌐 Web 接口层
│   ├── server.py                   # FastAPI 入口 + 路由
│   ├── context.py                  # ContextVar 协程隔离
│   ├── monitor.py                  # WebSocket 连接池 + 埋点监控
│   └── static/
│       └── index.html              # 前端调试页面
│
├── tools/                          # 🔧 工具函数（8 个 @tool）
│   ├── tavily_tool.py              # 网络搜索（含超时重试）
│   ├── db_tools.py                 # 数据库查询三件套
│   ├── ragflow_tools.py            # RAGFlow 知识库检索
│   ├── markdown_tools.py           # 生成 Markdown
│   ├── pdf_tools.py                # Markdown → PDF
│   └── upload_file_read_tool.py    # 读取上传文件
│
├── utils/                          # 🛠 工具层
│   ├── path_utils.py               # 路径安全解析
│   ├── retry.py                    # 指数退避重试装饰器
│   └── word_converter.py           # Word COM 引擎
│
├── prompt/
│   └── prompts.yml                 # 提示词配置
│
├── sql/
│   └── init.sql                    # PostgreSQL 建表 + 基础示例
│
├── scripts/
│   ├── init_db.py                  # 一键创建数据库、建表并生成 1000 行数据
│   ├── seed_mock_data.py           # 单独重新生成 1000 行模拟数据
│   └── check_setup.py              # 环境自检（DeepSeek / PostgreSQL / Tavily）
│
├── data/
│   └── checkpoints.db              # SQLite 对话持久化（不是业务数据库）
│
├── requirements.txt                # 依赖清单（版本锁定）
├── .env.example                    # 环境变量模板
├── 本地运行指南.md                  # 零基础详细步骤
├── LICENSE                         # MIT License
└── README.md
```

---

## 📖 推荐阅读顺序

| 顺序 | 文件 | 重点 |
|------|------|------|
| 1️⃣ | `agent/llm.py` | DeepSeek 模型怎么初始化、思考模式怎么关 |
| 2️⃣ | `prompt/prompts.yml` | system_prompt 怎么写、怎么约束 Agent |
| 3️⃣ | `agent/subagents/network_search_agent.py` | 最简单的子智能体，理解"子智能体 = 字典配置" |
| 4️⃣ | `tools/tavily_tool.py` | 完整 @tool 写法，埋点怎么做 |
| 5️⃣ | `agent/main_agent.py` | **核心** — 主智能体怎么 orchestrate、怎么流式执行 |
| 6️⃣ | `api/server.py` | FastAPI 怎么和 Agent 结合，异步任务怎么触发 |
| 7️⃣ | `api/monitor.py` | WebSocket 实时推送，事件循环归属判断 |
| 8️⃣ | `api/context.py` | ContextVar 为什么比全局变量好 |
| 9️⃣ | `utils/path_utils.py` | Agent 文件安全 — 边界场景大全 |

---

## 🧪 练手建议

项目的设计刻意保持简洁，给你留了很多动手空间：

### 入门级（加深理解）

- [ ] **换个模型**：把 `LLM_MODEL` 从 `deepseek-flash` 改成 `deepseek-v4-pro`，体验效果和价格差异
- [ ] **加一个子智能体**：比如"天气查询助手"，体验加子智能体要改多少行代码
- [ ] **改 system_prompt**：把"电商运营分析"换成你自己的业务场景

### 进阶级（工程能力）

- [ ] **加反思机制**：让子智能体执行完后再自我检查，提高准确性
- [ ] **加 JWT 认证**：给 `/api/task` 加上登录校验
- [ ] **给子智能体加通信**：让数据库和搜索子智能体互相交换信息

### 挑战级（深入学习）

- [ ] **WeasyPrint 替代 Word COM**：摆脱 Windows 依赖，Linux 也能跑 PDF 转换
- [ ] **人工审批节点**：敏感操作需用户确认才执行（LangGraph interrupt）
- [ ] **Docker 化**：写 Dockerfile + docker-compose，一键启动

---

## 🔧 技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| Agent 框架 | deepagents (LangChain 官方) | 多智能体编排 |
| 图编排 | LangGraph + SqliteSaver | 状态图 + 对话持久化 |
| LLM 接入 | DeepSeek 最新版 API（OpenAI 兼容协议） | `deepseek-flash` / `deepseek-v4-pro` |
| Web 框架 | FastAPI + Uvicorn | 异步 HTTP + 原生 WebSocket |
| 搜索引擎 | Tavily API | AI 专用搜索，免费额度 |
| 知识库 | RAGFlow（可选） | 开源 RAG 引擎 |
| 数据库 | PostgreSQL（本机） | Agent 自动写 SQL |
| 文档生成 | markdown + Word COM | MD 生成 + PDF 转换 |

---

## ❓ FAQ

### Q: 为什么选 deepagents？

**A:** 自己写编排要处理状态管理、tool_call 路由、流式输出、错误恢复等一堆事。`deepagents` 封装好了，你只需定义子智能体的 name / description / tools，框架帮你调度。先理解"用框架能做什么"，再看源码"框架怎么做的"。

### Q: 没有 RAGFlow 能跑吗？数据库必须装 PostgreSQL 吗？

**A:** RAGFlow 可以不配，知识库助手会自动跳过。数据库方面，本项目已经改成使用本机安装的 PostgreSQL；对话记忆仍然用 SQLite（`data/checkpoints.db`），这样不用额外配置。只要配好 DeepSeek + PostgreSQL + Tavily，就能体验完整链路。

### Q: 为什么用 ContextVar 而不是全局变量？

**A:** FastAPI 下多个请求跑在同一线程的不同协程里。用全局变量的话，用户 A 的数据会被用户 B 覆盖（串台）。ContextVar 是 asyncio 原生支持的协程级变量，每个请求链路互不干扰。

### Q: 项目为什么不到 1000 行？

**A:** 故意的。学习项目，不是生产项目。每个模块只做一件事，代码少才容易看懂。把这 1000 行读明白，多智能体 Agent 的核心概念就掌握了。

---

## 📄 License

MIT License — 随意使用、修改、分发。基于本项目做了有趣的东西，欢迎提 PR 😄

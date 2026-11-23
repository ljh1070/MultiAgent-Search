# MultiAgent-Search 本地运行指南（PostgreSQL + DeepSeek）

> 项目位置：`C:\Users\ASUS\Desktop\agent-learn\work11\MultiAgent-Search`
> 数据库：本机 PostgreSQL（端口 5432）
> 大模型：DeepSeek 最新版 API（`deepseek-flash` / `deepseek-v4-pro`）

---

## 1. 创建并激活虚拟环境

```powershell
cd C:\Users\ASUS\Desktop\agent-learn\work11\MultiAgent-Search
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

成功后命令行前面会出现 `(.venv)`。

如果提示“禁止运行脚本”：

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

---

## 2. 安装依赖

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

下载慢可以换镜像：

```powershell
pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/
```

---

## 3. 准备两个 API Key

### DeepSeek

1. 打开 <https://platform.deepseek.com/>
2. 登录后进入 **API Keys**
3. 创建并复制 `sk-` 开头的 Key
4. 账户需要有余额

### Tavily（网络搜索）

1. 打开 <https://tavily.com/>
2. 注册并复制 `tvly-` 开头的 Key

---

## 4. 填写 `.env`

```powershell
Copy-Item .env.example .env
notepad .env
```

需要改这 3 项：

```env
DEEPSEEK_API_KEY=sk-你的DeepSeek密钥
PGPASSWORD=你的PostgreSQL密码
TAVILY_API_KEY=tvly-你的Tavily密钥
```

其余保持默认：

```env
DEEPSEEK_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-flash
LLM_THINKING=disabled

PGHOST=localhost
PGPORT=5432
PGDATABASE=deep_search
PGUSER=postgres
PGCONNECT_TIMEOUT=10
```

> `PGPASSWORD` 是安装 PostgreSQL 时设置的密码；如果忘了，可以用 pgAdmin 重置。
> `.env` 不要提交到 Git。

---

## 5. 初始化 PostgreSQL

```powershell
python scripts/init_db.py
```

脚本会自动创建 `deep_search` 数据库、7 张业务表，并生成合计 1000 行模拟数据：

- `customers` 80 行
- `products` 100 行
- `orders` 600 行
- `order_items` 100 行
- `inventory` 60 行
- `campaigns` 30 行
- `reviews` 30 行

成功输出类似：

```text
[1/4] 数据库 deep_search 已存在，跳过创建。
[2/4] 已执行 sql/init.sql（7 张业务表）。
[3/4] 正在生成 1000 行模拟数据...
[4/4] 模拟数据生成完成：
      customers       80 行
      products       100 行
      orders         600 行
      order_items    100 行
      inventory       60 行
      campaigns       30 行
      reviews         30 行
      合计          1000 行
```

---

## 6. 环境自检

```powershell
python scripts/check_setup.py
```

想真实调用一次 DeepSeek：

```powershell
python scripts/check_setup.py --live
```

---

## 7. 启动

```powershell
python api/server.py
```

浏览器打开：

```text
http://localhost:8000
```

停止服务：`Ctrl + C`。

---

## 8. 试一试

- `查询 orders 表里各品类的总销售额，并给出分析`
- `搜索最近 AI Agent 领域的最新进展`
- `写一份 2026 年 AI Agent 行业分析报告，并生成 PDF`

生成的 Markdown / PDF 在：

```text
output\session_<会话ID>\
```

---

## 9. 常见问题

### `python` 不是内部或外部命令

用 `py -3.12`，或重新安装 Python 时勾选 “Add Python to PATH”。

### `ModuleNotFoundError: No module named 'xxx'`

虚拟环境没激活，确认命令行前面有 `(.venv)`，再执行：

```powershell
pip install -r requirements.txt
```

### `password authentication failed for user "postgres"`

`.env` 里的 `PGPASSWORD` 不对，检查或重置 PostgreSQL 密码。

### `database "deep_search" does not exist`

```powershell
python scripts/init_db.py
```

### `connection refused`

检查 PostgreSQL 服务：

```powershell
Get-Service postgresql-x64-18
```

状态应为 `Running`。

### `psql` 不是内部或外部命令

PostgreSQL 在 `F:\PostgreSQL`，用完整路径：

```powershell
& "F:\PostgreSQL\bin\psql.exe" -U postgres -d deep_search -f sql\init.sql
```

### DeepSeek 401 / 402 / 429

- `401`：Key 错误；
- `402`：余额不足；
- `429`：请求太频繁。

### PDF 转换失败

PDF 使用 Microsoft Word COM 接口，需要安装 Word。只生成 Markdown 不受影响。

### RAGFlow 没配置

不会影响启动，知识库助手会跳过。

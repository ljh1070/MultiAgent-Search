"""环境自检脚本：检查 DeepSeek、PostgreSQL、Tavily 是否配置正确。

运行：
    python scripts/check_setup.py

想顺便真实调用一次 DeepSeek（会消耗极少量 token）：
    python scripts/check_setup.py --live
"""

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ENV_PATH = PROJECT_ROOT / ".env"

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

if load_dotenv is not None and ENV_PATH.exists():
    load_dotenv(ENV_PATH, override=False)

OK = "[OK]"
WARN = "[提示]"
FAIL = "[失败]"


def check_env_file() -> bool:
    if not ENV_PATH.exists():
        print(f"{FAIL} 找不到 .env 文件：{ENV_PATH}")
        print("       请先执行：Copy-Item .env.example .env，然后填入配置。")
        return False
    print(f"{OK} 已找到 .env：{ENV_PATH}")
    return True


def check_python_packages() -> bool:
    """提前检查关键依赖，避免启动时才报 ModuleNotFoundError。"""
    packages = {
        "psycopg": "psycopg[binary]",
        "fastapi": "fastapi",
        "uvicorn": "uvicorn",
        "langchain": "langchain",
        "langchain_core": "langchain-core",
        "langgraph.checkpoint.sqlite": "langgraph-checkpoint-sqlite",
        "deepagents": "deepagents",
        "tavily": "tavily-python",
        "dotenv": "python-dotenv",
        "yaml": "PyYAML",
        "matplotlib": "matplotlib",
    }
    missing = []
    for module, package in packages.items():
        try:
            __import__(module)
        except Exception as e:
            missing.append(f"{module}（{package}）：{e}")

    if missing:
        print(f"{FAIL} 缺少 Python 依赖：")
        for item in missing:
            print(f"       - {item}")
        print("       请先激活虚拟环境，再执行：pip install -r requirements.txt")
        return False

    print(f"{OK} 核心 Python 依赖已安装")
    return True


def check_deepseek() -> bool:
    key = os.getenv("DEEPSEEK_API_KEY", "")
    model = os.getenv("LLM_MODEL", "deepseek-flash")
    base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

    if not key or "替换" in key:
        print(f"{FAIL} DEEPSEEK_API_KEY 未填写，或仍是模板占位符。")
        print("       申请地址：https://platform.deepseek.com/api_keys")
        return False

    print(f"{OK} DeepSeek Key 已填写（{key[:6]}...{key[-4:]}）")
    print(f"     Base URL：{base_url}")
    print(f"     模型：{model}")

    try:
        from agent.llm import model as llm  # noqa: F401
        print(f"{OK} 模型对象创建成功：{type(llm).__name__}")
    except Exception as e:
        print(f"{FAIL} 模型创建失败：{e}")
        return False

    if "--live" in sys.argv:
        print("     正在真实调用 DeepSeek 测试连接...")
        try:
            from agent.llm import model as llm

            reply = llm.invoke("请只回复四个字：连接成功")
            content = getattr(reply, "content", reply)
            print(f"{OK} DeepSeek 返回：{content}")
        except Exception as e:
            print(f"{FAIL} DeepSeek 调用失败：{e}")
            print("       常见原因：Key 错误、账户余额不足、网络无法访问 api.deepseek.com。")
            return False

    return True


def check_postgres() -> bool:
    import psycopg

    config = {
        "host": os.getenv("PGHOST", "localhost"),
        "port": int(os.getenv("PGPORT", "5432")),
        "user": os.getenv("PGUSER", "postgres"),
        "password": os.getenv("PGPASSWORD"),
        "dbname": os.getenv("PGDATABASE", "deep_search"),
        "connect_timeout": int(os.getenv("PGCONNECT_TIMEOUT", "10")),
    }
    config = {k: v for k, v in config.items() if v not in (None, "")}

    print(
        f"     PostgreSQL：{config.get('host')}:{config.get('port')}"
        f" / 用户 {config.get('user')} / 数据库 {config.get('dbname')}"
    )

    try:
        with psycopg.connect(**config) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT current_database(), version()")
                dbname, version = cur.fetchone()
                print(f"{OK} PostgreSQL 连接成功：{dbname}")
                print(f"     版本：{version.splitlines()[0]}")

                cur.execute(
                    "SELECT tablename FROM pg_tables "
                    "WHERE schemaname = 'public' ORDER BY tablename"
                )
                tables = [row[0] for row in cur.fetchall()]
                if tables:
                    print(f"{OK} 当前库的表：{', '.join(tables)}")
                else:
                    print(f"{WARN} 当前库没有表。请运行：python scripts/init_db.py")

                if "orders" in tables:
                    cur.execute("SELECT COUNT(*) FROM orders")
                    count = cur.fetchone()[0]
                    print(f"{OK} orders 表有 {count} 条示例数据。")
                else:
                    print(f"{WARN} 没有找到 orders 表，数据库助手将查不到示例数据。")
        return True
    except psycopg.OperationalError as e:
        print(f"{FAIL} PostgreSQL 连接失败：{e}")
        print("       请检查 .env 中的 PGPASSWORD，以及 PostgreSQL 服务是否启动。")
        print("       服务名：postgresql-x64-18")
        return False
    except psycopg.Error as e:
        print(f"{FAIL} PostgreSQL 查询失败：{e}")
        print("       如果提示 database does not exist，请运行：python scripts/init_db.py")
        return False


def check_tavily() -> bool:
    key = os.getenv("TAVILY_API_KEY", "")
    if not key or "替换" in key:
        print(f"{WARN} TAVILY_API_KEY 未填写，网络搜索助手会跳过搜索。")
        print("       免费注册：https://tavily.com")
        return False
    print(f"{OK} Tavily Key 已填写（{key[:6]}...）")
    return True


def check_ragflow() -> None:
    url = os.getenv("RAGFLOW_API_URL", "")
    key = os.getenv("RAGFLOW_API_KEY", "")
    if url and key:
        print(f"{OK} RAGFlow 已配置：{url}")
    else:
        print(f"{WARN} RAGFlow 未配置（可选），知识库助手会自动跳过。")


def main() -> int:
    print("=" * 60)
    print("MultiAgent-Search - 环境自检")
    print("=" * 60)
    print(f"Python：{sys.version.split()[0]}")
    print(f"项目目录：{PROJECT_ROOT}")
    print("-" * 60)

    if not check_env_file():
        return 1

    if not check_python_packages():
        return 1

    deepseek_ok = check_deepseek()
    print("-" * 60)
    postgres_ok = check_postgres()
    print("-" * 60)
    check_tavily()
    check_ragflow()
    print("-" * 60)

    if deepseek_ok and postgres_ok:
        print("核心配置检查通过！")
        print("启动项目：python api/server.py")
        print("浏览器打开：http://localhost:8000")
        return 0

    print("还有配置未完成，请根据上面的 [失败] / [提示] 处理。")
    return 1


if __name__ == "__main__":
    sys.exit(main())

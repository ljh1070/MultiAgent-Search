"""一键创建 PostgreSQL 数据库并导入 1000 行模拟数据。

使用前提：项目根目录的 .env 已经填好 PGHOST / PGPORT / PGUSER / PGPASSWORD。

运行：
    python scripts/init_db.py

脚本会：
1. 连接到 PostgreSQL 自带的 postgres 数据库；
2. 如果 deep_search 不存在，就创建它；
3. 连接到 deep_search，执行 sql/init.sql 创建 7 张业务表；
4. 清空演示表并生成 1000 行模拟数据；
5. 打印各表行数。
"""

import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg import sql

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = PROJECT_ROOT / ".env"
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from seed_mock_data import TOTAL_ROWS, seed_database  # noqa: E402


def get_config() -> dict:
    load_dotenv(ENV_PATH, override=False)

    config = {
        "host": os.getenv("PGHOST", "localhost"),
        "port": int(os.getenv("PGPORT", "5432")),
        "user": os.getenv("PGUSER", "postgres"),
        "password": os.getenv("PGPASSWORD"),
        "connect_timeout": int(os.getenv("PGCONNECT_TIMEOUT", "10")),
    }
    return {k: v for k, v in config.items() if v not in (None, "")}


def split_sql_statements(sql_text: str) -> list[str]:
    """按分号拆分 SQL 文件，避免一次执行多条语句时的兼容问题。"""
    statements = []
    buffer = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        buffer.append(line)
        if stripped.endswith(";"):
            statement = "\n".join(buffer).strip().rstrip(";").strip()
            if statement:
                statements.append(statement)
            buffer = []
    if buffer:
        statement = "\n".join(buffer).strip()
        if statement:
            statements.append(statement)
    return statements


def main() -> int:
    if not ENV_PATH.exists():
        print(f"[错误] 找不到 {ENV_PATH}")
        print("请先把 .env.example 复制为 .env，并填写 PostgreSQL 密码。")
        return 1

    config = get_config()
    dbname = os.getenv("PGDATABASE", "deep_search")

    print("=" * 60)
    print("MultiAgent-Search - PostgreSQL 初始化")
    print("=" * 60)
    print(f"连接地址：{config.get('host')}:{config.get('port')}")
    print(f"登录用户：{config.get('user')}")
    print(f"目标数据库：{dbname}")
    print("-" * 60)

    # 1. 连接到 postgres 维护库，检查/创建目标数据库
    try:
        with psycopg.connect(**config, dbname="postgres", autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT 1 FROM pg_database WHERE datname = %s",
                    (dbname,),
                )
                exists = cur.fetchone() is not None
                if exists:
                    print(f"[1/4] 数据库 {dbname} 已存在，跳过创建。")
                else:
                    cur.execute(
                        sql.SQL("CREATE DATABASE {} ENCODING 'UTF8'").format(
                            sql.Identifier(dbname)
                        )
                    )
                    print(f"[1/4] 已创建数据库 {dbname}。")
    except psycopg.OperationalError as e:
        print("\n[错误] 连接 PostgreSQL 失败。")
        print(f"详细信息：{e}")
        print("\n请检查：")
        print("  1. .env 里的 PGPASSWORD 是否是安装 PostgreSQL 时设置的密码；")
        print("  2. PostgreSQL 服务是否正在运行（服务名 postgresql-x64-18）；")
        print("  3. PGHOST / PGPORT 是否正确（默认 localhost:5432）。")
        return 1
    except psycopg.Error as e:
        print(f"\n[错误] 创建数据库失败：{e}")
        return 1

    # 2. 连接到目标库，执行建表脚本
    schema_path = PROJECT_ROOT / "sql" / "init.sql"
    if not schema_path.exists():
        print(f"[错误] 找不到建表脚本：{schema_path}")
        return 1

    schema_sql = schema_path.read_text(encoding="utf-8")
    try:
        with psycopg.connect(**config, dbname=dbname, autocommit=True) as conn:
            with conn.cursor() as cur:
                for statement in split_sql_statements(schema_sql):
                    cur.execute(statement)
                print("[2/4] 已执行 sql/init.sql（7 张业务表）。")

            print("[3/4] 正在生成 1000 行模拟数据...")
            counts = seed_database(conn)
            print("[4/4] 模拟数据生成完成：")
            for table, count in counts.items():
                print(f"      {table:<12} {count:>5} 行")
            total = sum(counts.values())
            if total != TOTAL_ROWS:
                print(f"[错误] 数据量校验失败：期望 {TOTAL_ROWS} 行，实际 {total} 行。")
                return 1
            print(f"      合计         {total:>5} 行")
    except psycopg.Error as e:
        print(f"\n[错误] 执行 sql/init.sql 或写入模拟数据失败：{e}")
        return 1
    except RuntimeError as e:
        print(f"\n[错误] {e}")
        return 1

    print("-" * 60)
    print("初始化完成！可以继续运行：python scripts/check_setup.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())

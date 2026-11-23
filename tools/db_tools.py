"""PostgreSQL 数据库查询工具（供“数据分析助手”子智能体使用）。

项目已完全切换到 PostgreSQL，使用 psycopg 3 连接。

.env 中需要配置：
    PGHOST=localhost
    PGPORT=5432
    PGDATABASE=deep_search
    PGUSER=postgres
    PGPASSWORD=你的数据库密码
"""

import os

from dotenv import find_dotenv, load_dotenv
from langchain_core.tools import tool
from psycopg import Error, connect, sql

from api.monitor import monitor

# 从项目根目录的 .env 读取配置
load_dotenv(find_dotenv(), override=False)


def get_db_config() -> dict:
    """从环境变量读取 PostgreSQL 连接配置。"""
    config = {
        "host": os.getenv("PGHOST", "localhost"),
        "port": int(os.getenv("PGPORT", "5432")),
        "user": os.getenv("PGUSER", "postgres"),
        "password": os.getenv("PGPASSWORD"),
        "dbname": os.getenv("PGDATABASE", "deep_search"),
        "connect_timeout": int(os.getenv("PGCONNECT_TIMEOUT", "10")),
    }
    # 去掉空值，避免把空字符串当成真实配置
    config = {k: v for k, v in config.items() if v not in (None, "")}

    required_keys = ["user", "dbname"]
    missing_keys = [k for k in required_keys if k not in config]
    if missing_keys:
        raise ValueError(f"缺失数据库核心配置：{', '.join(missing_keys)}")

    return config


def _format_rows(description, rows) -> str:
    """把查询结果转成 CSV 文本，方便大模型阅读。"""
    columns = [desc.name for desc in description]
    result_rows = [
        ",".join("" if value is None else str(value) for value in row)
        for row in rows
    ]
    header_str = ",".join(columns)
    data_str = "\n".join(result_rows)
    return f"{header_str}\n{data_str}" if data_str else header_str


@tool
def list_sql_tables() -> str:
    """
    查询当前 PostgreSQL 数据库中所有可用的表！
    作用：为了模型识别有哪些可用的表！方便进行后续的自定义 SQL 查询。
    :return: 有表： 可用的表有：表1,表2,表3....  没有表: 没有可用的表   出现异常：查询出现异常：异常信息
    """
    monitor.report_tool(tool_name="数据库表名查询工具：list_sql_tables", args={})

    try:
        config = get_db_config()
        with connect(**config) as conn:
            with conn.cursor() as cursor:
                # PostgreSQL 没有 SHOW TABLES，需要查询系统表
                cursor.execute(
                    """
                    SELECT tablename
                    FROM pg_tables
                    WHERE schemaname = 'public'
                    ORDER BY tablename
                    """
                )
                tables = cursor.fetchall()
                if not tables:
                    return "没有可用的表"
                table_names = [table[0] for table in tables]
                return f"可用的表有：{', '.join(table_names)}"
    except Error as e:
        return f"查询出现异常：{str(e)}"
    except Exception as e:
        return f"查询出现异常：{str(e)}"


@tool
def get_table_data(table_name: str) -> str:
    """
    查询指定表名的数据！当前工具调用之前，必须先调用 list_sql_tables 完成表名的校验！
    此工具的作用：1. 可以完成单表数据的查询 2. 可以为多表查询提供表结构信息（列名 & 数据格式）
    :param table_name: 表名
    :return: csv 格式的数据（模拟表格数据格式），至多查询 100 条
    """
    monitor.report_tool(
        tool_name="数据库表数据查询工具：get_table_data",
        args={"table_name": table_name},
    )

    try:
        config = get_db_config()
        with connect(**config) as conn:
            with conn.cursor() as cursor:
                # 用 Identifier 安全拼接表名，避免 SQL 注入
                query = sql.SQL("SELECT * FROM {} LIMIT 100").format(
                    sql.Identifier(table_name)
                )
                cursor.execute(query)

                description = cursor.description
                if not description:
                    return f"数据表：{table_name}为空没有数据！"

                rows = cursor.fetchall()
                return _format_rows(description, rows)
    except Error as e:
        return f"查询出现异常：{str(e)}"
    except Exception as e:
        return f"查询出现异常：{str(e)}"


@tool
def execute_sql_query(query: str) -> str:
    """
    执行自定义查询 SQL 语句！切记：执行之前，需要通过 list_sql_tables 明确表名！
    执行 get_table_data 明确表结构和数据格式！
    :param query: 要执行的自定义 SQL 语句（PostgreSQL 语法）
    :return: csv 格式的数据（模拟表格数据格式），至多返回 100 条
    """
    monitor.report_tool(
        tool_name="数据库表数据查询工具：execute_sql_query",
        args={"query": query},
    )

    try:
        config = get_db_config()
        with connect(**config) as conn:
            with conn.cursor() as cursor:
                cursor.execute(query)

                description = cursor.description
                if not description:
                    return f"SQL 执行成功，影响行数：{cursor.rowcount}"

                # 限制返回行数，避免大结果集一次性塞进模型上下文
                rows = cursor.fetchmany(100)
                return _format_rows(description, rows)
    except Error as e:
        return f"查询出现异常：{str(e)}"
    except Exception as e:
        return f"查询出现异常：{str(e)}"


if __name__ == "__main__":
    # 手动测试：先确保 .env 已配置，并且已经执行过 sql/init.sql
    print(execute_sql_query.invoke({"query": "SELECT * FROM orders LIMIT 5"}))

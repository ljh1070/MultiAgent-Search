"""生成 MultiAgent-Search 的 1000 行模拟电商数据。

数据规模（合计 1000 行）：
    customers     80
    products     100
    orders       600
    order_items  100
    inventory     60
    campaigns     30
    reviews       30

运行方式：
    python scripts/seed_mock_data.py

首次使用请先运行 python scripts/init_db.py，或先执行 sql/init.sql 创建 7 张表。
注意：本脚本会清空上述 7 张演示表后重新生成数据。
"""

from __future__ import annotations

import os
import random
import sys
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import psycopg
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = PROJECT_ROOT / ".env"
RNG_SEED = 20261112
TODAY = date(2026, 11, 12)

TABLE_COUNTS = {
    "customers": 80,
    "products": 100,
    "orders": 600,
    "order_items": 100,
    "inventory": 60,
    "campaigns": 30,
    "reviews": 30,
}
TOTAL_ROWS = sum(TABLE_COUNTS.values())


def money(value: float | Decimal) -> Decimal:
    """保留两位小数，避免浮点误差写入 NUMERIC。"""
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def get_config() -> dict:
    load_dotenv(ENV_PATH, override=False)
    config = {
        "host": os.getenv("PGHOST", "localhost"),
        "port": int(os.getenv("PGPORT", "5432")),
        "user": os.getenv("PGUSER", "postgres"),
        "password": os.getenv("PGPASSWORD"),
        "dbname": os.getenv("PGDATABASE", "deep_search"),
        "connect_timeout": int(os.getenv("PGCONNECT_TIMEOUT", "10")),
    }
    return {key: value for key, value in config.items() if value not in (None, "")}


def random_datetime(rng: random.Random, start: date, end: date) -> datetime:
    """在日期区间内生成随机时间。"""
    start_dt = datetime.combine(start, time(0, 0, 0))
    end_dt = datetime.combine(end, time(23, 59, 59))
    seconds = int((end_dt - start_dt).total_seconds())
    return start_dt + timedelta(seconds=rng.randint(0, seconds))


def build_customers(rng: random.Random) -> list[dict]:
    surnames = ["张", "王", "李", "赵", "陈", "刘", "杨", "黄", "周", "吴",
                "徐", "孙", "马", "朱", "胡", "郭", "何", "高", "林", "罗"]
    given_names = ["伟", "芳", "娜", "敏", "静", "丽", "强", "磊", "军", "洋",
                   "勇", "艳", "杰", "娟", "涛", "明", "超", "霞", "平", "刚",
                   "文", "辉", "欣", "宁", "子涵", "雨桐", "浩然", "思远", "嘉怡", "一诺"]
    cities = [
        ("上海", "上海"), ("北京", "北京"), ("杭州", "浙江"), ("深圳", "广东"),
        ("广州", "广东"), ("成都", "四川"), ("武汉", "湖北"), ("南京", "江苏"),
        ("苏州", "江苏"), ("重庆", "重庆"), ("西安", "陕西"), ("长沙", "湖南"),
    ]
    levels = ["普通", "银卡", "金卡", "黑卡"]
    channels = ["天猫", "京东", "抖音", "微信小程序", "线下门店", "小红书"]
    deliveries = ["男", "女", "其他"]

    combinations = [(surname + given) for surname in surnames for given in given_names]
    names = rng.sample(combinations, TABLE_COUNTS["customers"])

    customers = []
    for index, name in enumerate(names):
        city, province = rng.choice(cities)
        register_date = date(2023, 1, 1) + timedelta(days=rng.randint(0, 1094))
        customers.append({
            "customer_no": f"CUS2026{index + 1:04d}",
            "customer_name": name,
            "gender": rng.choices(deliveries, weights=[48, 50, 2], k=1)[0],
            "age": rng.randint(18, 65),
            "city": city,
            "province": province,
            "register_date": register_date,
            "member_level": rng.choices(levels, weights=[38, 30, 23, 9], k=1)[0],
            "preferred_channel": rng.choices(channels, weights=[26, 22, 20, 15, 9, 8], k=1)[0],
            "created_at": datetime.combine(register_date, time(rng.randint(9, 21), rng.randint(0, 59))),
        })
    return customers


def build_products(rng: random.Random) -> list[dict]:
    families = [
        {
            "category": "数码电子", "subcategory": "手机", "brand": "Apple",
            "base": "iPhone 16 Pro", "price": 8999,
            "variants": ["128G 黑色", "256G 白色", "256G 原色钛金属", "512G 沙漠金", "1TB 旗舰版"],
        },
        {
            "category": "数码电子", "subcategory": "笔记本", "brand": "Apple",
            "base": "MacBook Air M4", "price": 8499,
            "variants": ["13 英寸 16G/256G", "13 英寸 16G/512G", "15 英寸 16G/512G", "15 英寸 24G/1T", "官翻 13 英寸"],
        },
        {
            "category": "数码电子", "subcategory": "平板", "brand": "Apple",
            "base": "iPad Pro M4", "price": 6799,
            "variants": ["11 英寸 256G", "11 英寸 512G", "13 英寸 256G", "13 英寸 1T", "蜂窝版 512G"],
        },
        {
            "category": "数码电子", "subcategory": "手机", "brand": "华为",
            "base": "华为 Mate 70 Pro", "price": 6499,
            "variants": ["12G+256G 曜石黑", "12G+512G 雪域白", "16G+512G 云杉绿", "16G+1T 星河银", "典藏版"],
        },
        {
            "category": "数码电子", "subcategory": "耳机", "brand": "索尼",
            "base": "索尼 WH-1000XM6", "price": 2499,
            "variants": ["黑色", "铂金银", "午夜蓝", "限定红", "礼盒装"],
        },
        {
            "category": "生活家电", "subcategory": "清洁电器", "brand": "戴森",
            "base": "戴森 V15 Detect", "price": 4990,
            "variants": ["标准版", "Absolute 版", "轻量版", "宠物家庭版", "官翻版"],
        },
        {
            "category": "生活家电", "subcategory": "扫地机器人", "brand": "石头",
            "base": "石头 G30", "price": 4599,
            "variants": ["标准版", "上下水版", "自动集尘版", "超薄版", "旗舰版"],
        },
        {
            "category": "生活家电", "subcategory": "空调", "brand": "美的",
            "base": "美的 酷省电空调", "price": 3299,
            "variants": ["1.5 匹 一级能效", "1.5 匹 三级能效", "2 匹 一级能效", "3 匹 柜机", "新风版"],
        },
        {
            "category": "生活家电", "subcategory": "冰箱", "brand": "海尔",
            "base": "海尔 十字四门冰箱", "price": 5899,
            "variants": ["465L 星蕴银", "501L 墨韵灰", "520L 零嵌版", "550L 母婴版", "600L 旗舰版"],
        },
        {
            "category": "运动鞋服", "subcategory": "运动鞋", "brand": "Nike",
            "base": "Nike Air Max 270", "price": 999,
            "variants": ["40 码", "41 码", "42 码", "43 码", "44 码"],
        },
        {
            "category": "运动鞋服", "subcategory": "运动鞋", "brand": "Adidas",
            "base": "Adidas Ultraboost 5", "price": 1299,
            "variants": ["40 码", "41 码", "42 码", "43 码", "44 码"],
        },
        {
            "category": "运动鞋服", "subcategory": "瑜伽服", "brand": "Lululemon",
            "base": "Lululemon Align 瑜伽裤", "price": 850,
            "variants": ["S 码 24 英寸", "M 码 25 英寸", "L 码 28 英寸", "XL 码 28 英寸", "高腰款"],
        },
        {
            "category": "运动鞋服", "subcategory": "冲锋衣", "brand": "始祖鸟",
            "base": "始祖鸟 Beta Jacket", "price": 4500,
            "variants": ["S 码 黑色", "M 码 黑色", "L 码 黑色", "M 码 军绿", "L 码 橙红"],
        },
        {
            "category": "美妆护肤", "subcategory": "精华水", "brand": "SK-II",
            "base": "SK-II 神仙水", "price": 1590,
            "variants": ["75ml", "160ml", "230ml", "330ml", "双支装"],
        },
        {
            "category": "美妆护肤", "subcategory": "精华", "brand": "雅诗兰黛",
            "base": "雅诗兰黛小棕瓶", "price": 1080,
            "variants": ["30ml", "50ml", "75ml", "100ml", "双支装"],
        },
        {
            "category": "美妆护肤", "subcategory": "精华", "brand": "珀莱雅",
            "base": "珀莱雅 双抗精华", "price": 289,
            "variants": ["30ml", "50ml", "60ml 礼盒", "双支装", "年度限定"],
        },
        {
            "category": "食品饮料", "subcategory": "零食", "brand": "三只松鼠",
            "base": "三只松鼠 坚果礼盒", "price": 168,
            "variants": ["经典装", "家庭装", "尊享礼盒", "每日坚果 30 包", "混合装"],
        },
        {
            "category": "食品饮料", "subcategory": "饮用水", "brand": "农夫山泉",
            "base": "农夫山泉 天然水", "price": 59,
            "variants": ["550ml×12", "550ml×24", "1.5L×12", "4L×6", "整箱装"],
        },
        {
            "category": "家居日用", "subcategory": "床品", "brand": "网易严选",
            "base": "网易严选 四件套", "price": 399,
            "variants": ["1.5m 床 灰色", "1.8m 床 米白", "2.0m 床 雾蓝", "加厚磨毛款", "新疆棉款"],
        },
        {
            "category": "母婴玩具", "subcategory": "积木", "brand": "乐高",
            "base": "乐高 城市系列", "price": 599,
            "variants": ["消防局", "警察局", "火车站", "太空基地", "港口套装"],
        },
    ]

    category_codes = {
        "数码电子": "DE", "生活家电": "HA", "运动鞋服": "SP",
        "美妆护肤": "BE", "食品饮料": "FD", "家居日用": "HM", "母婴玩具": "BB",
    }
    multipliers = [0.88, 0.96, 1.0, 1.15, 1.3]
    statuses = ["在售", "预售", "停售"]

    products = []
    index = 0
    for family in families:
        for variant_index, variant in enumerate(family["variants"]):
            index += 1
            unit_price = money(family["price"] * multipliers[variant_index])
            cost_price = money(float(unit_price) * rng.uniform(0.52, 0.78))
            launch_date = date(2024, 1, 1) + timedelta(days=rng.randint(0, 730))
            products.append({
                "sku": f"SKU-{category_codes[family['category']]}-{index:03d}",
                "product_name": f"{family['base']} {variant}",
                "category": family["category"],
                "subcategory": family["subcategory"],
                "brand": family["brand"],
                "unit_price": unit_price,
                "cost_price": cost_price,
                "launch_date": launch_date,
                "status": rng.choices(statuses, weights=[88, 6, 6], k=1)[0],
                "created_at": datetime.combine(launch_date, time(10, 0, 0)),
            })
    return products


def build_orders(rng: random.Random, customers: list[dict], products: list[dict]) -> list[dict]:
    statuses = ["completed", "shipped", "pending", "cancelled", "refunded"]
    channels = ["天猫", "京东", "抖音", "微信小程序", "线下门店", "小红书"]
    payments = ["支付宝", "微信支付", "银行卡", "货到付款", "其他"]

    orders = []
    for index in range(TABLE_COUNTS["orders"]):
        customer = customers[index % len(customers)]
        product = products[(index * 13 + 5) % len(products)]
        quantity = rng.choices([1, 2, 3], weights=[74, 21, 5], k=1)[0]
        gross = Decimal(product["unit_price"]) * quantity
        discount_rate = 0 if rng.random() < 0.55 else rng.uniform(0.03, 0.18)
        discount = money(float(gross) * discount_rate)
        total = money(float(gross) - float(discount))
        orders.append({
            "customer_id": None,
            "product_id": None,
            "customer": customer,
            "product": product,
            "quantity": quantity,
            "price": product["unit_price"],
            "discount_amount": discount,
            "total_amount": total,
            "status": rng.choices(statuses, weights=[82, 7, 5, 3, 3], k=1)[0],
            "channel": rng.choices(channels, weights=[28, 24, 20, 14, 8, 6], k=1)[0],
            "payment_method": rng.choices(payments, weights=[40, 35, 15, 5, 5], k=1)[0],
            "created_at": random_datetime(rng, date(2026, 1, 1), date(2026, 11, 10)),
        })

    orders.sort(key=lambda item: item["created_at"])
    for index, order in enumerate(orders):
        order["order_no"] = f"ORD2026{1001 + index:04d}"
    return orders


def build_order_items(orders: list[dict]) -> list[dict]:
    # 每 6 笔订单抽取 1 笔，正好 100 条，且与订单主商品、金额保持一致。
    selected = orders[::6][:TABLE_COUNTS["order_items"]]
    return [
        {
            "order_no": order["order_no"],
            "sku": order["product"]["sku"],
            "product_name": order["product"]["product_name"],
            "quantity": order["quantity"],
            "unit_price": order["price"],
            "discount_amount": order["discount_amount"],
            "subtotal": order["total_amount"],
            "created_at": order["created_at"],
        }
        for order in selected
    ]


def build_inventory(rng: random.Random, products: list[dict]) -> list[dict]:
    selected = rng.sample(products, TABLE_COUNTS["inventory"])
    selected.sort(key=lambda item: item["sku"])
    warehouses = ["华东仓", "华北仓", "华南仓"]
    return [
        {
            "sku": product["sku"],
            "product_name": product["product_name"],
            "warehouse": rng.choice(warehouses),
            "stock_qty": 0 if rng.random() < 0.08 else rng.randint(1, 600),
            "safety_stock": rng.randint(20, 90),
            "inbound_qty": rng.randint(0, 200),
            "last_restock_date": date(2026, 6, 1) + timedelta(days=rng.randint(0, 162)),
            "turnover_days": rng.randint(5, 75),
            "updated_at": random_datetime(rng, date(2026, 11, 1), date(2026, 11, 12)),
        }
        for product in selected
    ]


def build_campaigns(rng: random.Random) -> list[dict]:
    themes = [
        ("年货节", 1), ("38 女神节", 3), ("春季焕新", 3), ("618 年中大促", 6),
        ("暑期清凉节", 7), ("开学季", 9), ("中秋礼遇", 9), ("国庆黄金周", 10),
        ("双11 预热", 10), ("双11 正日", 11), ("黑五海淘", 11), ("双12 收官", 12),
    ]
    channels = ["天猫", "京东", "抖音", "小红书", "微信小程序"]
    campaigns = []

    for index in range(TABLE_COUNTS["campaigns"]):
        theme, month = themes[index % len(themes)]
        channel = channels[(index * 2) % len(channels)]
        wave = index // len(themes) + 1
        name = f"2026 {theme}·{channel}" + (f" 第{wave}波" if wave > 1 else "")
        start = date(2026, month, rng.randint(1, 10))
        end = min(start + timedelta(days=rng.randint(7, 28)), date(2026, 12, 31))
        if start > TODAY:
            status = "计划中"
        elif end < TODAY:
            status = "已完成"
        else:
            status = "进行中"

        budget = money(rng.uniform(50000, 500000))
        if status == "计划中":
            spend = Decimal("0.00")
            revenue = Decimal("0.00")
        else:
            spend_rate = rng.uniform(0.35, 0.80) if status == "进行中" else rng.uniform(0.80, 0.98)
            spend = money(float(budget) * spend_rate)
            revenue = money(float(spend) * rng.uniform(1.2, 4.6))
        conversions = int(float(revenue) / rng.uniform(120, 350)) if revenue > 0 else 0
        roi = money(float(revenue) / float(spend)) if spend > 0 else Decimal("0.00")

        campaigns.append({
            "campaign_name": name,
            "channel": channel,
            "start_date": start,
            "end_date": end,
            "budget": budget,
            "spend": spend,
            "revenue": revenue,
            "conversions": conversions,
            "roi": roi,
            "status": status,
            "created_at": datetime.combine(start, time(9, 0, 0)),
        })
    return campaigns


def build_reviews(rng: random.Random, orders: list[dict]) -> list[dict]:
    completed = [order for order in orders if order["status"] == "completed"]
    selected = rng.sample(completed, TABLE_COUNTS["reviews"])
    templates = {
        5: "包装很仔细，物流也快，{product} 和描述一致，会回购。",
        4: "整体不错，{product} 质感符合预期，物流稍慢。",
        3: "中规中矩，{product} 没有特别惊喜，性价比一般。",
        2: "和预期有差距，{product} 的做工一般，客服响应偏慢。",
        1: "收到后有瑕疵，{product} 体验不好，已经申请售后。",
    }
    sentiments = {5: "正面", 4: "正面", 3: "中性", 2: "负面", 1: "负面"}

    reviews = []
    for order in selected:
        rating = rng.choices([5, 4, 3, 2, 1], weights=[52, 26, 13, 6, 3], k=1)[0]
        review_at = order["created_at"] + timedelta(days=rng.randint(1, 10), hours=rng.randint(0, 23))
        review_at = min(review_at, datetime.combine(TODAY, time(23, 59, 59)))
        reviews.append({
            "order_no": order["order_no"],
            "sku": order["product"]["sku"],
            "product_name": order["product"]["product_name"],
            "rating": rating,
            "content": templates[rating].format(product=order["product"]["product_name"]),
            "sentiment": sentiments[rating],
            "created_at": review_at,
        })
    return reviews


def insert_customers(cur, customers: list[dict]) -> dict[str, int]:
    cur.executemany(
        """
        INSERT INTO customers
            (customer_no, customer_name, gender, age, city, province,
             register_date, member_level, preferred_channel, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        [
            (
                c["customer_no"], c["customer_name"], c["gender"], c["age"], c["city"],
                c["province"], c["register_date"], c["member_level"],
                c["preferred_channel"], c["created_at"],
            )
            for c in customers
        ],
    )
    cur.execute("SELECT customer_no, customer_id FROM customers")
    return dict(cur.fetchall())


def insert_products(cur, products: list[dict]) -> dict[str, int]:
    cur.executemany(
        """
        INSERT INTO products
            (sku, product_name, category, subcategory, brand, unit_price,
             cost_price, launch_date, status, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        [
            (
                p["sku"], p["product_name"], p["category"], p["subcategory"],
                p["brand"], p["unit_price"], p["cost_price"], p["launch_date"],
                p["status"], p["created_at"],
            )
            for p in products
        ],
    )
    cur.execute("SELECT sku, product_id FROM products")
    return dict(cur.fetchall())


def insert_orders(cur, orders: list[dict]) -> None:
    cur.executemany(
        """
        INSERT INTO orders
            (order_no, product_name, category, price, quantity, total_amount,
             customer_name, status, created_at, customer_id, product_id,
             channel, payment_method, discount_amount)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        [
            (
                o["order_no"], o["product"]["product_name"], o["product"]["category"],
                o["price"], o["quantity"], o["total_amount"], o["customer"]["customer_name"],
                o["status"], o["created_at"], o["customer_id"], o["product_id"],
                o["channel"], o["payment_method"], o["discount_amount"],
            )
            for o in orders
        ],
    )


def fetch_counts(conn) -> dict[str, int]:
    counts = {}
    with conn.cursor() as cur:
        for table in TABLE_COUNTS:
            cur.execute(f"SELECT COUNT(*) FROM {table}")
            counts[table] = cur.fetchone()[0]
    return counts


def seed_database(conn) -> dict[str, int]:
    """清空演示表并写入 1000 行数据，返回各表行数。"""
    rng = random.Random(RNG_SEED)
    customers = build_customers(rng)
    products = build_products(rng)
    orders = build_orders(rng, customers, products)
    order_items = build_order_items(orders)
    inventory = build_inventory(rng, products)
    campaigns = build_campaigns(rng)
    reviews = build_reviews(rng, orders)

    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute(
                "TRUNCATE TABLE reviews, order_items, inventory, campaigns, orders, products, customers RESTART IDENTITY"
            )
            customer_ids = insert_customers(cur, customers)
            product_ids = insert_products(cur, products)

            for order in orders:
                order["customer_id"] = customer_ids[order["customer"]["customer_no"]]
                order["product_id"] = product_ids[order["product"]["sku"]]

            insert_orders(cur, orders)

            cur.execute(
                """
                UPDATE customers AS c
                SET order_count = stats.order_count,
                    total_spent = stats.total_spent
                FROM (
                    SELECT customer_id,
                           COUNT(*)::INTEGER AS order_count,
                           ROUND(SUM(total_amount)::NUMERIC, 2) AS total_spent
                    FROM orders
                    WHERE status = 'completed'
                    GROUP BY customer_id
                ) AS stats
                WHERE c.customer_id = stats.customer_id
                """
            )
            cur.execute(
                """
                UPDATE products AS p
                SET sales_count = stats.sales_count,
                    sales_amount = stats.sales_amount
                FROM (
                    SELECT product_id,
                           SUM(quantity)::INTEGER AS sales_count,
                           ROUND(SUM(total_amount)::NUMERIC, 2) AS sales_amount
                    FROM orders
                    WHERE status = 'completed'
                    GROUP BY product_id
                ) AS stats
                WHERE p.product_id = stats.product_id
                """
            )

            cur.executemany(
                """
                INSERT INTO order_items
                    (order_no, sku, product_name, quantity, unit_price,
                     discount_amount, subtotal, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                [
                    (
                        item["order_no"], item["sku"], item["product_name"], item["quantity"],
                        item["unit_price"], item["discount_amount"], item["subtotal"], item["created_at"],
                    )
                    for item in order_items
                ],
            )
            cur.executemany(
                """
                INSERT INTO inventory
                    (sku, product_name, warehouse, stock_qty, safety_stock,
                     inbound_qty, last_restock_date, turnover_days, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                [
                    (
                        item["sku"], item["product_name"], item["warehouse"], item["stock_qty"],
                        item["safety_stock"], item["inbound_qty"], item["last_restock_date"],
                        item["turnover_days"], item["updated_at"],
                    )
                    for item in inventory
                ],
            )
            cur.executemany(
                """
                INSERT INTO campaigns
                    (campaign_name, channel, start_date, end_date, budget, spend,
                     revenue, conversions, roi, status, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                [
                    (
                        item["campaign_name"], item["channel"], item["start_date"], item["end_date"],
                        item["budget"], item["spend"], item["revenue"], item["conversions"],
                        item["roi"], item["status"], item["created_at"],
                    )
                    for item in campaigns
                ],
            )
            cur.executemany(
                """
                INSERT INTO reviews
                    (order_no, sku, product_name, rating, content, sentiment, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                [
                    (
                        item["order_no"], item["sku"], item["product_name"], item["rating"],
                        item["content"], item["sentiment"], item["created_at"],
                    )
                    for item in reviews
                ],
            )

    counts = fetch_counts(conn)
    total = sum(counts.values())
    if total != TOTAL_ROWS:
        raise RuntimeError(f"数据量校验失败：期望 {TOTAL_ROWS} 行，实际 {total} 行")
    return counts


def print_counts(counts: dict[str, int]) -> None:
    print("-" * 60)
    for table, count in counts.items():
        print(f"  {table:<12} {count:>5} 行")
    print(f"  {'合计':<10} {sum(counts.values()):>5} 行")


def main() -> int:
    config = get_config()
    if "password" not in config:
        print("[错误] 未读取到 PGPASSWORD，请检查 .env。")
        return 1
    print("=" * 60)
    print("MultiAgent-Search - 1000 行模拟数据")
    print("=" * 60)
    print(f"连接地址：{config.get('host')}:{config.get('port')}")
    print(f"目标数据库：{config.get('dbname')}")
    print("将清空 customers/products/orders/order_items/inventory/campaigns/reviews 后重建。")
    print("-" * 60)

    try:
        with psycopg.connect(**config) as conn:
            counts = seed_database(conn)
    except psycopg.Error as exc:
        print(f"[错误] 写入数据库失败：{exc}")
        return 1
    except RuntimeError as exc:
        print(f"[错误] {exc}")
        return 1

    print("[完成] 模拟数据已生成")
    print_counts(counts)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""重建本地 ShopOps 演示库。价格以人民币分存储，时间统一为 UTC。"""

import random
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "shopops.db"
RANDOM_SEED = 42
ORDER_COUNT = 1000
# V1 Day 3 上午 09:00（UTC+09:00）。测试价保时使用同一时刻。
REFERENCE_TIME = datetime(2026, 11, 30, tzinfo=UTC)

KETTLE_SKU = "SKU-KETTLE"
SWITCH_SKU = "SKU-SWITCH-XIKE"
KEYBOARD_SKU = "SKU-KEYBOARD-TL84"
MOP_SKU = "SKU-MOP-FLAT"

# 商品名和型号来自 data/docs/ 中的说明书文件名，定价和保修期均为模拟值。
# 每项依次为 SKU、名称、品类、当前价（分）、保修天数。
PRODUCTS = (
    (KETTLE_SKU, "多功能养生壶", "厨房电器", 16900, 365),
    (SWITCH_SKU, "兮克以太网交换机", "网络设备", 28900, 365),
    (KEYBOARD_SKU, "红龙 REDRAGON 三模机械键盘 TL84", "数码配件", 39900, 365),
    (MOP_SKU, "洗脱一体平板拖把刮刮桶", "清洁用品", 7990, 90),
    ("SKU-GRINDER", "高速多功能粉碎机", "厨房电器", 25900, 365),
    ("SKU-HDMI-AW501", "绿联 HDMI 双向切换器 AW501", "数码配件", 5990, 365),
    ("SKU-MIJIA-MOP", "米家免洗扫拖机器人", "清洁电器", 239900, 365),
    ("SKU-AUCMA-FREEZER", "澳柯玛顶开式冷藏冷冻柜", "大家电", 109900, 365),
    ("SKU-MONITOR-S135", "海乐思高清便携触控显示器 S135 系列", "显示设备", 99900, 365),
    ("SKU-HDMI-5IN1", "毕亚兹 HDMI 2.0 五进一出切换器", "数码配件", 14900, 365),
    ("SKU-ARM-T6", "松能人体工学显示器支架 T6-1B/T6-1W", "数码配件", 22900, 365),
    ("SKU-VACUUM-XAC02A", "奥克斯床铺吸尘器 XAC-02A", "清洁电器", 29900, 365),
    ("SKU-TAP-SUNRAIN", "太阳雨快速电热水龙头", "生活电器", 19900, 365),
    ("SKU-BOWANG-BLENDER", "伯旺多功能电动料理机", "厨房电器", 33900, 365),
)

# 先删子表，再删父表。显式开启事务，使建表和以下批量插入一起提交。
REBUILD_SCHEMA = """
BEGIN IMMEDIATE;
DROP TABLE IF EXISTS after_sales_tickets;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS inventory;
DROP TABLE IF EXISTS products;

CREATE TABLE products (
    id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price INTEGER NOT NULL CHECK (price >= 0),
    warranty_days INTEGER NOT NULL CHECK (warranty_days >= 0)
);

CREATE TABLE orders (
    order_id TEXT NOT NULL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    sku TEXT NOT NULL REFERENCES products(sku),
    paid_amount INTEGER NOT NULL CHECK (paid_amount >= 0),
    created_at TEXT NOT NULL,
    status TEXT NOT NULL,
    shipping_address TEXT NOT NULL
);

CREATE TABLE inventory (
    sku TEXT NOT NULL PRIMARY KEY REFERENCES products(sku),
    stock_qty INTEGER NOT NULL CHECK (stock_qty >= 0),
    warehouse TEXT NOT NULL
);

CREATE TABLE after_sales_tickets (
    ticket_id TEXT NOT NULL PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES orders(order_id),
    ticket_type TEXT NOT NULL,
    reason TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

Order = tuple[str, int, str, int, str, str, str]


def order_time(days_ago: int, seconds_ago: int = 0) -> str:
    created_at = REFERENCE_TIME - timedelta(days=days_ago, seconds=seconds_ago)
    return created_at.isoformat(timespec="seconds")


def make_orders(rng: random.Random, prices: dict[str, int]) -> list[Order]:
    fixed_orders = (
        ("SO-PP-DAY6", KETTLE_SKU, 19900, 6, "delivered"),
        ("SO-PP-DAY8", KETTLE_SKU, 19900, 8, "delivered"),
        ("SO-ADDR-UNSHIPPED", MOP_SKU, prices[MOP_SKU], 1, "pending_shipment"),
        ("SO-STOCK-ZERO", SWITCH_SKU, prices[SWITCH_SKU], 12, "delivered"),
        # 399 元标价，减 60 元满减与 30 元优惠券，实付 309 元。
        ("SO-DISCOUNT-STACK", KEYBOARD_SKU, prices[KEYBOARD_SKU] - 6000 - 3000, 3, "delivered"),
    )
    orders = []
    for index, (order_id, sku, paid_amount, days_ago, status) in enumerate(fixed_orders, start=1):
        orders.append((
            order_id,
            10000 + index,
            sku,
            paid_amount,
            order_time(days_ago),
            status,
            f"模拟市测试路{index}号",
        ))

    skus = list(prices)
    age_ranges = {
        "pending_shipment": (0, 3),
        "shipped": (1, 7),
        "delivered": (5, 90),
        "cancelled": (0, 90),
    }
    statuses = rng.choices(
        list(age_ranges), weights=(15, 20, 60, 5), k=ORDER_COUNT - len(orders)
    )
    for index, status in enumerate(statuses, start=1):
        sku = rng.choice(skus)
        price = prices[sku]
        paid_amount = price * rng.choice((85, 90, 95, 100, 100)) // 100
        days_ago = rng.randint(*age_ranges[status])
        orders.append((
            f"SO-SIM-{index:04d}",
            rng.randint(10001, 10180),
            sku,
            paid_amount,
            order_time(days_ago, rng.randrange(86400)),
            status,
            f"模拟市测试路{rng.randint(10, 999)}号",
        ))
    return orders


def make_tickets(rng: random.Random, orders: list[Order]) -> list[tuple[str, ...]]:
    ticket_cases = (
        ("return", "商品尺寸不合适，申请退货"),
        ("refund", "收到的商品与描述不符，申请退款"),
        ("repair", "商品使用中故障，申请维修"),
    )
    delivered_orders = [
        (order_id, created_at)
        for order_id, _, _, _, created_at, status, _ in orders
        if status == "delivered" and order_id.startswith("SO-SIM-")
    ]
    tickets = []
    for index, (order_id, ordered_at) in enumerate(rng.sample(delivered_orders, 100), start=1):
        ticket_type, reason = rng.choice(ticket_cases)
        created_at = datetime.fromisoformat(ordered_at) + timedelta(days=rng.randint(3, 5))
        tickets.append((
            f"TICKET-{index:04d}",
            order_id,
            ticket_type,
            reason,
            rng.choice(("open", "processing", "closed")),
            created_at.isoformat(timespec="seconds"),
        ))
    return tickets


def main() -> None:
    rng = random.Random(RANDOM_SEED)
    prices = {sku: price for sku, _, _, price, _ in PRODUCTS}
    warehouses = ("华东仓", "华北仓", "华南仓")
    inventory = [
        (sku, 0 if sku == SWITCH_SKU else rng.randint(1, 200), rng.choice(warehouses))
        for sku in prices
    ]
    orders = make_orders(rng, prices)
    tickets = make_tickets(rng, orders)

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB_PATH)) as connection, connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(REBUILD_SCHEMA)
        connection.executemany(
            "INSERT INTO products (id, sku, name, category, price, warranty_days) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            ((index, *product) for index, product in enumerate(PRODUCTS, start=1)),
        )
        connection.executemany(
            "INSERT INTO inventory (sku, stock_qty, warehouse) VALUES (?, ?, ?)", inventory
        )
        connection.executemany(
            "INSERT INTO orders (order_id, user_id, sku, paid_amount, created_at, status, shipping_address) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            orders,
        )
        connection.executemany(
            "INSERT INTO after_sales_tickets (ticket_id, order_id, ticket_type, reason, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            tickets,
        )

    print(f"Database: {DB_PATH}")
    print(
        f"Rows: {len(PRODUCTS)} products, {len(inventory)} inventory, "
        f"{len(orders)} orders, {len(tickets)} tickets"
    )


if __name__ == "__main__":
    main()

import sqlite3
from pathlib import Path
from contextlib import closing


def get_connection() -> sqlite3.Connection:
    path = Path(__file__).resolve().parents[1] / "data"  / "shopops.db"
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn
 
def get_order_detail(order_id: str) -> dict[str, object] | None:
    sql ="""
        SELECT
            o.*,
            name AS product_name,price AS unit_price,warranty_days
            FROM orders AS o
            join products AS p
                on o.sku=p.sku
            WHERE  o.order_id= ?
    """
    with closing(get_connection()) as conn:
        cursor = conn.execute(sql,(order_id,))
        row  =cursor.fetchone()
        if row is None:
                return None
        else:
                return dict(row)


def list_user_orders(
    user_id: int, status: str | None = None, limit: int = 20
) -> list[dict[str, object]]:
    sql = """
        SELECT *
        FROM orders
        WHERE user_id = ?
"""
    params = [user_id]
    if status is not None:
        sql +=" AND status = ?"
        params.append(status)
    sql +="ORDER BY created_at DESC LIMIT ?"
    params.append(limit)

    with closing(get_connection()) as conn:
        cursor = conn.execute(sql,params)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]  
            


def get_inventory(sku: str) -> dict[str, object] | None:
    sql = """
    SELECT i.*,name AS product_name
    FROM inventory AS i
    join products AS p
    on i.sku = p.sku
    WHERE i.sku = ?
"""
    with closing(get_connection()) as conn:
            cursor = conn.execute(sql,(sku,))
            row = cursor.fetchone()
            if row is None:
                    return None
            else:
                    return dict(row)

def search_products(keyword: str) -> list[dict[str, object]]:
    sql = """
    SELECT *
    FROM products
    WHERE name LIKE ?
"""
    pattern = f"%{keyword}%"

    with closing(get_connection()) as conn:
        cursor = conn.execute(sql, (pattern,))
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
        

"""
models/order_model.py
---------------------
Handles order placement and order history retrieval.

Cassandra Design Decisions:
  - Primary Key: (user_id, order_id)
    → Partition key = user_id: all orders for a user on one node
    → Clustering key = order_id: unique ID per order within partition
  - product_list stored as LIST<FROZEN<MAP<TEXT,TEXT>>> (denormalized)
    → No JOIN to a products table needed
    → Each order row is self-contained
  - In SQL: you'd have OrderItems table → JOIN required → slow at scale
"""

import uuid
from datetime import datetime, timezone
from cassandra_connection import db
from models.activity_model import log_activity


def place_order(user_id: str, products: list, total_price: float) -> dict:
    """
    Place a new order.
    
    Args:
        user_id:     UUID string of the user
        products:    List of dicts [{product_id, name, quantity, price, category}]
        total_price: Total order value
    
    Writes:
      1. orders table → one row per order
      2. activity_log → 'purchase' event for each product bought
    
    NOTE: Cassandra does NOT support multi-row ACID transactions.
    For true atomicity, use Lightweight Transactions (LWT) with IF NOT EXISTS:
      INSERT INTO orders ... IF NOT EXISTS
    Or use a Saga pattern with compensating transactions.
    """
    session    = db.get_session()
    uid        = uuid.UUID(user_id)
    order_id   = uuid.uuid4()
    order_date = datetime.now(timezone.utc)

    # Serialize product list as list of maps (denormalized)
    # Cassandra stores this as a BLOB-like structure; no external table needed
    product_list = [{
        'product_id': str(p['product_id']),
        'name':       str(p['name']),
        'quantity':   str(p['quantity']),
        'price':      str(p['price'])
    } for p in products]

    # ── Write 1: Create the order record
    session.execute("""
        INSERT INTO orders (user_id, order_id, product_list, total_price, order_date, status)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, [uid, order_id, product_list, total_price, order_date, 'pending'])

    # ── Write 2: Log activity for each product purchased
    for p in products:
        log_activity(
            user_id, 'purchase',
            str(p['product_id']), p['name'],
            p.get('category', 'General'),
            {'order_id': str(order_id), 'price': str(p['price'])}
        )

    return {
        "success":     True,
        "order_id":    str(order_id),
        "total_price": total_price,
        "status":      "pending",
        "order_date":  order_date.isoformat()
    }


def get_order_history(user_id: str, limit: int = 20) -> list:
    """
    Get all orders for a user.
    
    PARTITION KEY ADVANTAGE:
      All orders for user_id live in the same Cassandra partition.
      This query hits exactly ONE node → no scatter-gather → very fast.
      
    SQL equivalent with JOINs to OrderItems:
      SELECT o.*, oi.product_name, oi.qty
      FROM orders o JOIN order_items oi ON o.id = oi.order_id
      WHERE o.user_id = X
      → Multiple row lookups, potentially multiple table scans
    """
    session = db.get_session()
    uid     = uuid.UUID(user_id)

    rows = session.execute("""
        SELECT order_id, product_list, total_price, order_date, status
        FROM orders
        WHERE user_id = %s
        LIMIT %s
    """, [uid, limit])

    orders = []
    for r in rows:
        products = []
        if r.product_list:
            for p in r.product_list:
                products.append({
                    "product_id": p.get('product_id', ''),
                    "name":       p.get('name', ''),
                    "quantity":   p.get('quantity', '1'),
                    "price":      p.get('price', '0')
                })
        orders.append({
            "order_id":    str(r.order_id),
            "products":    products,
            "total_price": float(r.total_price) if r.total_price else 0,
            "order_date":  r.order_date.isoformat() if r.order_date else None,
            "status":      r.status
        })

    return orders


def update_order_status(user_id: str, order_id: str, status: str) -> dict:
    """Update the status of an order (admin operation)."""
    session = db.get_session()
    uid = uuid.UUID(user_id)
    oid = uuid.UUID(order_id)

    allowed_statuses = ['pending', 'shipped', 'delivered', 'cancelled']
    if status not in allowed_statuses:
        return {"error": f"Invalid status. Choose from: {allowed_statuses}"}

    session.execute(
        "UPDATE orders SET status = %s WHERE user_id = %s AND order_id = %s",
        [status, uid, oid]
    )
    return {"success": True, "order_id": order_id, "new_status": status}

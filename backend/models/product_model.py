"""
models/product_model.py
-----------------------
Handles product browsing history (time-series data) and cart management.

Cassandra Design Decisions:
  - browsing_history: Partition by user_id, cluster by timestamp DESC
    → "Show recent views" = read first N rows from one partition → very fast
  - product_views_by_category: COUNTER table for recommendation engine
    → Cassandra COUNTER type is atomic → safe for concurrent increments
  - Time-series pattern is Cassandra's STRONGEST use case (vs SQL)
"""

import uuid
from datetime import datetime, timezone
from cassandra_connection import db
from models.activity_model import log_activity


def log_product_view(user_id: str, product_id: str, product_name: str,
                     category: str, price: float) -> dict:
    """
    Log that a user viewed a product.
    
    This is a HIGH-FREQUENCY WRITE operation (Cassandra's strength!).
    Writes go to:
      1. browsing_history  → for "recently viewed" display
      2. product_views_by_category → for recommendation counts
      3. activity_log      → for unified timeline
    
    In a real system, this could be millions of writes/second.
    Cassandra handles this with its LSM-tree storage (writes are always
    sequential → no random disk I/O → extremely fast).
    """
    session   = db.get_session()
    uid       = uuid.UUID(user_id)
    pid       = uuid.UUID(product_id)
    viewed_at = datetime.now(timezone.utc)

    # ── Write 1: browsing_history (time-series)
    session.execute("""
        INSERT INTO browsing_history (user_id, viewed_at, product_id, product_name, category, price)
        VALUES (%s, %s, %s, %s, %s, %s)
        USING TTL 2592000
    """, [uid, viewed_at, pid, product_name, category, price])
    # TTL = 30 days (2592000 seconds) → old browsing history auto-deleted
    # Cassandra handles TTL natively → no manual cleanup needed

    # ── Write 2: Increment view counter for recommendations
    session.execute("""
        UPDATE product_views_by_category
        SET view_count = view_count + 1
        WHERE category = %s AND product_id = %s
    """, [category, pid])
    # COUNTER tables use atomic increments → safe even with concurrent writes

    # ── Write 3: Unified activity log
    log_activity(user_id, 'view', product_id, product_name, category,
                 {'price': str(price)})

    return {
        "success": True,
        "message": f"Logged view of '{product_name}'",
        "timestamp": viewed_at.isoformat()
    }


def get_recently_viewed(user_id: str, limit: int = 10) -> list:
    """
    Get recently viewed products for a user.
    
    WHY THIS IS FAST IN CASSANDRA:
      - All data for user_id is in ONE partition on ONE node
      - Data is already sorted by timestamp DESC (clustering order)
      - LIMIT means we read only the first N rows → O(limit), not O(table_size)
      - No sorting needed at query time → extremely fast
    
    This same query in SQL would require:
      SELECT * FROM browsing_history WHERE user_id = X ORDER BY timestamp DESC LIMIT 10
      → Full table scan + sort unless indexed properly
    """
    session = db.get_session()
    uid     = uuid.UUID(user_id)

    rows = session.execute("""
        SELECT product_id, product_name, category, price, viewed_at
        FROM browsing_history
        WHERE user_id = %s
        LIMIT %s
    """, [uid, limit])

    return [{
        "product_id":   str(r.product_id),
        "product_name": r.product_name,
        "category":     r.category,
        "price":        float(r.price) if r.price else 0,
        "viewed_at":    r.viewed_at.isoformat()
    } for r in rows]


def add_to_cart(user_id: str, product_id: str, product_name: str,
                category: str, price: float, quantity: int = 1) -> dict:
    """Add or update item in user's cart."""
    session   = db.get_session()
    uid       = uuid.UUID(user_id)
    pid       = uuid.UUID(product_id)
    added_at  = datetime.now(timezone.utc)

    # Upsert: if product already in cart, update quantity
    session.execute("""
        INSERT INTO cart (user_id, product_id, product_name, category, price, quantity, added_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """, [uid, pid, product_name, category, price, quantity, added_at])

    # Log activity
    log_activity(user_id, 'add_to_cart', product_id, product_name, category,
                 {'price': str(price), 'quantity': str(quantity)})

    return {"success": True, "message": f"Added '{product_name}' to cart"}


def get_cart(user_id: str) -> list:
    """Get all items in user's cart."""
    session = db.get_session()
    uid     = uuid.UUID(user_id)

    rows = session.execute(
        "SELECT * FROM cart WHERE user_id = %s", [uid]
    )

    return [{
        "product_id":   str(r.product_id),
        "product_name": r.product_name,
        "category":     r.category,
        "price":        float(r.price) if r.price else 0,
        "quantity":     r.quantity,
        "added_at":     r.added_at.isoformat()
    } for r in rows]


def get_all_products() -> list:
    """Get all products from the catalog."""
    session = db.get_session()
    rows    = session.execute("SELECT * FROM products LIMIT 50")

    return [{
        "product_id":  str(r.product_id),
        "name":        r.name,
        "category":    r.category,
        "price":       float(r.price) if r.price else 0,
        "description": r.description,
        "stock":       r.stock
    } for r in rows]

"""
models/activity_model.py
------------------------
Handles the unified activity timeline stored in activity_log table.

Cassandra Design Decision:
  - activity_log is a "wide row" table: all activities per user in one partition
  - Clustering by timestamp DESC enables efficient "recent activity" queries
  - This is a pure WRITE-HEAVY pattern: every user action appends one row
  - Cassandra's write path: MemTable → CommitLog → SSTable (all sequential I/O)
    This makes writes extremely fast even at millions of ops/second
"""

import uuid
from datetime import datetime, timezone
from cassandra_connection import db


def log_activity(user_id: str, activity_type: str, product_id: str,
                 product_name: str, category: str, metadata: dict = None) -> None:
    """
    Append an activity event to the user's timeline.
    
    Called internally by other models (product view, order placement, etc.)
    
    activity_type values:
      'view'         → user viewed a product
      'add_to_cart'  → user added item to cart
      'purchase'     → user placed an order
    
    WRITE PERFORMANCE:
      Cassandra writes are O(1) → just append to MemTable
      No locking, no transaction overhead
      Even at 1 million writes/second, Cassandra handles this efficiently
    """
    session       = db.get_session()
    uid           = uuid.UUID(user_id)
    pid           = uuid.UUID(product_id)
    activity_time = datetime.now(timezone.utc)
    meta          = metadata or {}

    session.execute("""
        INSERT INTO activity_log
            (user_id, activity_time, activity_type, product_id, product_name, category, metadata)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        USING TTL 7776000
    """, [uid, activity_time, activity_type, pid, product_name, category, meta])
    # TTL = 90 days → old activity auto-expires


def get_activity_timeline(user_id: str, limit: int = 20) -> list:
    """
    Get user's recent activity in reverse chronological order.
    
    WHY CASSANDRA IS PERFECT HERE:
      - Data physically sorted on disk by timestamp DESC (clustering order)
      - Reading 20 items = reading 20 consecutive rows from one partition
      - No sorting → no extra CPU overhead → sub-millisecond queries
    
    The equivalent SQL query would need an index on (user_id, timestamp)
    and would still be slower due to B-tree traversal vs. Cassandra's sequential read.
    """
    session = db.get_session()
    uid     = uuid.UUID(user_id)

    rows = session.execute("""
        SELECT activity_time, activity_type, product_id, product_name, category, metadata
        FROM activity_log
        WHERE user_id = %s
        LIMIT %s
    """, [uid, limit])

    activity_icons = {
        'view':        '👁️',
        'add_to_cart': '🛒',
        'purchase':    '✅'
    }

    return [{
        "activity_time":  r.activity_time.isoformat(),
        "activity_type":  r.activity_type,
        "icon":           activity_icons.get(r.activity_type, '📌'),
        "product_id":     str(r.product_id),
        "product_name":   r.product_name,
        "category":       r.category,
        "metadata":       dict(r.metadata) if r.metadata else {}
    } for r in rows]

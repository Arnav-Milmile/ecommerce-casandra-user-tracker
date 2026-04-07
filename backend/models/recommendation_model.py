"""
models/recommendation_model.py
--------------------------------
Simple recommendation engine based on:
  1. Most viewed products in the same category as recent browsing
  2. Products frequently viewed by the user

Cassandra Design Decisions:
  - product_views_by_category COUNTER table gives us popularity scores
  - No ML required: frequency-based recommendations from Cassandra counters
  - Partition key = category → get top products in a category in O(1)
"""

import uuid
from cassandra_connection import db


def get_recommendations(user_id: str, limit: int = 8) -> dict:
    """
    Generate product recommendations for a user.
    
    Strategy:
    1. Find user's most recently browsed category
    2. Find top viewed products in that category (from counter table)
    3. Find other frequently browsed categories as alternates
    
    Returns: {"category_based": [...], "trending": [...]}
    """
    session = db.get_session()
    uid     = uuid.UUID(user_id)

    # ── Step 1: Get user's recently viewed categories
    recent_views = session.execute("""
        SELECT category, product_id, product_name, price
        FROM browsing_history
        WHERE user_id = %s
        LIMIT 20
    """, [uid])

    # Count frequency of each category
    category_counts = {}
    viewed_ids      = set()
    for row in recent_views:
        category_counts[row.category] = category_counts.get(row.category, 0) + 1
        viewed_ids.add(str(row.product_id))

    if not category_counts:
        # New user → return trending products from all categories
        return get_trending_products(limit)

    # Most browsed category
    top_category = max(category_counts, key=category_counts.get)

    # ── Step 2: Top products in that category (from counters)
    cat_rows = session.execute("""
        SELECT product_id, product_name, view_count
        FROM product_views_by_category
        WHERE category = %s
        LIMIT %s
    """, [top_category, limit])

    category_recs = []
    for r in cat_rows:
        pid = str(r.product_id)
        if pid not in viewed_ids:  # Don't recommend already-viewed products
            category_recs.append({
                "product_id":   pid,
                "product_name": r.product_name,
                "category":     top_category,
                "view_count":   r.view_count,
                "reason":       f"Popular in {top_category}"
            })

    # ── Step 3: Trending products from user's secondary categories
    secondary_cats = [c for c in category_counts if c != top_category]
    trending = []
    for cat in secondary_cats[:2]:  # Up to 2 secondary categories
        sec_rows = session.execute("""
            SELECT product_id, product_name, view_count
            FROM product_views_by_category
            WHERE category = %s
            LIMIT 4
        """, [cat])
        for r in sec_rows:
            trending.append({
                "product_id":   str(r.product_id),
                "product_name": r.product_name,
                "category":     cat,
                "view_count":   r.view_count,
                "reason":       f"Trending in {cat}"
            })

    return {
        "primary_category": top_category,
        "category_based":   category_recs[:limit],
        "trending":         trending[:limit]
    }


def get_trending_products(limit: int = 8) -> dict:
    """
    Get trending products across all categories (for new users).
    Queries product_views_by_category for multiple popular categories.
    """
    session            = db.get_session()
    popular_categories = ['Electronics', 'Fashion', 'Books', 'Sports', 'Home']
    trending           = []

    for cat in popular_categories:
        rows = session.execute("""
            SELECT product_id, product_name, view_count
            FROM product_views_by_category
            WHERE category = %s
            LIMIT 2
        """, [cat])
        for r in rows:
            trending.append({
                "product_id":   str(r.product_id),
                "product_name": r.product_name,
                "category":     cat,
                "view_count":   r.view_count,
                "reason":       "Trending"
            })

    return {
        "primary_category": "All",
        "category_based":   [],
        "trending":         trending[:limit]
    }

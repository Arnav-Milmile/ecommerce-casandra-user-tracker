"""
routes/recommendation_routes.py
--------------------------------
Flask Blueprint for recommendation engine.
  GET /recommendations/<user_id> → personalized product recommendations
"""

from flask import Blueprint, request, jsonify
from models.recommendation_model import get_recommendations

recommendation_bp = Blueprint('recommendation', __name__)


@recommendation_bp.route('/recommendations/<user_id>', methods=['GET'])
def get_product_recommendations(user_id):
    """
    Get personalized product recommendations for a user.
    
    Algorithm:
      1. Fetch user's browsing history (recent 20 items)
      2. Find most-viewed category
      3. Query product_views_by_category counter table for that category
      4. Return top products not already viewed by user
    
    Optional: ?limit=8
    
    CASSANDRA ADVANTAGE:
      Counter tables handle concurrent increments atomically.
      If 10,000 users view a product simultaneously, Cassandra safely
      increments the counter 10,000 times without race conditions.
      SQL would need row-level locking → performance bottleneck.
    """
    limit = request.args.get('limit', 8, type=int)
    try:
        recs = get_recommendations(user_id, limit)
        return jsonify({
            "user_id":          user_id,
            "primary_category": recs.get("primary_category"),
            "category_based":   recs.get("category_based", []),
            "trending":         recs.get("trending", [])
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

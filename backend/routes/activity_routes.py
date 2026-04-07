"""
routes/activity_routes.py
--------------------------
Flask Blueprint for activity timeline.
  GET /activity/<user_id> → get unified activity timeline
"""

from flask import Blueprint, request, jsonify
from models.activity_model import get_activity_timeline

activity_bp = Blueprint('activity', __name__)


@activity_bp.route('/activity/<user_id>', methods=['GET'])
def get_activity(user_id):
    """
    Get user's unified activity timeline.
    Combines: product views, cart additions, and purchases.
    Returns in descending time order (newest first).
    
    Optional: ?limit=20
    
    WHY CASSANDRA EXCELS HERE:
      Activity log is a "wide partition" table — potentially thousands of 
      rows per user, all physically sorted on disk by timestamp DESC.
      Reading the latest 20 activities = reading 20 sequential disk blocks.
      No sorting overhead. Sub-millisecond response even for users with
      millions of activity events.
    """
    limit = request.args.get('limit', 20, type=int)
    try:
        timeline = get_activity_timeline(user_id, limit)
        return jsonify({
            "user_id":  user_id,
            "count":    len(timeline),
            "timeline": timeline
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

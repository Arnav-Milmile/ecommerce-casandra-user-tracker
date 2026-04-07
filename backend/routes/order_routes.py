"""
routes/order_routes.py
----------------------
Flask Blueprint for order management.
  POST /place_order           → place a new order
  GET  /orders/<user_id>      → get order history
  PUT  /orders/status         → update order status
"""

from flask import Blueprint, request, jsonify
from models.order_model import place_order, get_order_history, update_order_status

order_bp = Blueprint('order', __name__)


@order_bp.route('/place_order', methods=['POST'])
def place_new_order():
    """
    Place a new order.
    
    Expected JSON:
    {
        "user_id": "uuid-string",
        "products": [
            {
                "product_id": "uuid",
                "name":       "Samsung Galaxy S24",
                "quantity":   1,
                "price":      79999.00,
                "category":   "Electronics"
            }
        ],
        "total_price": 79999.00
    }
    """
    data = request.get_json()
    if not data:
        return jsonify({"error": "No JSON body"}), 400

    required = ['user_id', 'products', 'total_price']
    missing  = [f for f in required if f not in data]
    if missing:
        return jsonify({"error": f"Missing: {missing}"}), 400

    if not isinstance(data['products'], list) or len(data['products']) == 0:
        return jsonify({"error": "products must be a non-empty list"}), 400

    try:
        result = place_order(
            user_id     = data['user_id'],
            products    = data['products'],
            total_price = float(data['total_price'])
        )
        return jsonify(result), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@order_bp.route('/orders/<user_id>', methods=['GET'])
def get_orders(user_id):
    """
    Get order history for a user.
    Optional: ?limit=20
    
    WHY FAST: All orders in single Cassandra partition (user_id)
    No cross-node scatter needed → single-partition read.
    """
    limit = request.args.get('limit', 20, type=int)
    try:
        orders = get_order_history(user_id, limit)
        return jsonify({
            "user_id": user_id,
            "count":   len(orders),
            "orders":  orders
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@order_bp.route('/orders/status', methods=['PUT'])
def update_status():
    """
    Update order status.
    
    Body: { "user_id": "...", "order_id": "...", "status": "shipped" }
    Valid statuses: pending, shipped, delivered, cancelled
    """
    data = request.get_json()
    if not data:
        return jsonify({"error": "No JSON body"}), 400

    required = ['user_id', 'order_id', 'status']
    missing  = [f for f in required if f not in data]
    if missing:
        return jsonify({"error": f"Missing: {missing}"}), 400

    result = update_order_status(data['user_id'], data['order_id'], data['status'])
    if "error" in result:
        return jsonify(result), 400
    return jsonify(result), 200

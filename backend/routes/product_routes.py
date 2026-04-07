"""
routes/product_routes.py
------------------------
Flask Blueprint for product browsing and cart endpoints.
  POST /view_product          → log a product view
  GET  /recently_viewed/<uid> → get recently viewed products
  POST /add_to_cart           → add product to cart
  GET  /cart/<user_id>        → get user's cart
  GET  /products              → list all products
"""

from flask import Blueprint, request, jsonify
from models.product_model import (
    log_product_view, get_recently_viewed,
    add_to_cart, get_cart, get_all_products
)

product_bp = Blueprint('product', __name__)


@product_bp.route('/view_product', methods=['POST'])
def view_product():
    """
    Log that a user viewed a product (high-frequency write endpoint).
    This is the most write-heavy operation → Cassandra handles perfectly.
    
    Expected JSON:
    {
        "user_id":      "uuid-string",
        "product_id":   "uuid-string",
        "product_name": "Samsung Galaxy S24",
        "category":     "Electronics",
        "price":        79999.00
    }
    """
    data = request.get_json()
    if not data:
        return jsonify({"error": "No JSON body"}), 400

    required = ['user_id', 'product_id', 'product_name', 'category', 'price']
    missing  = [f for f in required if f not in data]
    if missing:
        return jsonify({"error": f"Missing: {missing}"}), 400

    try:
        result = log_product_view(
            user_id      = data['user_id'],
            product_id   = data['product_id'],
            product_name = data['product_name'],
            category     = data['category'],
            price        = float(data['price'])
        )
        return jsonify(result), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@product_bp.route('/recently_viewed/<user_id>', methods=['GET'])
def recently_viewed(user_id):
    """
    Get recently viewed products for a user.
    Optional query param: ?limit=10
    
    Response: List of products in descending view time order
    """
    limit = request.args.get('limit', 10, type=int)
    try:
        products = get_recently_viewed(user_id, limit)
        return jsonify({
            "user_id":  user_id,
            "count":    len(products),
            "products": products
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@product_bp.route('/add_to_cart', methods=['POST'])
def add_item_to_cart():
    """
    Add a product to user's cart.
    
    Expected JSON:
    {
        "user_id":      "uuid-string",
        "product_id":   "uuid-string",
        "product_name": "Nike Air Max",
        "category":     "Fashion",
        "price":        8999.00,
        "quantity":     2
    }
    """
    data = request.get_json()
    if not data:
        return jsonify({"error": "No JSON body"}), 400

    required = ['user_id', 'product_id', 'product_name', 'category', 'price']
    missing  = [f for f in required if f not in data]
    if missing:
        return jsonify({"error": f"Missing: {missing}"}), 400

    result = add_to_cart(
        user_id      = data['user_id'],
        product_id   = data['product_id'],
        product_name = data['product_name'],
        category     = data['category'],
        price        = float(data['price']),
        quantity     = int(data.get('quantity', 1))
    )
    return jsonify(result), 200


@product_bp.route('/cart/<user_id>', methods=['GET'])
def get_user_cart(user_id):
    """Get all items in a user's cart."""
    try:
        items = get_cart(user_id)
        total = sum(float(i['price']) * i['quantity'] for i in items)
        return jsonify({
            "user_id": user_id,
            "items":   items,
            "total":   round(total, 2)
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@product_bp.route('/products', methods=['GET'])
def list_products():
    """List all available products in the catalog."""
    try:
        products = get_all_products()
        return jsonify({"products": products, "count": len(products)}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

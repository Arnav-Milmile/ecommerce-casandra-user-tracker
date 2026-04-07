"""
routes/auth_routes.py
---------------------
Flask Blueprint for user authentication endpoints.
  POST /register  → create new user account
  POST /login     → authenticate user
  GET  /profile/<user_id> → get user profile
  PUT  /profile/<user_id> → update profile
"""

from flask import Blueprint, request, jsonify
from models.user_model import register_user, login_user, get_user_profile, update_user_profile

# Blueprint groups related routes together (modular Flask pattern)
auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/register', methods=['POST'])
def register():
    """
    Register a new user.
    
    Expected JSON body:
    {
        "name":     "Alice Kumar",
        "email":    "alice@example.com",
        "phone":    "9876543210",
        "address":  "123 MG Road, Bangalore",
        "password": "securePass123"
    }
    """
    data = request.get_json()
    if not data:
        return jsonify({"error": "No JSON body provided"}), 400

    required = ['name', 'email', 'phone', 'address', 'password']
    missing  = [f for f in required if f not in data]
    if missing:
        return jsonify({"error": f"Missing fields: {missing}"}), 400

    result = register_user(
        name    = data['name'],
        email   = data['email'],
        phone   = data['phone'],
        address = data['address'],
        password= data['password']
    )

    if "error" in result:
        return jsonify(result), 409   # 409 Conflict = email already exists
    return jsonify(result), 201       # 201 Created


@auth_bp.route('/login', methods=['POST'])
def login():
    """
    Authenticate user with email + password.
    
    Expected JSON body:
    { "email": "alice@example.com", "password": "securePass123" }
    """
    data = request.get_json()
    if not data or 'email' not in data or 'password' not in data:
        return jsonify({"error": "email and password are required"}), 400

    result = login_user(data['email'], data['password'])

    if "error" in result:
        return jsonify(result), 401   # 401 Unauthorized
    return jsonify(result), 200


@auth_bp.route('/profile/<user_id>', methods=['GET'])
def get_profile(user_id):
    """Get full user profile by user_id UUID."""
    try:
        result = get_user_profile(user_id)
        if "error" in result:
            return jsonify(result), 404
        return jsonify(result), 200
    except ValueError:
        return jsonify({"error": "Invalid user_id format"}), 400


@auth_bp.route('/profile/<user_id>', methods=['PUT'])
def update_profile(user_id):
    """
    Update user profile fields.
    Updatable fields: name, phone, address, preferences (map)
    
    Example body:
    {
        "phone": "9999999999",
        "preferences": {"theme": "dark", "currency": "USD"}
    }
    """
    data = request.get_json()
    if not data:
        return jsonify({"error": "No JSON body"}), 400

    result = update_user_profile(user_id, data)
    if "error" in result:
        return jsonify(result), 400
    return jsonify(result), 200

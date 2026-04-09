"""
app.py
------
Main Flask application entry point.

Architecture:
  - Flask micro-framework handles HTTP routing
  - Cassandra (via cassandra-driver) handles all data storage
  - Blueprints organize routes by domain (auth, product, order, activity)
  - CORS enabled for frontend communication

To run:
  python app.py
  Server starts at http://localhost:5000
"""

from flask import Flask, jsonify
from flask_cors import CORS
import logging

# Import Blueprints (modular route groups)
from routes.auth_routes           import auth_bp
from routes.product_routes        import product_bp
from routes.order_routes          import order_bp
from routes.activity_routes       import activity_bp
from routes.recommendation_routes import recommendation_bp
from routes.analytics_routes      import analytics_bp

# Import Cassandra connection
from cassandra_connection import db

# ─── APP SETUP ────────────────────────────────────────────────
app = Flask(__name__)

# Enable Cross-Origin Resource Sharing so the frontend HTML can call the API
CORS(app, resources={r"/api/*": {"origins": "*"}})

# Configure logging
logging.basicConfig(
    level   = logging.INFO,
    format  = '%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger(__name__)

# ─── REGISTER BLUEPRINTS ──────────────────────────────────────
# All routes are prefixed with /api for clean separation
app.register_blueprint(auth_bp,           url_prefix='/api')
app.register_blueprint(product_bp,        url_prefix='/api')
app.register_blueprint(order_bp,          url_prefix='/api')
app.register_blueprint(activity_bp,       url_prefix='/api')
app.register_blueprint(recommendation_bp, url_prefix='/api')
app.register_blueprint(analytics_bp,      url_prefix='/api')


# ─── HEALTH CHECK ─────────────────────────────────────────────
@app.route('/api/health', methods=['GET'])
def health_check():
    """
    Simple health check endpoint.
    Verifies Flask is running and Cassandra is reachable.
    """
    try:
        session = db.get_session()
        # Quick ping query
        row = session.execute("SELECT release_version FROM system.local").one()
        version = row.release_version if row else "unknown"
        return jsonify({
            "status":      "healthy",
            "database":    f"Cassandra {version} connected ✅",
            "service":     "CassaShop Big Data E-Commerce API",
            "keyspace":    "ecommerce",
            "nodes":       3,
            "replication": "RF=3, SimpleStrategy",
            "endpoints":   [
                "GET  /api/products",
                "POST /api/login",
                "POST /api/register",
                "GET  /api/orders/<user_id>",
                "GET  /api/activity/<user_id>",
                "GET  /api/recommendations/<user_id>",
                "GET  /api/analytics/summary",
                "GET  /api/analytics/throughput",
                "GET  /api/analytics/heatmap",
                "GET  /api/analytics/leaderboard",
            ]
        }), 200
    except Exception as e:
        return jsonify({
            "status":   "unhealthy",
            "database": f"Cassandra error: {str(e)}",
        }), 503


# ─── ERROR HANDLERS ───────────────────────────────────────────
@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Endpoint not found", "hint": "Check /api/health"}), 404


@app.errorhandler(500)
def internal_error(e):
    return jsonify({"error": "Internal server error", "detail": str(e)}), 500


# ─── APPLICATION STARTUP ──────────────────────────────────────
if __name__ == '__main__':
    logger.info("=" * 60)
    logger.info("  Distributed E-Commerce Tracker — Flask Backend")
    logger.info("=" * 60)

    # Connect to Cassandra on startup
    try:
        db.connect()
        logger.info("✅ Cassandra connection established")
    except Exception as e:
        logger.error(f"❌ Could not connect to Cassandra: {e}")
        logger.error("   Make sure Cassandra is running: nodetool status")
        exit(1)

    # Print all registered routes
    logger.info("\n📌 Registered API Endpoints:")
    for rule in app.url_map.iter_rules():
        methods = ','.join(sorted(rule.methods - {'HEAD', 'OPTIONS'}))
        logger.info(f"   [{methods:6}] {rule}")

    # Start the development server
    # In production: use gunicorn → gunicorn -w 4 app:app
    app.run(
        host  = '0.0.0.0',   # Accept connections from any network interface
        port  = 5000,
        debug = True          # Set False in production
    )

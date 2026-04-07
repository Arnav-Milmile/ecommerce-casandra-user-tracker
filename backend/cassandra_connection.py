"""
cassandra_connection.py
-----------------------
Manages the connection to Apache Cassandra cluster.

KEY CONCEPTS:
  - Cluster: Represents the Cassandra cluster (1 or more nodes)
  - Session: Used to execute CQL queries
  - Keyspace: Logical grouping of tables (like a database in SQL)
  - Consistency Level: How many replicas must agree before returning result

CAP Theorem (for viva):
  Cassandra chooses AP (Availability + Partition Tolerance)
  It sacrifices strong Consistency in favor of high availability.
  You can tune consistency per query using ConsistencyLevel.
"""

from cassandra.cluster import Cluster
from cassandra.auth import PlainTextAuthProvider
from cassandra.policies import DCAwareRoundRobinPolicy, RetryPolicy
from cassandra import ConsistencyLevel
from cassandra.query import SimpleStatement
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ─── CONFIGURATION ───────────────────────────────────────────
CASSANDRA_HOSTS = ['127.0.0.1']   # List of Cassandra node IPs
CASSANDRA_PORT  = 9042            # Default Cassandra native transport port
KEYSPACE        = 'ecommerce'     # Our keyspace name

# Consistency levels explained:
#   ONE    → fastest, any 1 node responds
#   QUORUM → balanced, majority of nodes must agree (RF/2 + 1)
#   ALL    → strongest, all nodes must respond (lowest availability)
DEFAULT_CONSISTENCY = ConsistencyLevel.ONE  # Good for dev/single-node
# DEFAULT_CONSISTENCY = ConsistencyLevel.QUORUM  # Use in multi-node prod


class CassandraConnection:
    """
    Singleton connection manager for Cassandra.
    Ensures only one Cluster object is created throughout the app lifecycle.
    """

    _instance = None   # Singleton instance

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._cluster = None
            cls._instance._session = None
        return cls._instance

    def connect(self):
        """Establish connection to Cassandra cluster and set keyspace."""
        try:
            logger.info(f"Connecting to Cassandra at {CASSANDRA_HOSTS}:{CASSANDRA_PORT}...")

            # Create cluster object
            # In production, you'd also pass auth_provider for authentication:
            # auth_provider = PlainTextAuthProvider(username='user', password='pass')
            self._cluster = Cluster(
                contact_points=CASSANDRA_HOSTS,
                port=CASSANDRA_PORT,
                # Load balancing: prefer local datacenter to minimize latency
                load_balancing_policy=DCAwareRoundRobinPolicy(local_dc='datacenter1'),
                # Retry failed queries automatically
                default_retry_policy=RetryPolicy(),
                protocol_version=4
            )

            # Create a session connected to our keyspace
            self._session = self._cluster.connect(KEYSPACE)

            # Set default consistency level for all queries in this session
            self._session.default_consistency_level = DEFAULT_CONSISTENCY

            logger.info(f"✅ Connected to Cassandra keyspace '{KEYSPACE}'")
            return self._session

        except Exception as e:
            logger.error(f"❌ Failed to connect to Cassandra: {e}")
            raise

    def get_session(self):
        """Return existing session or create a new one."""
        if self._session is None:
            self.connect()
        return self._session

    def close(self):
        """Gracefully shut down the connection."""
        if self._cluster:
            self._cluster.shutdown()
            logger.info("Cassandra connection closed.")

    def execute(self, query, params=None, consistency=None):
        """
        Execute a CQL query with optional parameters.
        
        Args:
            query   : CQL query string or SimpleStatement
            params  : Tuple/dict of parameter values
            consistency: Override consistency level for this query
        """
        session = self.get_session()

        if consistency:
            stmt = SimpleStatement(query, consistency_level=consistency)
            return session.execute(stmt, params or [])
        
        return session.execute(query, params or [])


# ─── GLOBAL INSTANCE ──────────────────────────────────────────
# Import this in other modules: from cassandra_connection import db
db = CassandraConnection()

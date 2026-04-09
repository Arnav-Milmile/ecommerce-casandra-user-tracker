-- ============================================================
-- Cassandra Schema for Distributed E-Commerce Tracker
-- ============================================================
-- Author: Cassandra E-Commerce Project
-- 
-- KEY CASSANDRA CONCEPTS USED:
--   - Denormalization: No JOINs, data duplicated for each query pattern
--   - Partition Key: Distributes data across nodes (e.g., user_id)
--   - Clustering Key: Orders data within a partition (e.g., timestamp)
--   - Replication Factor: 3 (copies of data across nodes for fault tolerance)
--   - Consistency Level: QUORUM (majority of nodes must agree)
-- ============================================================

-- Step 1: Create keyspace with replication strategy
-- NetworkTopologyStrategy is used in production multi-datacenter setups
-- SimpleStrategy is fine for development/single datacenter
CREATE KEYSPACE IF NOT EXISTS ecommerce
    WITH REPLICATION = {
        'class': 'SimpleStrategy',
        'replication_factor': 3
    }
    AND DURABLE_WRITES = true;

-- Switch to keyspace
USE ecommerce;

-- ============================================================
-- TABLE 1: users
--   - Partition Key: user_id (UUID)
--   - Each user has a unique partition → fast lookup by user_id
--   - Stores profile info + preferences (stored as a map)
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    user_id     UUID PRIMARY KEY,
    name        TEXT,
    email       TEXT,
    phone       TEXT,
    address     TEXT,
    preferences MAP<TEXT, TEXT>,   -- e.g., {'color': 'dark', 'currency': 'INR'}
    password    TEXT,              -- hashed password
    created_at  TIMESTAMP
);

-- Create a secondary index on email for login lookups
-- NOTE: Secondary indexes in Cassandra are not ideal for large datasets
-- In production, a separate lookup table (email → user_id) is better
CREATE INDEX IF NOT EXISTS users_email_idx ON users (email);

-- ============================================================
-- TABLE 1b: users_by_email (better pattern than secondary index)
--   - Used for login: look up user_id by email
-- ============================================================
CREATE TABLE IF NOT EXISTS users_by_email (
    email       TEXT PRIMARY KEY,
    user_id     UUID,
    password    TEXT,
    name        TEXT
);

-- ============================================================
-- TABLE 2: browsing_history
--   - Partition Key: user_id → all views for a user in one partition
--   - Clustering Key: timestamp DESC → newest views come first
--   - WHY: "Show recently viewed products" = range scan within a partition
-- ============================================================
CREATE TABLE IF NOT EXISTS browsing_history (
    user_id     UUID,
    viewed_at   TIMESTAMP,
    product_id  UUID,
    product_name TEXT,
    category    TEXT,
    price       DECIMAL,
    PRIMARY KEY (user_id, viewed_at)
) WITH CLUSTERING ORDER BY (viewed_at DESC)
  AND comment = 'Stores product browsing history per user, newest first';

-- ============================================================
-- TABLE 3: orders
--   - Partition Key: user_id → all orders for a user in one partition
--   - Clustering Key: order_id → unique identifier for each order
--   - product_list stored as a list of frozen maps (denormalized)
-- ============================================================
CREATE TABLE IF NOT EXISTS orders (
    user_id     UUID,
    order_id    UUID,
    product_list LIST<FROZEN<MAP<TEXT, TEXT>>>,  -- [{product_id, name, qty, price}]
    total_price DECIMAL,
    order_date  TIMESTAMP,
    status      TEXT,   -- 'pending', 'shipped', 'delivered', 'cancelled'
    PRIMARY KEY (user_id, order_id)
) WITH comment = 'Stores all orders per user';

-- ============================================================
-- TABLE 4: activity_log
--   - Partition Key: user_id
--   - Clustering Key: timestamp DESC → most recent activity first
--   - Combines ALL activity types: view, cart, purchase
--   - This is the ACTIVITY TIMELINE table
-- ============================================================
CREATE TABLE IF NOT EXISTS activity_log (
    user_id         UUID,
    activity_time   TIMESTAMP,
    activity_type   TEXT,    -- 'view', 'add_to_cart', 'purchase'
    product_id      UUID,
    product_name    TEXT,
    category        TEXT,
    metadata        MAP<TEXT, TEXT>,  -- extra info like order_id, price
    PRIMARY KEY (user_id, activity_time)
) WITH CLUSTERING ORDER BY (activity_time DESC)
  AND comment = 'Unified activity timeline per user, newest first';

-- ============================================================
-- TABLE 5: product_views_by_category
--   - Used for recommendations: "what do users view in category X?"
--   - Partition Key: category → all views in a category
--   - Clustering Key: view_count DESC → most viewed products first
-- ============================================================
CREATE TABLE IF NOT EXISTS product_views_by_category (
    category        TEXT,
    product_id      UUID,
    product_name    TEXT,
    view_count      int,
    PRIMARY KEY (category, product_id)
) WITH comment = 'Tracks total views per product per category for recommendations';

-- ============================================================
-- TABLE 6: cart
--   - Stores current cart items for a user
--   - Partition Key: user_id
--   - Clustering Key: product_id
-- ============================================================
CREATE TABLE IF NOT EXISTS cart (
    user_id     UUID,
    product_id  UUID,
    product_name TEXT,
    category    TEXT,
    price       DECIMAL,
    quantity    INT,
    added_at    TIMESTAMP,
    PRIMARY KEY (user_id, product_id)
) WITH comment = 'Current shopping cart for each user';

-- ============================================================
-- TABLE 7: products (sample catalog)
-- ============================================================
CREATE TABLE IF NOT EXISTS products (
    product_id  UUID PRIMARY KEY,
    name        TEXT,
    category    TEXT,
    price       DECIMAL,
    description TEXT,
    stock       INT
);

-- ============================================================
-- CONSISTENCY LEVEL NOTES (for viva/explanation):
-- 
-- ONE:    Only 1 replica must acknowledge → fastest, but may read stale data
-- QUORUM: Majority (RF/2 + 1) must acknowledge → balanced consistency
-- ALL:    All replicas must respond → strongest consistency, low availability
--
-- With RF=3:
--   QUORUM = 2 nodes must agree (tolerates 1 node failure)
--   ONE = any 1 node responds (tolerates 2 node failures for reads)
-- ============================================================


-- ============================================================
-- BIG DATA EXTENSIONS
-- ============================================================
-- The following tables demonstrate advanced Cassandra data
-- modelling patterns used in production big data systems.
-- ============================================================

-- ============================================================
-- TABLE 8: events_by_hour  (TIME-BUCKET PARTITIONING)
--
-- WHY THIS PATTERN?
--   If we stored events by user_id, counting events per category
--   per hour would require scanning EVERY user partition — O(N).
--
--   Instead, we partition by (category, hour_bucket):
--     → All Electronics events at 9 PM live in ONE partition.
--     → A global "events this hour" query = a single partition read.
--     → This is the canonical Cassandra big-data aggregation pattern.
--
--   Partition Key : (category, hour_bucket) — spreads across token ring
--   Clustering Key: event_time DESC, user_id  — newest events first
-- ============================================================
CREATE TABLE IF NOT EXISTS events_by_hour (
    category     TEXT,
    hour_bucket  TIMESTAMP,    -- Truncated to nearest hour: '2024-03-15 14:00:00+0000'
    event_time   TIMESTAMP,
    user_id      UUID,
    event_type   TEXT,         -- 'view', 'add_to_cart', 'purchase'
    product_id   UUID,
    product_name TEXT,
    price        DECIMAL,
    PRIMARY KEY ((category, hour_bucket), event_time, user_id)
) WITH CLUSTERING ORDER BY (event_time DESC, user_id ASC)
  AND comment = 'Time-bucket partitioned event stream. Core Big Data Cassandra pattern. '
              'Enables O(1) global aggregates per category per hour.';

-- ============================================================
-- TABLE 9: user_session_stats  (TTL — TIME TO LIVE)
--
-- KEY CASSANDRA BIG DATA FEATURE: TTL (Time To Live)
--   - Every row automatically expires and is deleted by Cassandra.
--   - No application-level cleanup jobs needed!
--   - default_time_to_live = 86400 → sessions expire after 24 hours.
--   - In production: use TTL for session tokens, rate-limit counters,
--     temporary caches, rolling time windows, etc.
--   - Cassandra uses "tombstones" internally to mark deleted rows,
--     then removes them during compaction.
-- ============================================================
CREATE TABLE IF NOT EXISTS user_session_stats (
    user_id       UUID PRIMARY KEY,
    session_start TIMESTAMP,
    last_active   TIMESTAMP,
    pages_viewed  INT,
    device_type   TEXT,        -- 'mobile', 'desktop', 'tablet'
    geo_region    TEXT,        -- e.g., 'IN-MH', 'US-CA'
    referrer      TEXT
) WITH default_time_to_live = 86400   -- 24 hours → auto-expires, no DELETE needed
  AND comment = 'TTL-based session tracking. Cassandra auto-deletes after 24h — '
              'no cleanup job needed. Tombstones → compaction.';

-- ============================================================
-- TABLE 10: product_sales_counter  (COUNTER TABLE)
--
-- KEY CASSANDRA BIG DATA FEATURE: COUNTER COLUMNS
--   - COUNTER is a special Cassandra column type.
--   - Supports: UPDATE t SET total_views = total_views + 1
--   - Implemented as a CRDT (Conflict-free Replicated Data Type):
--       * Thread-safe without locks
--       * Safe under massive concurrent writes from many nodes
--       * Each replica tracks its own delta, merged on read
--   - RULES:
--       * Cannot mix COUNTER + regular columns (separate table)
--       * Must UPDATE (not INSERT) to increment
--       * All non-PK columns must be COUNTER type
--   - USE CASES: page views, cart adds, purchases, API rate limits
-- ============================================================
CREATE TABLE IF NOT EXISTS product_sales_counter (
    category    TEXT,
    product_id  UUID,
    total_views COUNTER,   -- Atomic view count
    total_carts COUNTER,   -- Atomic add-to-cart count
    total_sales COUNTER,   -- Atomic purchase count
    PRIMARY KEY (category, product_id)
) WITH comment = 'Atomic COUNTER table — lock-free, safe under millions of concurrent writes. '
              'CRDT-based: each replica tracks delta, merged on read (eventual consistency).';

-- ============================================================
-- TABLE 11: global_event_counter  (CLUSTER-WIDE COUNTERS)
--
-- Singleton COUNTER rows for total cluster-wide metrics.
-- Demonstrates using COUNTER for global aggregates — a common
-- pattern to avoid expensive COUNT(*) full-ring scans in production.
--
-- Write pattern:
--   UPDATE global_event_counter SET total_count = total_count + 1
--   WHERE metric_name = 'total_product_views';
-- ============================================================
CREATE TABLE IF NOT EXISTS global_event_counter (
    metric_name TEXT PRIMARY KEY,
    total_count COUNTER
) WITH comment = 'Cluster-wide COUNTER metrics. Avoids slow COUNT(*) full scans. '
              'Metrics: total_product_views, total_cart_adds, total_purchases, total_orders.';

-- Pre-define metric rows (conceptual — COUNTERs cannot be INSERTed, only UPDATEd)
-- In application code:
--   UPDATE global_event_counter SET total_count = total_count + 1
--   WHERE metric_name = 'total_product_views';
--   WHERE metric_name = 'total_cart_adds';
--   WHERE metric_name = 'total_purchases';

-- ============================================================
-- COMPACTION STRATEGY NOTES (Big Data Production Tuning):
--
-- SizeTieredCompactionStrategy (STCS) — default:
--   Best for: write-heavy workloads (our activity_log table)
--   Merges SSTables of similar size → reduces read amplification
--
-- LeveledCompactionStrategy (LCS):
--   Best for: read-heavy workloads (our products, users tables)
--   Keeps SSTables at fixed sizes per level → better read perf
--
-- TimeWindowCompactionStrategy (TWCS):
--   Best for: time-series data (our events_by_hour table)
--   Compacts data within the same time window together
--   → Expired TTL data is cleaned up efficiently
--   ALTER TABLE events_by_hour WITH compaction = {
--     'class': 'TimeWindowCompactionStrategy',
--     'compaction_window_unit': 'HOURS',
--     'compaction_window_size': 1
--   };
-- ============================================================

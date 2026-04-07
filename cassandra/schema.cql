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

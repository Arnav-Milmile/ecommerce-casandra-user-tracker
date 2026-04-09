# CassaShop — Distributed E-Commerce Big Data Tracker

> A full-stack e-commerce platform built on **Apache Cassandra** — demonstrating
> real-world Big Data patterns: time-bucket partitioning, COUNTER tables, TTL, LSM-tree writes,
> tunable consistency, and linear scalability.

---

## Architecture

```
                         ┌─────────────────────────────┐
  Browser (HTML/CSS/JS)  │     Flask REST API (Python)  │
  ─────────────────────► │  /api/products               │
  Live Analytics Dash    │  /api/analytics/throughput   │
  Heatmap & Leaderboard  │  /api/analytics/heatmap      │
                         │  /api/analytics/leaderboard  │
                         └──────────┬──────────────────┘
                                    │ cassandra-driver
                         ┌──────────▼──────────────────┐
                         │   Apache Cassandra Cluster   │
                         │                              │
                         │  ┌──────┐ ┌──────┐ ┌──────┐ │
                         │  │ N1   │ │ N2   │ │ N3   │ │
                         │  │ DC1  │ │ DC1  │ │ DC2  │ │
                         │  └──────┘ └──────┘ └──────┘ │
                         │                              │
                         │   RF = 3  │  QUORUM / ONE    │
                         └──────────────────────────────┘
```

---

## Big Data Concepts Demonstrated

| Concept | Where Used | Why It Matters |
|---|---|---|
| **Wide-Row / Denormalization** | All tables | Eliminates JOINs — all data for a query in one partition read |
| **Partition Key Design** | `orders(user_id)`, `browsing_history(user_id)` | Controls data distribution across the token ring |
| **Clustering Keys** | `activity_log(user_id, activity_time DESC)` | Keeps rows sorted on disk — range scans = sequential I/O |
| **Time-Bucket Partitioning** | `events_by_hour((category, hour_bucket), event_time)` | Global time-window aggregates without scanning all user partitions |
| **COUNTER Table** | `product_sales_counter`, `product_views_by_category` | Atomic distributed increment — no locks, safe under massive concurrency |
| **TTL (Time To Live)** | `user_session_stats` | Auto-expiry without DELETE — Cassandra tombstones + compaction handles cleanup |
| **Tunable Consistency** | `simulate_writes.py` uses `ConsistencyLevel.ONE` | Trade consistency for max write throughput when appropriate |
| **Prepared Statements** | `simulate_writes.py`, `WriteSimulator` | Parse CQL once, execute N times → 10-30% faster writes |
| **LSM-Tree Writes** | All write operations | RAM first (MemTable) → sequential CommitLog → SSTables |
| **Replication Factor = 3** | Keyspace definition | Data on 3 nodes — survives 1-node failure at QUORUM |
| **CAP: AP System** | Overall architecture | Prefers Availability + Partition-tolerance over strict Consistency |

---

## Schema — Table Summary

```
ecommerce keyspace
│
├── users                    → Profile data, partitioned by user_id
├── users_by_email           → Login lookup table (email → user_id)
├── browsing_history         → Views per user, sorted by timestamp DESC
├── orders                   → Denormalized orders (product_list as frozen list)
├── activity_log             → Unified event stream per user, newest first
├── product_views_by_category→ COUNTER table for recommendation engine
├── cart                     → Current shopping cart per user
├── products                 → Product catalog
│
├── [BIG DATA TABLES]
├── events_by_hour           → Time-bucket partitioned: (category, hour_bucket)
├── user_session_stats       → TTL = 86400s (auto-expires after 24 hours)
├── product_sales_counter    → COUNTER: total_views, total_carts, total_sales
└── global_event_counter     → COUNTER: cluster-wide metric singletons
```

---

## API Endpoints

### Auth
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/register` | Create account |
| `POST` | `/api/login` | Authenticate user |

### Products & Shopping
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/products` | List all products |
| `POST` | `/api/view_product` | Log a product view (writes to 3 tables) |
| `POST` | `/api/add_to_cart` | Add item to cart |
| `POST` | `/api/place_order` | Place order (denormalized insert) |
| `GET` | `/api/orders/<user_id>` | User order history |
| `GET` | `/api/activity/<user_id>` | Activity timeline |
| `GET` | `/api/recommendations/<user_id>` | Personalized recs |

### Big Data Analytics
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/analytics/summary` | Cluster-wide metrics (products, users, revenue, events) |
| `GET` | `/api/analytics/throughput` | Live write throughput — 12 × 5s buckets, last 60s |
| `GET` | `/api/analytics/heatmap` | Activity density grid: category × hour of day |
| `GET` | `/api/analytics/leaderboard` | Top-10 products by view count (COUNTER table) |
| `GET` | `/api/health` | Cluster health check with Cassandra version |

---

## Getting Started

### Prerequisites
- Python 3.9+
- Apache Cassandra 4.x (or Docker)
- Node.js (optional, for a local HTTP server)

### 1. Start Cassandra

**Docker (recommended):**
```bash
docker run -d --name cassandra -p 9042:9042 cassandra:4.1
# Wait ~30s for startup
docker exec -it cassandra nodetool status
```

### 2. Create Schema
```bash
docker exec -i cassandra cqlsh < cassandra/schema.cql
```

### 3. Install Python Dependencies
```bash
cd backend
python -m venv venv
.\venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

### 4. Insert Sample Data
```bash
python sample_data.py
```

### 5. Start API Server
```bash
python app.py
# Server: http://localhost:5000
# Health: http://localhost:5000/api/health
```

### 6. Open Frontend
Open `frontend/index.html` in your browser.

**Demo Login:** `aarav@demo.com` / `Demo@1234`

---

## High-Volume Write Simulation

Demonstrates Cassandra's core Big Data strength:

```bash
# Default: 5000 writes with 8 worker threads
python simulate_writes.py

# Custom: 50,000 writes with 16 threads
python simulate_writes.py --writes 50000 --workers 16
```

Sample output:
```
  [████████████████████] 100.0%  |  50,000/50,000 writes  |  12,847 writes/sec

  📊 SIMULATION RESULTS
  =============================================
  Total writes attempted : 50,000
  Successful writes      : 50,000
  Average throughput     : 12,847 writes/second
  =============================================
```

---

## Frontend Pages

| Page | Description |
|---|---|
| **Home** | Hero + Cassandra cluster visual + CAP theorem diagram |
| **Products** | Full catalog with category filters — clicking logs a browse event |
| **Orders** | Cart management + order history (denormalized wide-row) |
| **Timeline** | Unified activity stream — `activity_log` table, `timestamp DESC` |
| **For You** | Recommendations from `product_views_by_category` COUNTER scans |
| **📊 Analytics** | Live write throughput chart, activity heatmap, product leaderboard |

---

## Compaction Strategies (Production Notes)

| Table | Strategy | Why |
|---|---|---|
| `activity_log` | `SizeTieredCompactionStrategy` | Write-heavy time-series data |
| `events_by_hour` | `TimeWindowCompactionStrategy` | Time-bucketed; expired rows compact together |
| `products`, `users` | `LeveledCompactionStrategy` | Read-heavy; predictable read performance |

---

## Tech Stack

| Layer | Technology |
|---|---|
| Database | Apache Cassandra 4.1 |
| Backend | Python 3 + Flask + cassandra-driver |
| Frontend | Vanilla HTML / CSS / JavaScript |
| Fonts | Google Fonts (Inter, Space Grotesk) |
| Architecture | REST API + SPA (Single-Page Application) |
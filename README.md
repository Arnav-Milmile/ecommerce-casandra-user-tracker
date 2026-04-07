# 🚀 Distributed E-Commerce User Profile & Activity Tracker
## Powered by Apache Cassandra

> A complete mini-project demonstrating real-world usage of Apache Cassandra for a write-heavy, distributed e-commerce platform.

---

## 📁 Project Structure

```
casandra-project/
├── backend/
│   ├── app.py                      # Flask entry point
│   ├── cassandra_connection.py     # Cassandra cluster manager (Singleton)
│   ├── requirements.txt
│   ├── sample_data.py              # Seed DB with demo data
│   ├── simulate_writes.py          # High-write simulation (BONUS)
│   ├── models/
│   │   ├── user_model.py           # Register, login, profile
│   │   ├── product_model.py        # Browsing history, cart
│   │   ├── order_model.py          # Place order, order history
│   │   ├── activity_model.py       # Unified activity timeline
│   │   └── recommendation_model.py # Category-based recommendations
│   └── routes/
│       ├── auth_routes.py          # /register /login /profile
│       ├── product_routes.py       # /view_product /recently_viewed /cart
│       ├── order_routes.py         # /place_order /orders
│       ├── activity_routes.py      # /activity
│       └── recommendation_routes.py# /recommendations
├── frontend/
│   ├── index.html                  # Single-page app
│   ├── style.css                   # Dark-mode design system
│   └── script.js                   # API integration + SPA logic
└── cassandra/
    └── schema.cql                  # All table definitions + comments
```

---

## ⚙️ Setup Instructions

### Step 1 — Install Apache Cassandra

**Windows:**
1. Download Cassandra from: https://cassandra.apache.org/download/
2. Extract to `C:\cassandra`
3. Start Cassandra:
   ```
   C:\cassandra\bin\cassandra.bat -f
   ```

**Ubuntu/Linux:**
```bash
sudo apt update
sudo apt install default-jdk -y

# Add Cassandra repository
echo "deb https://debian.cassandra.apache.org 41x main" | sudo tee /etc/apt/sources.list.d/cassandra.list
curl https://downloads.apache.org/cassandra/KEYS | sudo apt-key add -

sudo apt update
sudo apt install cassandra -y
sudo systemctl start cassandra
sudo systemctl enable cassandra
```

**Using Docker (Easiest!):**
```bash
docker run --name cassandra-ecom \
  -p 9042:9042 \
  -e MAX_HEAP_SIZE=512M \
  -e HEAP_NEWSIZE=100M \
  -d cassandra:4.1

# Wait ~30 seconds for Cassandra to start, then verify:
docker exec -it cassandra-ecom nodetool status
```

**Verify Cassandra is running:**
```bash
# Should show UN (Up/Normal) status
nodetool status

# Or open cqlsh shell
cqlsh
```

---

### Step 2 — Load the Cassandra Schema

```bash
# Navigate to project root
cd casandra-project

# Load schema using cqlsh
cqlsh < cassandra/schema.cql

# Verify tables were created
cqlsh -e "USE ecommerce; DESCRIBE TABLES;"
```

Expected output:
```
users  users_by_email  browsing_history  orders
activity_log  product_views_by_category  cart  products
```

---

### Step 3 — Set Up Python Backend

```bash
cd backend

# Create virtual environment (recommended)
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Activate (Linux/Mac)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

### Step 4 — Load Sample Data

```bash
# Make sure you're in the backend folder
cd backend

python sample_data.py
```

Expected output:
```
📦 Inserting products...
   ✓ Samsung Galaxy S24 (Electronics) — ₹79999.0
   ...
👤 Inserting users...
   ✓ Aarav Sharma (aarav@demo.com)
   ...
✅ Sample data inserted successfully!

Demo Login Credentials:
  Email:    aarav@demo.com
  Password: Demo@1234
```

---

### Step 5 — Start the Flask Backend

```bash
# In the backend folder
python app.py
```

You should see:
```
✅ Cassandra connection established

📌 Registered API Endpoints:
   [GET   ] /api/health
   [POST  ] /api/register
   [POST  ] /api/login
   ...

* Running on http://0.0.0.0:5000
```

---

### Step 6 — Open the Frontend

Open `frontend/index.html` in your browser:
- **Windows**: Double-click `index.html` or right-click → Open with Browser
- **Or**: Navigate to `http://localhost:5000` (if serving via Flask)

---

## 🌐 API Endpoints Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET`  | `/api/health` | Health check + Cassandra ping |
| `POST` | `/api/register` | Register new user |
| `POST` | `/api/login` | Authenticate user |
| `GET`  | `/api/profile/<user_id>` | Get user profile |
| `PUT`  | `/api/profile/<user_id>` | Update profile |
| `GET`  | `/api/products` | List product catalog |
| `POST` | `/api/view_product` | Log product view (time-series write) |
| `GET`  | `/api/recently_viewed/<user_id>` | Get recently viewed products |
| `POST` | `/api/add_to_cart` | Add item to cart |
| `GET`  | `/api/cart/<user_id>` | Get cart contents |
| `POST` | `/api/place_order` | Place an order |
| `GET`  | `/api/orders/<user_id>` | Get order history |
| `PUT`  | `/api/orders/status` | Update order status |
| `GET`  | `/api/activity/<user_id>` | Get activity timeline |
| `GET`  | `/api/recommendations/<user_id>` | Get personalized recommendations |

---

## 🔥 BONUS — Simulate High Writes

```bash
cd backend

# Default: 5000 writes with 8 threads
python simulate_writes.py

# Custom: 50,000 writes with 20 worker threads
python simulate_writes.py --writes 50000 --workers 20
```

Sample output:
```
⚡ Cassandra High-Write Simulation
  CAP Theorem: Cassandra = AP (Availability + Partition Tolerance)

  [████████████████████] 100.0%  |  50,000/50,000 writes  |  12,543 writes/sec

📊 SIMULATION RESULTS
  Total writes attempted : 50,000
  Successful writes       : 49,987
  Failed writes           : 13
  Total time              : 3.99 seconds
  Average throughput      : 12,543 writes/second
```

---

## 🗄️ Cassandra Schema Design Explained

### Table 1: `users`
```cql
PRIMARY KEY (user_id)
```
- **Partition Key**: `user_id` (UUID)
- **Why**: Each user is isolated in its own partition → O(1) lookup by user_id
- **Preferences** stored as `MAP<TEXT,TEXT>` → flexible, no schema changes needed

### Table 2: `users_by_email`
```cql
PRIMARY KEY (email)
```
- **Why a separate table?**: Cassandra doesn't support efficient secondary index lookups across partitions. Instead we duplicate data for the email→user_id lookup pattern (denormalization).

### Table 3: `browsing_history`
```cql
PRIMARY KEY (user_id, viewed_at)
WITH CLUSTERING ORDER BY (viewed_at DESC)
```
- **Partition Key**: `user_id` → all views for one user in one partition
- **Clustering Key**: `viewed_at DESC` → rows physically sorted newest-first on disk
- **Result**: "Recently viewed" = read first N rows from partition → sub-millisecond, no sorting

### Table 4: `orders`
```cql
PRIMARY KEY (user_id, order_id)
```
- **Partition Key**: `user_id` → all orders on one node
- **product_list** stored as `LIST<FROZEN<MAP<TEXT,TEXT>>>` → denormalized, no JOIN needed
- **Equivalent SQL would require**: `orders JOIN order_items ON order_id`

### Table 5: `activity_log`
```cql
PRIMARY KEY (user_id, activity_time)
WITH CLUSTERING ORDER BY (activity_time DESC)
```
- **Wide Row Pattern**: Thousands of rows per user, all in one partition
- **All event types** in one table: view, add_to_cart, purchase
- **TTL = 90 days**: Old events auto-deleted by Cassandra (no manual cleanup)

### Table 6: `product_views_by_category` (COUNTER)
```cql
PRIMARY KEY (category, product_id)
```
- **Counter Table**: Atomic increments under high concurrency
- **Partition Key**: `category` → get all products in a category at once
- **Used for**: Recommendation engine (most viewed in your category)

---

## 🎓 Concepts for Viva

### Why Cassandra Instead of SQL?

| Feature | SQL (MySQL/PostgreSQL) | Cassandra |
|---------|------------------------|-----------|
| **Write Speed** | Slow (B-tree index updates) | Fast (LSM-tree, sequential) |
| **Horizontal Scale** | Difficult (sharding complex) | Built-in (linear scaling) |
| **Fault Tolerance** | Single master failure = downtime | No single point of failure |
| **Schema** | Rigid (ALTER TABLE is costly) | Flexible (add columns anytime) |
| **JOINs** | Yes | No (denormalize instead) |
| **Transactions** | ACID (full) | Limited (LWT for single partition) |
| **Best For** | Complex queries, reporting | Write-heavy, time-series, scale |

### CAP Theorem

```
         C (Consistency)
        /|\
       / | \
      /  |  \
  MySQL  |  Cassandra
 (CP)    |    (AP)
      \  |  /
       \ | /
        \|/
    P (Partition Tolerance)
```

- **CP Systems** (MySQL, PostgreSQL, HBase): Consistent but sacrifice availability during partitions
- **AP Systems** (Cassandra, CouchDB): Always available, but may return stale data during partitions
- **Cassandra choose AP**: It always accepts writes and reads, even during network splits

### Consistency Levels

```
With Replication Factor = 3 (3 copies of data):

ConsistencyLevel.ONE:
  ✓ Any 1 node responds → fastest, may read stale data
  ✓ Survives: 2 node failures

ConsistencyLevel.QUORUM:
  ✓ Majority (2/3) must agree → balanced
  ✓ Survives: 1 node failure

ConsistencyLevel.ALL:
  ✓ All 3 nodes must respond → strongest consistency
  ✗ Any 1 node failure = query fails
```

### Fault Tolerance & Replication

```
Write with RF=3:
   Client
     │
     ▼
 Cassandra Node 1 ──► writes to Node 2 (replica)
      │                          │
      └──────────────────► Node 3 (replica)

Even if Node 2 goes down:
  - Nodes 1 and 3 still have the data
  - Hinted handoff: Node 1 stores the write and replays it when Node 2 recovers
```

### LSM-Tree Write Path (Why Writes Are Fast)

```
Write Request
     │
     ├──► CommitLog (sequential disk append for durability)
     │
     └──► MemTable (in-memory, very fast)
               │
               │  (when full)
               ▼
           SSTable (on-disk, immutable, sorted)
               │
               │  (background)
               ▼
          Compaction (merges SSTables, removes tombstones)
```

**No random I/O** = Cassandra writes are 10-100x faster than SQL B-tree updates.

---

## 🧪 Sample API Test Commands

```bash
# Test health check
curl http://localhost:5000/api/health

# Register a user
curl -X POST http://localhost:5000/api/register \
  -H "Content-Type: application/json" \
  -d '{"name":"Test User","email":"test@test.com","phone":"9999999999","address":"123 Test St","password":"Test@123"}'

# Login
curl -X POST http://localhost:5000/api/login \
  -H "Content-Type: application/json" \
  -d '{"email":"aarav@demo.com","password":"Demo@1234"}'

# View a product (replace USER_ID and PRODUCT_ID with actual UUIDs)
curl -X POST http://localhost:5000/api/view_product \
  -H "Content-Type: application/json" \
  -d '{"user_id":"USER_ID","product_id":"PRODUCT_ID","product_name":"Test Product","category":"Electronics","price":9999}'

# Get recently viewed
curl http://localhost:5000/api/recently_viewed/USER_ID

# Get activity timeline
curl http://localhost:5000/api/activity/USER_ID

# Get recommendations
curl http://localhost:5000/api/recommendations/USER_ID
```

---

## 📦 Dependencies

```
flask==3.0.3          # Web framework
flask-cors==4.0.1     # Cross-Origin Resource Sharing for frontend
cassandra-driver==3.29.1  # Official DataStax Cassandra Python driver
```

---

## 👥 Demo Credentials

After running `sample_data.py`:

| Name | Email | Password |
|------|-------|----------|
| Aarav Sharma | aarav@demo.com | Demo@1234 |
| Priya Mehta | priya@demo.com | Demo@1234 |
| Rohan Verma | rohan@demo.com | Demo@1234 |
| Sneha Pillai | sneha@demo.com | Demo@1234 |
| Vikram Singh | vikram@demo.com | Demo@1234 |

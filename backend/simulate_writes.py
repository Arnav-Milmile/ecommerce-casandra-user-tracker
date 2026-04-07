"""
simulate_writes.py
------------------
BONUS: Simulates high-volume write load to demonstrate Cassandra's
       write scalability (a core advantage over SQL databases).

WHY CASSANDRA HANDLES HIGH WRITES:
  1. LSM-Tree Storage: Writes first go to in-memory MemTable (fast RAM write)
  2. CommitLog: Sequential disk write for durability (not random I/O)
  3. No Locking: Cassandra uses optimistic concurrency → no write locks
  4. Horizontal Scaling: Add more nodes → linear write throughput increase
  5. Tunable Consistency: Use ConsistencyLevel.ONE for maximum write speed

Run this script AFTER sample_data.py:
  python simulate_writes.py

Usage:
  python simulate_writes.py --writes 10000 --workers 10
"""

import uuid
import sys
import os
import time
import random
import argparse
import threading
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cassandra_connection import db
from cassandra import ConsistencyLevel
from cassandra.query import SimpleStatement


# ─── SAMPLE DATA POOLS ────────────────────────────────────────
CATEGORIES = ['Electronics', 'Fashion', 'Books', 'Sports', 'Home']
ACTIVITY_TYPES = ['view', 'add_to_cart', 'purchase']

SAMPLE_PRODUCTS = [
    ("Samsung Galaxy S24",       "Electronics", 79999.00),
    ("Nike Air Max 270",         "Fashion",     8995.00),
    ("Clean Code",               "Books",       599.00),
    ("Yonex Badminton Racket",   "Sports",      2499.00),
    ("Philips Air Purifier",     "Home",        12999.00),
    ("Apple MacBook Air M2",     "Electronics", 114900.00),
    ("Levi's 511 Slim Jeans",    "Fashion",     3999.00),
    ("System Design Interview",  "Books",       799.00),
    ("Cosco Football",           "Sports",      899.00),
    ("Prestige Induction Cooker","Home",        2199.00),
]


class WriteSimulator:
    """Thread-safe write simulator for Cassandra."""

    def __init__(self, num_writes: int, num_workers: int):
        self.num_writes   = num_writes
        self.num_workers  = num_workers
        self.success      = 0
        self.errors       = 0
        self.lock         = threading.Lock()
        self.session      = None

        # Prepared statements for efficiency
        # (Prepared = parsed once, executed many times → faster)
        self.activity_stmt  = None
        self.browsing_stmt  = None
        self.counter_stmt   = None

    def prepare_statements(self):
        """Pre-compile CQL statements for maximum write performance."""
        self.activity_stmt = self.session.prepare("""
            INSERT INTO activity_log
                (user_id, activity_time, activity_type, product_id,
                 product_name, category, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            USING TTL 3600
        """)
        self.activity_stmt.consistency_level = ConsistencyLevel.ONE  # Fastest

        self.browsing_stmt = self.session.prepare("""
            INSERT INTO browsing_history
                (user_id, viewed_at, product_id, product_name, category, price)
            VALUES (?, ?, ?, ?, ?, ?)
            USING TTL 3600
        """)
        self.browsing_stmt.consistency_level = ConsistencyLevel.ONE

        self.counter_stmt = self.session.prepare("""
            UPDATE product_views_by_category
            SET view_count = view_count + 1
            WHERE category = ? AND product_id = ?
        """)

    def simulate_single_write(self, user_id: uuid.UUID):
        """Perform one simulated activity write."""
        try:
            product_name, category, price = random.choice(SAMPLE_PRODUCTS)
            product_id    = uuid.uuid4()
            activity_type = random.choice(ACTIVITY_TYPES)
            now           = datetime.now(timezone.utc)

            # Write 1: activity_log (main time-series write)
            self.session.execute(self.activity_stmt, [
                user_id, now, activity_type, product_id,
                product_name, category, {'price': str(price)}
            ])

            # Write 2: browsing_history (if view action)
            if activity_type == 'view':
                self.session.execute(self.browsing_stmt, [
                    user_id, now, product_id, product_name, category, price
                ])
                # Write 3: counter increment
                self.session.execute(self.counter_stmt, [category, product_id])

            with self.lock:
                self.success += 1

        except Exception as e:
            with self.lock:
                self.errors += 1

    def worker_thread(self, writes_per_worker: int, user_ids: list):
        """Worker thread: performs multiple writes."""
        for _ in range(writes_per_worker):
            user_id = random.choice(user_ids)
            self.simulate_single_write(user_id)

    def run(self):
        """Execute the simulation with multiple threads."""
        try:
            self.session = db.connect()
            self.prepare_statements()
        except Exception as e:
            print(f"❌ Connection failed: {e}")
            return

        # Generate random user IDs to simulate multiple users
        user_ids = [uuid.uuid4() for _ in range(100)]  # 100 virtual users

        writes_per_worker = self.num_writes // self.num_workers
        extra_writes      = self.num_writes % self.num_workers

        print(f"\n🚀 Starting simulation:")
        print(f"   Total writes : {self.num_writes:,}")
        print(f"   Worker threads: {self.num_workers}")
        print(f"   Writes/thread : {writes_per_worker:,}")
        print(f"   Keyspace      : ecommerce")
        print(f"   Consistency   : ONE (maximum write speed)")
        print()

        start_time = time.time()

        # Launch worker threads
        threads = []
        for i in range(self.num_workers):
            count = writes_per_worker + (1 if i < extra_writes else 0)
            t = threading.Thread(
                target=self.worker_thread,
                args=(count, user_ids),
                daemon=True
            )
            threads.append(t)

        for t in threads:
            t.start()

        # Progress reporting
        last_report = 0
        while any(t.is_alive() for t in threads):
            time.sleep(1)
            elapsed  = time.time() - start_time
            total    = self.success + self.errors
            rate     = total / elapsed if elapsed > 0 else 0
            progress = (total / self.num_writes) * 100

            if total != last_report:
                bar  = '█' * int(progress / 5) + '░' * (20 - int(progress / 5))
                print(f"\r  [{bar}] {progress:5.1f}%  |  "
                      f"{total:,}/{self.num_writes:,} writes  |  "
                      f"{rate:,.0f} writes/sec  |  "
                      f"Errors: {self.errors}", end='', flush=True)
                last_report = total

        for t in threads:
            t.join()

        elapsed   = time.time() - start_time
        avg_rate  = self.success / elapsed if elapsed > 0 else 0

        print(f"\n\n{'='*55}")
        print(f"  📊 SIMULATION RESULTS")
        print(f"{'='*55}")
        print(f"  Total writes attempted : {self.num_writes:,}")
        print(f"  Successful writes       : {self.success:,}")
        print(f"  Failed writes           : {self.errors:,}")
        print(f"  Total time              : {elapsed:.2f} seconds")
        print(f"  Average throughput      : {avg_rate:,.0f} writes/second")
        print(f"{'='*55}")
        print()
        print("  💡 WHY CASSANDRA IS FAST:")
        print("  • Writes go to RAM (MemTable) first → microsecond latency")
        print("  • CommitLog = sequential disk write → no random I/O")
        print("  • No row-level locking → all threads write simultaneously")
        print("  • ConsistencyLevel.ONE → only 1 node acknowledgement needed")
        print("  • Horizontal: add nodes → throughput scales linearly!")

        db.close()


def main():
    parser = argparse.ArgumentParser(
        description="Cassandra High-Write Simulation for E-Commerce Tracker"
    )
    parser.add_argument(
        '--writes',   type=int, default=5000,
        help='Total number of write operations (default: 5000)'
    )
    parser.add_argument(
        '--workers',  type=int, default=8,
        help='Number of concurrent worker threads (default: 8)'
    )
    args = parser.parse_args()

    print("=" * 55)
    print("  ⚡ Cassandra High-Write Simulation")
    print("  Distributed E-Commerce Activity Tracker")
    print("=" * 55)
    print()
    print("  This demonstrates Cassandra's core strength:")
    print("  Handling millions of writes with low latency.")
    print()
    print("  CAP Theorem: Cassandra = AP (Availability + Partition Tolerance)")
    print("  Fault Tolerance: With RF=3, survives 1-node failure at QUORUM")
    print("  Replication: Data copied to 3 nodes simultaneously on write")

    sim = WriteSimulator(args.writes, args.workers)
    sim.run()


if __name__ == '__main__':
    main()

"""
sample_data.py
--------------
Populates the Cassandra database with sample data for testing.
"""

import uuid
import sys
import os
import hashlib
from datetime import datetime, timezone, timedelta
import random

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cassandra_connection import db


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


# ─── PRODUCTS ─────────────────────────────────────────────
PRODUCTS = [
    {"name": "Samsung Galaxy S24", "category": "Electronics", "price": 79999.00, "desc": "Latest flagship smartphone"},
    {"name": "Apple MacBook Air M2", "category": "Electronics", "price": 114900.00, "desc": "Thin and powerful laptop"},
    {"name": "Sony WH-1000XM5", "category": "Electronics", "price": 29990.00, "desc": "Premium headphones"},
    {"name": "iPad Pro 12.9", "category": "Electronics", "price": 112900.00, "desc": "Professional tablet"},
    {"name": "LG 4K Smart TV 55\"", "category": "Electronics", "price": 59990.00, "desc": "4K display"},
    {"name": "Nike Air Max 270", "category": "Fashion", "price": 8995.00, "desc": "Running shoes"},
    {"name": "Levi's 511 Slim Jeans", "category": "Fashion", "price": 3999.00, "desc": "Slim-fit denim"},
    {"name": "Adidas Hoodie", "category": "Fashion", "price": 4999.00, "desc": "Streetwear hoodie"},
    {"name": "Ray-Ban Aviators", "category": "Fashion", "price": 7990.00, "desc": "Sunglasses"},
    {"name": "Fastrack Smartwatch", "category": "Fashion", "price": 2999.00, "desc": "Smartwatch"},
    {"name": "Clean Code", "category": "Books", "price": 599.00, "desc": "Coding practices"},
    {"name": "System Design Interview", "category": "Books", "price": 799.00, "desc": "System design"},
    {"name": "Pragmatic Programmer", "category": "Books", "price": 649.00, "desc": "Dev wisdom"},
    {"name": "Deep Learning", "category": "Books", "price": 1299.00, "desc": "ML book"},
    {"name": "Yonex Racket", "category": "Sports", "price": 2499.00, "desc": "Badminton"},
    {"name": "Cosco Football", "category": "Sports", "price": 899.00, "desc": "Football"},
    {"name": "Yoga Mat", "category": "Sports", "price": 799.00, "desc": "Mat"},
    {"name": "Air Purifier", "category": "Home", "price": 12999.00, "desc": "HEPA filter"},
    {"name": "Induction Cooker", "category": "Home", "price": 2199.00, "desc": "Cooker"},
    {"name": "Water Bottle", "category": "Home", "price": 399.00, "desc": "Bottle"},
]

USERS = [
    {"name": "Aarav Sharma", "email": "aarav@demo.com", "phone": "9876543210", "address": "Bangalore"},
    {"name": "Priya Mehta", "email": "priya@demo.com", "phone": "9123456789", "address": "Pune"},
    {"name": "Rohan Verma", "email": "rohan@demo.com", "phone": "9988776655", "address": "Delhi"},
    {"name": "Sneha Pillai", "email": "sneha@demo.com", "phone": "9765432109", "address": "Chennai"},
    {"name": "Vikram Singh", "email": "vikram@demo.com", "phone": "9654321098", "address": "Kolkata"},
]

PASSWORD = "Demo@1234"


def insert_products(session):
    print("\n📦 Inserting products...")
    products = []

    for p in PRODUCTS:
        pid = uuid.uuid4()
        products.append({"id": pid, **p})

        session.execute("""
            INSERT INTO products (product_id, name, category, price, description, stock)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, [pid, p["name"], p["category"], p["price"], p["desc"], random.randint(50, 500)])

        print(f"   ✓ {p['name']}")

    return products


def insert_users(session):
    print("\n👤 Inserting users...")
    users = []
    hashed_pw = hash_password(PASSWORD)

    for u in USERS:
        uid = uuid.uuid4()

        session.execute("""
            INSERT INTO users (user_id, name, email, phone, address, preferences, password, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, [uid, u["name"], u["email"], u["phone"], u["address"], {}, hashed_pw, datetime.now(timezone.utc)])

        users.append({"id": uid, **u})
        print(f"   ✓ {u['name']}")

    return users


def insert_browsing_history(session, users, products):
    print("\n🔍 Inserting browsing history...")

    for user in users:
        viewed = random.sample(products, k=random.randint(5, 10))

        for prod in viewed:
            viewed_at = datetime.now(timezone.utc)

            session.execute("""
                INSERT INTO browsing_history
                (user_id, viewed_at, product_id, product_name, category, price)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, [user["id"], viewed_at, prod["id"], prod["name"], prod["category"], prod["price"]])

            # Activity log
            session.execute("""
                INSERT INTO activity_log
                (user_id, activity_time, activity_type, product_id, product_name, category, metadata)
                VALUES (%s, %s, 'view', %s, %s, %s, %s)
            """, [user["id"], viewed_at, prod["id"], prod["name"], prod["category"], {'price': str(prod["price"])}])

        print(f"   ✓ {user['name']} — viewed {len(viewed)} items")


def insert_orders(session, users, products):
    print("\n📦 Inserting orders...")

    for user in users:
        for _ in range(2):
            order_id = uuid.uuid4()
            selected = random.sample(products, k=2)

            session.execute("""
                INSERT INTO orders (user_id, order_id, product_list, total_price, order_date, status)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, [
                user["id"],
                order_id,
                [{"name": p["name"], "price": str(p["price"])} for p in selected],
                sum(p["price"] for p in selected),
                datetime.now(timezone.utc),
                "delivered"
            ])

        print(f"   ✓ {user['name']} — orders inserted")


def main():
    print("🌱 Loading sample data...")

    session = db.connect()

    products = insert_products(session)
    users = insert_users(session)

    insert_browsing_history(session, users, products)
    insert_orders(session, users, products)

    print("\n✅ Sample data inserted successfully!")
    print("Login → aarav@demo.com / Demo@1234")

    db.close()


if __name__ == "__main__":
    main()
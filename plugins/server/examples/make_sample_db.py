"""Create examples/sample_sales.sqlite: a small demo database (customers, products, orders) to try the plugin with no
real database. Run from the plugin directory:  python examples/make_sample_db.py
"""
import random
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "sample_sales.sqlite"
REGIONS = ["North", "South", "East", "West"]
PRODUCTS = [("Laptop", "Hardware", 62000), ("Monitor", "Hardware", 14000), ("Keyboard", "Accessories", 1800),
            ("Mouse", "Accessories", 900), ("Cloud Plan", "Services", 4500), ("Support Pack", "Services", 7000)]


def main() -> None:
    OUT.unlink(missing_ok=True)
    rnd = random.Random(42)
    db = sqlite3.connect(OUT)
    db.executescript("""
        CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT, region TEXT, segment TEXT);
        CREATE TABLE products (product_id INTEGER PRIMARY KEY, name TEXT, category TEXT, unit_price REAL);
        CREATE TABLE orders (order_id INTEGER PRIMARY KEY, order_date TEXT, customer_id INTEGER REFERENCES customers,
                             product_id INTEGER REFERENCES products, quantity INTEGER, amount REAL, status TEXT);
    """)
    db.executemany("INSERT INTO customers VALUES (?,?,?,?)",
                   [(i, f"Customer {i:03d}", rnd.choice(REGIONS), rnd.choice(["Enterprise", "SMB", "Retail"]))
                    for i in range(1, 121)])
    db.executemany("INSERT INTO products VALUES (?,?,?,?)", [(i, *p) for i, p in enumerate(PRODUCTS, 1)])
    start, rows = date.today() - timedelta(days=89), []
    for n in range(1, 3001):
        pid = rnd.randint(1, len(PRODUCTS))
        qty = rnd.randint(1, 5)
        day = start + timedelta(days=rnd.randint(0, 89))
        rows.append((n, day.isoformat(), rnd.randint(1, 120), pid, qty, round(qty * PRODUCTS[pid - 1][2] *
                     rnd.uniform(0.85, 1.05), 2), rnd.choices(["Delivered", "Shipped", "Cancelled"], [80, 15, 5])[0]))
    db.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?)", rows)
    db.commit()
    db.close()
    print(f"Created {OUT}")


if __name__ == "__main__":
    main()

import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from core.database import SessionLocal
from schema.customers import Customer
from schema.orders import Order


def load_json(path):
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def seed():
    with SessionLocal() as db:
        # Stop here if data exists, so running twice never makes duplicates
        if db.query(Customer).first():
            print("Customers already exist, nothing added")
            return

        customers = {}
        for row in load_json("data/customers.json"):
            customers[row["phone"]] = Customer(**row)
        db.add_all(customers.values())
        db.flush()  # Postgres gives each customer an id here

        now = datetime.now(timezone.utc)
        orders = load_json("data/orders.json")
        for row in orders:
            db.add(Order(
                customer_id=customers[row["phone"]].customer_id,
                items=row["items"],
                amount=Decimal(row["amount"]),
                paid_status=row["paid_status"],
                ordered_at=now - timedelta(days=row["days_ago"]),
            ))

        db.commit()
        print(f"Added {len(customers)} customers and {len(orders)} orders")


if __name__ == "__main__":
    seed()

from schema.customers import Customer
from schema.orders import Order
from services.customers import clean_phone


def get_orders(db, customer_id):
    rows = (
        db.query(Order)
        .filter(Order.customer_id == customer_id)
        .order_by(Order.ordered_at.desc())
        .all()
    )
    return [
        {
            "items": row.items,
            "amount": str(row.amount),
            "paid_status": row.paid_status,
            "ordered_at": row.ordered_at.date().isoformat(),
        }
        for row in rows
    ]


def create_order(db, name, phone, items, amount, paid_status):
    phone = clean_phone(phone)  # No valid phone, no order
    customer = db.query(Customer).filter(Customer.phone == phone).first()
    if customer is None:
        customer = Customer(name=name, phone=phone)
        db.add(customer)
        db.flush()  # Gives the new customer an id

    order = Order(
        customer_id=customer.customer_id,
        items=items,
        amount=amount,
        paid_status=paid_status,
    )
    db.add(order)
    return order

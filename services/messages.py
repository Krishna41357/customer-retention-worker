from sqlalchemy import func

from schema.messages import Message
from schema.orders import Order
from services.customers import get_customer


def get_messages(db, customer_id):
    rows = (
        db.query(Message)
        .filter(Message.customer_id == customer_id)
        .order_by(Message.message_id)
        .all()
    )
    return [{"role": row.role, "content": row.content} for row in rows]


def count_unanswered(db, customer_id):
    # Messages we sent since the customer last replied or ordered
    last_reply = (
        db.query(func.max(Message.created_at))
        .filter(Message.customer_id == customer_id, Message.role == "user")
        .scalar()
    )
    last_order = (
        db.query(func.max(Order.ordered_at))
        .filter(Order.customer_id == customer_id)
        .scalar()
    )
    sent = db.query(Message).filter(
        Message.customer_id == customer_id, Message.role == "assistant"
    )
    for last_contact in (last_reply, last_order):
        if last_contact is not None:
            sent = sent.filter(Message.created_at > last_contact)
    return sent.count()


def save_reply(db, customer_id, text):
    get_customer(db, customer_id)  # Stops here if the customer doesn't exist
    db.add(Message(customer_id=customer_id, role="user", content=text))


def send_message(db, customer_id, text):
    if get_customer(db, customer_id).opted_out:
        raise ValueError("Customer has opted out")

    # Sending is simulated: saving the message counts as sending it
    db.add(Message(customer_id=customer_id, role="assistant", content=text))

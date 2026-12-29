from schema.messages import Message
from services.customers import get_customer


def get_messages(db, customer_id):
    rows = (
        db.query(Message)
        .filter(Message.customer_id == customer_id)
        .order_by(Message.message_id)
        .all()
    )
    return [{"role": row.role, "content": row.content} for row in rows]


def save_reply(db, customer_id, text):
    get_customer(db, customer_id)  # Stops here if the customer doesn't exist
    db.add(Message(customer_id=customer_id, role="user", content=text))


def send_message(db, customer_id, text):
    if get_customer(db, customer_id).opted_out:
        raise ValueError("Customer has opted out")

    # Sending is simulated: saving the message counts as sending it
    db.add(Message(customer_id=customer_id, role="assistant", content=text))

import random

from core.database import SessionLocal
from guardrails.system import SHOP_GUIDE
from services.activities import get_last_activity_id
from services.customers import get_customer
from services.messages import get_messages
from services.orders import get_orders
from tools.message_user import message_user

SHOP_NAME = SHOP_GUIDE.splitlines()[0].lstrip("# ")  # The guide's title

MESSAGES = [
    "Namaste {name} ji, {shop} se. Bahut dino se aap aaye nahi, sab sahi hai na?",
    "Hello {name} ji, {shop} se bol rahe hain. Kaafi din ho gaye aapse mile. Sab theek hai na? Kuch chahiye ho to bataiye.",
    "Namaste {name} ji! {shop} mein aapki kami mehsoos ho rahi hai. Pichhli baar koi dikkat hui thi kya?",
    "Hello {name} ji, {shop} se. Aapke liye dukaan mein khoob saamaan aur offers hain. Jaldi aaiye, kab aa rahe hain?",
    "Namaste {name} ji, {shop} se. Aap kaafi dino se aaye nahi. 3 km tak home delivery free hai, kuch bhijwa dein?",
]


def is_first_contact(db, customer_id):
    """True if there is nothing for the AI to understand: no chat, no past decisions, no debt."""
    return (
        not get_messages(db, customer_id)
        and get_last_activity_id(db, customer_id) == 0
        and all(order["paid_status"] == "paid" for order in get_orders(db, customer_id))
    )


def send_first_message(customer_id):
    """Send one ready-made message with the customer's name. Uses no AI."""
    with SessionLocal() as db:
        name = get_customer(db, customer_id).name
    text = random.choice(MESSAGES).format(name=name, shop=SHOP_NAME)
    why = "First contact, so a ready-made check-in was sent without AI"
    message_user(customer_id, text, "check_in", "gone_quiet", why, ready_made=True)


def send_acknowledgement(customer_id):
    """Tell the customer their message reached the owner. Uses no AI."""
    with SessionLocal() as db:
        name = get_customer(db, customer_id).name
    text = f"Dhanyavaad {name} ji, aapka message mil gaya. Humne ise dukaan ke owner tak pahuncha diya hai."
    why = "Told the customer that the owner has their message"
    message_user(customer_id, text, None, "owner_case", why, ready_made=True)

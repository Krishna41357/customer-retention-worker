from core.database import SessionLocal
from guardrails.earned_trust import can_send_alone
from guardrails.message_text import check_text
from guardrails.output import CheckFailed, check_output
from services.activities import save_activity
from services.customers import get_customer
from services.messages import send_message

# Offers the owner allows: code -> percent off
OFFERS = {"WELCOME5": 5, "WELCOME10": 10}


def add_offer(text, offer_code):
    # The code writes the discount line. It needs no translation, so it fits any language
    return f"{text}\n{offer_code} → {OFFERS[offer_code]}% OFF"


def offer_discount(customer_id, text, offer_code, scenario, why):
    """Prepare a discount message. The owner approves it, unless the agent has earned trust."""
    if offer_code not in OFFERS:
        raise ValueError("Offer is not allowed")

    percent = OFFERS[offer_code]
    draft = add_offer(text, offer_code)
    check_text(draft, offer_code, percent)

    with SessionLocal() as db:
        if get_customer(db, customer_id).opted_out:
            raise ValueError("Customer has opted out")
        send_now = can_send_alone(db, offer_code)

    if send_now:
        try:
            # The owner won't read this one, so the AI check must
            check_output(text, why, f"{percent}% off with code {offer_code}, added by the shop")
        except (ValueError, CheckFailed):
            send_now = False  # Any doubt goes to the owner

    with SessionLocal() as db:
        if send_now:
            send_message(db, customer_id, draft)
        status = "sent" if send_now else "waiting_for_approval"
        save_activity(db, customer_id, "offer_discount", scenario, why, status, draft, offer_code)
        db.commit()

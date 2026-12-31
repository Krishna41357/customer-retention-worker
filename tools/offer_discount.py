from core.database import SessionLocal
from guardrails.message_text import check_text
from services.activities import save_activity
from services.customers import get_customer

# Offers the owner allows: code -> percent off
OFFERS = {"WELCOME5": 5, "WELCOME10": 10}


def offer_discount(customer_id, text, offer_code, scenario, why):
    """Prepare a discount message for the owner to approve. Sends nothing."""
    if offer_code not in OFFERS:
        raise ValueError("Offer is not allowed")

    # The code writes the discount line. It needs no translation, so it fits any language
    percent = OFFERS[offer_code]
    draft = f"{text}\n{offer_code} → {percent}% OFF"
    check_text(draft, offer_code, percent)

    with SessionLocal() as db:
        if get_customer(db, customer_id).opted_out:
            raise ValueError("Customer has opted out")
        save_activity(db, customer_id, "offer_discount", scenario, why, "waiting_for_approval", draft)
        db.commit()

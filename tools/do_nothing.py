from core.database import SessionLocal
from services.activities import save_activity
from services.customers import get_customer


def do_nothing(customer_id, scenario, why):
    """Leave the customer alone for now and record why."""
    with SessionLocal() as db:
        get_customer(db, customer_id)  # Stops here if the customer doesn't exist
        save_activity(db, customer_id, "do_nothing", scenario, why, "skipped")
        db.commit()

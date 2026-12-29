import string

# The only reasons worth the owner's time. "I didn't understand" is not one of them
REASONS = ["complaint", "conflicting_info", "owes_money", "wants_owner"]

# Words that show no problem on their own
FILLER = {"ok", "okay", "k", "yes", "no", "hmm", "hm", "hi", "hello", "thanks",
          "haan", "nahi", "accha", "acha", "theek", "thik", "hai"}

NO_PUNCTUATION = str.maketrans({mark: " " for mark in string.punctuation + "’‘“”।"})


def get_words(text):
    return text.lower().translate(NO_PUNCTUATION).split()


def check_escalation(reason, quote, messages, orders):
    """Raises ValueError unless the database backs up the reason."""
    if reason not in REASONS:
        raise ValueError("Not a reason to ask the owner. If the reply is unclear, ask the customer")

    if reason == "owes_money":
        if not any(order["paid_status"] == "credit" for order in orders):
            raise ValueError("Customer has no unpaid order")
        return

    # Other reasons need the customer's own words, so the AI can't invent a problem
    words = get_words(quote)
    if all(word in FILLER for word in words):  # Also true for an empty quote
        raise ValueError("Quote shows no problem. Ask the customer for details")

    # The spaces make sure only whole words match, so "rude" is not found in "crude"
    quote_text = f" {' '.join(words)} "
    replies = [f" {' '.join(get_words(m['content']))} " for m in messages if m["role"] == "user"]
    if not any(quote_text in reply for reply in replies):
        raise ValueError("Customer never said this")

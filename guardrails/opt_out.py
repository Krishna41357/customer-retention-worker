import re

from guardrails.escalation import get_words

# "stop messaging me", "don't send me messages", "I don't want any more texts"
STOP = re.compile(
    r"\b(stop|dont|don t|do not|no more|never)"
    r"( (want|any|more|ever|please|me|the|these|your|all|to|send|sending))*"
    r" (messages?|messaging|msgs?|sms|texts?|texting|contact|contacting|calls?|calling|disturb|bother)\b"
)
STOP_PHRASES = ["unsubscribe", "leave me alone", "message mat", "msg mat", "mat bhejo", "मैसेज मत", "मत भेजो"]

MOVED = re.compile(r"\b(moved|moving|shifted|shifting|relocated|relocating|left the city|left town)\b")
# Going to a competitor is a customer to win back, not one to lose
OTHER_SHOP = re.compile(r"\b(another|other|different|new) (shop|store)\b")


def asked_to_stop(text):
    if "don t stop" in text or "do not stop" in text or "dont stop" in text:
        return False
    return text in ("stop", "please stop", "stop please") or bool(STOP.search(text)) \
        or any(phrase in text for phrase in STOP_PHRASES)


def moved_away(text):
    return bool(MOVED.search(text)) and not OTHER_SHOP.search(text)


CHECKS = {"asked_to_stop": asked_to_stop, "moved_away": moved_away}


def check_opt_out(reason, messages):
    """Raises ValueError unless the customer's latest reply clearly says so."""
    if reason not in CHECKS:
        raise ValueError("Not a reason to opt out")

    # Only replies since our last message count, so old words are not reused
    for message in reversed(messages):
        if message["role"] != "user":
            break
        if CHECKS[reason](" ".join(get_words(message["content"]))):
            return
    raise ValueError("Customer did not clearly say this")

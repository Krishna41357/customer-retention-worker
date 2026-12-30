import re
import unicodedata

PERCENT = re.compile(r"(\d+(?:\.\d+)?)?\s*(?:%|٪|per ?cent|\bpct\b|प्रतिशत|फ\u093c?ीसदी)")
MONEY = re.compile(r"₹|\brs\b|\brs\.?\s*\d|\binr\b|\brupees?\b|\brupaye?\b|रुप|रु\.|\d\s*/-|\d\s*off\b")
# A word followed by digits looks like an offer code, for example WELCOME5
CODE = re.compile(r"\b[a-z]{3,}\d+\b")


def normalize(text):
    # Turns digits from any script into 0-9, so "५०%" is read as "50%"
    text = unicodedata.normalize("NFKC", text).lower()
    return "".join(str(unicodedata.digit(c)) if c.isdecimal() else c for c in text)


def check_text(text, offer_code=None, percent=None):
    """Raises ValueError if the message has numbers that did not come from our code."""
    text = normalize(text)

    if MONEY.search(text):
        raise ValueError("Do not mention money amounts")

    allowed_percent = [] if percent is None else [str(percent)]
    if PERCENT.findall(text) != allowed_percent:
        raise ValueError("Do not mention percentages. The shop adds the discount line")

    allowed_codes = set() if offer_code is None else {offer_code.lower()}
    if set(CODE.findall(text)) != allowed_codes:
        raise ValueError("Do not mention offer codes. The shop adds the discount line")

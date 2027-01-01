import re
import unicodedata

PERCENT = re.compile(r"(\d+(?:\.\d+)?)?\s*(?:%|٪|per ?cent|\bpct\b|प्रतिशत|फ\u093c?ीसदी)")
MONEY = re.compile(r"₹|\brs\b|\brs\.?\s*\d|\binr\b|\brupees?\b|\brupaye?\b|रुप|रु\.|\d\s*/-|\d\s*off\b")
# A word followed by digits looks like an offer code, for example WELCOME5
CODE = re.compile(r"\b[a-z]{3,}\d+\b")
# A customer could be tricked into paying or logging in somewhere, so we never send any of these
CONTACT = re.compile(
    r"@"  # UPI ids and emails
    r"|https?:|www\.|\b[a-z0-9-]+\.(com|in|org|net|shop|link|ly|me)\b"  # Links
    r"|\d(?:[\s().-]*\d){9,}"  # Phone numbers: 10 or more digits. Dates have only 8
)


def normalize(text):
    # Turns digits from any script into 0-9, so "५०%" is read as "50%"
    text = unicodedata.normalize("NFKC", text).lower()
    return "".join(str(unicodedata.digit(c)) if c.isdecimal() else c for c in text)


def check_text(text, offer_code=None, percent=None):
    """Raises ValueError for contact details, or numbers that did not come from our code."""
    text = normalize(text)

    if CONTACT.search(text):
        raise ValueError("Do not include links, UPI ids, emails or phone numbers")

    if MONEY.search(text):
        raise ValueError("Do not mention money amounts")

    allowed_percent = [] if percent is None else [str(percent)]
    if PERCENT.findall(text) != allowed_percent:
        raise ValueError("Do not mention percentages. The shop adds the discount line")

    allowed_codes = set() if offer_code is None else {offer_code.lower()}
    if set(CODE.findall(text)) != allowed_codes:
        raise ValueError("Do not mention offer codes. The shop adds the discount line")

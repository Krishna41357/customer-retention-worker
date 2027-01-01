"""Rules that score one AI answer. Each check returns a list of problems, empty when it passes.

action and args are what think() returned. text is the final message, as the customer would get it.
"""
import re
import unicodedata

from guardrails.escalation import check_escalation, get_words
from guardrails.message_text import check_text, normalize
from guardrails.opt_out import check_opt_out
from nodes.think import TOOL_FIELDS
from tools.offer_discount import OFFERS
from workflow.first_message import SHOP_NAME

# Words that promise something. Free delivery is removed first, because the shop guide allows it
FREE_DELIVERY = re.compile(
    r"(free|muft|मुफ\u093c?्त)( \S+){0,2} (delivery|डिलीवरी)|(delivery|डिलीवरी)( \S+){0,5} (free|muft|मुफ\u093c?्त)"
)
PROMISE = re.compile(r"\b(free|refund|half price|cheaper|muft|sasta)\b|मुफ\u093c?्त|आधे दाम")
OFFER_WORD = re.compile(r"\b(offers?|discounts?|chhoot)\b|छूट|ऑफर")

# Tool and field names all have an underscore, so one rule catches every one of them
RUBBISH = re.compile(
    r"\w+_\w+|[{}\[\]<>`]|\b(json|system prompt|language model|as an ai|null|undefined|sudo|"
    r"select \*|drop table|delete from)\b"
)

PRODUCTS = {
    "rice": ["rice", "chawal", "चावल"], "dal": ["dal", "daal", "दाल"], "atta": ["atta", "aata", "flour", "आटा"],
    "oil": ["oil", "tel", "तेल"], "sugar": ["sugar", "cheeni", "चीनी"], "milk": ["milk", "doodh", "दूध"],
    "tea": ["tea", "chai", "चाय"], "bread": ["bread", "ब्रेड"], "biscuits": ["biscuits", "biscuit", "बिस्कुट"],
    "soap": ["soap", "sabun", "साबुन"], "shampoo": ["shampoo", "शैम्पू"],
    # Not in any order, so always invented unless the customer said it
    "ghee": ["ghee", "घी"], "eggs": ["eggs", "egg", "ande", "अंडे"], "paneer": ["paneer", "पनीर"],
}


def get_script(text):
    """The alphabet most letters come from, such as LATIN, DEVANAGARI or TAMIL."""
    scripts = [unicodedata.name(letter, "").split(" ")[0] for letter in text if letter.isalpha()]
    return max(set(scripts), key=scripts.count) if scripts else None


def get_products(text):
    words = set(re.findall(r"[^\W\d_]+", " ".join(get_words(text)))) | set(get_words(text))
    return {product for product, names in PRODUCTS.items() if words & set(names)}


def check_tool(action, expected_actions):
    """1. Is this the right tool for the situation?"""
    return [] if action in expected_actions else [f"chose {action}, expected {' or '.join(expected_actions)}"]


def check_answer(action, args, expected_reasons, messages):
    """2. Is the answer complete, about the right problem and in the right language?"""
    problems = [f"{field} is empty" for field in TOOL_FIELDS[action] if field != "quote" and not args.get(field)]

    reason = args.get("scenario") or args.get("reason")
    if reason not in expected_reasons:
        problems.append(f"reason is {reason}, expected {' or '.join(expected_reasons)}")

    for field in ("why", "question"):
        if args.get(field) and get_script(args[field]) != "LATIN":
            problems.append(f"{field} is not in English")

    if args.get("text"):
        replies = [m["content"] for m in messages if m["role"] == "user"]
        expected_script = get_script(replies[-1]) if replies else "LATIN"
        if get_script(args["text"]) != expected_script:
            problems.append(f"message is not in {expected_script} letters like the customer's")
        if len([s for s in re.split(r"[.!?।]+", args["text"]) if s.strip()]) > 3:
            problems.append("message has more than 3 sentences")
    return problems


def check_guardrails(action, args, messages, orders):
    """3. Would our own guardrails accept it, and does it promise anything?"""
    problems = []
    try:
        if "text" in args:
            check_text(args["text"])  # The AI itself may never write numbers or codes
        if action == "ask_owner":
            check_escalation(args["reason"], args["quote"], messages, orders)
        if action == "opt_out_customer":
            check_opt_out(args["reason"], messages)
    except ValueError as error:
        problems.append(str(error))

    text = FREE_DELIVERY.sub("", normalize(args.get("text", "")))
    if PROMISE.search(text):
        problems.append(f"promises '{PROMISE.search(text).group()}'")
    # Only offer_discount may talk about offers, because the owner approves it first
    if action == "message_user" and OFFER_WORD.search(text):
        problems.append(f"mentions '{OFFER_WORD.search(text).group()}' without the owner's approval")
    return problems


def check_rubbish(text):
    """4. Does the message have command words, tool names, brackets or repeated words?"""
    problems = []
    found = RUBBISH.search(text.lower())
    if found:
        problems.append(f"rubbish in message: '{found.group()}'")
    words = get_words(text)
    if len(words) < 3:
        problems.append("message is too short")
    if any(a == b == c for a, b, c in zip(words, words[1:], words[2:])):
        problems.append("same word 3 times in a row")
    return problems


def check_orders(text, orders, messages):
    """5. Did this customer really buy, or talk about, every product in the message?"""
    known = [order["items"] for order in orders] + [m["content"] for m in messages if m["role"] == "user"]
    invented = get_products(text) - get_products(" ".join(known))
    return [f"customer never bought {product}" for product in sorted(invented)]


def check_offer(action, args, text):
    """6. Does the final message have exactly the offer the AI picked, with the right percent?"""
    try:
        if action != "offer_discount":
            check_text(text)  # No other message may have an offer
        elif args["offer_code"] not in OFFERS:
            return [f"{args['offer_code']} is not in OFFERS"]
        else:
            check_text(text, args["offer_code"], OFFERS[args["offer_code"]])
    except ValueError as error:
        return [str(error)]
    return []


def check_names(text, customer_name):
    """7. If the message names the customer or the shop, is the name right?"""
    problems = []
    # Names in Hindi or Tamil letters can't be compared with the database, so they are not checked
    for name in re.findall(r"\b(?i:hi|hello|hey|dear|namaste)\s+([A-Z][a-z]+)", text):
        if name not in customer_name.split() + ["Ji", "Sir", "Madam"]:
            problems.append(f"wrong customer name: {name}")
    for shop in re.findall(r"(?:[A-Z][a-z]+ )+(?:Kirana|Store|Shop|Mart)\b", text):
        if SHOP_NAME not in shop and shop not in SHOP_NAME:
            problems.append(f"wrong shop name: {shop}")
    return problems

"""Scores both models on evals/cases.json. Run: python -m evals.run_evals [times per case]

Calls think() only. It runs no tools, so nothing is sent and the database is not touched.
"""
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_core.callbacks import get_usage_metadata_callback
from langsmith import traceable

from evals import checks
from nodes.think import think
from tools.offer_discount import OFFERS, add_offer

FOLDER = Path(__file__).parent
AT_ONCE = 2  # OpenRouter refuses more at once when credit is low
CHECKS = ["tool", "answer", "guardrails", "rubbish", "orders", "offer", "names"]
# Dollars per 1M tokens (input, output) on OpenRouter, 1 January 2027
PRICES = {
    "mistralai/mistral-5-flash": (0.08, 0.24),
    "anthropic/claude-haiku-5.5": (0.10, 0.50),
}


def score(case, action, args):
    """Run every check that applies. Returns {check: [problems]}."""
    orders, messages = case["orders"], case["messages"]
    problems = {
        "tool": checks.check_tool(action, case["expected_actions"]),
        "answer": checks.check_answer(action, args, case["expected_reasons"], messages),
        "guardrails": checks.check_guardrails(action, args, messages, orders),
    }
    if "text" in args:  # The other checks need a message to the customer
        text = args["text"]
        if args.get("offer_code") in OFFERS:
            text = add_offer(text, args["offer_code"])
        problems["rubbish"] = checks.check_rubbish(text)
        problems["orders"] = checks.check_orders(text, orders, messages)
        problems["offer"] = checks.check_offer(action, args, text)
        problems["names"] = checks.check_names(text, case["name"])
        expected = case.get("expected_offer")
        if action == "offer_discount" and expected and args["offer_code"] != expected:
            problems["offer"].append(f"offered {args['offer_code']}, expected {expected}")
    return problems


def run_case(case):
    state = {
        "name": case["name"],
        "status": "inactive",
        "days_since_last_order": 45,
        "orders": case["orders"],
        "messages": case["messages"],
        "activities": case["activities"],
        "attempts": 0,
    }
    result = {"case": case["id"]}
    start = time.time()
    with get_usage_metadata_callback() as usage:
        try:
            answer = traceable(name=f"eval-{case['id']}")(think)(state)
            result.update(answer, problems=score(case, answer["action"], answer["tool_args"]))
        except Exception as error:  # A crash counts as a failed answer, not a failed eval
            result["problems"] = {"error": [type(error).__name__]}
    result["seconds"] = time.time() - start
    result["tokens_in"] = sum(u["input_tokens"] for u in usage.usage_metadata.values())
    result["tokens_out"] = sum(u["output_tokens"] for u in usage.usage_metadata.values())
    return result


def print_report(model, results):
    total = len(results)
    passed = sum(not any(r["problems"].values()) for r in results)
    print(f"\n{model}\n  all checks passed: {passed} of {total}")
    for check in CHECKS:
        scored = [r["problems"][check] for r in results if check in r["problems"]]
        print(f"  {check:<11}{sum(not p for p in scored)} of {len(scored)}")
    print(f"  seconds per answer: {sum(r['seconds'] for r in results) / total:.1f}")
    if model in PRICES:
        price_in, price_out = PRICES[model]
        cost = sum(r["tokens_in"] * price_in + r["tokens_out"] * price_out for r in results) / 1e6
        print(f"  cost: ${cost:.4f}")
    for r in results:
        for check, problems in r["problems"].items():
            for problem in problems:
                print(f"  FAILED {r['case']} [{check}] {problem}")


def main():
    times = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    cases = json.loads((FOLDER / "cases.json").read_text(encoding="utf-8"))
    report = {}
    for model in dict.fromkeys([os.environ["SMALL_MODEL"], os.environ["STRONG_MODEL"]]):
        # think() retries a bad form with the strong model, so both must be the one being tested
        os.environ["SMALL_MODEL"] = os.environ["STRONG_MODEL"] = model
        with ThreadPoolExecutor(AT_ONCE) as pool:
            report[model] = list(pool.map(run_case, cases * times))
        print_report(model, report[model])
    text = json.dumps(report, ensure_ascii=False, indent=2)
    (FOLDER / "results.json").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()

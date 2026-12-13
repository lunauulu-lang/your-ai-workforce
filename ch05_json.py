"""Chapter 5: get a reply as data, and check it before you use it."""

from workforce.agent import ask_json
from workforce.llm import ChatModel

email = """Hi, I ordered two Birch Smoke candles last week (order 5521).
One jar arrived cracked. Can you send a new one? - Priya"""

rules = "You sort customer emails for a candle shop."
data, problems = ask_json(
    ChatModel(),
    rules,
    "Email:\n" + email,
    required={
        "category": str,
        "order_number": str,
        "needs_human": bool,
        "summary": str,
    },
)
if problems:
    print("Not usable:", problems)
else:
    print("Category:     ", data["category"])
    print("Order number: ", data["order_number"])
    print("Needs a human:", data["needs_human"])
    print("Summary:      ", data["summary"])

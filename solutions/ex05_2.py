"""Exercise 5.2: check values, not just types."""
from workforce.agent import ask_json
from workforce.llm import ChatModel

CATEGORIES = {"shipping", "returns", "damaged", "product", "other"}
email = "Hi, my candle smells weak. What should I do? - Sam"

rules = (
    "You sort customer emails for a candle shop. category must be one "
    "of: " + ", ".join(sorted(CATEGORIES)) + ". Use an empty string "
    "for order_number if the email has no order number."
)
data, problems = ask_json(
    ChatModel(),
    rules,
    "Email:\n" + email,
    required={"category": str, "order_number": str, "needs_human": bool},
)
if data:
    number = data["order_number"]
    if number and not (number.isdigit() and 4 <= len(number) <= 6):
        problems.append("order_number must be empty or 4-6 digits")
    if data["category"] not in CATEGORIES:
        problems.append("category is not on the list")
print("Problems:", problems or "none")
print("Data:", data)

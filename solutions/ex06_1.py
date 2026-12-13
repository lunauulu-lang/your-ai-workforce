"""Exercise 6.1: add your own tool."""
from workforce.agent import Agent, Limits
from workforce.shop import support_toolbox
from workforce.tools import tool


@tool()
def shipping_cost(order_total: float) -> str:
    """Standard shipping cost for an order total in US dollars."""
    return "free" if order_total >= 60 else "$6.50"


box = support_toolbox()
box.tools[shipping_cost.name] = shipping_cost
agent = Agent(
    "desk",
    "You help Maple & Moss customers. Use the tools. Never guess.",
    box,
    limits=Limits(max_steps=4),
)
result = agent.run("What would shipping cost on a $45 order?")
used = [c["name"] for s in result.steps for c in s.get("tool_calls", [])]
print("Tools used:", used)
print("Answer:", result.answer)

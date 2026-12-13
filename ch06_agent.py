"""Chapter 6: an agent that decides which shop tool to use, inside firm
limits."""

import json
import sys

from workforce.agent import Agent, Limits
from workforce.shop import support_toolbox

question = (
    " ".join(sys.argv[1:])
    or "How much is the Birch Smoke candle, MM-101?"
)
agent = Agent(
    name="desk",
    instructions=(
        "You help customers of Maple & Moss, a candle shop. "
        "Use the tools to look things up. "
        "Never invent prices or policies. "
        "If the tools do not have the answer, "
        "say you will pass it to a person."
    ),
    toolbox=support_toolbox(),
    limits=Limits(max_steps=5, max_tool_calls=4, max_seconds=180),
)
result = agent.run(question)
print("Status:", result.status, "-", result.reason)
print("Answer:", result.answer)
print("\nReceipt:")
print(json.dumps(result.receipt()["steps"], indent=2))

"""Chapter 9: load skills from folders and let the agent pull in only the
one it needs."""

from workforce import skills
from workforce.agent import Agent, Limits
from workforce.shop import search_policies
from workforce.tools import Toolbox, tool

library = skills.load_all("skills")
for name, skill in library.items():
    problems = skills.validate(skill.folder)
    print(f"{name}: {'valid' if not problems else problems}")


@tool()
def use_skill(name: str) -> str:
    """Load the full instructions of a skill by name."""
    skill = library.get(name)
    return skill.body if skill else f"No skill named {name}"


agent = Agent(
    "desk",
    "You help Maple & Moss customers.\n" + skills.catalog(library),
    Toolbox([use_skill, search_policies]),
    limits=Limits(max_steps=5),
)
result = agent.run("A customer asks: do you ship to Canada?")
print("\nStatus:", result.status, result.reason)
print(
    "Tools used:",
    [c["name"] for s in result.steps for c in s.get("tool_calls", [])],
)
print("Answer:", result.answer)

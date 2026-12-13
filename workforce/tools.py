"""Tools: ordinary Python functions that an agent is allowed to ask for.

The model never runs code itself. It can only *ask* for a tool by name.
Your program decides whether the request is allowed and then runs it.
"""

from __future__ import annotations

import inspect
import json
from dataclasses import dataclass
from typing import Callable, get_type_hints

READ = "read"  # looks at information, changes nothing
WRITE = "write"  # changes something inside your own workspace
EXTERNAL = "external"  # affects the outside world: needs a human approval

_TYPES = {
    str: "string",
    int: "integer",
    float: "number",
    bool: "boolean",
    list: "array",
    dict: "object",
}


@dataclass
class Tool:
    name: str
    description: str
    function: Callable
    parameters: dict
    risk: str = READ

    def spec(self) -> dict:
        """The tool description in the format chat APIs expect."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


def tool(risk: str = READ):
    """Decorator that turns a typed, documented function into a Tool."""

    def wrap(function: Callable) -> Tool:
        hints = get_type_hints(function)
        signature = inspect.signature(function)
        properties, required = {}, []
        for name, parameter in signature.parameters.items():
            kind = _TYPES.get(hints.get(name, str), "string")
            properties[name] = {"type": kind}
            if parameter.default is inspect.Parameter.empty:
                required.append(name)
        doc = inspect.getdoc(function) or function.__name__
        return Tool(
            name=function.__name__,
            description=" ".join(doc.strip().split("\n\n")[0].split()),
            function=function,
            risk=risk,
            parameters={
                "type": "object",
                "properties": properties,
                "required": required,
            },
        )

    return wrap


class Toolbox:
    """The tools one agent may use, plus the rules for using them."""

    def __init__(
        self,
        tools: list[Tool] | None = None,
        allow_external: bool = False,
    ):
        self.tools = {t.name: t for t in (tools or [])}
        self.allow_external = allow_external

    def specs(self) -> list[dict]:
        return [t.spec() for t in self.tools.values()]

    def run(self, name: str, arguments: dict) -> dict:
        """Run one requested tool; always return a small, typed result."""
        chosen = self.tools.get(name)
        if chosen is None:
            return {
                "status": "DENIED",
                "reason": f"'{name}' is not on this agent's tool list",
            }
        if chosen.risk == EXTERNAL and not self.allow_external:
            return {
                "status": "NEEDS_APPROVAL",
                "reason": f"'{name}' affects the outside world; "
                "a person must approve it",
            }
        expected = set(chosen.parameters["properties"])
        unknown = set(arguments) - expected
        missing = [
            p for p in chosen.parameters["required"] if p not in arguments
        ]
        if unknown or missing:
            return {
                "status": "INVALID_INPUT",
                "reason": f"unknown={sorted(unknown)} missing={missing}",
            }
        for key, value in arguments.items():
            kind = chosen.parameters["properties"][key]["type"]
            if kind == "string" and not isinstance(value, str):
                return {
                    "status": "INVALID_INPUT",
                    "reason": f"{key} must be text",
                }
            if kind == "integer" and (
                not isinstance(value, int) or isinstance(value, bool)
            ):
                return {
                    "status": "INVALID_INPUT",
                    "reason": f"{key} must be a whole number",
                }
        try:
            result = chosen.function(**arguments)
        except (
            Exception
        ) as exc:  # a tool failure must not crash the agent
            return {
                "status": "TOOL_ERROR",
                "reason": f"{type(exc).__name__}: {exc}"[:300],
            }
        return {"status": "OK", "result": result}


def to_text(result: dict, limit: int = 4000) -> str:
    """Tool results go back to the model as text. Keep them short."""
    text = json.dumps(result, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + '..."(cut)"'

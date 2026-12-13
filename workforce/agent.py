"""The agent loop: ask the model, run the tools it asks for, repeat, stop.

1. Send the conversation and the tool list to the model.
2. If the model asks for tools, run them (only if allowed) and add the
results.
3. If the model answers in plain text, that is the final answer.
4. Stop early when a limit is reached. A stop is a normal, recorded
outcome.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field

from .llm import ChatModel, ModelError
from .tools import Toolbox, to_text


@dataclass
class Limits:
    max_steps: int = 6  # model calls per job
    max_tool_calls: int = 8  # tool runs per job
    max_seconds: float = 300.0  # wall-clock budget per job
    max_tokens: int = 40_000  # prompt + completion tokens per job


@dataclass
class Result:
    status: str  # DONE, STOPPED or FAILED
    answer: str = ""
    reason: str = ""
    steps: list[dict] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    seconds: float = 0.0

    def receipt(self) -> dict:
        """A record you can save, compare and show to someone else."""
        return {
            "status": self.status,
            "reason": self.reason,
            "answer": self.answer,
            "steps": self.steps,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "seconds": round(self.seconds, 2),
        }


class Agent:
    def __init__(
        self,
        name: str,
        instructions: str,
        toolbox: Toolbox | None = None,
        model: ChatModel | None = None,
        limits: Limits | None = None,
    ):
        self.name = name
        self.instructions = instructions
        self.toolbox = toolbox or Toolbox()
        self.model = model or ChatModel()
        self.limits = limits or Limits()

    def run(self, task: str, history: list[dict] | None = None) -> Result:
        messages = [{"role": "system", "content": self.instructions}]
        messages += history or []
        messages.append({"role": "user", "content": task})
        result = Result(status="STOPPED", reason="STEP_LIMIT")
        started = time.monotonic()
        tool_runs = 0
        for step in range(1, self.limits.max_steps + 1):
            if time.monotonic() - started > self.limits.max_seconds:
                result.reason = "TIME_LIMIT"
                break
            if (
                result.prompt_tokens + result.completion_tokens
                > self.limits.max_tokens
            ):
                result.reason = "TOKEN_LIMIT"
                break
            try:
                reply = self.model.chat(
                    messages, tools=self.toolbox.specs() or None
                )
            except ModelError as exc:
                result.status, result.reason = (
                    "FAILED",
                    f"MODEL_UNAVAILABLE: {exc}",
                )
                break
            result.prompt_tokens += reply.prompt_tokens
            result.completion_tokens += reply.completion_tokens
            record = {"step": step, "seconds": reply.seconds}
            if not reply.tool_calls:
                record["answer"] = reply.text
                result.steps.append(record)
                result.status, result.reason, result.answer = (
                    "DONE",
                    "ANSWERED",
                    reply.text,
                )
                break
            messages.append(reply.as_message())
            record["tool_calls"] = []
            for call in reply.tool_calls:
                tool_runs += 1
                if tool_runs > self.limits.max_tool_calls:
                    outcome = {
                        "status": "DENIED",
                        "reason": "tool-call limit reached",
                    }
                else:
                    outcome = self.toolbox.run(call.name, call.arguments)
                record["tool_calls"].append(
                    {
                        "name": call.name,
                        "arguments": call.arguments,
                        "status": outcome["status"],
                    }
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "name": call.name,
                        "content": to_text(outcome),
                    }
                )
            result.steps.append(record)
            if tool_runs > self.limits.max_tool_calls:
                result.reason = "TOOL_LIMIT"
                break
        result.seconds = time.monotonic() - started
        return result


def ask_json(
    model: ChatModel,
    instructions: str,
    task: str,
    required: dict,
    retries: int = 1,
) -> tuple[dict | None, list[str]]:
    """Ask for a JSON object with the given fields; check it before use.

    `required` maps each field to a Python type, e.g. {"answer": str}.
    Returns (data, problems). Use data only when problems is empty.
    """
    schema_text = json.dumps({k: v.__name__ for k, v in required.items()})
    messages = [
        {
            "role": "system",
            "content": instructions
            + "\nReply with one JSON object only, "
            + f"with these fields: {schema_text}",
        },
        {"role": "user", "content": task},
    ]
    problems: list[str] = []
    for _ in range(retries + 1):
        reply = model.chat(messages, json_mode=True)
        problems = []
        try:
            data = json.loads(reply.text)
        except json.JSONDecodeError:
            data, problems = None, ["reply was not valid JSON"]
        if isinstance(data, dict):
            for key, kind in required.items():
                if key not in data:
                    problems.append(f"missing field '{key}'")
                elif not isinstance(data[key], kind):
                    problems.append(
                        f"field '{key}' should be {kind.__name__}"
                    )
        elif not problems:  # valid JSON, but null, a list, a number...
            problems.append("reply was JSON but not an object")
        if not problems:
            return data, []
        messages += [
            {"role": "assistant", "content": reply.text},
            {
                "role": "user",
                "content": "Fix these problems and reply again "
                f"with JSON only: {problems}",
            },
        ]
    return None, problems

"""Talk to a language model through an OpenAI-compatible chat API.

The same few lines work with three kinds of "brain":

* Ollama on your own computer (free):   base_url =
http://localhost:11434/v1
* A paid cloud provider that speaks the same format (for example OpenAI)
* The offline rehearsal server in this package (no AI at all, for
practice)

Only the Python standard library is used, so there is nothing extra to
install.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .config import Settings


class ModelError(RuntimeError):
    """Raised when the model server cannot be reached or answers badly."""


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class Reply:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    seconds: float = 0.0
    raw: dict = field(default_factory=dict)

    def as_message(self) -> dict:
        """The assistant message to put back into the conversation
        history."""
        message: dict = {
            "role": "assistant",
            "content": self.text or "",
        }
        if self.tool_calls:
            message["tool_calls"] = [
                {
                    "id": c.id,
                    "type": "function",
                    "function": {
                        "name": c.name,
                        "arguments": json.dumps(c.arguments),
                    },
                }
                for c in self.tool_calls
            ]
        return message


def _parse_arguments(raw) -> dict:
    """Models send arguments as a JSON string (OpenAI style) or as an
    object."""
    if isinstance(raw, dict):
        return raw
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return {"_unreadable_arguments": str(raw)[:500]}
    return value if isinstance(value, dict) else {"_value": value}


class ChatModel:
    """A small client for POST {base_url}/chat/completions."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings.from_env()
        self.tokens_used = (
            0  # running total, used by the exam in evals.py
        )

    def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        json_mode: bool = False,
        temperature: float | None = None,
    ) -> Reply:
        s = self.settings
        body: dict = {
            "model": s.model,
            "messages": messages,
            "temperature": (
                s.temperature if temperature is None else temperature
            ),
            "stream": False,
        }
        if tools:
            body["tools"] = tools
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        if s.reasoning:
            body["reasoning_effort"] = s.reasoning
        data = json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            s.base_url.rstrip("/") + "/chat/completions",
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {s.api_key}",
            },
        )
        started = time.monotonic()
        try:
            with urllib.request.urlopen(
                request, timeout=s.timeout
            ) as response:
                payload = json.loads(response.read(2_000_000))
        except urllib.error.HTTPError as exc:
            detail = exc.read(2000).decode("utf-8", "replace")
            raise ModelError(
                f"The model server said {exc.code}: {detail}"
            ) from exc
        except (
            urllib.error.URLError,
            TimeoutError,
            ConnectionError,
        ) as exc:
            raise ModelError(
                f"Could not reach {s.base_url}. "
                f"Is the model server running? ({exc})"
            ) from exc
        seconds = time.monotonic() - started
        try:
            message = payload["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ModelError(
                f"Unexpected reply shape: {str(payload)[:300]}"
            ) from exc
        calls = []
        for i, call in enumerate(message.get("tool_calls") or []):
            function = call.get("function", {})
            calls.append(
                ToolCall(
                    id=call.get("id") or f"call_{i}",
                    name=function.get("name", ""),
                    arguments=_parse_arguments(function.get("arguments")),
                )
            )
        usage = payload.get("usage") or {}
        self.tokens_used += int(usage.get("prompt_tokens") or 0) + int(
            usage.get("completion_tokens") or 0
        )
        return Reply(
            text=message.get("content") or "",
            tool_calls=calls,
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
            seconds=round(seconds, 3),
            raw=payload,
        )

    def list_models(self) -> list[str]:
        """Ask the server which models it has (GET {base_url}/models)."""
        request = urllib.request.Request(
            self.settings.base_url.rstrip("/") + "/models",
            headers={"Authorization": f"Bearer {self.settings.api_key}"},
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                payload = json.loads(response.read(1_000_000))
        except (
            urllib.error.URLError,
            TimeoutError,
            ConnectionError,
        ) as exc:
            raise ModelError(
                f"Could not reach {self.settings.base_url} ({exc})"
            ) from exc
        return sorted(m.get("id", "") for m in payload.get("data", []))

    def embed(
        self, texts: list[str], model: str | None = None
    ) -> list[list[float]]:
        """Turn texts into vectors (POST {base_url}/embeddings)."""
        body = json.dumps(
            {
                "model": model or self.settings.embed_model,
                "input": texts,
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            self.settings.base_url.rstrip("/") + "/embeddings",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.settings.api_key}",
            },
        )
        try:
            with urllib.request.urlopen(
                request, timeout=self.settings.timeout
            ) as response:
                payload = json.loads(response.read(20_000_000))
        except (
            urllib.error.URLError,
            TimeoutError,
            ConnectionError,
        ) as exc:
            raise ModelError(
                f"Could not reach {self.settings.base_url} ({exc})"
            ) from exc
        return [item["embedding"] for item in payload["data"]]

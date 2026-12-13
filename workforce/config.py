"""Settings for the model connection, read from environment variables.

Free route (default): Ollama on your own computer.
    WORKFORCE_BASE_URL = http://localhost:11434/v1
    WORKFORCE_MODEL    = qwen3:4b
    WORKFORCE_API_KEY  = ollama        (Ollama ignores it, but a value is
    required)
    WORKFORCE_REASONING = none         (optional: turns "thinking" off,
    so replies come faster)

Paid route (optional): any provider with an OpenAI-compatible chat API.
    WORKFORCE_BASE_URL = the provider's base URL, for example
    https://api.openai.com/v1
    WORKFORCE_MODEL    = a model name from the provider's documentation
    WORKFORCE_API_KEY  = your secret key (never write it inside a script)
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class Settings:
    base_url: str = "http://localhost:11434/v1"
    model: str = "qwen3:4b"
    api_key: str = "ollama"
    embed_model: str = "embeddinggemma"
    temperature: float = 0.0
    timeout: float = 120.0
    reasoning: str = (
        ""  # "none", "low", "medium" or "high"; empty = do not send
    )

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ
        return cls(
            base_url=env.get("WORKFORCE_BASE_URL", cls.base_url),
            model=env.get("WORKFORCE_MODEL", cls.model),
            api_key=env.get("WORKFORCE_API_KEY", cls.api_key),
            embed_model=env.get("WORKFORCE_EMBED_MODEL", cls.embed_model),
            temperature=float(
                env.get("WORKFORCE_TEMPERATURE", cls.temperature)
            ),
            timeout=float(env.get("WORKFORCE_TIMEOUT", cls.timeout)),
            reasoning=env.get("WORKFORCE_REASONING", cls.reasoning),
        )

    def describe(self) -> str:
        """A safe one-line description. The key is never printed."""
        key = (
            "set"
            if self.api_key and self.api_key != "ollama"
            else "not needed"
        )
        return f"model={self.model} server={self.base_url} key={key}"

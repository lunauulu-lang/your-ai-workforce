"""Check your workshop: Python, model server, model, tools and JSON mode.

Run:  python -m workforce.doctor
Each line prints PASS, WARN or FAIL with a hint. A report is saved to
doctor_report.json.
"""

from __future__ import annotations

import json
import platform
import sys

from .config import Settings
from .llm import ChatModel, ModelError
from .tools import tool


@tool()
def get_price(sku: str) -> str:
    """Return the price of a product by SKU."""
    return "$24"


def main() -> int:
    settings = Settings.from_env()
    model = ChatModel(settings)
    report: list[dict] = []

    def line(status: str, check: str, detail: str) -> None:
        report.append(
            {"status": status, "check": check, "detail": detail}
        )
        print(f"{status:<5} {check:<22} {detail}")

    print(f"Settings: {settings.describe()}")
    if settings.model == "rehearsal":
        print(
            "Note: the rehearsal server is not AI. "
            "WARN on tools and JSON is expected."
        )
    print()
    ok_python = sys.version_info >= (3, 10)
    line(
        "PASS" if ok_python else "FAIL",
        "Python version",
        platform.python_version()
        + ("" if ok_python else "  (install 3.10 or newer)"),
    )
    try:
        names = model.list_models()
        line("PASS", "Model server", f"reachable, {len(names)} model(s)")
    except ModelError as exc:
        line(
            "FAIL",
            "Model server",
            f"{exc}  Hint: start Ollama, or the rehearsal server.",
        )
        return _save(report)
    if settings.model in names or any(
        n.startswith(settings.model + ":") for n in names
    ):
        line("PASS", "Model installed", settings.model)
    else:
        line(
            "FAIL",
            "Model installed",
            f"{settings.model} not found. "
            f"Hint: ollama pull {settings.model}",
        )
        return _save(report)
    try:
        reply = model.chat(
            [
                {
                    "role": "user",
                    "content": "Reply with the single word: ready",
                }
            ]
        )
        line(
            "PASS",
            "Plain chat",
            f"{reply.seconds}s  reply={reply.text.strip()[:40]!r}",
        )
    except ModelError as exc:
        line("FAIL", "Plain chat", str(exc))
        return _save(report)
    reply = model.chat(
        [
            {
                "role": "user",
                "content": "What is the price of MM-101? "
                "Use the get_price tool.",
            }
        ],
        tools=[get_price.spec()],
    )
    names_called = [c.name for c in reply.tool_calls]
    line(
        "PASS" if "get_price" in names_called else "WARN",
        "Tool calling",
        f"asked for {names_called or 'no tool'}"
        + (
            ""
            if names_called
            else "  Hint: choose a model with tool support, e.g. qwen3"
        ),
    )
    reply = model.chat(
        [
            {
                "role": "user",
                "content": "Reply with JSON only: "
                '{"color": "<any color>"}',
            }
        ],
        json_mode=True,
    )
    try:
        data = json.loads(reply.text)
        good = isinstance(data, dict) and "color" in data
        line(
            "PASS" if good else "WARN",
            "JSON mode",
            reply.text.strip()[:60],
        )
    except json.JSONDecodeError:
        line(
            "WARN",
            "JSON mode",
            "reply was not valid JSON: " + reply.text[:60],
        )
    return _save(report)


def _save(report: list[dict]) -> int:
    with open("doctor_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    failed = any(r["status"] == "FAIL" for r in report)
    print(
        "\nSaved doctor_report.json."
        + (" Fix the FAIL lines first." if failed else "")
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

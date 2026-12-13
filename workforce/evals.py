"""Exam for a digital worker: run fixed test cases and count what was
acceptable.

A case file is JSON lines, one job per line, with what you expect:
  {"id": "Q1", "kind": "question", "text": "...", "expect": "ANSWERED",
  "cite": "returns#1"}
  {"id": "Q9", "kind": "question", "text": "...", "expect": "ESCALATED"}

Accepted means: the status matches, and, if "cite" is given, that passage
is cited.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from .team import Manager


def load_cases(path: str | Path) -> list[dict]:
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def run_exam(manager: Manager, cases: list[dict]) -> dict:
    rows, tokens_before = [], _tokens(manager)
    started = time.monotonic()
    for case in cases:
        t0 = time.monotonic()
        outcome = manager.handle(case)
        cited = [
            c.get("source")
            for c in outcome.output.get("claims", [])
            if isinstance(c, dict)
        ]
        ok = outcome.status == case["expect"] and (
            "cite" not in case or case["cite"] in cited
        )
        rows.append(
            {
                "id": case["id"],
                "expected": case["expect"],
                "got": outcome.status,
                "cited": cited,
                "accepted": ok,
                "attempts": outcome.attempts,
                "seconds": round(time.monotonic() - t0, 2),
            }
        )
    accepted = sum(r["accepted"] for r in rows)
    used = _tokens(manager) - tokens_before
    return {
        "cases": len(rows),
        "accepted": accepted,
        "accept_rate": round(accepted / max(1, len(rows)), 3),
        "seconds": round(time.monotonic() - started, 2),
        "tokens": used,
        "tokens_per_accepted": (
            round(used / accepted) if accepted else None
        ),
        "rows": rows,
    }


def _tokens(manager: Manager) -> int:
    return getattr(manager.model, "tokens_used", 0)


def cost_per_accepted(
    tokens_per_accepted: float, dollars_per_million_tokens: float
) -> float:
    """Price comes from YOUR provider's pricing page. Local models cost
    $0 per token."""
    return round(
        tokens_per_accepted * dollars_per_million_tokens / 1_000_000, 6
    )

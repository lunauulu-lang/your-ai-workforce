"""Human approval for actions that leave your computer.

A worker may *propose* an outside action (send an email, publish a
listing).
A person reviews the exact text. The approval is tied to a fingerprint
(SHA-256) of those exact bytes, so if anything changes after approval,
even one comma, the approval no longer matches and the action is held.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from pathlib import Path


def fingerprint(action: dict) -> str:
    """SHA-256 of the action, written in one fixed, sorted JSON form."""
    data = json.dumps(
        action,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


@dataclass
class Decision:
    status: str  # APPROVED, HOLD_APPROVAL, REJECTED
    reason: str


class ApprovalBook:
    """A plain JSON-lines file of approvals: who approved which
    fingerprint, and when."""

    def __init__(self, path: str | Path = "approvals.jsonl"):
        self.path = Path(path)

    def approve(self, action: dict, person: str, note: str = "") -> str:
        if not person.strip():
            raise ValueError("an approval needs a person's name")
        digest = fingerprint(action)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(
                json.dumps(
                    {
                        "sha256": digest,
                        "person": person,
                        "note": note,
                        "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    }
                )
                + "\n"
            )
        return digest

    def reject(self, action: dict, person: str, note: str) -> str:
        digest = fingerprint(action)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(
                json.dumps(
                    {
                        "sha256": digest,
                        "person": person,
                        "note": note,
                        "rejected": True,
                        "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    }
                )
                + "\n"
            )
        return digest

    def check(self, action: dict) -> Decision:
        digest = fingerprint(action)
        if not self.path.exists():
            return Decision("HOLD_APPROVAL", "no approvals recorded yet")
        latest = None
        for line in self.path.read_text(encoding="utf-8").splitlines():
            entry = json.loads(line)
            if entry["sha256"] == digest:
                latest = entry
        if latest is None:
            return Decision(
                "HOLD_APPROVAL",
                "this exact action has not been approved",
            )
        if latest.get("rejected"):
            return Decision(
                "REJECTED",
                f"rejected by {latest['person']}: {latest['note']}",
            )
        return Decision(
            "APPROVED",
            f"approved by {latest['person']} at {latest['time']}",
        )

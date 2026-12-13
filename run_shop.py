"""Chapters 14-15: run the Maple & Moss workforce day to day from the
terminal.

  python run_shop.py ask "Do you ship to Canada?"
  python run_shop.py inbox shop/inbox.jsonl
  python run_shop.py listing MM-101
  python run_shop.py approve drafts/MM-101.json --by Rosa
  python run_shop.py publish drafts/MM-101.json
  python run_shop.py report

Nothing here sends email or publishes on the internet. "Publish" copies an
approved draft into the published/ folder, where you can paste it into
your store.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from workforce.approvals import ApprovalBook, fingerprint
from workforce.knowledge import KeywordIndex
from workforce.llm import ChatModel
from workforce.memory import Memory
from workforce.shop import CATALOG, PASSAGES
from workforce.team import Manager

HANDOFF = (
    "Thanks for writing! I've passed your question to Rosa, "
    "who replies within one business day."
)


def reply_text(outcome) -> str:
    if outcome.status != "ANSWERED":
        return HANDOFF
    return " ".join(c["text"] for c in outcome.output["claims"])


def cmd_ask(
    manager, memory, question: str, customer: str = "walk-in"
) -> str:
    outcome = manager.handle({"kind": "question", "text": question})
    memory.add_message(customer, "user", question)
    text = reply_text(outcome)
    memory.add_message(customer, "assistant", text)
    memory.save_job(
        "desk",
        question,
        outcome.status,
        {
            "output": outcome.output,
            "problems": outcome.problems,
            "attempts": outcome.attempts,
        },
    )
    return f"[{outcome.status}] {text}"


def cmd_listing(manager, memory, sku: str) -> str:
    outcome = manager.handle({"kind": "listing", "sku": sku})
    memory.save_job(
        "writer",
        f"listing {sku}",
        outcome.status,
        {"output": outcome.output, "problems": outcome.problems},
    )
    if outcome.status != "DRAFT_READY":
        return f"[{outcome.status}] {outcome.problems or outcome.output}"
    Path("drafts").mkdir(exist_ok=True)
    draft = {
        "tool": "publish_listing",
        "sku": sku.upper(),
        **outcome.output,
    }
    path = Path("drafts") / f"{sku.upper()}.json"
    path.write_text(
        json.dumps(draft, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    short = fingerprint(draft)[:12]
    return f"[DRAFT_READY] saved {path}  fingerprint {short}"


def cmd_approve(path: str, person: str) -> str:
    draft = json.loads(Path(path).read_text(encoding="utf-8"))
    digest = ApprovalBook().approve(draft, person)
    return f"Approved by {person}: {digest[:12]}"


def cmd_publish(path: str) -> str:
    draft = json.loads(Path(path).read_text(encoding="utf-8"))
    decision = ApprovalBook().check(draft)
    if decision.status != "APPROVED":
        reason = decision.reason
        return f"[{decision.status}] {reason}. Nothing was published."
    Path("published").mkdir(exist_ok=True)
    target = Path("published") / Path(path).name
    target.write_text(
        json.dumps(draft, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return f"[PUBLISHED] {target} ({decision.reason})"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Maple & Moss workforce")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("ask").add_argument("question")
    sub.add_parser("inbox").add_argument("file")
    sub.add_parser("listing").add_argument("sku")
    approve = sub.add_parser("approve")
    approve.add_argument("draft")
    approve.add_argument("--by", required=True)
    sub.add_parser("publish").add_argument("draft")
    sub.add_parser("report")
    args = parser.parse_args(argv)

    if args.command == "approve":
        print(cmd_approve(args.draft, args.by))
        return 0
    if args.command == "publish":
        print(cmd_publish(args.draft))
        return 0
    memory = Memory("shop_memory.db")
    try:
        if args.command == "report":
            print(json.dumps(memory.job_counts(), indent=2))
            return 0
        manager = Manager(ChatModel(), KeywordIndex(PASSAGES), CATALOG)
        if args.command == "ask":
            print(cmd_ask(manager, memory, args.question))
        elif args.command == "listing":
            print(cmd_listing(manager, memory, args.sku))
        elif args.command == "inbox":
            for line in (
                Path(args.file).read_text(encoding="utf-8").splitlines()
            ):
                if line.strip():
                    mail = json.loads(line)
                    print(
                        mail["from"],
                        "->",
                        cmd_ask(
                            manager, memory, mail["text"], mail["from"]
                        ),
                    )
    finally:
        memory.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

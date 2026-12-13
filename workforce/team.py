"""A small team of digital workers for Maple & Moss, plus the manager
that routes work.

  Support desk   answers customer questions from policy passages, with
  checked citations
  Listing writer drafts a product listing from the catalog record
  Fact checker   a plain program: numbers must match the catalog, banned
  claims are refused
  Manager        sends each job to the right worker and records a typed
  outcome

Every outcome is one of:
  ANSWERED       a checked answer, safe to show the customer
  ESCALATED      the desk could not support an answer; a person must reply
  DRAFT_READY    a listing passed the checks and waits for human approval
  BLOCKED        the listing failed the checks twice
  FAILED         the model server could not be reached
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .agent import ask_json
from .knowledge import KeywordIndex, Passage, check_citations
from .llm import ChatModel, ModelError

DESK_RULES = """You are the support desk for Maple & Moss, a candle shop.
Answer ONLY from the numbered passages you are given. Never guess.
For each fact you use, copy a short exact quote (at least 3 words)
from the passage and give the passage id. If the passages do not
answer the question, reply with status UNKNOWN and a short reason.
JSON shapes you may use:
{"status": "ANSWERED", "claims": [
  {"text": "...", "source": "returns#1", "quote": "exact words"}]}
{"status": "UNKNOWN", "reason": "..."}"""

WRITER_RULES = """You write short, honest listings for Maple & Moss.
Use only the facts in the product record. Do not invent awards,
health benefits, or numbers. Do not use these words: {banned}.
Write a title (under 60 characters) and exactly three bullet points."""

BANNED = [
    "non-toxic",
    "organic",
    "all natural",
    "all-natural",
    "clean burning",
    "clean-burning",
    "soot-free",
    "therapeutic",
    "cures",
    "best",
    "#1",
    "guaranteed",
]


@dataclass
class Outcome:
    status: str
    worker: str
    output: dict = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)
    attempts: int = 0


def passages_block(found: list[Passage]) -> str:
    return "\n".join(f"[{p.id}] {p.text}" for p in found)


def support_desk(
    model: ChatModel,
    index: KeywordIndex,
    question: str,
    attempts: int = 2,
) -> Outcome:
    found = [p for _, p in index.search(question, top=3)]
    if not found:
        return Outcome(
            "ESCALATED",
            "desk",
            {"reason": "no passage matched"},
            attempts=0,
        )
    task = f"Passages:\n{passages_block(found)}\n\nQuestion: {question}"
    problems: list[str] = []
    for attempt in range(1, attempts + 1):
        try:
            data, shape_problems = ask_json(
                model, DESK_RULES, task, {"status": str}, retries=0
            )
        except ModelError as exc:
            return Outcome(
                "FAILED", "desk", {"reason": str(exc)}, attempts=attempt
            )
        if shape_problems or data is None:
            problems = shape_problems or ["no data"]
        else:
            problems = [
                f"claim {p.claim}: {p.problem}"
                for p in check_citations(data, found)
            ]
            if not problems:
                status = (
                    "ANSWERED"
                    if data["status"] == "ANSWERED"
                    else "ESCALATED"
                )
                return Outcome(status, "desk", data, attempts=attempt)
        task += (
            "\n\nYour last reply was rejected by the checker: "
            + "; ".join(problems)
            + "\nTry again. Quote the passage words exactly."
        )
    return Outcome(
        "ESCALATED",
        "desk",
        {"reason": "citations failed the check"},
        problems,
        attempts,
    )


def fact_check_listing(listing: dict, product: dict) -> list[str]:
    """Plain-program checks. No AI. Returns problems; empty means it
    passed."""
    problems = []
    title = listing.get("title")
    bullets = listing.get("bullets")
    if not isinstance(title, str) or not title.strip():
        problems.append("title is missing")
    elif len(title) > 60:
        problems.append("title is longer than 60 characters")
    if (
        not isinstance(bullets, list)
        or len(bullets) != 3
        or not all(isinstance(b, str) and b.strip() for b in bullets)
    ):
        problems.append("need exactly three text bullets")
        bullets = [b for b in bullets or [] if isinstance(b, str)]
    text = " ".join([title or ""] + list(bullets)).lower()
    for word in BANNED:
        if re.search(
            r"(?<![a-z])" + re.escape(word) + r"(?![a-z])", text
        ):
            problems.append(f"banned claim: '{word}'")
    allowed = {
        str(product[k]) for k in ("size_oz", "price_usd", "burn_hours")
    }
    allowed |= set(re.findall(r"\d+", product["sku"]))
    for number in re.findall(r"\d+(?:\.\d+)?", text):
        if number not in allowed:
            problems.append(
                f"number {number} is not in the product record"
            )
    return problems


def listing_writer(
    model: ChatModel, product: dict, attempts: int = 2
) -> Outcome:
    rules = WRITER_RULES.format(banned=", ".join(BANNED))
    task = "Product record:\n" + json.dumps(product, indent=2)
    problems: list[str] = []
    for attempt in range(1, attempts + 1):
        try:
            data, shape_problems = ask_json(
                model,
                rules,
                task,
                {"title": str, "bullets": list},
                retries=0,
            )
        except ModelError as exc:
            return Outcome(
                "FAILED",
                "writer",
                {"reason": str(exc)},
                attempts=attempt,
            )
        problems = shape_problems or fact_check_listing(
            data or {}, product
        )
        if not problems:
            return Outcome(
                "DRAFT_READY", "writer", data, attempts=attempt
            )
        task += "\n\nThe fact checker rejected your draft: " + "; ".join(
            problems
        )
    return Outcome("BLOCKED", "writer", {}, problems, attempts)


class Manager:
    """Routes each job to one worker. A job is {"kind":
    "question"|"listing", ...}."""

    def __init__(
        self, model: ChatModel, index: KeywordIndex, catalog: list[dict]
    ):
        self.model, self.index = model, index
        self.catalog = {p["sku"]: p for p in catalog}

    def handle(self, job: dict) -> Outcome:
        kind = job.get("kind")
        if kind == "question":
            return support_desk(
                self.model, self.index, str(job.get("text", ""))
            )
        if kind == "listing":
            product = self.catalog.get(str(job.get("sku", "")).upper())
            if product is None:
                return Outcome(
                    "ESCALATED", "manager", {"reason": "unknown SKU"}
                )
            return listing_writer(self.model, product)
        return Outcome(
            "ESCALATED",
            "manager",
            {"reason": f"no worker for kind {kind!r}"},
        )

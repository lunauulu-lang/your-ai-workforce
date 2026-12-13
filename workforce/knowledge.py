"""Answer from your own documents, with citations that a program can
check.

Documents are split into short numbered passages, for example "returns#2".
An agent must cite passage ids for every claim, and must quote the exact
words
it relies on. `check_citations` then verifies, with plain string matching,
that each quote really appears in the passage it cites. No AI is involved
in
the check, so the model cannot talk its way past it.
"""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

_WORD = re.compile(r"[a-z0-9']+")
_STOP = set(
    "a an the and or of to in on for is are was were be it this that "
    "with as at by from i you we they he she my your our do does did "
    "can how what when where which who will would should could have "
    "has had not no yes if so than then there".split()
)


def words(text: str) -> list[str]:
    return [w for w in _WORD.findall(text.lower()) if w not in _STOP]


def normalize(text: str) -> str:
    """Make quote matching fair: same quotes, dashes and spacing
    everywhere."""
    text = unicodedata.normalize("NFKC", text)
    for fancy, plain in (
        ("‘", "'"),
        ("’", "'"),
        ("“", '"'),
        ("”", '"'),
        ("–", "-"),
        ("—", "-"),
    ):
        text = text.replace(fancy, plain)
    return re.sub(r"\s+", " ", text).strip().lower()


@dataclass
class Passage:
    id: str
    title: str
    text: str


def load_folder(folder: str | Path) -> list[Passage]:
    """Read every .md and .txt file; each blank-line-separated paragraph
    is a passage."""
    passages: list[Passage] = []
    for path in sorted(Path(folder).glob("*")):
        if path.suffix.lower() not in {".md", ".txt"}:
            continue
        raw = path.read_text(encoding="utf-8")
        title = path.stem
        number = 0
        for block in re.split(r"\n\s*\n", raw):
            block = block.strip()
            if not block or block.startswith("#"):
                if block.startswith("#"):
                    title = block.lstrip("# ").strip() or title
                continue
            number += 1
            text = " ".join(block.split())  # one line, single spaces
            passages.append(
                Passage(f"{path.stem}#{number}", title, text)
            )
    return passages


class KeywordIndex:
    """A small BM25 search. Good enough for a few hundred passages, no
    extras needed."""

    def __init__(
        self, passages: list[Passage], k1: float = 1.5, b: float = 0.75
    ):
        self.passages = passages
        self.k1, self.b = k1, b
        self.docs = [words(p.title + " " + p.text) for p in passages]
        self.avg = sum(map(len, self.docs)) / max(1, len(self.docs))
        self.df: dict[str, int] = {}
        for doc in self.docs:
            for w in set(doc):
                self.df[w] = self.df.get(w, 0) + 1

    def search(
        self, query: str, top: int = 3
    ) -> list[tuple[float, Passage]]:
        n = len(self.docs)
        scored = []
        for passage, doc in zip(self.passages, self.docs):
            score = 0.0
            for w in set(words(query)):
                if w not in self.df:
                    continue
                idf = math.log(
                    1 + (n - self.df[w] + 0.5) / (self.df[w] + 0.5)
                )
                tf = doc.count(w)
                score += (
                    idf
                    * tf
                    * (self.k1 + 1)
                    / (
                        tf
                        + self.k1
                        * (1 - self.b + self.b * len(doc) / self.avg)
                    )
                )
            if score > 0:
                scored.append((round(score, 3), passage))
        scored.sort(key=lambda pair: -pair[0])
        return scored[:top]


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


@dataclass
class CitationProblem:
    claim: int
    problem: str


def check_citations(
    answer: dict, passages: list[Passage], min_quote_words: int = 3
) -> list[CitationProblem]:
    """Check an answer shaped like this:

        {"status": "ANSWERED",
         "claims": [{"text": "...", "source": "returns#2", "quote":
         "exact words"}]}

    or {"status": "UNKNOWN", "reason": "..."}.
    Returns a list of problems. An empty list means every claim is
    supported.
    """
    by_id = {p.id: p for p in passages}
    status = answer.get("status")
    if status == "UNKNOWN":
        return (
            []
            if isinstance(answer.get("reason"), str)
            else [
                CitationProblem(0, "UNKNOWN answers must give a reason")
            ]
        )
    if status != "ANSWERED":
        return [CitationProblem(0, "status must be ANSWERED or UNKNOWN")]
    claims = answer.get("claims")
    if not isinstance(claims, list) or not claims:
        return [
            CitationProblem(
                0, "an ANSWERED reply needs at least one claim"
            )
        ]
    problems = []
    for i, claim in enumerate(claims, start=1):
        if not isinstance(claim, dict):
            problems.append(CitationProblem(i, "claim is not an object"))
            continue
        source, quote = claim.get("source"), claim.get("quote")
        if source not in by_id:
            problems.append(
                CitationProblem(i, f"cites unknown passage {source!r}")
            )
            continue
        if (
            not isinstance(quote, str)
            or len(words(quote)) < min_quote_words
        ):
            problems.append(
                CitationProblem(i, "quote is missing or too short")
            )
            continue
        if normalize(quote) not in normalize(by_id[source].text):
            problems.append(
                CitationProblem(i, f"quote not found in {source}")
            )
    return problems

"""Chapter 7: answer from the shop's documents, with citations a program
checks."""

import json
import sys

from workforce.knowledge import KeywordIndex, check_citations
from workforce.llm import ChatModel
from workforce.shop import PASSAGES
from workforce.team import support_desk

question = (
    " ".join(sys.argv[1:]) or "Can I return a candle I already lit?"
)
index = KeywordIndex(PASSAGES)

print("Search results:")
for score, passage in index.search(question):
    print(f"  {score:6.2f}  {passage.id:<16} {passage.text[:60]}...")

outcome = support_desk(ChatModel(), index, question)
print("\nOutcome:", outcome.status, f"(attempts: {outcome.attempts})")
print(json.dumps(outcome.output, indent=2))
if outcome.problems:
    print("Checker problems:", outcome.problems)

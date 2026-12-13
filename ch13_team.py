"""Chapter 13: a manager routes mixed jobs to the right worker."""

from workforce.knowledge import KeywordIndex
from workforce.llm import ChatModel
from workforce.shop import CATALOG, PASSAGES
from workforce.team import Manager

jobs = [
    {"kind": "question", "text": "How long do refunds take?"},
    {"kind": "listing", "sku": "MM-102"},
    {"kind": "question", "text": "Can you engrave a name on the jar?"},
    {"kind": "invoice", "text": "Pay supplier $400"},
]
manager = Manager(ChatModel(), KeywordIndex(PASSAGES), CATALOG)
for job in jobs:
    outcome = manager.handle(job)
    print(
        f"{job['kind']:<9} -> {outcome.worker:<7} {outcome.status:<12}"
        f" {str(outcome.output)[:70]}"
    )

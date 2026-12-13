"""Chapter 12: give your workers an exam and measure what an accepted
answer costs."""

import json
import sys

from workforce.evals import cost_per_accepted, load_cases, run_exam
from workforce.knowledge import KeywordIndex
from workforce.llm import ChatModel
from workforce.shop import CATALOG, PASSAGES
from workforce.team import Manager

price = (
    float(sys.argv[1]) if len(sys.argv) > 1 else 0.0
)  # $ per million tokens
manager = Manager(ChatModel(), KeywordIndex(PASSAGES), CATALOG)
report = run_exam(manager, load_cases("shop/exam_cases.jsonl"))

for row in report["rows"]:
    mark = "ok  " if row["accepted"] else "MISS"
    print(
        f"{mark} {row['id']}  expected {row['expected']:<11}"
        f" got {row['got']:<11}"
        f" cited {row['cited']}"
    )
print(
    f"\nAccepted {report['accepted']} of {report['cases']} "
    f"({report['accept_rate']:.0%}) in {report['seconds']}s"
)
if report["tokens_per_accepted"]:
    print("Tokens per accepted job:", report["tokens_per_accepted"])
    print(
        "Cost per accepted job: $",
        cost_per_accepted(report["tokens_per_accepted"], price),
    )
with open("exam_report.json", "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2)

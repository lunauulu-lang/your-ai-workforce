"""Exercise 13.1: a new kind of job."""
from workforce.knowledge import KeywordIndex
from workforce.llm import ChatModel
from workforce.shop import CATALOG, PASSAGES
from workforce.team import Manager


class CareManager(Manager):
    def handle(self, job: dict):
        if job.get("kind") == "care":
            text = "Candle care question: " + str(job.get("text", ""))
            job = {"kind": "question", "text": text}
        return super().handle(job)


manager = CareManager(ChatModel(), KeywordIndex(PASSAGES), CATALOG)
job = {"kind": "care", "text": "How long should the wick be?"}
outcome = manager.handle(job)
print(outcome.status, outcome.output)

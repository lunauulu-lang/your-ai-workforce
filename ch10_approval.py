"""Chapter 10: an outside action waits for a person, and approval is tied
to exact text."""

from workforce.approvals import ApprovalBook, fingerprint
from workforce.shop import send_email

book = ApprovalBook("approvals.jsonl")
action = {
    "tool": "send_email",
    "to": "priya@example.com",
    "subject": "Your replacement candle",
    "body": "Hi Priya, a new Birch Smoke candle ships today. - Rosa",
}

print("Fingerprint:", fingerprint(action)[:16], "...")
print("Before approval:", book.check(action).status)

book.approve(action, person="Rosa", note="checked the order")
print("After approval: ", book.check(action).status)

changed = dict(
    action, body=action["body"] + " Use code SORRY50 for 50% off!"
)
print("Changed text:   ", book.check(changed).status)

decision = book.check(action)
if decision.status == "APPROVED":
    print(
        send_email.function(
            action["to"], action["subject"], action["body"]
        )
    )

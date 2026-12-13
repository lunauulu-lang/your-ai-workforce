"""Exercise 10.1: a later rejection wins."""
from workforce.approvals import ApprovalBook

book = ApprovalBook("approvals_ex10.jsonl")
action = {"tool": "send_email", "to": "priya@example.com", "body": "Hi"}
book.approve(action, person="Rosa")
print("After approval: ", book.check(action).status)
book.reject(action, "Tom", "wrong address")
decision = book.check(action)
print("After rejection:", decision.status, "-", decision.reason)

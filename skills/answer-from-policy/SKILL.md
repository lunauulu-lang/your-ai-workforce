---
name: answer-from-policy
description: Answer shipping, returns or care questions from policy pages.
license: MIT
metadata:
  author: Alai Bek
  version: "1.0"
---

# Answer from policy

## When to use
A customer asks about shipping, returns, refunds, candle care
or the company.

## Steps
1. Call `search_policies` with the customer's words.
2. Read the passages. Use only what they say.
3. Answer in two or three friendly sentences.
4. End with the passage id in brackets, for example [returns#2].

## If the passages do not answer
Say: "Thanks for asking. I'm passing this to Rosa, who will reply
within one business day."
Never guess a price, a date or a rule.

## Example
Customer: "How long do refunds take?"
Answer: "Refunds are issued within 5 business days after your return
arrives at our studio. [returns#3]"

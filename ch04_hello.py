"""Chapter 4: send one message to a model, using nothing but Python
itself."""

import json
import os
import urllib.request

BASE_URL = os.environ.get(
    "WORKFORCE_BASE_URL", "http://localhost:11434/v1"
)
MODEL = os.environ.get("WORKFORCE_MODEL", "qwen3:4b")

body = {
    "model": MODEL,
    "messages": [
        {
            "role": "system",
            "content": "You are friendly. Answer in one sentence.",
        },
        {"role": "user", "content": "What is a digital employee?"},
    ],
}
request = urllib.request.Request(
    BASE_URL + "/chat/completions",
    data=json.dumps(body).encode("utf-8"),
    headers={
        "Content-Type": "application/json",
        "Authorization": "Bearer ollama",
    },
)
with urllib.request.urlopen(request, timeout=300) as response:
    answer = json.loads(response.read())

print(answer["choices"][0]["message"]["content"])
print("Tokens used:", answer.get("usage"))

"""Chapter 4: a chat that remembers the conversation while it runs. Type
'quit' to stop."""

from workforce.llm import ChatModel, ModelError

model = ChatModel()
print("Connected to:", model.settings.describe())
history = [
    {
        "role": "system",
        "content": "You help a small candle shop. Be brief.",
    }
]
while True:
    text = input("\nYou: ").strip()
    if text.lower() in {"quit", "exit", ""}:
        break
    history.append({"role": "user", "content": text})
    try:
        reply = model.chat(history)
    except ModelError as problem:
        print("Problem:", problem)
        history.pop()
        continue
    history.append({"role": "assistant", "content": reply.text})
    print("Model:", reply.text)
    print(
        f"  ({reply.seconds}s, "
        f"{reply.prompt_tokens}+{reply.completion_tokens} tokens)"
    )

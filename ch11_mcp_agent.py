"""Chapter 11: an agent whose tools come from an MCP server instead of
Python functions."""

import asyncio
import json
import sys

from mcp import Client, StdioServerParameters

from workforce.llm import ChatModel

MAX_STEPS = 5


async def main(question: str) -> None:
    model = ChatModel()
    server = StdioServerParameters(
        command=sys.executable, args=["mcp_shop_server.py"]
    )
    async with Client(server) as client:
        listed = await client.list_tools()
        specs = [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description or "",
                    "parameters": t.input_schema,
                },
            }
            for t in listed.tools
        ]
        allowed = {t.name for t in listed.tools}
        messages = [
            {
                "role": "system",
                "content": "You help Maple & Moss customers. "
                "Use the tools. Never invent facts.",
            },
            {"role": "user", "content": question},
        ]
        for step in range(1, MAX_STEPS + 1):
            reply = model.chat(messages, tools=specs)
            if not reply.tool_calls:
                print("Answer:", reply.text)
                return
            messages.append(reply.as_message())
            for call in reply.tool_calls:
                if call.name not in allowed:
                    text = json.dumps({"status": "DENIED"})
                else:
                    result = await client.call_tool(
                        call.name, call.arguments
                    )
                    text = "\n".join(
                        getattr(c, "text", "") for c in result.content
                    )
                print(
                    f"step {step}: {call.name}({call.arguments})"
                    f" -> {text[:60]}..."
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "name": call.name,
                        "content": text[:4000],
                    }
                )
        print("Stopped: STEP_LIMIT")


asyncio.run(
    main(" ".join(sys.argv[1:]) or "Is Maple Porch MM-201 in stock?")
)

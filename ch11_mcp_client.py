"""Chapter 11: connect to the shop's MCP server, list its tools and call
one."""

import asyncio
import sys

from mcp import Client, StdioServerParameters


async def main() -> None:
    server = StdioServerParameters(
        command=sys.executable, args=["mcp_shop_server.py"]
    )
    async with Client(server) as client:
        tools = await client.list_tools()
        print("Tools offered by the server:")
        for item in tools.tools:
            print(f"  - {item.name}: {item.description}")
        result = await client.call_tool("get_product", {"sku": "MM-202"})
        print("\nget_product MM-202 ->", result.structured_content)
        result = await client.call_tool(
            "search_policies", {"query": "express shipping Alaska"}
        )
        print("\nsearch_policies ->", result.structured_content)


asyncio.run(main())

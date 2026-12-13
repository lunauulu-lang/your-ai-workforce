"""Chapter 11: share the shop's tools with any MCP-compatible app.

Needs the official MCP Python SDK, version 2. Install the tested version:
    pip install --require-hashes -r requirements-mcp.txt
Run directly (stdio):        python mcp_shop_server.py
Run over HTTP for testing:   python mcp_shop_server.py --http
(http://127.0.0.1:8000/mcp)
"""

import sys
from typing import TypedDict

from mcp.server import MCPServer

from workforce import shop

mcp = MCPServer("maple-and-moss")


class Product(TypedDict, total=False):
    sku: str
    name: str
    size_oz: int
    price_usd: int
    burn_hours: int
    notes: list[str]
    wax: str
    in_stock: int
    error: str


@mcp.tool()
def search_policies(query: str) -> list[dict]:
    """Search policy pages; returns passages with ids like returns#2."""
    return shop.search_policies.function(query)


@mcp.tool()
def get_product(sku: str) -> Product:
    """Look up one Maple & Moss product by SKU, for example MM-101."""
    return shop.get_product.function(sku)


@mcp.resource("policy://{name}")
def policy_page(name: str) -> str:
    """Return a whole policy page, for example policy://returns."""
    allowed = {p.stem for p in (shop.SHOP / "policies").glob("*.md")}
    if name not in allowed:
        pages = ", ".join(sorted(allowed))
        return f"No policy page named {name}. Pages: {pages}"
    return (shop.SHOP / "policies" / f"{name}.md").read_text(
        encoding="utf-8"
    )


if __name__ == "__main__":
    if "--http" in sys.argv:
        mcp.run("streamable-http", host="127.0.0.1", port=8000)
    else:
        mcp.run()

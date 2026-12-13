"""Tools for the book's example business, Maple & Moss (a fictional
candle studio).

Every tool is an ordinary Python function. Read tools look things up.
The one external tool, send_email, never really sends anything in this
package: it only writes to an outbox file after a person approves it.
"""

from __future__ import annotations

import json
from pathlib import Path

from .knowledge import KeywordIndex, load_folder
from .tools import EXTERNAL, READ, Toolbox, tool

SHOP = Path(__file__).resolve().parent.parent / "shop"
PASSAGES = load_folder(SHOP / "policies")
INDEX = KeywordIndex(PASSAGES)
CATALOG = json.loads(
    (SHOP / "products" / "catalog.json").read_text(encoding="utf-8")
)


@tool(READ)
def search_policies(query: str) -> list[dict]:
    """Search the policy pages; return the best passages with ids."""
    return [
        {"id": p.id, "text": p.text}
        for _, p in INDEX.search(query, top=3)
    ]


@tool(READ)
def get_product(sku: str) -> dict:
    """Look up one product by its SKU code, for example MM-101."""
    for item in CATALOG:
        if item["sku"].lower() == sku.strip().lower():
            return item
    return {"error": f"no product with SKU {sku}"}


@tool(READ)
def list_products() -> list[dict]:
    """List every product with SKU, name, price and stock."""
    return [
        {k: p[k] for k in ("sku", "name", "price_usd", "in_stock")}
        for p in CATALOG
    ]


@tool(EXTERNAL)
def send_email(to: str, subject: str, body: str) -> str:
    """Send an email to a customer (needs a person's approval first)."""
    outbox = Path("outbox.jsonl")
    with outbox.open("a", encoding="utf-8") as f:
        f.write(
            json.dumps({"to": to, "subject": subject, "body": body})
            + "\n"
        )
    return f"written to {outbox} (nothing was sent over the internet)"


def support_toolbox() -> Toolbox:
    return Toolbox(
        [search_policies, get_product, list_products, send_email]
    )

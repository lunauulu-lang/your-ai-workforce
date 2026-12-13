"""Rehearsal server: a fake "model" that follows fixed rules. It is NOT
AI.

Why it exists
  * You can practice every program in the book before your real model is
  ready.
  * Tests can check the plumbing (requests, tools, limits, checks) the
  same way every time.

What it does (the full rule list is in Appendix B of the book)
  1. If tools are offered and none has run yet for the latest user
  message:
     asks for get_product when the text contains a SKU like MM-101,
     otherwise asks for search_policies with the user's words.
  2. After tool results arrive, it writes a short answer from the first
  result.
  3. In JSON mode it builds a cited answer from "[id] text" passages in
  the prompt,
     or fills the requested fields with placeholder values.
  4. Otherwise it says plainly that no AI is running.

Start it with:   python -m workforce.rehearsal          (port 11500)
Practice faults: python -m workforce.rehearsal --fault bad_json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .knowledge import words

SKU = re.compile(r"\bMM-\d{3}\b", re.IGNORECASE)
PASSAGE = re.compile(r"^\[([A-Za-z0-9_-]+#\d+)\]\s*(.+)$", re.MULTILINE)
FIELDS = re.compile(r"with these fields: (\{.*?\})")
FAULTS = {
    "none",
    "bad_json",
    "unknown_tool",
    "wrong_quote",
    "slow",
    "loop",
}
PLACEHOLDER = {
    "str": "REHEARSAL",
    "int": 0,
    "float": 0.0,
    "bool": False,
    "list": [],
    "dict": {},
}


def first_sentence(text: str, max_words: int = 12) -> str:
    sentence = re.split(r"(?<=[.!?])\s", text.strip(), maxsplit=1)[0]
    return " ".join(sentence.split()[:max_words]).rstrip(".,;:")


def _after_last_user(messages: list[dict]) -> list[dict]:
    for i in range(len(messages) - 1, -1, -1):
        if messages[i].get("role") == "user":
            return messages[i + 1 :]
    return []


def _last_user_text(messages: list[dict]) -> str:
    for m in reversed(messages):
        if m.get("role") == "user":
            return str(m.get("content") or "")
    return ""


def cited_answer(prompt: str, fault: str) -> dict:
    passages = PASSAGE.findall(prompt)
    question = prompt.split("Question:", 1)[-1]
    q = set(words(question))
    best, best_score = None, 0
    for pid, text in passages:
        score = len(q & set(words(text)))
        if score > best_score:
            best, best_score = (pid, text), score
    if best is None:
        return {
            "status": "UNKNOWN",
            "reason": "REHEARSAL: no passage shares words "
            "with the question",
        }
    quote = first_sentence(best[1])
    if fault == "wrong_quote":
        quote = quote.replace(" ", " really ", 1)
    return {
        "status": "ANSWERED",
        "claims": [
            {
                "text": f"REHEARSAL: {first_sentence(best[1], 40)}.",
                "source": best[0],
                "quote": quote,
            }
        ],
    }


def _product_record(prompt: str) -> dict | None:
    if "Product record:" not in prompt:
        return None
    text = prompt.split("Product record:", 1)[1]
    try:
        return json.loads(text[text.index("{") : text.index("}") + 1])
    except ValueError:
        return None


def rehearsal_listing(p: dict) -> dict:
    """Fill a fixed template from the record. Real models write their own
    wording."""
    notes = ", ".join(p.get("notes", []))
    return {
        "title": f"{p['name']} Candle, {p['size_oz']} oz",
        "bullets": [
            f"Scent notes: {notes}.",
            f"{p['size_oz']} oz jar with about {p['burn_hours']} hours "
            "of burn time.",
            f"Hand-poured with {p['wax']} wax and a cotton wick.",
        ],
    }


def respond(body: dict, fault: str = "none") -> dict:
    messages = body.get("messages") or []
    tools = body.get("tools") or []
    json_mode = (body.get("response_format") or {}).get("type") in {
        "json_object",
        "json_schema",
    }
    tool_names = {t.get("function", {}).get("name") for t in tools}
    recent = _after_last_user(messages)
    tool_results = [m for m in recent if m.get("role") == "tool"]
    user_text = _last_user_text(messages)
    content, calls = "", []

    if tools and (not tool_results or fault == "loop"):
        sku = SKU.search(user_text)
        if fault == "unknown_tool":
            calls = [("delete_everything", {})]
        elif sku and "get_product" in tool_names:
            calls = [("get_product", {"sku": sku.group(0).upper()})]
        elif "search_policies" in tool_names:
            calls = [("search_policies", {"query": user_text[:200]})]
    if not calls:
        if tool_results:
            content = _answer_from_tool(
                tool_results[-1].get("content") or "", json_mode
            )
        elif json_mode:
            prompt = "\n".join(
                str(m.get("content") or "") for m in messages
            )
            match = FIELDS.search(prompt)
            record = _product_record(prompt)
            if record:
                content = json.dumps(rehearsal_listing(record))
            elif PASSAGE.search(prompt):
                content = json.dumps(cited_answer(prompt, fault))
            elif match:
                try:
                    wanted = json.loads(match.group(1))
                    content = json.dumps(
                        {
                            k: PLACEHOLDER.get(v, "REHEARSAL")
                            for k, v in wanted.items()
                        }
                    )
                except json.JSONDecodeError:
                    content = json.dumps({"note": "REHEARSAL"})
            else:
                content = json.dumps(
                    {"note": "REHEARSAL: no AI model is running"}
                )
        else:
            content = (
                "REHEARSAL MODE: no AI model is running. "
                f"I received {len(messages)} message(s). "
                "Your last one began: "
                f'"{user_text[:60]}"'
            )
        if fault == "bad_json" and json_mode:
            content = content[:-1] + " (oops"
    message: dict = {"role": "assistant", "content": content}
    if calls:
        message["tool_calls"] = [
            {
                "id": f"call_{i}",
                "type": "function",
                "function": {"name": n, "arguments": json.dumps(a)},
            }
            for i, (n, a) in enumerate(calls)
        ]
    prompt_words = sum(
        len(str(m.get("content") or "").split()) for m in messages
    )
    return {
        "id": "rehearsal-"
        + hashlib.sha1(json.dumps(body).encode()).hexdigest()[:10],
        "object": "chat.completion",
        "created": int(time.time()),
        "model": body.get("model", "rehearsal"),
        "choices": [
            {
                "index": 0,
                "message": message,
                "finish_reason": "tool_calls" if calls else "stop",
            }
        ],
        "usage": {
            "prompt_tokens": prompt_words,
            "completion_tokens": len(content.split()),
            "total_tokens": prompt_words + len(content.split()),
            "note": "rehearsal counts words, not real tokens",
        },
    }


def _answer_from_tool(raw: str, json_mode: bool) -> str:
    try:
        outcome = json.loads(raw)
    except json.JSONDecodeError:
        outcome = {"status": "OK", "result": raw}
    if not isinstance(outcome, dict) or "status" not in outcome:
        outcome = {
            "status": "OK",
            "result": outcome,
        }  # e.g. raw MCP tool text
    if outcome.get("status") != "OK":
        status, reason = outcome.get("status"), outcome.get("reason")
        text = f"REHEARSAL: the tool said {status}: {reason}"
        return (
            json.dumps({"status": "UNKNOWN", "reason": text})
            if json_mode
            else text
        )
    result = outcome.get("result")
    if (
        isinstance(result, list)
        and result
        and isinstance(result[0], dict)
        and "id" in result[0]
    ):
        top = result[0]
        if json_mode:
            return json.dumps(
                {
                    "status": "ANSWERED",
                    "claims": [
                        {
                            "text": "REHEARSAL: "
                            + first_sentence(top["text"], 40)
                            + ".",
                            "source": top["id"],
                            "quote": first_sentence(top["text"]),
                        }
                    ],
                }
            )
        sentence = first_sentence(top["text"], 40)
        return f"REHEARSAL: {sentence}. (source: {top['id']})"
    if isinstance(result, dict) and "sku" in result:
        stock = "in stock" if result.get("in_stock") else "out of stock"
        return (
            f"REHEARSAL: {result['name']} ({result['sku']}) "
            f"costs ${result['price_usd']}, size {result['size_oz']} oz, "
            f"about {result['burn_hours']} burn hours, "
            f"{stock}."
        )
    return f"REHEARSAL: the tool returned {json.dumps(result)[:200]}"


def embed(texts: list[str], dims: int = 256) -> list[list[float]]:
    """Hashed bag of words. Similar words give similar vectors; meaning
    is NOT understood."""
    vectors = []
    for text in texts:
        v = [0.0] * dims
        for w in words(text):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % dims] += 1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        vectors.append([x / norm for x in v])
    return vectors


class Handler(BaseHTTPRequestHandler):
    fault = "none"

    def log_message(self, *args):  # keep the terminal quiet
        pass

    def _send(self, code: int, payload: dict) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.rstrip("/").endswith("/v1/models"):
            self._send(
                200,
                {
                    "object": "list",
                    "data": [{"id": "rehearsal", "object": "model"}],
                },
            )
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        length = min(
            int(self.headers.get("Content-Length") or 0), 5_000_000
        )
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._send(400, {"error": "request body is not JSON"})
            return
        if self.path.rstrip("/").endswith("/v1/chat/completions"):
            if self.fault == "slow":
                time.sleep(3)
            self._send(200, respond(body, self.fault))
        elif self.path.rstrip("/").endswith("/v1/embeddings"):
            texts = body.get("input")
            texts = (
                [texts] if isinstance(texts, str) else list(texts or [])
            )
            self._send(
                200,
                {
                    "object": "list",
                    "data": [
                        {
                            "object": "embedding",
                            "index": i,
                            "embedding": v,
                        }
                        for i, v in enumerate(embed(texts))
                    ],
                },
            )
        else:
            self._send(404, {"error": "not found"})


def serve(port: int = 11500, fault: str = "none") -> ThreadingHTTPServer:
    handler = type("FaultHandler", (Handler,), {"fault": fault})
    return ThreadingHTTPServer(("127.0.0.1", port), handler)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Rehearsal server (not AI)"
    )
    parser.add_argument("--port", type=int, default=11500)
    parser.add_argument("--fault", default="none", choices=sorted(FAULTS))
    args = parser.parse_args()
    server = serve(args.port, args.fault)
    print(
        f"Rehearsal server (NOT AI) on http://127.0.0.1:{args.port}/v1"
        f"  fault={args.fault}"
    )
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()

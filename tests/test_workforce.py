"""Tests for the companion code. Run from the companion folder:

    python -m unittest discover -s tests -v

They use the rehearsal server (not AI), started on a free port inside the test.
They check the plumbing and the safety checks, not the quality of any real model.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from workforce import rehearsal, skills  # noqa: E402
from workforce.agent import Agent, Limits, ask_json  # noqa: E402
from workforce.approvals import ApprovalBook, fingerprint  # noqa: E402
from workforce.config import Settings  # noqa: E402
from workforce.knowledge import (
    KeywordIndex,
    Passage,
    check_citations,
    normalize,
)  # noqa: E402
from workforce.llm import ChatModel, ModelError  # noqa: E402
from workforce.memory import Memory  # noqa: E402
from workforce.secrets import scan  # noqa: E402
from workforce.shop import (
    CATALOG,
    PASSAGES,
    support_toolbox,
)  # noqa: E402
from workforce.team import (
    Manager,
    fact_check_listing,
    support_desk,
)  # noqa: E402
from workforce.tools import EXTERNAL, Toolbox, tool  # noqa: E402

SERVERS: dict[str, tuple] = {}


def server_url(fault: str = "none") -> str:
    if fault not in SERVERS:
        httpd = rehearsal.serve(0, fault)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        SERVERS[fault] = (httpd, thread)
    port = SERVERS[fault][0].server_address[1]
    return f"http://127.0.0.1:{port}/v1"


def model(fault: str = "none") -> ChatModel:
    return ChatModel(
        Settings(
            base_url=server_url(fault), model="rehearsal", timeout=10
        )
    )


def tearDownModule():
    for httpd, _ in SERVERS.values():
        httpd.shutdown()
        httpd.server_close()


@tool()
def add(a: int, b: int) -> int:
    """Add two whole numbers."""
    return a + b


@tool()
def broken(x: str) -> str:
    """Always fails."""
    raise RuntimeError("disk full")


@tool(EXTERNAL)
def wire_money(to: str) -> str:
    """Send money."""
    return "sent"


class ToolTests(unittest.TestCase):
    def test_schema_from_type_hints(self):
        spec = add.spec()["function"]
        self.assertEqual(spec["name"], "add")
        self.assertEqual(
            spec["parameters"]["properties"]["a"], {"type": "integer"}
        )
        self.assertEqual(spec["parameters"]["required"], ["a", "b"])

    def test_outcomes(self):
        box = Toolbox([add, broken, wire_money])
        self.assertEqual(
            box.run("add", {"a": 2, "b": 3}),
            {"status": "OK", "result": 5},
        )
        self.assertEqual(box.run("format_disk", {})["status"], "DENIED")
        self.assertEqual(
            box.run("wire_money", {"to": "x"})["status"],
            "NEEDS_APPROVAL",
        )
        self.assertEqual(
            box.run("add", {"a": 2})["status"], "INVALID_INPUT"
        )
        self.assertEqual(
            box.run("add", {"a": "2", "b": 3})["status"],
            "INVALID_INPUT",
        )
        self.assertEqual(
            box.run("add", {"a": True, "b": 3})["status"],
            "INVALID_INPUT",
        )
        self.assertEqual(
            box.run("broken", {"x": "y"})["status"], "TOOL_ERROR"
        )


class ModelTests(unittest.TestCase):
    def test_plain_chat_reports_rehearsal(self):
        reply = model().chat([{"role": "user", "content": "hello"}])
        self.assertIn("REHEARSAL MODE", reply.text)
        self.assertGreater(reply.prompt_tokens, 0)

    def test_unreachable_server_is_a_clear_error(self):
        dead = ChatModel(
            Settings(base_url="http://127.0.0.1:9/v1", timeout=2)
        )
        with self.assertRaises(ModelError):
            dead.chat([{"role": "user", "content": "hi"}])

    def test_list_models(self):
        self.assertEqual(model().list_models(), ["rehearsal"])

    def test_embeddings_are_unit_length(self):
        vectors = model().embed(["birch smoke candle", "refund"])
        for v in vectors:
            self.assertAlmostEqual(sum(x * x for x in v), 1.0, places=6)


class AgentTests(unittest.TestCase):
    def test_agent_uses_tool_then_answers(self):
        agent = Agent("desk", "help", support_toolbox(), model())
        result = agent.run("What does MM-102 cost?")
        self.assertEqual(
            (result.status, result.reason), ("DONE", "ANSWERED")
        )
        self.assertEqual(
            result.steps[0]["tool_calls"][0]["name"], "get_product"
        )
        self.assertIn("$24", result.answer)

    def test_step_limit_stops_a_loop(self):
        agent = Agent(
            "desk",
            "help",
            support_toolbox(),
            model("loop"),
            Limits(max_steps=3, max_tool_calls=10),
        )
        result = agent.run("returns?")
        self.assertEqual(
            (result.status, result.reason), ("STOPPED", "STEP_LIMIT")
        )
        self.assertEqual(len(result.steps), 3)

    def test_tool_limit(self):
        agent = Agent(
            "desk",
            "help",
            support_toolbox(),
            model("loop"),
            Limits(max_steps=10, max_tool_calls=2),
        )
        self.assertEqual(agent.run("returns?").reason, "TOOL_LIMIT")

    def test_unknown_tool_is_denied_not_run(self):
        agent = Agent(
            "desk", "help", support_toolbox(), model("unknown_tool")
        )
        result = agent.run("hi")
        self.assertEqual(
            result.steps[0]["tool_calls"][0]["status"], "DENIED"
        )

    def test_model_down_is_failed(self):
        dead = ChatModel(
            Settings(base_url="http://127.0.0.1:9/v1", timeout=2)
        )
        result = Agent("desk", "help", model=dead).run("hi")
        self.assertEqual(result.status, "FAILED")
        self.assertTrue(result.reason.startswith("MODEL_UNAVAILABLE"))

    def test_time_limit(self):
        agent = Agent(
            "desk",
            "help",
            support_toolbox(),
            model("slow"),
            Limits(max_steps=5, max_seconds=1),
        )
        self.assertEqual(agent.run("returns?").reason, "TIME_LIMIT")


class JsonTests(unittest.TestCase):
    def test_fields_are_checked(self):
        data, problems = ask_json(
            model(), "sort", "email", {"category": str, "urgent": bool}
        )
        self.assertEqual(problems, [])
        self.assertEqual(set(data), {"category", "urgent"})

    def test_bad_json_is_reported(self):
        data, problems = ask_json(
            model("bad_json"), "sort", "email", {"category": str}
        )
        self.assertIsNone(data)
        self.assertIn("reply was not valid JSON", problems)


class FixedReplyModel:
    """A stand-in model that always answers with the same text."""

    def __init__(self, text: str):
        self.text, self.calls = text, 0

    def chat(self, messages, tools=None, json_mode=False, temperature=None):
        from workforce.llm import Reply

        self.calls += 1
        return Reply(text=self.text)


class JsonShapeRegressionTests(unittest.TestCase):
    """Regression: a reply of JSON null (or a list) must never pass."""

    def test_null_reply_is_a_problem_not_silent_none(self):
        fake = FixedReplyModel("null")
        data, problems = ask_json(fake, "sort", "email", {"category": str})
        self.assertIsNone(data)
        self.assertEqual(problems, ["reply was JSON but not an object"])
        self.assertEqual(fake.calls, 2)  # first try plus one retry

    def test_list_and_number_replies_are_problems(self):
        for text in ("[]", "42", '"text"'):
            data, problems = ask_json(
                FixedReplyModel(text), "s", "t", {"a": str}
            )
            self.assertIsNone(data)
            self.assertTrue(problems, text)


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.p = [
            Passage(
                "a#1", "A", "Refunds are issued within 5 business days."
            ),
            Passage(
                "b#1", "B", "We do not ship outside the United States."
            ),
        ]

    def test_search_finds_canada_answer(self):
        top = KeywordIndex(PASSAGES).search(
            "ship outside United States Canada"
        )
        self.assertEqual(top[0][1].id, "shipping#4")

    def test_good_citation(self):
        answer = {
            "status": "ANSWERED",
            "claims": [
                {
                    "text": "5 days",
                    "source": "a#1",
                    "quote": "issued within 5 business days",
                }
            ],
        }
        self.assertEqual(check_citations(answer, self.p), [])

    def test_invented_quote_is_caught(self):
        answer = {
            "status": "ANSWERED",
            "claims": [
                {
                    "text": "2 days",
                    "source": "a#1",
                    "quote": "issued within 2 business days",
                }
            ],
        }
        self.assertIn(
            "quote not found",
            check_citations(answer, self.p)[0].problem,
        )

    def test_wrong_source_unknown_id_and_short_quote(self):
        wrong = {
            "status": "ANSWERED",
            "claims": [
                {
                    "text": "x",
                    "source": "b#1",
                    "quote": "issued within 5 business days",
                }
            ],
        }
        self.assertTrue(check_citations(wrong, self.p))
        unknown = {
            "status": "ANSWERED",
            "claims": [{"text": "x", "source": "z#9", "quote": "a b c"}],
        }
        self.assertIn(
            "unknown passage",
            check_citations(unknown, self.p)[0].problem,
        )
        short = {
            "status": "ANSWERED",
            "claims": [
                {"text": "x", "source": "a#1", "quote": "Refunds"}
            ],
        }
        self.assertIn(
            "too short", check_citations(short, self.p)[0].problem
        )

    def test_unknown_needs_reason_and_status_must_be_known(self):
        self.assertEqual(
            check_citations(
                {"status": "UNKNOWN", "reason": "no info"}, self.p
            ),
            [],
        )
        self.assertTrue(check_citations({"status": "UNKNOWN"}, self.p))
        self.assertTrue(check_citations({"status": "MAYBE"}, self.p))

    def test_curly_quotes_and_dashes_match(self):
        self.assertEqual(normalize("don’t – ok"), "don't - ok")


class MemoryTests(unittest.TestCase):
    def test_survives_restart_and_forget(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "m.db"
            m = Memory(path)
            m.add_message("t1", "user", "hello")
            self.assertTrue(
                m.remember("t1", "likes birch", "chat", "Rosa")
            )
            self.assertFalse(
                m.remember("t1", "likes birch", "chat", "Rosa")
            )
            with self.assertRaises(ValueError):
                m.remember("t1", "x", "chat", " ")
            m.close()
            m = Memory(path)
            self.assertEqual(
                m.recent("t1"), [{"role": "user", "content": "hello"}]
            )
            self.assertEqual(m.facts_about("t1"), ["likes birch"])
            self.assertEqual(m.forget("t1"), 1)
            self.assertEqual(m.facts_about("t1"), [])
            m.close()


class ApprovalTests(unittest.TestCase):
    def test_exact_text_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = ApprovalBook(Path(tmp) / "a.jsonl")
            action = {"to": "a@example.com", "body": "Hi"}
            self.assertEqual(book.check(action).status, "HOLD_APPROVAL")
            book.approve(action, "Rosa")
            self.assertEqual(book.check(action).status, "APPROVED")
            self.assertEqual(
                book.check({"to": "a@example.com", "body": "Hi!"}).status,
                "HOLD_APPROVAL",
            )
            self.assertEqual(
                fingerprint({"b": 1, "a": 2}),
                fingerprint({"a": 2, "b": 1}),
            )
            book.reject(action, "Tom", "wrong address")
            self.assertEqual(book.check(action).status, "REJECTED")


class SkillTests(unittest.TestCase):
    def test_book_skills_are_valid(self):
        library = skills.load_all(ROOT / "skills")
        self.assertEqual(
            set(library),
            {"answer-from-policy", "write-product-listing"},
        )
        self.assertEqual(
            library["answer-from-policy"].extra["metadata"]["author"],
            "Alai Bek",
        )

    def test_bad_skills_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            cases = {
                "Bad-Name": "---\nname: Bad-Name\ndescription: x\n---\nbody",
                "other": "---\nname: not-other\ndescription: x\n---\nbody",
                "nodesc": "---\nname: nodesc\n---\nbody",
                "noheader": "just text",
            }
            for folder, text in cases.items():
                (Path(tmp) / folder).mkdir()
                (Path(tmp) / folder / "SKILL.md").write_text(text)
                self.assertTrue(
                    skills.validate(Path(tmp) / folder), folder
                )


class TeamTests(unittest.TestCase):
    product = CATALOG[0]

    def test_fact_checker(self):
        good = {
            "title": "Birch Smoke, 8 oz",
            "bullets": [
                "Birch and cedar.",
                "About 45 hours.",
                "Soy and coconut wax.",
            ],
        }
        self.assertEqual(fact_check_listing(good, self.product), [])
        bad = {
            "title": "The best candle",
            "bullets": ["Non-toxic.", "60 hours.", "x"],
        }
        problems = " ".join(fact_check_listing(bad, self.product))
        self.assertIn("'best'", problems)
        self.assertIn("'non-toxic'", problems)
        self.assertIn("number 60", problems)

    def test_desk_answers_with_checked_citation(self):
        out = support_desk(
            model(), KeywordIndex(PASSAGES), "Do you ship to Canada?"
        )
        self.assertEqual(out.status, "ANSWERED")
        self.assertEqual(out.output["claims"][0]["source"], "shipping#4")

    def test_desk_escalates_when_quotes_are_wrong(self):
        out = support_desk(
            model("wrong_quote"),
            KeywordIndex(PASSAGES),
            "Do you ship to Canada?",
        )
        self.assertEqual(out.status, "ESCALATED")
        self.assertEqual(out.attempts, 2)

    def test_manager_routes(self):
        m = Manager(model(), KeywordIndex(PASSAGES), CATALOG)
        self.assertEqual(
            m.handle({"kind": "listing", "sku": "mm-101"}).status,
            "DRAFT_READY",
        )
        self.assertEqual(
            m.handle({"kind": "listing", "sku": "MM-999"}).status,
            "ESCALATED",
        )
        self.assertEqual(
            m.handle({"kind": "invoice"}).status, "ESCALATED"
        )


class SecretTests(unittest.TestCase):
    def test_finds_pasted_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = "sk-" + "A1b2C3d4" * 4
            (Path(tmp) / "app.py").write_text(f'API_KEY = "{fake}"\n')
            (Path(tmp) / "ok.py").write_text(
                'key = os.environ["WORKFORCE_API_KEY"]\n'
            )
            hits = scan(tmp)
            self.assertTrue(hits)
            self.assertTrue(all(h[0].endswith("app.py") for h in hits))


@unittest.skipUnless(
    importlib.util.find_spec("mcp"), "MCP SDK not installed"
)
class McpTests(unittest.TestCase):
    def test_in_process_server(self):
        from mcp import Client

        spec = importlib.util.spec_from_file_location(
            "srv", ROOT / "mcp_shop_server.py"
        )
        server = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(server)

        async def run():
            async with Client(server.mcp) as client:
                names = sorted(
                    t.name for t in (await client.list_tools()).tools
                )
                product = await client.call_tool(
                    "get_product", {"sku": "MM-202"}
                )
                return names, product.structured_content

        names, product = asyncio.run(run())
        self.assertEqual(names, ["get_product", "search_policies"])
        self.assertEqual(product["name"], "Moss Garden")


if __name__ == "__main__":
    unittest.main()

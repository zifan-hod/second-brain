"""Offline Notion contract fixtures and real MCP stdio handshakes."""
import importlib.util
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/second-brain/skills/second-brain-kit/scripts"))
from sbcore.local import initialize, open_store, save
from sbcore.model import Problem, build, replay
from sbcore.notion import COLUMNS, TABLE, NotionStore, encode, request


def schema():
    return {"properties": {name: {"type": "title" if key == "title" else "rich_text"}
                           for key, name in COLUMNS.items()}}


def fixture(props):
    row = {"id": str(uuid4()), "properties": {}}
    for name, obj in props.items():
        kind, spans = next(iter(obj.items()))
        row["properties"][name] = {kind: [{"plain_text": span["text"]["content"]}
                                         for span in spans]}
    return row


class NotionContract(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.parent, self.source = str(uuid4()), str(uuid4())

    @patch("sbcore.notion.request")
    def test_create_read_write_retry(self, transport):
        rows = []
        def api(method, path, payload=None):
            if path.startswith("/blocks/"):
                return {"results": [], "has_more": False}
            if path == "/databases":
                self.assertEqual(payload["parent"]["page_id"], self.parent)
                self.assertEqual(len(payload["initial_data_source"]["properties"]), 11)
                return {"data_sources": [{"id": self.source}]}
            if path == "/data_sources/" + self.source:
                return schema()
            if path.endswith("/query"):
                return {"results": rows, "has_more": False}
            if path == "/pages":
                self.assertEqual(payload["parent"]["data_source_id"], self.source)
                row = fixture(payload["properties"])
                rows.append(row)
                return row
            raise AssertionError("Unexpected route")
        transport.side_effect = api
        initialize(self.home, parent=self.parent)
        save(self.home, kind="question", title="问一问", event="q1")
        duplicate = save(self.home, kind="question", title="问一问", event="q1")
        self.assertEqual(duplicate["status"], "duplicate")
        save(self.home, kind="review", card=duplicate["card"]["id"], grade="wrong")
        self.assertEqual(len(rows), 2)
        self.assertEqual(replay(open_store(self.home).read())[0]["mistakes"], 1)

    @patch("sbcore.notion.request")
    def test_query_pagination(self, transport):
        row = fixture(encode(build("note", "first")))
        transport.side_effect = [schema(), {"results": [row], "has_more": True, "next_cursor": "opaque"},
                                 {"results": [row], "has_more": False}]
        self.assertEqual(len(NotionStore(self.source).read()), 1)
        self.assertEqual(transport.call_args.args[2]["start_cursor"], "opaque")

    @patch("sbcore.notion.request")
    def test_stop_on_schema_drift(self, transport):
        transport.return_value = {"properties": {}}
        with self.assertRaisesRegex(Problem, "notion_schema_mismatch"):
            initialize(self.home, source=self.source)
        self.assertFalse((self.home / "config.json").exists())

    @patch("sbcore.notion.request")
    def test_no_duplicate_journals(self, transport):
        transport.return_value = {"results": [{"child_database": {"title": TABLE}}]}
        with self.assertRaisesRegex(Problem, "journal_exists"):
            initialize(self.home, parent=self.parent)
        self.assertEqual(transport.call_count, 1)

    @patch("sbcore.notion.request")
    def test_invalid_receipt(self, transport):
        transport.return_value = fixture(encode(build("note", "other")))
        with self.assertRaisesRegex(Problem, "verification_failed"):
            NotionStore(self.source).append(build("note", "attempt"))

    def test_empty_token(self):
        with patch.dict(os.environ, {"SECOND_BRAIN_NOTION_TOKEN": ""}):
            with self.assertRaisesRegex(Problem, "missing_token"):
                request("GET", "/data_sources/" + self.source)

    @patch("sbcore.notion.build_opener")
    def test_unknown_outcome_no_post_retry(self, factory):
        with patch.dict(os.environ, {"SECOND_BRAIN_NOTION_TOKEN": "example"}):
            send = factory.return_value.open
            send.side_effect = TimeoutError
            with self.assertRaisesRegex(Problem, "notion_result_unknown"):
                request("POST", "/pages", {})
            self.assertEqual(send.call_count, 1)


@unittest.skipUnless(importlib.util.find_spec("mcp"), "optional mcp package not installed")
class MCPIntegration(unittest.IsolatedAsyncioTestCase):
    async def test_real_stdio(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        with TemporaryDirectory() as dirname:
            root = Path(dirname)
            initialize(root, lang="en")
            for write in (False, True):
                args = [str(ROOT / "brain.py"), "--home", dirname, "mcp"]
                if write:
                    args.append("--allow-write")
                server = StdioServerParameters(command=sys.executable, args=args)
                async with stdio_client(server) as (reader, writer):
                    async with ClientSession(reader, writer) as client:
                        await client.initialize()
                        names = {tool.name for tool in (await client.list_tools()).tools}
                        expected = {"brain_search", "brain_stats", "brain_cards", "brain_resume", "brain_continue"}
                        self.assertEqual(names, expected | ({"brain_add", "brain_review", "brain_checkpoint"} if write else set()))
                        async def call(name, **kwargs):
                            result = await client.call_tool(name, kwargs)
                            self.assertFalse(result.isError)
                            return json.loads(result.content[0].text)
                        self.assertEqual((await call("brain_search"))["total"], 0)
                        self.assertEqual((await call("brain_continue"))["status"], "no_checkpoint")
                        if write:
                            cp = dict(project="Demo", goal="parse", done="empty file passed", next_step="test EOF",
                                      acceptance="EOF test passes", event="cp-1", mode="work")
                            self.assertEqual((await call("brain_checkpoint", **cp))["status"], "preview")
                            self.assertEqual((await call("brain_continue"))["status"], "no_checkpoint")
                            self.assertEqual((await call("brain_checkpoint", **cp, dry_run=False))["status"], "saved")
                            self.assertEqual((await call("brain_continue"))["project"], "Demo")
                            entry = dict(kind="question", title="Next card")
                            self.assertEqual((await call("brain_add", **entry))["status"], "preview")
                            self.assertEqual((await call("brain_cards"))["total"], 0)
                            receipt = await call("brain_add", **entry, dry_run=False)
                            self.assertEqual(receipt["status"], "saved")
                            self.assertEqual((await call("brain_cards"))["total"], 1)
                            review = await call("brain_review", card=receipt["card"]["id"],
                                                grade="wrong", dry_run=False)
                            self.assertEqual(review["card"]["mistakes"], 1)
                            self.assertEqual((await call("brain_stats"))["events"], 3)
                            self.assertIsNone((await call("brain_resume", project="none"))["handoff"])

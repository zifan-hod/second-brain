"""Notion data source transport. Keep tokens in the process environment only."""
from dataclasses import asdict
import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

from .model import Event, Problem, ordered

API = "https://api.notion.com/v1"
VERSION = "2025-09-03"
TABLE = "Second Brain Journal"
COLUMNS = {"title": "Title", "event_id": "Event", "at": "At", "kind": "Kind",
           "topic": "Topic", "project": "Project", "text": "Details",
           "next_step": "Next", "evidence": "Evidence", "grade": "Grade", "card": "Card"}


def uid(value):
    try:
        return str(UUID(value))
    except (AttributeError, TypeError, ValueError):
        raise Problem("invalid_notion_id") from None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(method, path, payload=None):
    token = os.getenv("SECOND_BRAIN_NOTION_TOKEN", "").strip()
    if not token:
        raise Problem("missing_token")
    body = json.dumps(payload).encode() if payload is not None else None
    req = Request(API + path, data=body, method=method, headers={
        "Content-Type": "application/json", "Authorization": "Bearer " + token,
        "Notion-Version": VERSION})
    opener = build_opener(NoRedirect())
    for retry in range(3):
        try:
            with opener.open(req, timeout=20) as response:
                data = json.load(response)
                if not isinstance(data, dict):
                    raise Problem("invalid_notion_response")
                return data
        except HTTPError as error:
            if error.code == 429 and retry < 2:
                wait = error.headers.get("Retry-After", "1")
                if wait.isdigit() and 0 < int(wait) <= 15:
                    time.sleep(int(wait))
                    continue
            raise Problem(f"notion_http_{error.code}") from None
        except (URLError, OSError, ValueError):
            raise Problem("notion_result_unknown") from None


def rich(value):
    return [{"type": "text", "text": {"content": value}}] if value else []


def encode(item):
    item.check()
    props = {}
    for key, value in asdict(item).items():
        kind = "title" if key == "title" else "rich_text"
        props[COLUMNS[key]] = {kind: rich(value)}
    return props


def decode(page):
    try:
        result = {}
        for key, name in COLUMNS.items():
            kind = "title" if key == "title" else "rich_text"
            spans = page["properties"][name][kind]
            result[key] = "".join(chunk["plain_text"] for chunk in spans)
        return Event.parse(result)
    except (KeyError, TypeError):
        raise Problem("invalid_notion_row") from None


class NotionStore:
    def __init__(self, source):
        self.source = uid(source)

    @staticmethod
    def create(parent):
        parent = uid(parent)
        # Refuse to adopt a same-name journal or silently duplicate a previous attempt.
        cursor, seen = None, set()
        while True:
            suffix = "?" + urlencode({"page_size": 100, **({"start_cursor": cursor} if cursor else {})})
            page = request("GET", f"/blocks/{parent}/children{suffix}")
            if not isinstance(page.get("results"), list):
                raise Problem("invalid_notion_response")
            for block in page["results"]:
                if block.get("child_database", {}).get("title") == TABLE:
                    raise Problem("journal_exists")
            if not page.get("has_more"):
                break
            cursor = page.get("next_cursor")
            if not cursor or cursor in seen:
                raise Problem("invalid_notion_cursor")
            seen.add(cursor)
        props = {v: {"title" if k == "title" else "rich_text": {}} for k, v in COLUMNS.items()}
        result = request("POST", "/databases", {
            "parent": {"type": "page_id", "page_id": parent},
            "title": rich(TABLE), "initial_data_source": {"properties": props}})
        sources = result.get("data_sources", [])
        if len(sources) != 1 or "id" not in sources[0]:
            raise Problem("check_new_database")
        return uid(sources[0]["id"])

    def validate(self):
        info = request("GET", f"/data_sources/{self.source}")
        props = info.get("properties") or {}
        for key, name in COLUMNS.items():
            if props.get(name, {}).get("type") != ("title" if key == "title" else "rich_text"):
                raise Problem("notion_schema_mismatch")

    def read(self):
        self.validate()
        payload, events, cursors = {"page_size": 100}, [], set()
        while True:
            page = request("POST", f"/data_sources/{self.source}/query", payload)
            if not isinstance(page.get("results"), list):
                raise Problem("invalid_notion_response")
            for row in page["results"]:
                if not row.get("archived") and not row.get("in_trash"):
                    events.append(decode(row))
            if not page.get("has_more"):
                return ordered(events)
            cursor = page.get("next_cursor")
            if not cursor or cursor in cursors:
                raise Problem("invalid_notion_cursor")
            cursors.add(cursor)
            payload = dict(page_size=100, start_cursor=cursor)

    def append(self, item):
        parent = {"type": "data_source_id", "data_source_id": self.source}
        page = request("POST", "/pages", {"parent": parent, "properties": encode(item)})
        if not page.get("id") or decode(page) != item:
            raise Problem("verification_failed")

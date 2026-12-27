"""Immutable learning events, replayable review schedules and progress reports."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import json
import re
import unicodedata
from uuid import NAMESPACE_URL, uuid5

KINDS = ("note", "idea", "question", "mistake", "experiment", "handoff", "job", "reflection")
GRADES = ("wrong", "assisted", "independent")
INTERVALS = (1, 3, 7, 14, 30)
LIMITS = {"title": 180, "topic": 80, "project": 120, "text": 1600,
          "next_step": 600, "evidence": 500}
PRIVATE = re.compile(
    r"-----BEGIN [^\n]*PRIVATE KEY-----|(?:gh[pousr]_|github_pat_|ntn_|sk-(?:proj-)?)[\w-]{16,}"
    r"|https?://[^\s/]+:[^\s/]+@|(?:authorization\s*:\s*bearer|(?:password|api[_-]?key|token)\s*[:=])\s*\S{6,}",
    re.I,
)


class Problem(ValueError):
    """A short public error code without raw input, credentials or provider responses."""


def normalized(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def digest(*parts):
    data = json.dumps(parts, ensure_ascii=False, separators=(",", ":"))
    return uuid5(NAMESPACE_URL, "second-brain-kit/v1/" + data).hex[:24]


def check_text(key, value):
    if not isinstance(value, str) or len(value) > LIMITS[key] or "\0" in value:
        raise Problem("invalid_" + key)
    if key != "text" and any(c in value for c in "\n\r"):
        raise Problem("invalid_" + key)
    if PRIVATE.search(value):
        raise Problem("possible_secret")
    return value.strip().replace("\r\n", "\n").replace("\r", "\n")


def instant():
    return datetime.now().astimezone()


def timestamp(text):
    try:
        time = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        raise Problem("invalid_timestamp") from None
    if time.tzinfo is None:
        raise Problem("timezone_required")
    return time


@dataclass(frozen=True)
class Event:
    event_id: str
    at: str
    kind: str
    title: str
    topic: str = ""
    project: str = ""
    text: str = ""
    next_step: str = ""
    evidence: str = ""
    grade: str = ""
    card: str = ""

    @property
    def day(self):
        return timestamp(self.at).date()

    def check(self):
        for k, v in asdict(self).items():
            if not isinstance(v, str):
                raise Problem("invalid_event")
            if k in LIMITS:
                if check_text(k, v) != v:
                    raise Problem("invalid_event")
        if not re.fullmatch("[a-f0-9]{24}", self.event_id) or not self.title.strip():
            raise Problem("invalid_event")
        timestamp(self.at)
        if self.kind not in (*KINDS, "review"):
            raise Problem("invalid_kind")
        if self.kind == "handoff" and not (self.project and self.text and self.next_step):
            raise Problem("missing_handoff_fields")
        if self.kind == "review":
            if self.grade not in GRADES or not re.fullmatch("[a-f0-9]{24}", self.card):
                raise Problem("invalid_review")
        elif self.grade or self.card:
            raise Problem("invalid_event")
        return self

    def payload(self):
        return {k: v for k, v in asdict(self).items() if k not in ("event_id", "at")}

    @classmethod
    def parse(cls, obj):
        try:
            return cls(**obj).check()
        except (TypeError, AttributeError):
            raise Problem("invalid_event") from None


def build(kind, title, *, topic="", project="", text="", next_step="", evidence="",
          grade="", card="", event="", now=None):
    now = now or instant()
    fields = {k: check_text(k, v) for k, v in dict(
        title=title, topic=topic, project=project, text=text,
        next_step=next_step, evidence=evidence).items()}
    if not isinstance(event, str) or (event and not re.fullmatch(r"[\w.:-]{1,100}", event)):
        raise Problem("invalid_event_key")
    # A retry is identical on the same calendar day. A caller-supplied key is
    # stable across midnight. Reusing a key for different content is a conflict.
    key = (digest("key", event) if event else
           digest("auto", now.date().isoformat(), kind, fields, card, grade))
    return Event(key, now.isoformat(timespec="microseconds"), kind,
                 grade=grade, card=card, **fields).check()


def learning_key(e):
    return tuple(normalized(s) for s in (e.project, e.topic, e.title))


def ordered(events):
    unique = {}
    for e in events:
        if e.event_id in unique:
            if e.payload() != unique[e.event_id].payload():
                raise Problem("event_conflict")
            continue
        unique[e.event_id] = e
    return sorted(unique.values(), key=lambda x: (timestamp(x.at), x.kind == "review", x.event_id))


def replay(events):
    """Questions and mistakes about one exact concept share a single logical card."""
    cards, ids = {}, {}
    for e in ordered(events):
        if e.kind not in ("question", "mistake", "review"):
            continue
        if e.kind == "review":
            if e.card not in ids or learning_key(e) != ids[e.card]:
                raise Problem("orphan_review")
            card = cards[ids[e.card]]
        else:
            key = learning_key(e)
            ids[e.event_id] = key
            card = cards.setdefault(key, dict(id=e.event_id, title=e.title, topic=e.topic,
                                              project=e.project, mistakes=0, streak=0,
                                              status="open", due=e.day.isoformat(), last=e.at,
                                              context=e.text))
        card["last"] = e.at
        if e.text:
            card["context"] = e.text
        result = "wrong" if e.kind == "mistake" else e.grade
        if not result:
            continue
        card["status"] = result
        if result == "independent":
            card["streak"] += 1
            wait = INTERVALS[min(len(INTERVALS), card["streak"]) - 1]
        else:
            card["streak"] = 0
            card["mistakes"] += int(result == "wrong")
            wait = 1
        card["due"] = (e.day + timedelta(days=wait)).isoformat()
    return list(cards.values())


def card_lookup(events, card_id):
    if not isinstance(card_id, str) or not re.fullmatch(r"[a-f0-9]{6,24}", card_id):
        raise Problem("card_not_found_or_ambiguous")
    hits = [c for c in replay(events) if c["id"].startswith(card_id)]
    if len(hits) != 1:
        raise Problem("card_not_found_or_ambiguous")
    return hits[0]


def prepare(events, *, kind, title="", topic="", project="", text="", next_step="",
            evidence="", grade="", card="", event="", now=None):
    if kind == "review":
        c = card_lookup(events, card)
        title, topic, project, card = c["title"], c["topic"], c["project"], c["id"]
    item = build(kind, title, topic=topic, project=project, text=text, next_step=next_step,
                 evidence=evidence, grade=grade, card=card, event=event, now=now)
    same = next((x for x in events if x.event_id == item.event_id), None)
    if same and same.payload() != item.payload():
        raise Problem("event_conflict")
    updated = replay([*events, item])
    card_info = next((x for x in updated if learning_key(item) ==
                      tuple(normalized(x[n]) for n in ("project", "topic", "title"))), None)
    return same or item, same is not None, card_info if kind in ("question","mistake","review") else None


def checkpoint_fields(project, *, goal, done, next_step, acceptance, constraints="", remaining="",
                      evidence="", mode="chat", event=""):
    """Keep checkpoints backward compatible with the existing handoff journal schema."""
    if mode not in ("chat", "work", "codex", "dot"):
        raise Problem("invalid_mode")
    if not all(isinstance(v, str) and v.strip() for v in (project, goal, done, next_step, acceptance)):
        raise Problem("missing_checkpoint_fields")
    text = "\n".join((f"Mode: {mode}", f"Goal: {goal.strip()}",
                      f"Constraints: {constraints.strip() or '(not recorded)'}",
                      f"Completed: {done.strip()}", f"Remaining: {remaining.strip() or '(not recorded)'}",
                      f"Acceptance: {acceptance.strip()}"))
    # prepare/build enforce the existing field limits and possible-secret checks.
    return dict(kind="handoff", title="Checkpoint", project=project, text=text,
                next_step=next_step, evidence=evidence, event=event)


def matches(row, topic="", project=""):
    return all(not val or normalized(row[key]) == normalized(val)
               for key, val in (("topic", topic), ("project", project)))


def query(events, *, action="search", topic="", project="", query="", days=7, limit=10, today=None):
    if not 1 <= limit <= 100 or not 1 <= days <= 3660:
        raise Problem("invalid_range")
    today = today or instant().date()
    all_rows = ordered(events)
    rows = [e for e in all_rows if matches(asdict(e), topic, project)]
    if action == "search":
        hits = [asdict(e) for e in reversed(rows) if normalized(query) in normalized(
            " ".join([e.title, e.topic, e.project, e.text, e.evidence, e.next_step]))]
        return {"total": len(hits), "events": hits[:limit]}
    if action == "continuity":
        # Unnamed continuation may choose the sole project; never guess between multiple projects.
        latest = {}
        for item in reversed(all_rows):
            if item.kind == "handoff":
                latest.setdefault(normalized(item.project), item)
        candidates = [{"project": e.project, "at": e.at, "event_id": e.event_id}
                      for e in latest.values()]
        if not normalized(project):
            if len(candidates) != 1:
                return {"status": "choose_project" if candidates else "no_checkpoint",
                        "total": len(candidates), "projects": candidates[:limit]}
            project = candidates[0]["project"]
        item = latest.get(normalized(project))
        if item is None:
            return {"status": "no_checkpoint", "project": project,
                    "total": len(candidates), "projects": candidates[:limit]}
        newer = [asdict(e) for e in reversed(all_rows)
                 if e.kind == "experiment" and normalized(e.project) == normalized(project)
                 and timestamp(e.at) > timestamp(item.at)]
        return {"status": "ready", "project": item.project, "checkpoint": asdict(item),
                "newer_experiments": newer[:limit], "newer_total": len(newer)}
    if action == "resume":
        if not normalized(project):
            raise Problem("missing_project")
        relevant = [e for e in reversed(rows) if e.kind in ("experiment", "handoff")]
        handoff = next((asdict(e) for e in relevant if e.kind == "handoff"), None)
        return {"handoff": handoff, "experiments": [asdict(e) for e in relevant
                                                    if e.kind == "experiment"][:limit]}
    cards = [c for c in replay(all_rows) if matches(c, topic, project)]
    cards.sort(key=lambda c: (c["due"], -c["mistakes"], c["title"]))
    due = [c for c in cards if c["due"] <= today.isoformat()]
    if action in ("due", "cards"):
        chosen = due if action == "due" else cards
        return {"today": today.isoformat(), "total": len(chosen), "cards": chosen[:limit]}
    if action != "stats":
        raise Problem("invalid_action")
    start = today - timedelta(days=days - 1)
    period = [e for e in rows if start <= e.day <= today]
    topics = defaultdict(lambda: Counter(events=0, wrong=0, independent=0, assisted=0))
    for item in period:
        bucket = topics[item.topic or "—"]
        bucket["events"] += 1
        if item.kind == "mistake":
            bucket["wrong"] += 1
        elif item.kind == "review":
            bucket[item.grade] += 1
    return {"from": start.isoformat(), "to": today.isoformat(), "events": len(period),
            "kinds": dict(Counter(e.kind for e in period)), "topics": dict(topics),
            "cards_now": len(cards), "due_now": len(due),
            "evidence": [dict(title=e.title, evidence=e.evidence, at=e.at)
                         for e in reversed(period) if e.evidence][:limit]}

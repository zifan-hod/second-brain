"""Local profile and append-only Markdown journal. All paths are caller-selected."""
from contextlib import contextmanager
from dataclasses import asdict
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .model import Event, Problem, check_text, ordered, prepare, replay


def home_path(home=None):
    value = home or os.getenv("SECOND_BRAIN_HOME") or (Path.home() / ".second-brain")
    return Path(value).expanduser().absolute()


def safe_dir(path, create=False):
    if path.is_symlink():
        raise Problem("unsafe_path")
    if create:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not path.is_dir():
        raise Problem("not_initialized")


@contextmanager
def exclusive(home):
    lock = home / ".write.lock"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise Problem("busy") from None
    os.close(fd)
    try:
        yield
    finally:
        lock.unlink()


def write_new(path, data):
    if path.exists() or path.is_symlink():
        raise Problem("file_exists")
    pending = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            pending = Path(tmp.name)
            tmp.write(data.encode("utf-8"))
            tmp.flush()
            os.fsync(tmp.fileno())
        if path.exists() or path.is_symlink():
            raise Problem("file_exists")
        # Atomic no-clobber creation on filesystems that support hard links.
        try:
            os.link(pending, path)
        except FileExistsError:
            raise Problem("file_exists") from None
        except OSError:
            # Some external drives do not support hard links.
            with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as out:
                out.write(data.encode("utf-8"))
                out.flush()
                os.fsync(out.fileno())
    finally:
        if pending:
            pending.unlink(missing_ok=True)


def render(item):
    attrs = asdict(item)
    content = attrs.pop("text")
    title = attrs.pop("title")
    meta = json.dumps(attrs, ensure_ascii=False, indent=2)
    return f"---\n{meta}\n---\n\n# {title}\n\n{content}\n"


def parse_file(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
        raise Problem("invalid_markdown")
    try:
        raw = path.read_text(encoding="utf-8")
        meta, sep, body = raw.removeprefix("---\n").partition("\n---\n\n# ")
        if not raw.startswith("---\n") or not sep:
            raise Problem("invalid_markdown")
        title, sep, text = body.partition("\n\n")
        data = json.loads(meta)
        if not isinstance(data, dict) or not sep or path.stem != data.get("event_id"):
            raise Problem("invalid_markdown")
        return Event.parse({**data, "title": title, "text": text.rstrip("\n")})
    except (json.JSONDecodeError, UnicodeError):
        raise Problem("invalid_markdown") from None


class MarkdownStore:
    def __init__(self, home):
        self.path = home / "entries"
        safe_dir(self.path)

    def read(self):
        safe_dir(self.path)
        return ordered(parse_file(p) for p in self.path.glob("*.md"))

    def append(self, item):
        item.check()
        safe_dir(self.path)
        path = self.path / (item.event_id + ".md")
        write_new(path, render(item))
        if parse_file(path) != item:
            raise Problem("verification_failed")


def settings(home):
    safe_dir(home)
    path = home / "config.json"
    if path.is_symlink():
        raise Problem("unsafe_path")
    if not path.is_file():
        raise Problem("not_initialized")
    try:
        cfg = json.loads(path.read_text("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        raise Problem("invalid_profile") from None
    if (not isinstance(cfg, dict) or cfg.get("version") != 1 or
            cfg.get("lang") not in ("zh", "en") or cfg.get("storage") not in ("markdown", "notion")
            or not isinstance(cfg.get("topics"), list)
            or not all(isinstance(t, str) for t in cfg["topics"])):
        raise Problem("invalid_profile")
    if cfg["storage"] == "notion" and not cfg.get("source"):
        raise Problem("invalid_profile")
    return cfg


def initialize(home, lang=None, topics=None, goal=None, parent=None, source=None):
    if parent and source:
        raise Problem("choose_one_target")
    if lang and lang not in ("zh", "en"):
        raise Problem("invalid_profile")
    if topics is not None:
        topics = list(dict.fromkeys(check_text("topic", t) for t in topics if t.strip()))
    if goal is not None:
        goal = check_text("next_step", goal)
    conf = home / "config.json"
    safe_dir(home, create=True)
    with exclusive(home):
        if conf.exists() or conf.is_symlink():
            current = settings(home)
            requested = dict(lang=lang, topics=topics, goal=goal)
            if parent or source:
                from .notion import uid
                requested.update(storage="notion")
                requested["parent" if parent else "source"] = uid(parent or source)
            if any(value is not None and current.get(k) != value for k, value in requested.items()):
                raise Problem("different_profile")
            return {"status": "exists", "storage": current["storage"], "lang": current["lang"]}
        cfg = dict(version=1, lang=lang or "zh", topics=topics or [], goal=goal or "",
                   storage="markdown")
        if parent or source:
            from .notion import NotionStore, uid
            if parent:
                cfg["parent"] = uid(parent)
                source = NotionStore.create(cfg["parent"])
            store = NotionStore(source)
            store.validate()
            cfg.update(storage="notion", source=store.source)
        else:
            safe_dir(home / "entries", create=True)
        write_new(conf, json.dumps(cfg, ensure_ascii=False, indent=2) + "\n")
        return {"status": "created", "storage": cfg["storage"], "lang": cfg["lang"]}


def open_store(home):
    cfg = settings(home)
    if cfg["storage"] == "notion":
        from .notion import NotionStore
        return NotionStore(cfg["source"])
    return MarkdownStore(home)


def save(home, *, dry_run=False, **fields):
    store = open_store(home)

    def run():
        events = store.read()
        item, exists, card = prepare(events, **fields)
        if not dry_run and not exists:
            store.append(item)
        action = "duplicate" if exists else "preview" if dry_run else "saved"
        return {"status": action, "event": asdict(item), "card": card}
    if dry_run:
        return run()
    with exclusive(home):
        return run()


def backup(home, target):
    store = open_store(home)
    items = store.read()
    replay(items)
    data = dict(format="second-brain-v1", events=[asdict(e) for e in items])
    write_new(Path(target), json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return dict(status="exported", events=len(items))


def restore(home, path, apply=False):
    if Path(path).is_symlink():
        raise Problem("unsafe_path")
    try:
        data = json.loads(Path(path).read_text("utf-8"))
        if not isinstance(data, dict) or data.get("format") != "second-brain-v1":
            raise Problem("invalid_backup")
        incoming = ordered(Event.parse(obj) for obj in data["events"])
    except (json.JSONDecodeError, UnicodeError, KeyError, TypeError):
        raise Problem("invalid_backup") from None
    store = open_store(home)

    def merge():
        original = store.read()
        merged = ordered([*original, *incoming])
        replay(merged)
        known = {e.event_id for e in original}
        additions = [e for e in merged if e.event_id not in known]
        if apply:
            for event in additions:
                store.append(event)
        return dict(status="imported" if apply else "preview", new=len(additions),
                    unchanged=len(incoming) - len(additions))
    if not apply:
        return merge()
    with exclusive(home):
        return merge()

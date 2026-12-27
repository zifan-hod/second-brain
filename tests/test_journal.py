"""Behavior checks use disposable profiles and no network."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins/second-brain/skills/second-brain-kit/scripts"
sys.path.insert(0, str(SCRIPTS))
from sbcore.local import backup, exclusive, initialize, open_store, restore, save, settings
from sbcore.model import Problem, query, replay
from sbcore.evidence import git_snapshot, github_snapshot


class Journal(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.home = self.base / "private vault"
        initialize(self.home, lang="zh", topics=["编程"], goal="独立完成每日实验")
        self.start = datetime(2026, 3, 5, 23, 50, tzinfo=timezone(timedelta(hours=8)))

    def read(self):
        return open_store(self.home).read()

    def add(self, day=0, **fields):
        return save(self.home, now=self.start + timedelta(days=day), **fields)

    def test_init_same_and_changed(self):
        self.assertEqual(initialize(self.home)["status"], "exists")
        with self.assertRaisesRegex(Problem, "different_profile"):
            initialize(self.home, lang="en")
        self.assertEqual(settings(self.home)["topics"], ["编程"])

    def test_can_read_markdown(self):
        self.add(kind="note", title="A 💡", text="中文\n\n# One\n\n---\n\nTwo")
        file = next((self.home / "entries").glob("*.md"))
        self.assertIn("# A 💡", file.read_text("utf-8"))
        self.assertEqual(self.read()[0].text, "中文\n\n# One\n\n---\n\nTwo")
        if os.name != "nt":
            self.assertEqual(file.stat().st_mode & 0o077, 0)

    def test_corrupt_entry_does_not_get_overwritten(self):
        self.add(kind="note", title="hello")
        file = next((self.home / "entries").glob("*.md"))
        file.write_text("edited by hand", encoding="utf-8")
        with self.assertRaisesRegex(Problem, "invalid_markdown"):
            self.add(kind="note", title="different")
        self.assertEqual(file.read_text(), "edited by hand")

    def test_exact_replay_and_new_attempt(self):
        item = self.add(kind="mistake", title="JOIN", topic="SQL", event="e1")
        self.assertEqual(self.add(1, kind="mistake", title="JOIN", topic="SQL", event="e1")["status"], "duplicate")
        self.add(1, kind="mistake", title=" join ", topic="ＳＱＬ", event="e2")
        cards = replay(self.read())
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]["mistakes"], 2)
        self.assertEqual(item["card"]["id"], cards[0]["id"])

    def test_different_contexts(self):
        self.add(kind="mistake", project="First", title="case")
        self.add(kind="mistake", project="Second", title="case")
        self.assertEqual(len(replay(self.read())), 2)

    def test_wrong_assisted_independent(self):
        item = self.add(kind="question", title="slice")
        card = item["card"]["id"]
        self.assertEqual(item["card"]["mistakes"], 0)
        for i, (grade, days) in enumerate([("wrong", 1), ("assisted", 1), ("independent", 1),
                                           ("independent", 3), ("independent", 7),
                                           ("independent", 14), ("independent", 30),
                                           ("independent", 30), ("wrong", 1)], 1):
            c = self.add(i, kind="review", card=card[:8], grade=grade)["card"]
            self.assertEqual(c["due"], (self.start.date() + timedelta(days=i + days)).isoformat())
        self.assertEqual((c["mistakes"], c["streak"]), (2, 0))

    def test_due_local_day_and_stats(self):
        self.add(kind="question", title="alpha", topic="code")
        self.add(kind="mistake", title="beta", topic="code")
        self.add(1, kind="experiment", title="future")
        data = query(self.read(), action="due", today=self.start.date())
        self.assertEqual([i["title"] for i in data["cards"]], ["alpha"])
        self.assertEqual(query(self.read(), action="stats", days=1, today=self.start.date())["events"], 2)
        self.assertEqual(query(self.read(), action="search", topic="CODE")["total"], 2)

    def test_dry_run_does_not_persist(self):
        result = self.add(kind="question", title="demo", dry_run=True)
        self.assertEqual(result["status"], "preview")
        self.assertFalse(self.read())
        self.assertFalse((self.home / ".write.lock").exists())

    def test_missing_card_and_mismatched_key(self):
        with self.assertRaises(Problem):
            self.add(kind="review", card="aaaaaa", grade="wrong")
        self.add(kind="note", title="abc", event="one")
        with self.assertRaisesRegex(Problem, "event_conflict"):
            self.add(kind="note", title="xyz", event="one")
        self.assertEqual(len(self.read()), 1)

    def test_query_range_and_unsafe_content(self):
        for bad in ["", "two\nlines", "password=" + "m" * 14, "a" * 181]:
            with self.assertRaises(Problem):
                self.add(kind="note", title=bad)
        with self.assertRaises(Problem):
            query([], days=0)

    def test_lock(self):
        with exclusive(self.home), self.assertRaisesRegex(Problem, "busy"):
            self.add(kind="idea", title="X")

    def test_handoff_and_project_scope(self):
        with self.assertRaises(Problem):
            self.add(kind="handoff", title="no project")
        for i, project in enumerate(["Parser", "other", "Parser"]):
            self.add(i, kind="handoff", title=str(i), project=project,
                     text="input verified", next_step="test EOF")
        self.add(3, kind="experiment", title="EOF", project="parser", evidence="passed")
        result = query(self.read(), action="resume", project="Parser")
        self.assertEqual(result["handoff"]["title"], "2")
        self.assertEqual(len(result["experiments"]), 1)
        self.assertIsNone(query(self.read(), action="resume", project="none")["handoff"])

    def test_continuity_uses_latest_and_never_guesses(self):
        self.assertEqual(query(self.read(), action="continuity")["status"], "no_checkpoint")
        self.add(kind="experiment", project="A", title="old", evidence="not current")
        self.add(1, kind="handoff", project="A", title="Checkpoint", text="goal", next_step="next")
        self.add(2, kind="experiment", project="a", title="new", evidence="passed")
        result = query(self.read(), action="continuity")
        self.assertEqual(result["project"], "A")
        self.assertEqual([e["title"] for e in result["newer_experiments"]], ["new"])
        self.add(3, kind="handoff", project="B", title="Checkpoint", text="other", next_step="test")
        result = query(self.read(), action="continuity")
        self.assertEqual(result["status"], "choose_project")
        self.assertEqual([e["project"] for e in result["projects"]], ["B", "A"])
        self.assertNotIn("text", result["projects"][0])
        self.assertEqual(query(self.read(), action="continuity", project="a")["project"], "A")
        self.assertEqual(query(self.read(), action="continuity", project="AB")["status"], "no_checkpoint")

    def test_checkpoint_cross_process_cli(self):
        args = [sys.executable, str(ROOT / "brain.py"), "--home", str(self.home), "--json"]
        def call(*parts):
            return json.loads(subprocess.run([*args, *parts], capture_output=True, check=True).stdout)
        cp = ["checkpoint", "Demo", "--goal", "parser", "--done", "empty test passes", "--next", "test EOF",
              "--acceptance", "EOF returns empty result", "--constraints", "no network", "--remaining", "EOF untested",
              "--evidence", "test report", "--event", "cp1", "--mode", "codex"]
        self.assertEqual(call(*cp)["status"], "preview")
        self.assertEqual(call("continue")["status"], "no_checkpoint")
        self.assertEqual(call(*cp, "--apply")["status"], "saved")
        self.assertEqual(call(*cp, "--apply")["status"], "duplicate")
        resumed = call("continue", "Demo")["checkpoint"]
        self.assertIn("Mode: codex", resumed["text"])
        self.assertIn("Acceptance: EOF returns empty result", resumed["text"])
        self.assertEqual(resumed["next_step"], "test EOF")
        self.assertEqual(len(self.read()), 1)
        self.assertEqual(call("resume", "Demo")["handoff"], resumed)
        bad = subprocess.run([*args, *cp, "--event", "cp2", "--goal", "password=invalid-secret-test", "--apply"], capture_output=True)
        self.assertEqual(bad.returncode, 2)
        self.assertNotIn(b"invalid-secret-test", bad.stderr)
        self.assertEqual(len(self.read()), 1)

    def test_transfer(self):
        first = self.add(kind="mistake", title="card")
        self.add(1, kind="review", card=first["card"]["id"], grade="independent")
        self.add(2, kind="handoff", project="lib", title="now", text="ok", next_step="more")
        dest = self.base / "new"
        initialize(dest, lang="en")
        path = self.base / "backup.json"
        backup(self.home, path)
        with self.assertRaisesRegex(Problem, "file_exists"):
            backup(self.home, path)
        self.assertEqual(restore(dest, path)["new"], 3)
        self.assertEqual(open_store(dest).read(), [])
        self.assertEqual(restore(dest, path, apply=True)["new"], 3)
        self.assertEqual(restore(dest, path, apply=True)["new"], 0)
        restored = open_store(dest).read()
        self.assertEqual(self.read(), restored)
        self.assertEqual(replay(self.read()), replay(restored))

    def test_bad_import_is_all_checked_first(self):
        self.add(kind="note", title="keep")
        path = self.base / "b.json"
        backup(self.home, path)
        doc = json.loads(path.read_text())
        doc["events"].append({"bad": "data"})
        path.write_text(json.dumps(doc))
        with self.assertRaises(Problem):
            restore(self.home, path, True)
        self.assertEqual(len(self.read()), 1)

    def test_snapshot_local(self):
        root = self.base / "repo"
        root.mkdir()
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        (root / "private.txt").write_text("test")
        self.assertIsNone(git_snapshot(root)["head"])
        self.assertEqual(git_snapshot(root)["untracked_entries"], 1)
        subprocess.run(["git", "-C", str(root), "add", "private.txt"], check=True)
        (root / "private.txt").write_text("test 2")
        snap = git_snapshot(root)
        self.assertEqual((snap["staged"], snap["unstaged"]), (1, 1))
        self.assertNotIn("private", json.dumps(snap))
        sub = root / "sub"
        sub.mkdir()
        with self.assertRaisesRegex(Problem, "choose_repository_root"):
            git_snapshot(sub)

    @patch("sbcore.evidence.build_opener")
    def test_github_metadata_only(self, opener):
        response = opener.return_value.open.return_value.__enter__.return_value
        response.read.return_value = json.dumps([{"sha":"a"*40, "author":"ignored"}]).encode()
        result = github_snapshot("example/demo")
        self.assertEqual(result["head"], "a"*12)
        self.assertNotIn("ignored", json.dumps(result))
        for s in ("u/..", "a/b?key=x", "https://example.invalid"):
            with self.assertRaises(Problem):
                github_snapshot(s)

    def test_source_and_standalone(self):
        target = self.base / "skills"
        install = [sys.executable, str(ROOT / "install.py"), "--skills-dir", str(target)]
        subprocess.run([*install, "--dry-run"], check=True, capture_output=True)
        self.assertFalse(target.exists())
        for _ in range(2):
            subprocess.run(install, check=True, capture_output=True)
        copied = target / "second-brain-kit/scripts/brain.py"
        for path in [ROOT / "brain.py", copied]:
            cmd = [sys.executable, str(path), "--home", str(self.home), "--json"]
            p = subprocess.run([*cmd, "add", "note", "Card 1", "--event", "x"],
                               capture_output=True, check=True)
            self.assertIn(json.loads(p.stdout)["status"], ("saved", "duplicate"))
        copied.write_text("custom")
        self.assertEqual(subprocess.run(install, capture_output=True).returncode, 2)
        self.assertEqual(copied.read_text(), "custom")
        self.assertEqual(len(self.read()), 1)


if __name__ == "__main__":
    unittest.main()

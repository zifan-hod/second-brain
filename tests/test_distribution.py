"""Verify packaged resources, private-data boundaries and bilingual launch commands."""
from pathlib import Path
import json
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/second-brain"
KIT = PLUGIN / "skills/second-brain-kit"


class Distribution(unittest.TestCase):
    def test_manifests(self):
        market = json.loads((ROOT / ".agents/plugins/marketplace.json").read_text("utf8"))
        agent = json.loads((PLUGIN / "plugin.json").read_text("utf8"))
        legacy = json.loads((PLUGIN / ".codex-plugin/plugin.json").read_text("utf8"))
        item = market["plugins"][0]
        self.assertEqual(ROOT / item["source"]["path"], PLUGIN)
        self.assertEqual(item["name"], legacy["name"])
        self.assertEqual(agent["name"], item["name"])
        self.assertEqual(agent["version"], legacy["version"])
        self.assertEqual(agent["license"], "MIT")
        self.assertEqual((KIT / "LICENSE").read_bytes(), (ROOT / "LICENSE").read_bytes())
        self.assertTrue((PLUGIN / legacy["onboardingSkill"]).is_file())
        self.assertIn("name: second-brain-kit", (KIT / "SKILL.md").read_text("utf8"))

    def test_personal_profiles_never_inside_package(self):
        for name in ("config.json", ".env", "entries", ".write.lock"):
            self.assertEqual(list(PLUGIN.rglob(name)), [])

    def test_bilingual_cli_and_dry_run(self):
        with TemporaryDirectory() as tmp:
            for lang, word in (("zh", "已创建"), ("en", "created")):
                cmd = [sys.executable, str(ROOT / "brain.py"), "--home", str(Path(tmp) / lang)]
                def invoke(*args):
                    return subprocess.run(cmd + list(args), check=True, capture_output=True,
                                          text=True, encoding="utf-8").stdout
                self.assertIn(word, invoke("init", "--lang", lang))
                self.assertIn("preview", invoke("--json", "add", "note", "测试", "--dry-run"))
                self.assertEqual(json.loads(invoke("--json", "search"))["total"], 0)
                invoke("add", "note", "测试", "--text", "one\r\ntwo")
                result = json.loads(invoke("--json", "search"))
                self.assertEqual(result["events"][0]["text"], "one\ntwo")

    def test_credentials_not_printed(self):
        with TemporaryDirectory() as tmp:
            fake = "SAMPLE-ONLY-987654"
            cmd = [sys.executable, str(ROOT / "brain.py"), "--home", tmp, "--json"]
            subprocess.run(cmd + ["init"], capture_output=True, check=True)
            result = subprocess.run(cmd + ["add", "note", "demo", "--text", "password=" + fake],
                                    capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn(fake.encode(), result.stderr + result.stdout)
            self.assertFalse(list((Path(tmp) / "entries").iterdir()))

#!/usr/bin/env python3
"""Install the standalone local Codex skill into the current user's skills folder."""
from argparse import ArgumentParser
from pathlib import Path
import shutil
import sys
import tempfile

NAME = "second-brain-kit"
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "plugins" / "second-brain" / "skills" / NAME


def install(base, preview):
    target = base / NAME
    required = ("SKILL.md", "agents/openai.yaml", "scripts/brain.py", "references/storage.md",
                "references/commands.md", "LICENSE", *(f"scripts/sbcore/{x}.py" for x in
                ("__init__", "evidence", "local", "model", "notion", "server")))
    if any((SOURCE / file).is_symlink() or not (SOURCE / file).is_file() for file in required):
        return "Incomplete skill package / 安装文件不完整", 2
    if target.is_symlink() or target.exists():
        if not target.is_symlink() and all(
                not (target / file).is_symlink() and (target / file).is_file()
                and (target / file).read_bytes() == (SOURCE / file).read_bytes() for file in required):
            return "Already installed / 已安装", 0
        return "Target exists, kept intact / 已存在其他版本，未覆盖", 2
    if preview:
        return f"Preview / 将安装到 {target}", 0
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base, prefix=".sb-install-") as temp:
        staged = Path(temp) / NAME
        for file in required:
            dst = staged / file
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SOURCE / file, dst)
        if target.exists() or target.is_symlink():
            return "Target changed / 目标目录发生变化，已停止", 2
        staged.rename(target)
    return "Installed / 已安装 · $second-brain-kit", 0


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--skills-dir", type=Path, default=Path.home() / ".agents/skills")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        msg, result = install(args.skills_dir, args.dry_run)
    except OSError:
        msg, result = "Check folder permissions / 请检查目录权限", 2
    print(msg)
    sys.exit(result)

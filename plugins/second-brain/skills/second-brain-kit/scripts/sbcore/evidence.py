"""Read-only repository facts. No paths, branch names, patches, authors or commit messages."""
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.request import Request, build_opener
from urllib.error import HTTPError

from .model import Problem
from .notion import NoRedirect


def git_snapshot(root):
    if not Path(root).is_dir():
        raise Problem("invalid_repository")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0",
               GIT_NO_LAZY_FETCH="1", GIT_PAGER="cat")

    def git(*args):
        try:
            out = subprocess.run(["git", "--no-optional-locks", "-C", str(root),
                                  "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false",
                                  *args], capture_output=True, timeout=12, env=env,
                                 stdin=subprocess.DEVNULL, check=True)
        except (subprocess.SubprocessError, OSError):
            raise Problem("invalid_repository") from None
        return out.stdout

    if git("rev-parse", "--show-prefix").rstrip(b"\n"):
        raise Problem("choose_repository_root")
    raw = git("status", "--porcelain=v2", "--branch", "-z", "--no-renames",
              "--no-ahead-behind", "--ignore-submodules=all", "--untracked-files=normal")
    facts = dict(head=None, staged=0, unstaged=0, untracked_entries=0, conflicts=0)
    if not raw.startswith(b"# branch.oid "):
        raise Problem("invalid_repository")
    for line in raw.split(b"\0"):
        if line.startswith(b"# branch.oid "):
            oid = line.split()[-1]
            if re.fullmatch(b"[a-f0-9]{40,64}", oid):
                facts["head"] = oid[:12].decode("ascii")
            elif oid != b"(initial)":
                raise Problem("invalid_repository")
        elif not line or line.startswith(b"# "):
            continue
        elif line.startswith(b"? "):
            facts["untracked_entries"] += 1
        elif line.startswith(b"u "):
            facts["conflicts"] += 1
        elif line.startswith(b"1 ") and len(line) > 4:
            facts["staged"] += int(line[2:3] != b".")
            facts["unstaged"] += int(line[3:4] != b".")
        else:
            raise Problem("invalid_repository")
    return facts


def github_snapshot(repo):
    if not re.fullmatch(r"[A-Za-z0-9][\w-]{0,38}/[A-Za-z0-9_.-]{1,100}", repo, re.ASCII):
        raise Problem("invalid_repository")
    if repo.split("/")[-1] in (".", ".."):
        raise Problem("invalid_repository")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "Second-Brain-Kit"}
    token = os.getenv("SECOND_BRAIN_GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = Request(f"https://api.github.com/repos/{repo}/commits?per_page=1", headers=headers)
    try:
        with build_opener(NoRedirect()).open(req, timeout=15) as response:
            data = json.load(response)
        sha = data[0]["sha"]
        if not re.fullmatch("[a-f0-9]{40,64}", sha):
            raise Problem("invalid_repository")
        return dict(head=sha[:12], evidence=f"https://github.com/{repo}/commit/{sha}")
    except HTTPError as err:
        raise Problem(f"github_http_{err.code}") from None
    except (ValueError, IndexError, KeyError, TypeError, OSError):
        raise Problem("github_unavailable") from None

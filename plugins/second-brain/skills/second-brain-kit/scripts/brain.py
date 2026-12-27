#!/usr/bin/env python3
"""Second Brain command line. Use --json for agent-readable results."""
import argparse
import json
import sys
from pathlib import Path

from sbcore import __version__
from sbcore.evidence import git_snapshot, github_snapshot
from sbcore.local import backup, home_path, initialize, open_store, restore, save, settings
from sbcore.model import GRADES, KINDS, Problem, checkpoint_fields, query

MESSAGES = {
    "created": ("资料库已创建", "Journal created"),
    "exists": ("沿用原资料库", "Existing journal kept"),
    "saved": ("已保存", "Saved"), "duplicate": ("记录已存在，未重复写入", "Already recorded"),
    "preview": ("预览，未写入", "Preview only"), "imported": ("已导入", "Imported"),
    "exported": ("已导出", "Exported"), "empty": ("没有匹配的记录", "No matching records"),
    "not_initialized": ("请先运行 init 初始化资料库", "Run init to create a profile first"),
    "different_profile": ("配置不同，请用 --home 指向新目录", "Use --home for a separate profile"),
    "missing_token": ("未设置 SECOND_BRAIN_NOTION_TOKEN", "Missing SECOND_BRAIN_NOTION_TOKEN"),
    "journal_exists": ("检测到同名库，请核对后用 --notion-source 连接", "Check the journal and use --notion-source"),
    "notion_result_unknown": ("请求结果不确定，请先查原库再重试", "Check Notion before retrying"),
    "event_conflict": ("同一事件标识对应不同内容，已停止", "Conflicting event key"),
    "missing_handoff_fields": ("交接需要 --project、--text 和 --next", "Handoffs need --project, --text and --next"),
    "card_not_found_or_ambiguous": ("请用 cards 核对卡片 ID", "Use cards to check the ID"),
    "busy": ("资料库正在写入，请稍后再试", "A writer is active, please retry later"),
    "possible_secret": ("检测到疑似凭据，请脱敏", "Remove potential secrets first"),
    "file_exists": ("目标已存在，未覆盖", "Target already exists"),
    "install_mcp_extra": ("请先安装可选 MCP 依赖", "Install the optional MCP dependency first"),
    "invalid_markdown": ("笔记格式损坏，请先核对原文件", "Check damaged Markdown entries"),
    "journal_io": ("请检查路径与读写权限", "Check paths and permissions"),
}


def parser():
    p = argparse.ArgumentParser(description="Second Brain · 学习记录、复测与项目交接")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--home", help="profile folder / 资料库目录")
    p.add_argument("--json", action="store_true", help="return stable JSON / 机器可读输出")
    cmds = p.add_subparsers(dest="action", required=True)
    setup = cmds.add_parser("init", help="create a profile / 建立资料库")
    setup.add_argument("--lang", choices=("zh", "en"))
    setup.add_argument("--topic", dest="topics", action="append", help="repeatable / 可重复")
    setup.add_argument("--goal")
    targets = setup.add_mutually_exclusive_group()
    targets.add_argument("--notion-source", dest="source", metavar="DATA_SOURCE_ID")
    targets.add_argument("--notion-parent", dest="parent", metavar="PAGE_ID")
    cmds.add_parser("profile", help="show topics and goal / 查看偏好")
    add = cmds.add_parser("add", help="capture / 记录")
    add.add_argument("kind", choices=KINDS)
    add.add_argument("title")
    add.add_argument("--topic", default="")
    add.add_argument("--project", default="")
    add.add_argument("--next", dest="next_step", default="")
    review = cmds.add_parser("review", help="record a new attempt / 复测")
    review.add_argument("card")
    review.add_argument("grade", choices=GRADES)
    for cmd in (add, review):
        cmd.add_argument("--text", default="")
        cmd.add_argument("--evidence", default="")
        cmd.add_argument("--event", default="", help="retry key / 作答标识")
        cmd.add_argument("--dry-run", action="store_true", help="preview only / 只预览")
    for name, hint in (("search", "search / 检索"), ("cards", "review list / 全部卡片"),
                       ("due", "due today / 到期卡片"), ("stats", "progress / 回顾"),
                       ("resume", "last handoff / 项目接力")):
        cmd = cmds.add_parser(name, help=hint)
        if name == "resume":
            cmd.add_argument("project")
        else:
            cmd.add_argument("--project", default="")
            cmd.add_argument("--topic", default="")
        if name == "stats":
            cmd.add_argument("--days", type=int, default=7)
        if name == "search":
            cmd.add_argument("query", nargs="?", default="")
        cmd.add_argument("--limit", type=int, default=10)
    checkpoint = cmds.add_parser("checkpoint", help="preview a cross-client checkpoint; --apply saves")
    checkpoint.add_argument("project")
    for name in ("goal", "done", "acceptance"):
        checkpoint.add_argument("--" + name, required=True)
    checkpoint.add_argument("--next", dest="next_step", required=True)
    for name in ("constraints", "remaining", "evidence", "event"):
        checkpoint.add_argument("--" + name, default="")
    checkpoint.add_argument("--mode", choices=("chat", "work", "codex", "dot"), default="chat")
    checkpoint.add_argument("--apply", action="store_true")
    continuity = cmds.add_parser("continue", help="restore a named or sole project without guessing")
    continuity.add_argument("project", nargs="?", default="")
    continuity.add_argument("--limit", type=int, default=10)
    for name in ("export", "import"):
        cmd = cmds.add_parser(name)
        cmd.add_argument("path", type=Path)
        if name == "import":
            cmd.add_argument("--apply", action="store_true")
    snap = cmds.add_parser("snapshot", help="read-only code facts / 只读代码状态")
    target = snap.add_mutually_exclusive_group(required=True)
    target.add_argument("--git", metavar="REPO_ROOT")
    target.add_argument("--github", metavar="OWNER/REPO")
    mcp = cmds.add_parser("mcp", help="local stdio / 本地 MCP")
    mcp.add_argument("--allow-write", action="store_true")
    return p


def run(action, home, **kwargs):
    if action == "init":
        return initialize(home, **kwargs)
    if action == "profile":
        return {k: v for k, v in settings(home).items() if k in ("lang", "topics", "goal", "storage")}
    if action in ("add", "review"):
        if action == "review":
            kwargs["kind"] = "review"
        return save(home, **kwargs)
    if action == "checkpoint":
        apply = kwargs.pop("apply")
        return save(home, dry_run=not apply, **checkpoint_fields(**kwargs))
    if action == "continue":
        return query(open_store(home).read(), action="continuity", **kwargs)
    if action == "export":
        return backup(home, kwargs["path"])
    if action == "import":
        return restore(home, **kwargs)
    if action == "snapshot":
        return git_snapshot(kwargs["git"]) if kwargs["git"] else github_snapshot(kwargs["github"])
    if action == "mcp":
        from sbcore.server import make_server
        make_server(home, kwargs["allow_write"]).run(transport="stdio")
        return None
    return query(open_store(home).read(), action=action, **kwargs)


def display(data, lang):
    en = int(lang == "en")
    if data.get("status") in MESSAGES:
        print(MESSAGES[data["status"]][en])
    if "checkpoint" in data:
        entry = data["checkpoint"]
        print(data["project"], entry["at"], entry["text"], "Next: " + entry["next_step"], sep="\n")
        if entry["evidence"]:
            print("Evidence: " + entry["evidence"])
        for event in data["newer_experiments"]:
            print(f"{event['at']}  {event['title']}  {event['text']}  {event['evidence']}")
    elif "projects" in data:
        print(data["status"])
        for item in data["projects"]:
            print(item["project"], item["at"])
    elif "cards" in data:
        for c in data["cards"]:
            word = "errors" if en else "错次"
            print(f"{c['id']}  {c['due']}  {word} {c['mistakes']}  {c['title']}")
        if not data["total"]:
            print(MESSAGES["empty"][en])
    elif "handoff" in data:
        entry = data["handoff"]
        if entry:
            print(entry["title"], entry["text"], ("Next " if en else "下一步 ") + entry["next_step"], sep="\n")
            if entry["evidence"]:
                print(entry["evidence"])
        else:
            print("No handoff yet" if en else "这个项目还没有交接记录")
        for event in data["experiments"]:
            print(f"{event['at'][:10]}  {event['title']}  {event['text']}  {event['evidence']}")
    elif "kinds" in data:
        print(f"{data['from']} — {data['to']}")
        print(("Events / cards / due" if en else "期间记录 / 现有卡片 / 到期") +
              f"   {data['events']} / {data['cards_now']} / {data['due_now']}")
        print("Topic · errors / assisted / independent" if en else "领域 · 答错 / 提示后完成 / 独立完成")
        for topic, counts in data["topics"].items():
            print(f"{topic}   {counts['wrong']} / {counts['assisted']} / {counts['independent']}")
    elif isinstance(data.get("events"), list):
        for entry in data["events"]:
            print(f"{entry['at'][:10]}  {entry['title']}  {entry['text']}")
        if not data["total"]:
            print(MESSAGES["empty"][en])
    elif "event" in data:
        print(data["event"]["title"])
        if data["card"]:
            card = data["card"]
            print(f"ID {card['id']}   " + ("Review " if en else "回看 ") + card["due"])
    else:
        print(json.dumps({k: v for k, v in data.items() if k != "status"}, ensure_ascii=False, indent=2))


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    args = vars(parser().parse_args(argv))
    machine, home = args.pop("json"), home_path(args.pop("home"))
    lang = args.get("lang") or "zh"
    try:
        if args["action"] not in ("init", "snapshot"):
            lang = settings(home)["lang"]
        result = run(home=home, **args)
        if result is not None:
            if machine:
                print(json.dumps(result, ensure_ascii=False))
            else:
                display(result, result.get("lang", lang))
        return 0
    except (OSError, Problem) as exc:
        code = str(exc) if isinstance(exc, Problem) else "journal_io"
        msg = MESSAGES.get(code, ("操作未完成", "Operation incomplete"))[int(lang == "en")]
        print(json.dumps({"error": code, "message": msg}, ensure_ascii=False) if machine
              else f"{msg} [{code}]", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

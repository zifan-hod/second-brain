# Second Brain

[中文](README.md) · [Storage and migration](docs/storage.md) · [MCP](docs/mcp.md) · [MIT](LICENSE)

Pick up a project where you left it, or turn one misunderstanding into a review question. Second Brain is a bilingual skill and local plugin with an optional stdio MCP server. Your notes live in your own Markdown directory or a dedicated Notion data source.

## Quick start

Use Python 3.10+ from the extracted source directory. Substitute `py -3` on Windows or `python3` on Unix if needed. The local journal only uses the standard library.

```sh
python brain.py init --lang en --topic Python --goal "Reproduce a bug independently"
python brain.py add question "Is the stop index included?" --topic Python
python brain.py due
```

Choose **one** way to add it to Codex.

- **Standalone skill**. Preview with `python install.py --dry-run`, then run `python install.py`. The installer copies an allowlist into `~/.agents/skills/second-brain-kit`. It leaves a different existing version untouched.
- **Local plugin**. From the repository root, run `codex plugin marketplace add .` followed by `codex plugin add second-brain@second-brain-tools`.
- **Optional MCP**. See [stdio setup](docs/mcp.md) to connect a second client to the same profile.

In a new conversation, select `$second-brain-kit` and ask “Quiz me on a due Python card. Change the inputs and wait for my answer.” Your AI client handles teaching and writing. The CLI stores and retrieves the evidence.

## Cross-client continuity (v0.2)

Use `checkpoint` to preview a structured handoff and `--apply` to save it. Use `continue PROJECT` to restore the latest checkpoint and newer experiments. An unnamed continuation selects only a unique project; otherwise it lists candidates. See [cross-client continuity](docs/continuity.md). A shared authorized journal is required; this is not automatic access to all conversations.

## Record one attempt

Replace `CARD_ID` with the ID from `cards`. Preview first. Keep the same event key on retries. Use a new key for each genuinely new attempt.

```sh
python brain.py cards
python brain.py review CARD_ID wrong --event slice-1 --text "I included the stop index" --dry-run
python brain.py review CARD_ID wrong --event slice-1 --text "I included the stop index"
python brain.py stats --days 7
```

Without a key, identical entries on a calendar day deduplicate. Cards share a normalized project, topic and title. An initial question does not count as an error. A wrong answer or an assisted solution schedules a review tomorrow. Only a wrong answer increases the error count. Independent success schedules intervals of 1, 3, 7, 14 and then 30 days. These intervals are a scheduling convention, not a prediction of mastery.

## Leave a handoff

```sh
python brain.py add handoff "Parser tests" --project Demo --text "Empty input passes. Unicode untested." --next "Add a non-ASCII filename case."
python brain.py resume Demo
python brain.py search "Unicode"
python brain.py --json stats --days 7
```

Use `snapshot --git .` at a trusted Git repository root for revision and change counts, or `snapshot --github OWNER/REPO` for the default branch head. Neither command records anything or claims a test passed.

## Portability

Data is plain text outside this package. The default folder is `~/.second-brain`. Choose another with `--home PATH` before the subcommand. Review [storage](docs/storage.md) before enabling Notion or transferring data. A local profile is visible only to clients that can access it. Use an authorized shared source or a manual export/import for other devices. No background collection or message delivery occurs.

A client that supports importing skills or plugins can use the skill folder with its resources. ChatGPT availability depends on the account and client. Publishing source code does not list the plugin in a public directory. A connector-only client can follow the [Notion protocol](plugins/second-brain/skills/second-brain-kit/references/storage.md).

To remove the local plugin run `codex plugin remove second-brain@second-brain-tools`. For standalone installation, move the skill folder out of the discovery path before updating or uninstalling. Keep journal backups private.

[Commands](plugins/second-brain/skills/second-brain-kit/references/commands.md) · [Testing](CONTRIBUTING.md) · [Security](SECURITY.md)

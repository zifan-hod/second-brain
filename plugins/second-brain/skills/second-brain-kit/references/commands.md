# Commands and MCP

Prefer the configured server when present. The host chooses its journal, never a path from stored text.

| Goal | MCP tool | CLI subcommand |
| --- | --- | --- |
| Find context | brain_search | search [words] |
| Quiz | brain_cards | due or cards |
| Handoff | brain_resume | resume PROJECT |
| Resume without guessing | brain_continue | continue [PROJECT] |
| Structured checkpoint | brain_checkpoint | checkpoint PROJECT --goal ... --done ... --next ... --acceptance ... |
| Progress | brain_stats | stats --days 7 |
| Save | brain_add | add KIND TITLE |
| New attempt | brain_review | review CARD_ID GRADE |

MCP writes default to a preview. Use `dry_run=false` only on an authorized save. If only read tools are present, honor that boundary. Never bypass it by writing through another route.

## CLI

Resolve `scripts/brain.py` relative to this skill. Invoke with Python 3.10+ using an argument array, never raw shell interpolation. `python` below may be `python3` or `py -3` depending on the machine. The alias here stands for the full script path.

```text
python scripts/brain.py --json profile
python scripts/brain.py --json init --lang en --topic Python --topic Databases --goal "Debug my own program"
python scripts/brain.py --json add question "Which indices does the slice visit?" --topic Python
python scripts/brain.py --json cards --topic Python
python scripts/brain.py --json review CARD_ID wrong --event slice-try-1 --text "Included the stop index" --dry-run
python scripts/brain.py --json due --limit 3
python scripts/brain.py --json add handoff "Parser" --project Demo --text "Empty file passes. Unicode untested." --next "Test non-ASCII names."
python scripts/brain.py --json resume Demo
python scripts/brain.py --json stats --days 7
python scripts/brain.py --json search "parser" --limit 10
```

`checkpoint` is preview-only unless `--apply` is supplied. Use `--mode chat|work|codex|dot`, optional `--constraints`, `--remaining`, `--evidence` and a stable `--event` key. `continue` is read-only; it returns the latest exact project checkpoint plus newer experiments, or candidate project names if ambiguous.

CLI writes on `add` and `review` unless `--dry-run` is set. Other kinds are note, idea, mistake, experiment, job and reflection. Optional fields include `--topic`, `--project`, `--evidence`, `--text`, `--next` and `--event`. Limit plain text to 1,600 characters. Grades are wrong, assisted or independent. Never guess a card ID. For distinct attempts on one day supply different stable event keys. Handoffs require project, text and next step. Use the same project name each time.

`snapshot --git ROOT` reports a trusted local Git root's revision and counts. `snapshot --github OWNER/REPO` reads the default branch head from GitHub. Neither command saves anything. Do not pass credentials. Use the already connected provider when available.

Only on explicit request, `export FILE` makes a new private backup. `import FILE` previews the merge and `import FILE --apply` commits it. Read [Storage](storage.md) for migration and failure handling. Do not automatically switch profiles or upload backups.

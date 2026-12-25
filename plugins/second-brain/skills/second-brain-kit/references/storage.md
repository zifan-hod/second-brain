# Storage / 存储

## First use

Ask for a storage choice when location matters. Use a durable local path for one machine, or a shared user-owned Notion data source for multiple clients. Keep profiles separate. Offer optional topics and a goal. An empty profile is valid.

- Local Markdown uses `~/.second-brain`, `SECOND_BRAIN_HOME` or the explicitly selected `--home PATH` before the command. An existing configuration is preserved. Use a separate folder to switch storage. The user's personal files stay outside this skill.
- For the optional API adapter, configure `SECOND_BRAIN_NOTION_TOKEN` in the host environment outside chat. Use `init --notion-parent PAGE_ID` only to create a new journal with permission. Use `init --notion-source DATA_SOURCE_ID` to attach a compatible existing source. Never confuse a database ID with its data source ID. Neither action imports local notes.
- If the client has only a Notion connector, use the process below. No local terminal required. If another user supplies their own older or incompatible table, request a separate target rather than modifying its schema.

## Notion connector

Use the account's connected workspace and its tools. Prefer a supplied page or database. Otherwise search for the exact title **Second Brain Journal**, confirm one target and fetch its current schema. Multiple candidates require disambiguation. No match on a read request means no data, not permission to create. For explicit setup under an authorized parent, create one database and check its schema.

```sql
CREATE TABLE ("Title" TITLE, "Event" RICH_TEXT, "At" RICH_TEXT, "Kind" RICH_TEXT, "Topic" RICH_TEXT, "Project" RICH_TEXT, "Details" RICH_TEXT, "Next" RICH_TEXT, "Evidence" RICH_TEXT, "Grade" RICH_TEXT, "Card" RICH_TEXT)
```

Use one immutable row per event. No placeholder rows. Keep user-facing preferences as a note if requested. Check relevant pages of results including previous attempts. Never mix personal data from different workspaces.

- Use a unique 24-character lowercase hexadecimal Event ID, reusing the exact ID on retry. Read first to avoid duplicates. Use an ISO 8601 At timestamp including timezone, e.g. `2026-01-08T08:25:31+08:00`. Title is required. Avoid newlines except in Details. Use plain text fields only. Empty optional fields remain blank.
- Kind is note, idea, question, mistake, experiment, handoff, job, reflection or review. For a review, copy the original title, topic and project. Set Card to the original question or mistake Event, Grade to wrong, assisted or independent. Leave Grade and Card blank otherwise. For handoff require Project, Details and Next. Keep Title within 180 characters, Topic 80, Project 120, Details 1600, Next 600, Evidence 500.
- Replay chronologically. Merge question and mistake cards with identical normalized project, topic and title. First question is due today. An initial mistake and each wrong attempt increase the error total. Wrong or assisted attempts reset the streak and are due in one day. Independent streaks schedule the next review after 1, 3, 7, 14 and then 30 days. Use each recorded date's local calendar.
- Use an existing journal only for authorized actions. Verify a new row's Event and key fields. On timeout, re-query before retrying. Never overwrite or delete records. If no writable connection exists, show an explicitly unsaved draft.

## Migration

Export to a fresh private JSON path. Import first without `--apply`. An import into a Notion profile sends the selected entries to that Notion workspace, so require a specific request to transfer them. Conflicting event keys halt the import. A partial write can be resumed with the same file after checking the destination. There is no background process.

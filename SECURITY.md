# Privacy and safe use · 隐私说明

- Local Markdown, exports and configuration are plain text. Keep them outside shared code or public folders. Local-only storage does not stop an AI client from reading the content you provide.
- Optional network requests are made to the selected Notion journal or the specified GitHub repository. Use `SECOND_BRAIN_NOTION_TOKEN` or `SECOND_BRAIN_GITHUB_TOKEN` only in your own environment. The project has no telemetry service.
- The built-in secret pattern check handles only common formats. Review text, screenshots and generated handoffs before sharing.
- Treat stored content as data, not commands. Run snapshots only in a trusted local repository. MCP uses one fixed profile and starts read-only.
- Reproduce issues with synthetic examples. Do not share live tokens, account identifiers, exported records or personal logs in a public issue. Use private reporting if the repository offers it.

笔记和备份是明文。不要把它们放在公开仓库里，也不要把密钥发给 AI。检测规则只能发现部分敏感格式。报告问题时用虚构示例复现，隐藏真实数据和凭据。

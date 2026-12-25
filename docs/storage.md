# 资料库与迁移 · Storage and migration

## 本地 Markdown

`python brain.py init` 建立 `~/.second-brain/config.json` 和 `entries/`。指定其他目录时，把 `--home PATH` 放在命令名前面。环境变量 `SECOND_BRAIN_HOME` 可以设置默认路径。命令参数优先于环境变量。

```sh
python brain.py --home journal-a init --lang zh --topic Python --topic SQL --goal "学会解释自己的代码"
python brain.py --home journal-a profile
```

这些示例使用相对目录，实际笔记请放在公开仓库外。每条记录有独立文件，文件顶部是 JSON 元数据，正文为 Markdown。修改或合并历史时保留事件 ID、时间、标题和原题关联。遇到损坏的文件会停止读取，先备份再修复。用新的 `--home` 可建立另一个独立资料库。

## Notion

有 Notion 连接器的客户端可以直接使用[表结构与操作说明](../plugins/second-brain/skills/second-brain-kit/references/storage.md)。下列命令只适用于自己运行 Python 适配器的情况。

1. 在自己的 Notion 中准备一个专用页面。仅给自己的集成授予读取、插入所需权限，允许访问选中的页面。写入内容对拥有该页面访问权的成员可见。
2. 通过本机环境或密钥管理工具提供 `SECOND_BRAIN_NOTION_TOKEN`。不要在对话、命令参数、源码、配置文件或问题报告中粘贴令牌。
3. 将 `PAGE_ID` 换成专用页面的 UUID。命令会在其下创建一个名为 **Second Brain Journal** 的数据库。已有同名库时停止，避免重复建库。

```sh
python brain.py --home journal-n init --lang zh --notion-parent PAGE_ID
python brain.py --home journal-n add note "第一次记录" --dry-run
python brain.py --home journal-n add note "第一次记录"
python brain.py --home journal-n search "第一次"
```

若要在另一台设备连接同一张表，请使用有权限的集成和 `--notion-source DATA_SOURCE_ID`。可以在第一台设备的本地配置中查阅 `source`，也可以从检索数据库返回的 `data_sources` 找到。不能用页面 ID 或数据库 ID 代替。

适配器使用 Notion API `2025-09-03`。正文限制 1,600 个字符。仅在结构完全兼容的专用表里追加记录。单次查询会遍历该表所有分页，适合个人规模。不要同时从多台设备提交同一作答。应用层会按 Event 去重，但远端不提供此处需要的跨客户端唯一写入限制。遇到超时先查询原表，核对是否已经成功，再用相同事件标识重试。

## 迁移与恢复

```sh
python brain.py --home journal-a export private-backup.json
python brain.py --home journal-b init --lang en
python brain.py --home journal-b import private-backup.json
python brain.py --home journal-b import private-backup.json --apply
python brain.py --home journal-b cards
```

导出文件只含事件，不含账号密钥与个人配置。它含有笔记原文。导入默认预览，明确添加 `--apply` 才执行。导入到 Notion 会把这些笔记上传到目标工作区。相同事件会跳过，标识相同而内容冲突会停止。若远端部分写入后中断，核对已写行后用同一份文件重试。

本地写入以 `.write.lock` 避免并发。进程意外终止后若锁仍存在，先确认无人使用该资料库并备份，再将锁文件移到其他位置。普通用户无需清理笔记。

## English

Local profiles are plain text under `~/.second-brain`. Override with `SECOND_BRAIN_HOME` or `--home PATH`. Profiles hold one configuration and one Markdown file per event. Preserve the metadata, heading and original references if you edit by hand.

To use Notion, grant your own integration access to a dedicated parent with read and insert capabilities. Supply `SECOND_BRAIN_NOTION_TOKEN` through a protected process environment. Do not paste it into chat or a command. Use `init --notion-parent PAGE_ID` on a fresh profile to create **Second Brain Journal**. Use `init --notion-source DATA_SOURCE_ID` to attach another client. The source ID is available as `source` in the first profile. The connector-only workflow uses the [same schema](../plugins/second-brain/skills/second-brain-kit/references/storage.md).

The adapter uses version `2025-09-03` and paginates through the whole personal journal. Keep details under 1,600 characters. Avoid concurrent writes from different devices. Check the journal first if a request times out. A repeated Event with identical content is ignored on replay. This is not a distributed lock.

The example commands above export events, preview an import, apply it and verify the cards. Backups contain private journal text. An import to Notion transfers that text to the selected workspace. Remote imports can be partial. Inspect the destination before resuming. On a stale local lock, verify no writer is active and back up the journal before moving `.write.lock` aside.

[Notion API](https://developers.notion.com/reference/intro) · [Create a database](https://developers.notion.com/reference/create-a-database) · [Query a data source](https://developers.notion.com/reference/query-a-data-source)

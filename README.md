# Second Brain · 第二大脑

[English](README.en.md) · [存储与迁移](docs/storage.md) · [MCP](docs/mcp.md) · [开发与测试](CONTRIBUTING.md) · [MIT](LICENSE)

**换一个对话，接着上次做。** 用自己的 Markdown 文件或 Notion 保存错题、项目进度和验证结果。可以通过 Codex 插件使用，也可以把技能单独装到本地，或通过 MCP 接到其他客户端。

> “我这次又把切片的结束下标算进去了。记一次，下次换个例子考我。”
>
> “记录解析器的进度。空文件已经通过测试，中文文件名还没验证。下次从这里接着做。”

前一个请求会留下一次可复测的作答。后一个会保存项目交接。两端读取同一个资料库，才能看到同一份进度。

## 三分钟开始

电脑需要 Python 3.10 或更高版本，基础功能只用标准库。下载源码并解压，或克隆仓库，在项目根目录打开终端。Windows 下如果没有 `python` 命令，用 `py -3`，macOS 或 Linux 通常用 `python3`。

**先试用。** 以下命令可以离线执行，无需登录或申请 API 密钥。

```sh
python brain.py init --lang zh --topic Python --topic 数据库 --goal "能自己调试课程项目"
python brain.py add question "切片会包含结束下标吗" --topic Python
python brain.py due
```

**再选择一种安装方式。** 插件版和独立技能版任选其一，避免出现两个同名入口。

| 方式 | 适合谁 | 安装位置 |
| --- | --- | --- |
| 独立技能 | 在自己的电脑上使用 Codex | `~/.agents/skills/second-brain-kit` |
| 插件 | 使用带插件命令的 Codex CLI | 本地插件市场 |
| MCP | 需要让另一个支持 stdio 的客户端读同一份记录 | [配置指南](docs/mcp.md) |

独立技能可以先预览安装路径，再确认安装。

```sh
python install.py --dry-run
python install.py
```

如果选择插件，在仓库根目录执行以下两条命令。

```sh
codex plugin marketplace add .
codex plugin add second-brain@second-brain-tools
```

新对话中选择 `$second-brain-kit`，试试“从我的 Python 到期卡中出一道变式题，别提前给答案”。通用版的名字带 `-kit`，可以和其他叫 second-brain 的个人技能分开。纯命令行只负责存取和统计，出题、讲解和分析由你使用的 AI 客户端完成。

## 跨模式接力（v0.2）

新增 `checkpoint` 和 `continue`：保存结构化任务状态并从最近的检查点恢复，多个项目时不猜测。实际共享记忆需要各端连接同一份私有资料库。详见[跨 Chat、Work、Codex 接力说明](docs/continuity.md)。

## 日常用法

| 对话 | 结果 |
| --- | --- |
| “把这个想法先放进收件箱。” | 新增一条想法 |
| “我只是没懂，先记成疑问。” | 建立一张卡，错次为零 |
| “这次在提示下才做对，请记录。” | 结束连续独立答对计数，不增加错次 |
| “帮我看看近七天最容易错在哪里。” | 按领域统计作答，分开显示答错、提示后完成与独立完成 |
| “给项目留一份交接，说明哪些测试还没跑。” | 保存目标、已验证结果和下一步 |
| “对照这个岗位，把能证明的能力列出来。” | 对照真实要求和用户提供的成果，不代投递 |

### 错题、复测与去重

```sh
python brain.py cards
python brain.py review CARD_ID wrong --event slice-attempt-1 --text "把结束下标也算进去了" --dry-run
python brain.py review CARD_ID wrong --event slice-attempt-1 --text "把结束下标也算进去了"
python brain.py stats --days 7
```

将 `CARD_ID` 换成列表返回的卡片编号。一次作答只用一个 `--event`，重发时保留，新作答换一个。相同标识对应不同内容时会停止。省略标识时，同一自然日相同内容默认只记一次。

项目、领域和题目标题相同的疑问与错题合并为一张逻辑卡。错答或提示后完成的题隔一天再看。连续独立答对时，复习间隔按 1、3、7、14、30 天递增。这个规则用于排队，不预测记忆水平。`due` 只显示今天或更早到期的卡。

### 保存一次项目交接

```sh
python brain.py add handoff "解析器边界测试" --project Demo --text "空文件通过，未验证中文文件名" --next "增加一个中文文件名用例"
python brain.py resume Demo
python brain.py search "空文件"
python brain.py snapshot --git .
```

最后一条命令只适用于已克隆的可信 Git 项目根目录。它只返回版本和变更数。`snapshot --github OWNER/REPO` 会向 GitHub 请求指定仓库默认分支的最新提交。快照不会自动保存，不代表测试通过。

## 数据与边界

- 默认数据在 `~/.second-brain`，每次记录写一份 Markdown。可以用 `--home` 指定独立目录。请勿放在准备公开的代码目录里。
- 数据默认明文存储。把一条笔记提供给 AI 时，该内容会进入你所选客户端的上下文。请勿保存凭据、私密日志或未授权的源码。
- 仅当你选择 Notion 或请求 GitHub 快照时，相应适配器才会联网。连接自己的 Notion 前，请阅读[配置和迁移说明](docs/storage.md)。
- 本项目不读取完整聊天历史，不在后台监控项目，不会自动给另一端发送消息。不同设备请使用同一个已授权的 Notion 数据源，或显式导出和导入。
- GitHub 上的源码可以用于本地安装。ChatGPT 客户端需要具备相应的技能或插件导入权限。上传仓库不会自动上架公共插件目录。仅能使用连接器的客户端可按[原生 Notion 使用约定](plugins/second-brain/skills/second-brain-kit/references/storage.md)操作。
- 安装脚本不会覆盖不同版本。更新时先备份笔记，再将旧技能目录改名移到技能搜索目录外。卸载插件用 `codex plugin remove second-brain@second-brain-tools`。卸载独立技能时移出相应技能目录。笔记与程序分开保存。

[命令参考](plugins/second-brain/skills/second-brain-kit/references/commands.md) · [测试范围](CONTRIBUTING.md) · [隐私与问题反馈](SECURITY.md)

# 开发与测试 · Contributing

通用版刻意分开“决定该记什么”和“怎样保存”。技能负责确认用户意图，Python 层负责存储、去重、到期与统计。项目根的 `brain.py` 调用插件内同一份代码。独立安装器只复制明确列出的文件，增加运行时模块时请同步更新清单。

| 实现 | 责任 |
| --- | --- |
| [model.py](plugins/second-brain/skills/second-brain-kit/scripts/sbcore/model.py) | Event validation, duplicate detection, spaced review and reports |
| [local.py](plugins/second-brain/skills/second-brain-kit/scripts/sbcore/local.py) | Markdown, profiles, backup and restore |
| [notion.py](plugins/second-brain/skills/second-brain-kit/scripts/sbcore/notion.py) | Notion schema and HTTP transport |
| [evidence.py](plugins/second-brain/skills/second-brain-kit/scripts/sbcore/evidence.py) | Git and GitHub metadata |
| [server.py](plugins/second-brain/skills/second-brain-kit/scripts/sbcore/server.py) | Optional MCP tools |

在仓库根目录执行。基础测试只需 Python 3.10+ 和 Git，若未安装 MCP 依赖，MCP 集成测试会跳过。

```sh
python -m unittest discover -s tests -v
python -m pip install -r requirements-mcp.txt
python -m unittest discover -s tests -v
```

测试使用临时目录。MCP 测试启动真实的本机 stdio 子进程。Notion 和 GitHub 使用接口样例，不需要真实令牌。发布前另用干净的客户端配置测试插件安装与卸载。如需试验真实 Notion，请在独立的测试页面操作，并确认测试账号有权限。不要在提交中附带私人笔记、导出备份或原始聊天。

For a new storage adapter, return ordered validated events from `read()` and verify the receipt from `append(event)`. Register the adapter in the profile factory. Preserve event IDs across imports. Test a retry, a conflicting key, a failed write and recovery. Keep private fixtures, credentials and client-specific paths out of examples. If you add a runtime file, update the standalone installer allowlist.

The suite uses disposable profiles, Git fixtures and a real local MCP subprocess when available. Notion and GitHub transports are mocked. A passing suite does not assert OAuth, cloud accounts or hosted plugin directory approval.

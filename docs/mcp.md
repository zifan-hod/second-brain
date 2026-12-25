# MCP · 接入其他客户端

本地服务使用标准输入输出，不监听网络端口。默认只读。仅需独立技能或命令行时，跳过本页即可。

## 安装与注册

在项目根目录运行。建议先用 `python -m venv .venv` 创建隔离环境。Windows PowerShell 示例使用虚拟环境里的解释器，无需更改脚本执行策略。

```powershell
python -m venv .venv
$PythonPath = (Resolve-Path .\.venv\Scripts\python.exe).Path
$BrainPath = (Resolve-Path .\brain.py).Path
& $PythonPath -m pip install -r requirements-mcp.txt
& $PythonPath $BrainPath init
codex mcp add second-brain -- $PythonPath $BrainPath mcp
```

macOS 或 Linux 使用以下命令。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-mcp.txt
.venv/bin/python brain.py init
codex mcp add second-brain -- "$PWD/.venv/bin/python" "$PWD/brain.py" mcp
```

若资料库不在默认位置，在 `brain.py` 后、`mcp` 前添加 `--home` 和资料库的绝对路径。安装后保留源码所在目录。`codex mcp list` 可查看注册结果，`codex mcp remove second-brain` 可取消注册。其他客户端按其 stdio 格式填写解释器完整路径和参数，避免依赖工作目录。

## 权限

| 工具 | 默认可用 | 用途 |
| --- | --- | --- |
| brain_search | 是 | 查询近期或匹配内容 |
| brain_cards | 是 | 获取到期卡或全部卡片 |
| brain_resume | 是 | 读取项目交接 |
| brain_stats | 是 | 统计作答与验证结果 |
| brain_add | 否 | 新增记录，默认只预览 |
| brain_review | 否 | 保存复测，默认只预览 |

需要允许记录时，在注册命令最后改用 `mcp --allow-write`。即使已开放写入，写工具仍需传入 `dry_run=false` 才会落库。只给信任的客户端开放写权限。服务不提供任意路径读取、执行命令、导入、导出或删除工具。客户端可读取所选资料库里的笔记。按需使用独立资料库，避免误共享。

## English

Create a virtual environment and run the commands for your platform above. This is an optional local stdio server. Set your client command to the virtual environment's Python executable. Give it the absolute path to `brain.py` and the argument `mcp`. For a non-default profile place `--home` and its absolute folder before `mcp`. The selected client can read all entries in the chosen profile.

Read-only mode exposes search, cards, resume and stats. To permit writes, append `--allow-write` when registering. Both additional tools default to preview and require `dry_run=false` to persist. Use `codex mcp list` to inspect and `codex mcp remove second-brain` to unregister. Local stdio does not make a computer accessible to a remote chat client.

[Python SDK](https://github.com/modelcontextprotocol/python-sdk) · [Codex MCP](https://developers.openai.com/codex/mcp/)

# RelayExec（nex-route-ai）

> 当前版本 **1.1.0** · 通过 MCP 让 AI 安全地使用一台 Windows 电脑

RelayExec 由 **中继服务器（RelayServer）** 与 **目标机 Agent（RelayAgent）** 组成：AI 客户端通过 MCP 连接中继，中继把任务转发给在线 Agent 执行并回传结果。可以远程执行 PowerShell / Python、查询 SQL Server、传输文件、读取浏览器页面、查看日志、控制 Windows 服务。

完整安装、卸载与常见问题见 [安装说明.md](./安装说明.md)。

## 组成

| 组件 | 运行位置 | 说明 |
|---|---|---|
| **RelayServer** | 有公网地址的中转机 | Web 管理面板、Agent 注册与在线状态、`/mcp` 端点、客户端与工具权限、文件传输 |
| **RelayAgent** | 被操作的 Windows 机器 | 以 Windows 服务运行，连接中继执行任务；双击打开本地 App 面板 |
| **MCP 客户端** | 任意支持 MCP 的 AI 客户端 | 通过中继调用各台目标机上的工具 |

## 架构

```
AI 客户端 (MCP)
      │  /mcp
      ▼
  RelayServer（中继机）── Web 管理面板
      │  WebSocket
      ▼
  RelayAgent（目标机）──► PowerShell / Python / SQL Server / 文件 / Chrome / Windows 服务
```

## 特性

- **MCP 接入**：中继提供 `/mcp` 端点；在面板「客户端」页绑定服务器后点「复制 MCP」即可得到配置。
- **多机管理**：一个 ClientId 可绑定多台服务器，调用时用 `serverId` 指定目标机；`list_servers` 只返回有权限的服务器。
- **细粒度权限**：按 ClientId 配置可用工具，按服务器开关能力；高风险能力默认关闭。
- **文件传输**：分片上传 / 下载，带任务与传输归属校验。
- **SQL Server 工具**：`db_query` 按语句类型受权限控制（删除与结构变更默认关闭）。
- **浏览器工具**：读取目标机已打开的 Chrome 标签页、元素树、截图、收藏夹与历史。
- **在线状态跟随登录**：Agent 启动后默认不连中继，登录本地面板才上线；退出或关窗即断开（关窗同时停止服务、释放文件）。
- **Windows 服务**：Server 与 Agent 均以 Windows 服务运行，由安装向导弹窗完成配置。

## 快速开始

1. **中继机**：解压 `RelayExec-Server-1.1.0.zip`，双击 `RelayServer.exe`，按向导设置管理员密码、监听端口等；完成后自动打开 `http://127.0.0.1:10100/admin/`。
2. 在面板中生成接入包 `relay-access.json`。
3. **目标机**：解压 `RelayExec-Agent-1.1.0.zip`，把 `relay-access.json` 放到 `RelayAgent.exe` 同目录，双击按向导完成安装。
4. 在面板「客户端」页绑定服务器，点「复制 MCP」，把配置粘贴到 AI 客户端（DSH、Claude Code 等）。
5. 让 AI 先调用 `list_servers` 取到 `serverId`，再调用其他工具。

## MCP 工具一览

| 分组 | 工具 |
|---|---|
| 服务器 | `list_servers`、`agent_status` |
| 执行 | `exec_shell`、`exec_python`、`task_status`、`task_output`、`task_kill` |
| 文件 | `file_list`、`file_stat`、`file_search`、`file_delete`、`file_upload_start` / `file_upload_chunk` / `file_upload_finish` / `file_upload_cancel`、`file_download_start` / `file_download_chunk` / `file_download_cancel` |
| 数据库 | `db_query` |
| 系统 | `service_control`、`log_tail` |
| 浏览器 | `browser_tabs`、`browser_open`、`browser_navigate`、`browser_snapshot`、`browser_get_text`、`browser_screenshot`、`browser_close`、`browser_bookmarks`、`browser_history` |

> 工具是否可用取决于目标机 Agent 的权限开关与运行环境。

## 安全注意事项

- 首次安装后请**立即修改管理员密码**。源码中的默认口令是公开值，不能用于生产环境。
- `exec_shell` 与 `exec_python` 可以绕过 `db_query` 的 SQL 类型限制；不需要时请在面板权限中关闭。
- 中继面板和 `/mcp` 端点不要直接暴露在公网，建议用防火墙限制来源或放在反向代理之后。
- Agent 的在线状态跟随登录 / 窗口：登出或关窗后自动离线。

## 目录

```
src/
  relay_server/   中继服务（FastAPI）与 Web 面板
  relay_agent/    Windows 目标机 Agent 与本地 App 面板
  shared/         协议与工具定义
  packaging/      安装脚本、包内说明、打包资源
docs/             设计与构建文档
安装说明.md       安装 / 卸载 / 常见问题
打包.bat          一键构建（Windows + Python 3.12+）
```

## 许可

MIT，见 [LICENSE](./LICENSE)。

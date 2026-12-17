# 中转机安装包（Relay Server）

RelayExec v1.1.0 · **双击 exe 即可**，不需要装 Python，也不需要 bat 脚本

## 首次安装
1. 解压后双击 **`RelayServer.exe`**，Windows 弹 UAC 时点"是"。
2. 配置窗口里填：
   - 管理员账号（默认 `admin`，可改）
   - 管理员密码（**至少 6 位**，明文显示，便于核对）
   - 监听端口（默认 `10100`，被占用可改）
   - 注册密钥（留空自动生成）
3. 点"开始安装"，窗口内逐行显示 5 步进度，成功后自动打开面板。

失败会自动回滚（删服务、删刚生成的配置），窗口里显示 `[失败]`，详见 `_app\logs\install.log`。

## 登录
- 地址：`http://127.0.0.1:10100/admin/`
- 账号/密码：安装时填的
- 登录页用户名已默认填 `admin`

## 接入包（给目标机用）
面板首页 → **生成接入包** → 复制，保存为 `relay-access.json`。

接入包里的地址按"打开面板用的地址"生成：
- 用公网地址打开 → 公网地址
- 用 `127.0.0.1` 打开 → 只能本机用

想固定公网地址，在 `_app\relay_server\data\relay.yaml` 顶部加：

```yaml
publicUrl: "http://<中转机公网IP>:10100"
```

然后重启服务。

## 复制 MCP（给 AI 客户端用）
面板 → **ClientId** 页 → 每行有 **复制 MCP**，点一下得到：

```json
{
  "mcpServers": {
    "relay": {
      "transport": "streamable-http",
      "url": "http://<中转机IP>:10100/mcp",
      "headers": { "X-Client-Id": "...", "X-Client-Secret": "..." }
    }
  }
}
```

粘到 Cursor / Claude Desktop 的 `mcpServers` 即可。

## 日常脚本（bin 目录）

| 脚本 | 作用 |
|---|---|
| `bin\重启.bat` | 停服务 → 启动 → 等 Running |
| `bin\停止.bat` | 只停服务 |
| `bin\卸载.bat` | 删服务 + 删配置，回到"刚解压"状态 |

三个脚本都会自动请求管理员权限。

## 权限概览

概览页有「权限健康」两张卡片：

- **允许自由命令的客户端**：`allowTools` 为空或包含 `exec_shell`/`exec_python` 的 ClientId 数量
- **允许删除的客户端**：`allowTools` 为空或包含 `file_delete` 的数量

ClientId 列表里，含这些工具的会标红「含自由命令」「含删除」，提醒你是否真的需要。

## 常用命令

| 命令 | 作用 |
|---|---|
| 双击 | 启动服务并打开面板 |
| `--install` | 重装服务 |
| `--uninstall` | 卸载服务 |
| `--reset-password` | 重置密码 |
| `--run` | 前台调试 |
| `--panel` | 只打开面板 |

## 运行信息

- 服务名：`RelayExecServer`（Automatic，崩溃 10 秒重启）
- 日志：`_app\logs\`（WinSW）、`_app\relay_server\logs\`（应用）
- 配置：`_app\relay_server\data\relay.yaml`

> 开放 10100 给公网有风险：请在云安全组收敛来源 IP；密码和注册密钥不要用默认值。

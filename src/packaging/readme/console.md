# 本地接入包（连接 AI 客户端）

RelayExec v1.1.0 · 不需要管理员，不需要 Python

这个包装在**你自己的电脑**上，把 AI 客户端接到中转机。

## 三步接入
1. 打开 **`bin`** 文件夹，双击 **连接AI客户端.bat**。
2. 填：MCP 地址 `http://<中转机IP>:10100/mcp`、ClientId、客户端密钥（面板「服务器」页复制）。
3. "写入到"选你的客户端（自动检测 / Cursor / Claude Desktop / DSH），点**体检并写入**。

## 各客户端
- **Cursor / Claude Desktop**：脚本自动改它们的配置文件，重启客户端即可。
- **DSH (DeepSeek Harness)**：写到 `%USERPROFILE%\.dsh\local-plugins\relay-mcp`，然后去 DSH 的 设置 → 插件管理 → 安装本地插件，选该目录并启用，再重启 DSH。
- **只体检**：选"只体检，不写配置"，日志会打印 JSON，可手动粘贴。

## 验证
成功后日志会显示 `initialize ok` 和 `tools/list ok, 29 tools`；然后让 AI 执行 `list_servers`。

> ClientId 必须先在面板里建好并勾选目标机，否则会报 `E_SERVER_DENIED`。

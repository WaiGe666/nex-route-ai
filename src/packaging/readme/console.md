# 本地接入包（连接 AI 客户端）

RelayExec v1.1.0 · 不需要管理员，不需要 Python

## 最简单：用面板的"复制 MCP"

中继面板 → **ClientId** 页 → 点 **复制 MCP**，得到：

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

粘到 Cursor / Claude Desktop 的 `mcpServers`，重启客户端。

## 用本包（Cursor / Claude / DSH 自动写配置）

1. 打开 **`bin`** 文件夹，双击 **`连接AI客户端.bat`**。
2. 填：MCP 地址 `http://<中转机IP>:10100/mcp`、ClientId、客户端密钥。
3. "写入到"选你的客户端：
   - **Cursor / Claude Desktop**：自动改配置文件，重启客户端
   - **DSH (DeepSeek Harness)**：写到 `%USERPROFILE%\.dsh\local-plugins\relay-mcp`，然后去 DSH「设置 → 插件管理 → 安装本地插件」选该目录并启用
   - **只体检**：只测连通性，打印 JSON 供手动粘贴
4. 点"体检并写入"，看到 `initialize ok` + `tools/list ok, 29 tools` 即连通。

> ClientId 必须先在面板建好并勾选目标机，否则会报 `E_SERVER_DENIED`。

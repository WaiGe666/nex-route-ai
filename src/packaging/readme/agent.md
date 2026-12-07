# 目标机安装包（Agent）

RelayExec v1.1.0 · **双击 exe 即可**，不需要装 Python，也不需要 bat 脚本

## 首次安装
1. 在中转机面板点 **生成接入包**，把内容保存为 **`relay-access.json`**。
2. 把 `relay-access.json` 放到解压目录（和 `RelayAgent.exe` 同级）。
3. 双击 **`RelayAgent.exe`**，UAC 点"是"。
4. 自动完成：读取接入包 → 生成配置 → 注册 Windows 服务 `RelayExecAgent` → 启动。

回中转机面板「服务器」页，应该看到这台机器**在线**。

## 以后
- **双击 `RelayAgent.exe`**：服务在跑就保持，没跑就启动。
- 卸载服务：管理员命令行

  ```
  RelayAgent.exe --uninstall
  ```

- 前台调试：`RelayAgent.exe --run`

## 服务
- 服务名：`RelayExecAgent`
- 开机自启：Automatic
- 崩溃后 10 秒自动重启
- 日志：`logs\`、`relay_agent\logs\agent.log`

## Chrome 控制
- 首次安装、以及每次启动时，会自动检查 9222；没开就用 `chrome-profile`（在安装目录内）拉起 Chrome。
- 第一次需要在这个 Chrome 窗口里登录要用的网站（之后记住登录态）。

## 配置
- `relay_agent\config\agent_config.json`：中继地址、密钥、允许目录、开关

> "允许操作的目录"默认 `D:\TIS,D:\Relay`，可在 `agent_config.json` 的 `pathAllow` 里改，尽量写具体，不要整盘。

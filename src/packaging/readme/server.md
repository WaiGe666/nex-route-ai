# 中转机安装包（Relay Server）

RelayExec v1.1.0 · **双击 exe 即可**，不需要装 Python，也不需要 bat 脚本

## 首次安装
1. 解压后双击 **`RelayServer.exe`**，Windows 弹 UAC 时点"是"。
2. 程序自动完成：生成配置 → 注册 Windows 服务 `RelayExecServer` → 启动 → 打开面板。
3. 首次安装会弹窗显示：
   - 面板地址 `http://127.0.0.1:10100/admin/`
   - 账号 `admin`
   - 管理员密码
   - 注册密钥
   
   **只显示这一次，请记录。**

## 以后
- **双击 `RelayServer.exe`**：服务在跑就直接打开面板；没跑就先启动再打开。
- 卸载服务：管理员命令行执行

  ```
  RelayServer.exe --uninstall
  ```

- 前台调试（不注册服务）：`RelayServer.exe --run`
- 只看面板地址：`RelayServer.exe --panel`

## 服务
- 服务名：`RelayExecServer`
- 开机自启：Automatic
- 崩溃后 10 秒自动重启
- 日志：`logs\`（WinSW 输出）、`relay_server\logs\`（应用日志）

## 配置
- `relay_server\data\relay.yaml`：端口、密码哈希、注册密钥
- `relay_server\data\servers.yaml`：目标机
- `relay_server\data\clients.yaml`：ClientId

> 开放 10100 给公网有风险：请在云安全组里收敛到固定办公 IP；密码和注册密钥不要用默认值。

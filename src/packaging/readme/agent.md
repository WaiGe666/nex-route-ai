# 目标机安装包（Agent）

RelayExec v1.1.0 · 自带运行时，**不需要装 Python**

这个包装在**要被执行命令的那台 Windows** 上。它只往外连中转机，不需要开放任何入站端口。

## 首次安装
1. 打开 **`bin`** 文件夹，双击 **安装目标机.bat**，UAC 点"是"。
2. 按提示填：
   - 中继地址：`ws://<中转机公网IP>:10100/ws/agent`
   - 注册密钥：中继面板「生成接入包」里的 `enrollSecret`
   - 允许操作的目录：例如 `D:\TIS,D:\Relay`
3. 等日志出现 `install finished`。

回中继面板「服务器」页，应该看到这台机器**在线**。

## 以后每次开机
1. 先确认中转机已经启动。
2. 双击 **重启目标机.bat**，回面板看服务器在线。

## Chrome 控制（自动）
- 安装时、以及每次启动 Agent 时，会自动检查 9222；没开就用 `chrome-profile`（在安装目录内）拉起 Chrome。
- 第一次需要登录要用的网站（之后记住登录态）。
- 手动重开：双击 **启动Chrome调试.bat**。

## 开机自启
默认注册计划任务 `RelayExecAgent`：开机运行，会顺带拉起 Chrome 调试。
取消：双击 **取消开机自启.bat**。

## 服务模式（可选，需要 WinSW）
把 `WinSW.exe` 放到本目录，管理员执行：

```
powershell -ExecutionPolicy Bypass -File packaging\install-exe.ps1 -Platform agent -Mode service
```

> "允许操作的目录"就是 AI 能碰的范围，尽量写具体（例如 `D:\TIS,D:\Relay`），不要写 `D:\` 整盘。

# 中转机安装包（Relay Server）

RelayExec v1.1.0 · 自带运行时，**不需要装 Python**

这个包装在**有公网 IP 的中转机**上，负责接 AI 的请求、把任务转给目标机。

## 首次安装
1. 打开 **`bin`** 文件夹，双击 **安装中转机.bat**，UAC 点"是"。
2. 按提示填：端口（默认 `10100`）、管理员密码（留空随机生成并打印）、注册密钥（留空自动生成）。
3. 等日志出现 `== install finished ==`，面板地址会打印出来。

## 以后每次开机
1. 打开 **`bin`** 文件夹，双击 **重启中转机.bat**（先停旧进程再启动）。
2. 浏览器打开 `http://127.0.0.1:10100/admin/` 登录。

## 开机自启
默认注册计划任务 `RelayExecServer`：开机运行，不需要有人登录。
取消：双击 **取消开机自启.bat**。

## 服务模式（可选，需要 WinSW）
把 `WinSW-x64.exe` 改名为 **`WinSW.exe`** 放到本目录，管理员执行：

```
powershell -ExecutionPolicy Bypass -File packaging\install-exe.ps1 -Platform server -Mode service
```

## 装完做一件事
面板首页点 **生成接入包** → 复制内容 → 到目标机安装窗口粘贴。

> 开放 10100 给公网有风险：请在云安全组里收敛到固定办公 IP；管理员密码和注册密钥不要用默认值。

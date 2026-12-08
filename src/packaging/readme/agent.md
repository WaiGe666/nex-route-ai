# 目标机安装包（Agent）

RelayExec v1.1.0 · **双击 exe 即可**，不需要装 Python，也不需要 bat 脚本

## 首次安装
1. 在中转机面板点 **生成接入包**，保存为 **`relay-access.json`**。
2. 把 `relay-access.json` 放到解压目录（和 `RelayAgent.exe` 同级）。
3. 双击 **`RelayAgent.exe`**，UAC 点"是"。
4. 窗口内逐行显示：

```
[1/5] 读取接入包 / 现有配置 ...
[2/5] 注册 Windows 服务 RelayExecAgent ...
[3/5] 启动服务 ...
[4/5] 等待 Agent 本地接口 10101 就绪 ...
[5/5] Agent 已启动，正在连接中转机 ...
```

成功后回中转机面板「服务器」页确认在线。

## 换中转机地址
重新生成接入包 → 覆盖 `relay-access.json` → 双击 `RelayAgent.exe`。

双击时会用 json 覆盖 `relayUrl` 和 `agentSecret`，并重新注册。

## 日常脚本（bin 目录）

| 脚本 | 作用 |
|---|---|
| `bin\重启.bat` | 停服务 → 启动 → 等 Running |
| `bin\停止.bat` | 只停服务 |
| `bin\卸载.bat` | 删服务 + 删配置/Chrome profile，回到"刚解压"状态 |

三个脚本都会自动请求管理员权限。

## 常用命令

| 命令 | 作用 |
|---|---|
| 双击 | 读接入包，装服务并启动 |
| `--install` | 重装服务 |
| `--uninstall` | 卸载服务 |
| `--run` | 前台调试 |

## 运行信息

- 服务名：`RelayExecAgent`（Automatic，崩溃 10 秒重启）
- 本地接口：`127.0.0.1:10101`
- Chrome 调试：`127.0.0.1:9222`（Agent 启动时自动拉起，profile 在 `chrome-profile\`）
- 日志：`_app\logs\`、`_app\relay_agent\logs\agent.log`
- 配置：`_app\relay_agent\config\agent_config.json`

## 权限

- **默认关闭**：执行命令、执行 Python、文件删除、数据库 DELETE/DROP/TRUNCATE
- 需要放开时打开面板「权限」页对应项，顶部会显示"⚠ 运维模式"
- 用完点「一键切换受控模式」把高危项全部关回去
- `pathAllow` 默认空 = 不限制文件路径
- 要收紧就改 `_app\relay_agent\config\agent_config.json` 后重启服务

## 本地管理面板

浏览器打开 `http://127.0.0.1:10101/admin/`，用安装时设置的账号密码登录。可看执行记录、改权限、配数据库连接。

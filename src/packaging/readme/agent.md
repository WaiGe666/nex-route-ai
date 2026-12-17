# 目标机安装包（Agent）

RelayExec v1.1.0 · **双击 exe 即可**，不需要装 Python，也不需要 bat 脚本

## 首次安装
1. 在中转机面板点 **生成接入包**，保存为 **`relay-access.json`**。
2. 把 `relay-access.json` 放到解压目录（和 `RelayAgent.exe` 同级）。
3. 双击 **`RelayAgent.exe`**，UAC 点"是"。
4. 安装窗口填本机管理员账号、密码和本地端口（默认 `10101`，被占用可改），密码明文显示便于核对；装完服务后**自动打开 App 窗口**（全程没有黑色命令行窗口）：

```
[1/5] 读取接入包 / 现有配置 ...
[2/5] 注册 Windows 服务 RelayExecAgent ...
[3/5] 启动服务 ...
[4/5] 等待 Agent 本地接口 10101 就绪 ...
[5/5] Agent 已启动，正在连接中转机 ...
```

成功后回中转机面板「服务器」页确认在线。

## App 窗口

双击 `RelayAgent.exe` 打开的是 Edge/Chrome 的独立应用窗口（`--app` 模式，无地址栏/标签页），
里面就是本机管理面板，可最大化，和浏览器打开的页面一致。

- **双击后先登录才上线**：服务启动时默认不连中继，必须在窗口里登录本机账号后才连上
- **关闭窗口**：先弹「是否离开应用?」，确认后断开中继并停止 Agent 服务（进程退出，exe/dll 释放，可直接覆盖安装）
- **登录态也是开关**：本地面板 8 小时无操作会话过期 → 自动断开中继（服务保留）；点「退出」也会断开；重新登录 → 自动恢复
- **再次双击**：启动服务并打开窗口，登录后恢复在线，不再要求账号密码
- 服务是**手动启动**（开机不自启），只有打开窗口时才可能在线
- 窗口 profile 在 `_app\window-profile`，保留登录状态，不影响日常浏览器
- 系统没有 Edge/Chrome 时降级为默认浏览器（此时关浏览器不会断开，需 `bin\停止.bat`）

## 换中转机地址
重新生成接入包 → 覆盖 `relay-access.json` → 双击 `RelayAgent.exe`。

双击时会用 json 覆盖 `relayUrl` 和 `agentSecret`，并重新注册。

## 日常脚本（bin 目录）

| 脚本 | 作用 |
|---|---|
| `bin\重启.bat` | 停服务 → 启动 → 等 Running |
| `bin\停止.bat` | 只停服务 |
| `bin\卸载.bat` | 删服务 + 删配置/Chrome profile/App 窗口 profile，回到"刚解压"状态 |

三个脚本都会自动请求管理员权限。

## 常用命令

| 命令 | 作用 |
|---|---|
| 双击 | 打开 App 窗口（未安装时先走安装向导） |
| `--install` | 等同双击 |
| `--install-only` | 只走安装向导，不打开窗口（提权用） |
| `--start-service` | 只启动后台服务（提权用） |
| `--uninstall` | 卸载服务 |
| `--run` | 前台调试（服务模式） |

## 运行信息

- 服务名：`RelayExecAgent`（**手动启动**，开机不自启；双击 exe 时启动，关窗即停；崩溃 10 秒重启）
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

App 窗口里就是面板；也可以浏览器打开 `http://127.0.0.1:10101/admin/`，用安装时设置的账号密码登录。可看执行记录、改权限、配数据库连接。

上传文件产生的 `file_upload_chunk` 分片不显示（一次上传只看到「上传-开始 / 上传-完成」），概览的记录数也不统计分片。

顶部横幅会显示当前模式：

- 绿色「受控模式」= 自由命令和删除已关闭
- 红色「运维模式」= 有高危项在开，用完点「一键切换受控模式」
- 灰色「已暂停」= 上次关窗口断开了与中继的连接，点概览里的「恢复连接」重新连上

## 数据库配置（可选）

要用 `db_query`（按 SQL 类型受权限控制）时，面板「设置」填连接串：

```
Server=localhost,1433;Database=TIS_HF_CAIJI;User Id=sa;Password=你的密码;TrustServerCertificate=True
```

- **端口写在 `Server=` 里**：默认实例 1433 可省略；非默认写 `localhost,14330`；命名实例写 `localhost\SQLEXPRESS`
- 用 SQL 账号，不要写 `Integrated Security=True`（Windows 验证走服务账号 SYSTEM，通常没 SQL 授权）
- 点「测试连接」显示成功，再点「保存」
- 连接串含明文密码，存在 `_app\relay_agent\config\agent_config.json`

数据库权限按语句类型：`SELECT/INSERT/UPDATE/MERGE/CREATE/ALTER/EXEC/注释` 默认开，`DELETE/DROP/TRUNCATE` 默认关；勾「只读模式」后只允许 `SELECT`。

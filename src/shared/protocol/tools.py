from typing import Any


def _obj(props: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": required}


_S = {"type": "string"}
_I = {"type": "integer"}
_B = {"type": "boolean"}


TOOLS: list[dict[str, Any]] = [
    {"name": "list_servers", "description": "列出当前 ClientId 有权限的服务器及在线状态", "inputSchema": _obj({}, [])},
    {"name": "agent_status", "description": "查看 Agent 版本、负载与开关摘要", "inputSchema": _obj({"serverId": _S}, ["serverId"])},
    {"name": "exec_shell", "description": "执行 PowerShell/CMD 命令", "inputSchema": _obj({"serverId": _S, "command": _S, "cwd": _S, "timeout": _I, "wait": _B}, ["serverId", "command"])},
    {"name": "exec_python", "description": "执行文本下发的 Python 脚本", "inputSchema": _obj({"serverId": _S, "scriptContent": _S, "cwd": _S, "pythonPath": _S, "timeout": _I}, ["serverId", "scriptContent"])},
    {"name": "task_status", "description": "查询任务状态与进度", "inputSchema": _obj({"taskId": _S}, ["taskId"])},
    {"name": "task_output", "description": "增量读取任务输出", "inputSchema": _obj({"taskId": _S, "offset": _I}, ["taskId"])},
    {"name": "task_kill", "description": "终止运行中的任务", "inputSchema": _obj({"taskId": _S}, ["taskId"])},
    {"name": "file_list", "description": "列出远程目录", "inputSchema": _obj({"serverId": _S, "remotePath": _S}, ["serverId", "remotePath"])},
    {"name": "file_stat", "description": "获取文件或目录信息", "inputSchema": _obj({"serverId": _S, "remotePath": _S}, ["serverId", "remotePath"])},
    {"name": "file_search", "description": "按通配符搜索文件", "inputSchema": _obj({"serverId": _S, "remotePath": _S, "pattern": _S}, ["serverId", "remotePath", "pattern"])},
    {"name": "file_delete", "description": "删除单个文件（默认关闭）", "inputSchema": _obj({"serverId": _S, "remotePath": _S}, ["serverId", "remotePath"])},
    {"name": "file_upload_start", "description": "初始化上传，返回 transferId", "inputSchema": _obj({"serverId": _S, "remotePath": _S, "totalSize": _I, "chunkSize": _I}, ["serverId", "remotePath", "totalSize"])},
    {"name": "file_upload_chunk", "description": "上传分片（base64）", "inputSchema": _obj({"transferId": _S, "chunkIndex": _I, "chunkData": _S}, ["transferId", "chunkIndex", "chunkData"])},
    {"name": "file_upload_finish", "description": "完成上传并合并分片", "inputSchema": _obj({"transferId": _S}, ["transferId"])},
    {"name": "file_upload_cancel", "description": "取消上传", "inputSchema": _obj({"transferId": _S}, ["transferId"])},
    {"name": "file_download_start", "description": "初始化下载，返回分片信息", "inputSchema": _obj({"serverId": _S, "remotePath": _S, "chunkSize": _I}, ["serverId", "remotePath"])},
    {"name": "file_download_chunk", "description": "读取下载分片（base64）", "inputSchema": _obj({"transferId": _S, "chunkIndex": _I}, ["transferId", "chunkIndex"])},
    {"name": "file_download_cancel", "description": "取消下载", "inputSchema": _obj({"transferId": _S}, ["transferId"])},
    {"name": "log_tail", "description": "读取远端日志尾部", "inputSchema": _obj({"serverId": _S, "path": _S, "lines": _I}, ["serverId", "path"])},
    {"name": "db_query", "description": "在目标机执行一条 SQL（按语句类型受 Agent 权限控制）", "inputSchema": _obj({"serverId": _S, "sql": _S, "timeout": _I}, ["serverId", "sql"])},
    {"name": "service_control", "description": "启停 Windows 服务（受系统开关）", "inputSchema": _obj({"serverId": _S, "serviceName": _S, "action": {"type": "string", "enum": ["start", "stop", "restart", "status"]}}, ["serverId", "serviceName", "action"])},
    {"name": "browser_tabs", "description": "列出目标机上已打开 Chrome 的标签页（只读）", "inputSchema": _obj({"serverId": _S}, ["serverId"])},
    {"name": "browser_open", "description": "在目标机 Chrome 中新开标签页并打开网址（只读）", "inputSchema": _obj({"serverId": _S, "url": _S}, ["serverId", "url"])},
    {"name": "browser_navigate", "description": "让指定标签页跳转到网址（只读）", "inputSchema": _obj({"serverId": _S, "tabId": _S, "url": _S}, ["serverId", "url"])},
    {"name": "browser_snapshot", "description": "获取标签页里可交互元素的文本树（比截图省 token）", "inputSchema": _obj({"serverId": _S, "tabId": _S}, ["serverId"])},
    {"name": "browser_get_text", "description": "读取标签页中某个选择器的文本", "inputSchema": _obj({"serverId": _S, "tabId": _S, "selector": _S}, ["serverId"])},
    {"name": "browser_screenshot", "description": "截取标签页为 JPEG base64（只读）", "inputSchema": _obj({"serverId": _S, "tabId": _S, "fullPage": _B, "quality": _I}, ["serverId"])},
    {"name": "browser_close", "description": "关闭指定标签页", "inputSchema": _obj({"serverId": _S, "tabId": _S}, ["serverId"])},
    {"name": "browser_bookmarks", "description": "读取目标机 Chrome 的收藏夹目录", "inputSchema": _obj({"serverId": _S}, ["serverId"])},
    {"name": "browser_history", "description": "读取目标机 Chrome 最近的历史记录", "inputSchema": _obj({"serverId": _S, "limit": _I}, ["serverId"])},
]

TOOL_NAMES = tuple(t["name"] for t in TOOLS)


def tool_by_name(name: str) -> dict[str, Any] | None:
    return next((t for t in TOOLS if t["name"] == name), None)

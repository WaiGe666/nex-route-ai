"""校验已在运行的中继与 Agent（不启动任何进程）。"""
import json
import os
import urllib.error
import urllib.request

URL = os.environ.get("RELAY_URL", "http://127.0.0.1:10100/mcp")
HEADERS = {
    "Content-Type": "application/json",
    "X-Client-Id": os.environ.get("RELAY_CLIENT_ID", "cli-001"),
    "X-Client-Secret": os.environ.get("RELAY_SECRET", "test-secret"),
}


def post(body: dict) -> dict:
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers=HEADERS, method="POST")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read())


def call(name: str, args: dict, req_id: int) -> dict:
    body = {"jsonrpc": "2.0", "id": req_id, "method": "tools/call", "params": {"name": name, "arguments": args}}
    resp = post(body)
    if "error" in resp:
        raise RuntimeError(resp["error"]["message"])
    return json.loads(resp["result"]["content"][0]["text"])


def main() -> int:
    checks = []
    try:
        init = post({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        checks.append(("initialize", bool(init.get("result", {}).get("protocolVersion"))))
        tools = post({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        checks.append(("tools_list", len(tools["result"]["tools"]) == 20))
        servers = call("list_servers", {}, 3)
        checks.append(("agent_online", any(s["online"] for s in servers.get("servers", []))))
        echo = call("exec_shell", {"serverId": "srv-001", "command": "Write-Output hello-relay"}, 4)
        checks.append(("exec_shell", "hello-relay" in echo.get("stdout", "")))
        cn = call("exec_shell", {"serverId": "srv-001", "command": "Write-Output '中文测试'"}, 5)
        checks.append(("chinese", "中文测试" in cn.get("stdout", "")))
    except (urllib.error.URLError, RuntimeError) as exc:
        print("FAIL", exc)
        return 1
    for name, ok in checks:
        print(("PASS" if ok else "FAIL"), name)
    return 0 if all(ok for _, ok in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())

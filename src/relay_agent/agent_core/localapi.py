from pathlib import Path

from fastapi import FastAPI, Header, HTTPException

from relay_agent.config.loader import LOG_DIR, Runtime
from shared.protocol.config_models import AgentConfig, WhitelistEntry


def create_app(rt: Runtime) -> FastAPI:
    app = FastAPI(title="RelayAgent Local API")

    def check(token: str) -> None:
        if token != rt.config.localToken:
            raise HTTPException(status_code=401, detail="bad local token")

    @app.get("/status")
    async def status(x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        return {
            "connected": rt.connected,
            "serverId": rt.config.serverId,
            "relayUrl": rt.config.relayUrl,
            "switches": rt.config.switches.model_dump(),
            "tasks": len(rt.tasks),
        }

    @app.get("/config")
    async def get_config(x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        return rt.config.model_dump()

    @app.put("/config")
    async def put_config(body: dict, x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        rt.update(AgentConfig(**body))
        return {"ok": True}

    @app.get("/whitelist")
    async def get_whitelist(x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        return {
            "enabled": rt.config.whitelistEnabled,
            "items": [w.model_dump() for w in rt.config.whitelist],
        }

    @app.post("/whitelist")
    async def add_whitelist(body: WhitelistEntry, x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        cfg = rt.config.model_copy(deep=True)
        cfg.whitelist = [w for w in cfg.whitelist if w.clientId != body.clientId] + [body]
        rt.update(cfg)
        return {"ok": True}

    @app.delete("/whitelist/{client_id}")
    async def del_whitelist(client_id: str, x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        cfg = rt.config.model_copy(deep=True)
        cfg.whitelist = [w for w in cfg.whitelist if w.clientId != client_id]
        rt.update(cfg)
        return {"ok": True}

    @app.get("/tasks")
    async def tasks(x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        return {"items": [{"taskId": k, "done": v.done()} for k, v in rt.tasks.items()]}

    @app.post("/tasks/{task_id}/kill")
    async def kill(task_id: str, x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        task = rt.tasks.get(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="task not found")
        task.cancel()
        return {"ok": True}

    @app.get("/logs")
    async def logs(
        lines: int = 100,
        x_local_token: str = Header(default="", alias="X-Local-Token"),
    ) -> dict:
        check(x_local_token)
        path = Path(LOG_DIR) / "agent.log"
        if not path.exists():
            return {"content": ""}
        content = path.read_text(encoding="utf-8", errors="replace")
        return {"content": "\n".join(content.splitlines()[-lines:])}

    @app.post("/selfcheck")
    async def selfcheck(x_local_token: str = Header(default="", alias="X-Local-Token")) -> dict:
        check(x_local_token)
        py = Path(rt.config.pythonPath)
        return {
            "pythonExists": py.exists(),
            "pythonPath": str(py),
            "relayConnected": rt.connected,
            "configValid": bool(rt.config.serverId and rt.config.agentSecret),
        }

    return app

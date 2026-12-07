from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/healthz")
async def healthz(request: Request) -> dict:
    ctx = request.app.state.ctx
    return {
        "status": "ok",
        "agents": sum(1 for sid in ctx.hub.conns if ctx.hub.online(sid)),
        "tasks": len(ctx.tasks.tasks),
    }

import asyncio
import base64

from fastapi import APIRouter, HTTPException, Request

router = APIRouter()


@router.post("/transfer/upload")
async def upload(request: Request, transferId: str, serverId: str) -> dict:
    ctx = request.app.state.ctx
    client_id = request.headers.get("x-client-id", "")
    secret = request.headers.get("x-client-secret", "")
    entry = ctx.auth.client(client_id, secret)
    ctx.auth.check_server(entry, serverId)
    owner = ctx.transfers.get(transferId)
    if not owner or owner[0] != serverId or owner[1] != client_id:
        raise HTTPException(status_code=404, detail="unknown transfer")
    raw = await request.body()
    chunk_index = int(request.headers.get("x-chunk-index", "0"))
    rec = ctx.tasks.create(client_id, serverId, "file_upload_chunk", 120)
    await ctx.hub.send_task(
        rec,
        {
            "transferId": transferId,
            "chunkIndex": chunk_index,
            "chunkData": base64.b64encode(raw).decode("ascii"),
        },
    )
    try:
        return await asyncio.wait_for(asyncio.shield(rec.future), timeout=20)
    except TimeoutError:
        return {"taskId": rec.task_id, "status": "running"}

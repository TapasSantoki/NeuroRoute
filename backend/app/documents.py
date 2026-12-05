from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool

router = APIRouter(prefix="/documents")


@router.get("")
def list_documents(request: Request):
    return {"documents": request.app.state.library.list(), "max_bytes": request.app.state.upload_limit}


@router.post("", status_code=201)
async def upload(request: Request, filename: str):
    if request.headers.get("content-type") != "application/octet-stream":
        raise HTTPException(415, "Send the file as application/octet-stream.")
    data = bytearray()
    async for block in request.stream():
        if len(data) + len(block) > request.app.state.upload_limit:
            raise HTTPException(413, "File exceeds the configured upload limit.")
        data.extend(block)
    retriever = request.app.state.retriever
    if retriever is None:
        raise HTTPException(503, "Build the handbook index to initialize the encoder.")
    try:
        return await run_in_threadpool(request.app.state.library.add, filename, bytes(data), retriever.encoder)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.delete("/{document_id}")
def remove(document_id: str, request: Request):
    if not request.app.state.library.remove(document_id):
        raise HTTPException(404, "Unknown uploaded document.")
    return {"removed":document_id}

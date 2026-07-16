import httpx
from fastapi import Depends, FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ollama_client import OLLAMA_BASE_URL, generate_reply
from prompts import KICKOFF_PROMPT, SYSTEM_PROMPT
from storage import Storage

app = FastAPI()


def get_storage() -> Storage:
    return app.state.storage


def get_ollama() -> httpx.AsyncClient:
    return app.state.ollama


@app.on_event("startup")
async def _startup():
    if not hasattr(app.state, "storage"):
        app.state.storage = Storage("data")
    if not hasattr(app.state, "ollama"):
        app.state.ollama = httpx.AsyncClient(base_url=OLLAMA_BASE_URL)


@app.on_event("shutdown")
async def _shutdown():
    if hasattr(app.state, "ollama"):
        await app.state.ollama.aclose()


class MessageIn(BaseModel):
    content: str


def _history_for_ai(session):
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages += [{"role": m["role"], "content": m["content"]} for m in session["messages"]]
    return messages


@app.post("/api/sessions")
async def create_session(
    storage: Storage = Depends(get_storage),
    ollama: httpx.AsyncClient = Depends(get_ollama),
):
    session = storage.create_session()
    reply = await generate_reply(
        ollama,
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": KICKOFF_PROMPT},
        ],
    )
    storage.append_message(session["id"], "assistant", reply)
    return storage.get_session(session["id"])


@app.get("/api/sessions")
async def list_sessions(storage: Storage = Depends(get_storage)):
    return storage.list_sessions()


@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str, storage: Storage = Depends(get_storage)):
    session = storage.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="session not found")
    return session


@app.post("/api/sessions/{session_id}/messages")
async def post_message(
    session_id: str,
    body: MessageIn,
    storage: Storage = Depends(get_storage),
    ollama: httpx.AsyncClient = Depends(get_ollama),
):
    session = storage.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="session not found")
    storage.append_message(session_id, "user", body.content)
    session = storage.get_session(session_id)
    reply = await generate_reply(ollama, _history_for_ai(session))
    storage.append_message(session_id, "assistant", reply)
    return {"reply": reply}


@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str, storage: Storage = Depends(get_storage)):
    if not storage.delete_session(session_id):
        raise HTTPException(status_code=404, detail="session not found")
    return {"ok": True}


app.mount("/", StaticFiles(directory=".", html=True), name="static")

"""The API and live updates behind the supervisor dashboard."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints

from knowledge import closest
from store import HELP_REQUESTS, LEARNED, PREDEFINED, open_store

load_dotenv()


@asynccontextmanager
async def lifespan(_):
    closest("hello", await all_answers())  # read the saved answers now, so the first caller doesn't have to wait
    yield


app = FastAPI(title="Salon receptionist API", lifespan=lifespan)
app.state.store = open_store()
watchers: set[WebSocket] = set()
being_answered: set[str] = set()

COLLECTIONS = {"predefined": PREDEFINED, "learned": LEARNED}
Source = Literal["predefined", "learned"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class NewRequest(BaseModel):
    question: Text
    caller: Text = "Unknown caller"


class SupervisorAnswer(BaseModel):
    answer: Text


class SavedAnswer(BaseModel):
    question: Text
    answer: Text


async def use_store(method, *args):
    """Firestore calls wait on the network, so run them off the main loop."""
    return await run_in_threadpool(getattr(app.state.store, method), *args)


async def notify(event, data):
    """Send an update to every open dashboard and every call in progress."""
    for watcher in list(watchers):
        try:
            await watcher.send_json({"type": event, "data": data})
        except (WebSocketDisconnect, RuntimeError):
            watchers.discard(watcher)


def now():
    return datetime.now(timezone.utc).isoformat()


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/help-requests")
async def list_requests():
    requests = await use_store("all", HELP_REQUESTS)
    return sorted(requests, key=lambda request: request.get("created_at", ""), reverse=True)


@app.post("/help-requests", status_code=201)
async def create_request(new: NewRequest):
    request = await use_store("add", HELP_REQUESTS, {**new.model_dump(), "status": "pending", "created_at": now()})
    await notify("request_created", request)
    return request


@app.post("/help-requests/{request_id}/answer")
async def answer_request(request_id: str, body: SupervisorAnswer):
    already_answered = HTTPException(409, "Someone already answered this request.")
    if request_id in being_answered:  # another supervisor pressed send a moment earlier
        raise already_answered

    being_answered.add(request_id)
    try:
        request = await use_store("get", HELP_REQUESTS, request_id)
        if request is None:
            raise HTTPException(404, "That request doesn't exist.")
        if request["status"] == "resolved":
            raise already_answered

        changes = {"status": "resolved", "supervisor_response": body.answer, "answered_at": now()}
        request = await use_store("update", HELP_REQUESTS, request_id, changes)

        # Save the answer, so the agent can use it on the next call.
        saved = {"question": request["question"], "answer": body.answer, "request_id": request_id}
        await use_store("add", LEARNED, saved)
    finally:
        being_answered.discard(request_id)

    await notify("request_answered", request)
    return request


async def all_answers():
    return [
        {**entry, "source": source}
        for source, collection in COLLECTIONS.items()
        for entry in await use_store("all", collection)
    ]


@app.get("/knowledge")
async def list_answers():
    return await all_answers()


@app.get("/knowledge/search")
async def search_answers(question: Text):
    return await run_in_threadpool(closest, question, await all_answers())


@app.post("/knowledge", status_code=201)
async def add_answer(new: SavedAnswer):
    entry = await use_store("add", PREDEFINED, new.model_dump())
    await notify("knowledge_changed", {"id": entry["id"]})
    return {**entry, "source": "predefined"}


@app.put("/knowledge/{source}/{entry_id}")
async def edit_answer(source: Source, entry_id: str, changes: SavedAnswer):
    entry = await use_store("update", COLLECTIONS[source], entry_id, changes.model_dump())
    if entry is None:
        raise HTTPException(404, "That answer doesn't exist.")
    await notify("knowledge_changed", {"id": entry_id})
    return {**entry, "source": source}


@app.delete("/knowledge/{source}/{entry_id}", status_code=204)
async def delete_answer(source: Source, entry_id: str):
    if not await use_store("delete", COLLECTIONS[source], entry_id):
        raise HTTPException(404, "That answer doesn't exist.")
    await notify("knowledge_changed", {"id": entry_id})


@app.websocket("/ws")
async def live_updates(socket: WebSocket):
    # Browsers let any website open a WebSocket, so refuse pages that aren't this dashboard.
    # The voice agent isn't a browser and sends no origin.
    origin = socket.headers.get("origin")
    if origin and urlsplit(origin).netloc != socket.headers.get("host"):
        await socket.close(code=1008)
        return

    await socket.accept()
    watchers.add(socket)
    try:
        while True:
            await socket.receive_text()  # nothing to read, but this notices when the other side leaves
    except WebSocketDisconnect:
        pass
    finally:
        watchers.discard(socket)


# After `npm run build`, this one server also serves the dashboard.
dashboard = Path(__file__).parent.parent / "frontend" / "dist"
if dashboard.exists():
    app.mount("/", StaticFiles(directory=dashboard, html=True))

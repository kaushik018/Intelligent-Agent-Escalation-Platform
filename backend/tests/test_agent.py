"""Runs the real agent against the real API. Only the language model is faked, so no accounts are needed."""

import asyncio
import json
import socket
import threading
import time

import httpx
import pytest
import uvicorn
from livekit.agents import AgentSession, llm

import server
from agent import Receptionist
from store import MemoryStore


class ScriptedStream(llm.LLMStream):
    async def _run(self):
        self._event_ch.send_nowait(llm.ChatChunk(id="test", delta=self._llm.next_step(self._chat_ctx)))


class ScriptedLLM(llm.LLM):
    """Calls one tool for each caller question, then repeats back whatever it was told."""

    def __init__(self, tool):
        super().__init__()
        self.tool = tool

    def chat(self, *, chat_ctx, tools=None, conn_options=llm.llm.DEFAULT_API_CONNECT_OPTIONS, **_):
        return ScriptedStream(self, chat_ctx=chat_ctx, tools=tools or [], conn_options=conn_options)

    def next_step(self, chat_ctx):
        last = chat_ctx.items[-1]
        if last.type == "message" and last.role == "user":
            call = llm.FunctionToolCall(
                name=self.tool, arguments=json.dumps({"question": last.text_content}), call_id="call_1"
            )
            return llm.ChoiceDelta(role="assistant", tool_calls=[call])
        said = last.output if last.type == "function_call_output" else last.text_content
        return llm.ChoiceDelta(role="assistant", content=said)


@pytest.fixture
def backend():
    server.app.state.store = MemoryStore()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    api = uvicorn.Server(uvicorn.Config(server.app, port=port, log_level="error"))
    threading.Thread(target=api.run, daemon=True).start()
    while not api.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    api.should_exit = True


async def until(condition):
    async with asyncio.timeout(5):
        while not condition():
            await asyncio.sleep(0.05)


def spoken(session):
    return " ".join(
        item.text_content or "" for item in session.history.items if item.type == "message" and item.role == "assistant"
    )


async def test_known_questions_are_answered_from_saved_answers(backend):
    async with AgentSession(llm=ScriptedLLM("look_up_answer")) as session:
        await session.start(Receptionist(backend))
        await session.run(user_input="How much is a haircut?")
        assert "$45" in spoken(session)


async def test_a_supervisor_answer_reaches_the_caller_who_asked(backend):
    async with (
        AgentSession(llm=ScriptedLLM("ask_supervisor")) as session,
        AgentSession(llm=ScriptedLLM("ask_supervisor")) as other_call,
        httpx.AsyncClient(base_url=backend) as dashboard,
    ):
        await session.start(Receptionist(backend, caller="Priya"))
        await other_call.start(Receptionist(backend, caller="Sam"))
        await until(lambda: len(server.watchers) == 2)
        await session.run(user_input="Do you do bridal makeup?")

        [request] = (await dashboard.get("/help-requests")).json()
        assert (request["question"], request["caller"]) == ("Do you do bridal makeup?", "Priya")

        await dashboard.post(f"/help-requests/{request['id']}/answer", json={"answer": "Yes, from $120."})
        await until(lambda: "from $120" in spoken(session))
        assert "from $120" not in spoken(other_call)


async def test_a_backend_outage_does_not_end_the_call():
    async with AgentSession(llm=ScriptedLLM("look_up_answer")) as session:
        await session.start(Receptionist("http://127.0.0.1:9"))
        await session.run(user_input="When are you open?")
        assert "take a message" in spoken(session)

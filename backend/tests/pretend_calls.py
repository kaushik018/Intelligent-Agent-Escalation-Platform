"""Stands in for the language model, so the tests can hold calls without any accounts."""

import asyncio
import json

from livekit.agents import llm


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


async def until(condition, seconds=5):
    async with asyncio.timeout(seconds):
        while not condition():
            await asyncio.sleep(0.05)


def spoken(session):
    return " ".join(
        item.text_content or "" for item in session.history.items if item.type == "message" and item.role == "assistant"
    )

"""The voice agent. It answers calls from the salon's saved answers and asks a person when it isn't sure."""

import asyncio
import json
import logging
import os

import httpx
import websockets
from dotenv import load_dotenv
from livekit.agents import Agent, AgentServer, AgentSession, JobContext, ToolError, cli, function_tool
from livekit.agents.voice.room_io import AudioInputOptions, RoomOptions
from livekit.plugins import cartesia, deepgram, noise_cancellation, openai, silero

load_dotenv()
logger = logging.getLogger("receptionist")

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

INSTRUCTIONS = """You are the phone receptionist at a hair salon.
Be warm, clear and brief, because callers hear every word you say.

Before you answer any question about the salon, call look_up_answer and use only what it returns.
If none of the saved answers fit, or the caller wants a person, call ask_supervisor.
Never guess prices, opening hours, availability or policies."""


class Receptionist(Agent):
    def __init__(self, backend_url=BACKEND_URL, caller="Unknown caller"):
        super().__init__(instructions=INSTRUCTIONS)
        self.backend_url = backend_url
        self.backend = httpx.AsyncClient(base_url=backend_url, timeout=5)
        self.caller = caller
        self.waiting = {}  # requests from this call that a supervisor hasn't answered yet
        self.listener = None

    async def on_enter(self):
        self.listener = asyncio.create_task(self.relay_supervisor_answers())
        self.session.generate_reply(
            instructions="Greet the caller, say you're the salon's AI receptionist, and ask how you can help."
        )

    async def on_exit(self):
        self.listener.cancel()
        await self.backend.aclose()

    @function_tool
    async def look_up_answer(self, question: str) -> str:
        """Get the salon's saved answers that are closest to the caller's question.

        Args:
            question: The caller's question, written as one clear sentence.
        """
        saved = await self.call_backend("GET", "/knowledge/search", params={"question": question})
        return json.dumps([{"question": entry["question"], "answer": entry["answer"]} for entry in saved])

    @function_tool
    async def ask_supervisor(self, question: str) -> str:
        """Send a question to a human supervisor. Their answer reaches the caller during this call.

        Args:
            question: What the supervisor needs to answer, written so it makes sense on its own.
        """
        request = await self.call_backend(
            "POST", "/help-requests", json={"question": question, "caller": self.caller}
        )
        self.waiting[request["id"]] = question
        return "Sent. Tell the caller you're checking with your supervisor, and offer to help with anything else."

    async def call_backend(self, method, path, **options):
        try:
            response = await self.backend.request(method, path, **options)
            response.raise_for_status()
        except httpx.HTTPError as error:
            logger.error("Backend request failed: %s", type(error).__name__)
            raise ToolError("The salon's system is down. Apologize and offer to take a message.") from error
        return response.json()

    async def relay_supervisor_answers(self):
        """Tell the caller as soon as a supervisor answers one of their questions."""
        url = self.backend_url.replace("http", "ws", 1) + "/ws"
        async for socket in websockets.connect(url):  # reconnects by itself if the connection drops
            try:
                if self.waiting:  # an answer given while the connection was down never got here, so go and look
                    for request in await self.call_backend("GET", "/help-requests"):
                        self.pass_on(request)
                async for message in socket:
                    event = json.loads(message)
                    if event["type"] == "request_answered":
                        self.pass_on(event["data"])
            except websockets.ConnectionClosed:
                continue
            except ToolError:  # the API isn't ready yet
                await asyncio.sleep(1)

    def pass_on(self, request):
        """Tell the caller what the supervisor said. Answers for other calls come through here too, so skip those."""
        if request["status"] == "resolved" and request["id"] in self.waiting:
            question = self.waiting.pop(request["id"])
            self.session.generate_reply(
                instructions=f"Your supervisor just answered the caller's question. "
                f"Question: {question} Answer: {request['supervisor_response']} "
                f"Pass the answer on to the caller now."
            )


server = AgentServer()


@server.rtc_session()
async def answer_call(ctx: JobContext):
    await ctx.connect()
    participant = await ctx.wait_for_participant()

    session = AgentSession(
        stt=deepgram.STT(model="nova-3", language="multi"),  # speech to text
        llm=openai.LLM(model=os.getenv("OPENAI_MODEL") or "gpt-6-luna"),  # decides what to say and which tool to use
        tts=cartesia.TTS(),  # text to speech
        vad=silero.VAD.load(),  # notices when someone is speaking
    )
    await session.start(
        room=ctx.room,
        agent=Receptionist(caller=participant.name or participant.identity),
        room_options=RoomOptions(audio_input=AudioInputOptions(noise_cancellation=noise_cancellation.BVC())),
    )


if __name__ == "__main__":
    cli.run_app(server)

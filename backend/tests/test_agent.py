"""Runs the real agent against the real API. Only the language model is faked, so no accounts are needed."""

import httpx
from livekit.agents import AgentSession
from pretend_calls import ScriptedLLM, spoken, until

import server
from agent import Receptionist


async def test_known_questions_are_answered_from_saved_answers(api):
    async with AgentSession(llm=ScriptedLLM("look_up_answer")) as session:
        await session.start(Receptionist(api.url))
        await session.run(user_input="How much is a haircut?")
        assert "$45" in spoken(session)


async def test_a_supervisor_answer_reaches_the_caller_who_asked(api):
    async with (
        AgentSession(llm=ScriptedLLM("ask_supervisor")) as session,
        AgentSession(llm=ScriptedLLM("ask_supervisor")) as other_call,
        httpx.AsyncClient(base_url=api.url) as dashboard,
    ):
        await session.start(Receptionist(api.url, caller="Priya"))
        await other_call.start(Receptionist(api.url, caller="Sam"))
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

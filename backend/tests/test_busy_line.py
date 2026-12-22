"""100 calls at once. Each caller asks something only a supervisor can answer.

Two supervisors reply to every question at the same moment, and 20 calls lose their connection before
the answer comes. To see how fast the answers arrive: pytest tests/test_busy_line.py -s
"""

import asyncio
import random
from statistics import median, quantiles
from time import perf_counter

import httpx
from livekit.agents import AgentSession
from pretend_calls import ScriptedLLM, until

import server
from agent import Receptionist

CALLS = 100
DROPPED = 20


async def test_every_answer_reaches_only_the_caller_who_asked(api):
    sessions = [AgentSession(llm=ScriptedLLM("ask_supervisor")) for _ in range(CALLS)]
    heard = {n: [] for n in range(CALLS)}  # what each caller was told, and when

    def listen(n):
        def note(event):
            if event.item.type == "message" and "Your supervisor just answered" in (event.item.text_content or ""):
                heard[n].append((event.item.text_content, perf_counter()))

        sessions[n].on("conversation_item_added", note)

    async with httpx.AsyncClient(base_url=api.url, timeout=30) as dashboard:
        for n, session in enumerate(sessions):
            listen(n)
            await session.start(Receptionist(api.url, caller=str(n)))
        await until(lambda: len(server.watchers) == CALLS, seconds=30)
        await asyncio.gather(*(session.run(user_input=f"Question {n}") for n, session in enumerate(sessions)))
        requests = (await dashboard.get("/help-requests")).json()
        assert sorted(int(request["caller"]) for request in requests) == list(range(CALLS))

        # Some connections go quiet. The API can't reach those calls anymore.
        lost = random.Random(1).sample(sorted(server.watchers, key=id), DROPPED)
        server.watchers.difference_update(lost)

        accepted, sent = {}, {}
        for request in requests:
            n = int(request["caller"])
            sent[n] = perf_counter()
            replies = await asyncio.gather(
                *(
                    dashboard.post(f"/help-requests/{request['id']}/answer", json={"answer": f"{name}'s answer to {n}."})
                    for name in ("Ana", "Ben")
                )
            )
            assert sorted(reply.status_code for reply in replies) == [200, 409]
            [accepted[n]] = [reply.json()["supervisor_response"] for reply in replies if reply.status_code == 200]
        await until(lambda: sum(map(bool, heard.values())) >= CALLS - DROPPED, seconds=30)
        waits = [(times[0][1] - sent[n]) * 1000 for n, times in heard.items() if times]

        # The quiet connections close, so those agents connect again.
        for socket in lost:
            asyncio.run_coroutine_threadsafe(socket.close(), api.loop)
        await until(lambda: all(heard.values()), seconds=30)
        await asyncio.sleep(0.5)  # time for any answer to turn up twice, or in the wrong call

    for n, told in heard.items():
        assert len(told) == 1, f"caller {n} was told {len(told)} answers"
        assert accepted[n] in told[0][0], f"caller {n} heard someone else's answer"
    print(
        f"\n{CALLS} of {CALLS} answers reached the right caller, {DROPPED} of them after a dropped connection."
        f"\nWith a working connection, the agent had the answer in {median(waits):.0f} ms (median), "
        f"and 95% arrived within {quantiles(waits, n=20)[-1]:.0f} ms."
    )
    await asyncio.gather(*(session.aclose() for session in sessions))

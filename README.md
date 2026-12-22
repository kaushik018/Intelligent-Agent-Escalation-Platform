# Intelligent Agent Escalation Platform

An AI phone receptionist for a hair salon that knows when to ask a person.

The agent answers calls by voice. When the salon's saved answers don't cover a question, it sends the
question to a supervisor's live dashboard. The supervisor types an answer, the agent tells the caller
during the same call, and the answer is saved for the next one.

![A caller's question waiting on the supervisor dashboard, with an answer typed in](docs/dashboard.png)

## How a call works

```mermaid
flowchart TD
    A[Caller asks a question] --> B[Deepgram turns speech into text]
    B --> C{Is it covered by a saved answer?}
    C -- Yes --> D[OpenAI model words the reply]
    C -- No --> E[Question appears on the dashboard]
    E --> F[Supervisor types an answer]
    F --> G[(Saved for the next call)]
    F --> D
    D --> H[Cartesia speaks it to the caller]
```

The language model runs the conversation and has two tools:

| Tool | What it does |
|---|---|
| `look_up_answer` | Gets the 20 saved answers closest in meaning to the question. The model uses one only if it really fits. |
| `ask_supervisor` | Sends the question to the dashboard, then keeps helping the caller while they wait. |

LiveKit carries the audio. The dashboard and the agent both get updates over a WebSocket, so nobody has to refresh.

## Results

**Finding the right saved answer.** Tested on 120 caller questions that weren't used to choose the search method:

| The right answer is in the | Keyword search | Search by meaning (used now) |
|---|---|---|
| first result | 32% | **67%** |
| top 5 results | 58% | **90%** |
| 20 results the agent reads | 82% | **95%** |

Keyword search misses "Can I bring my dog?" when a caller says "is it ok if my puppy comes with me". A small
embedding model, [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2), finds it
first. A search runs on the CPU and takes about 2 ms. The questions and the 60 saved answers are made up, so
real callers could score differently.

**Getting each supervisor's answer to the right caller.** With 100 calls at once, all 100 answers reached the
right caller, and nobody heard anyone else's. In this test, two supervisors answer every question at the same
moment and only the first one counts. 20 of the calls also lose their connection before the answer comes. The
language model and speech are scripted, and everything runs on one computer.

```bash
cd backend
pip install -r requirements-dev.txt
python -m evals.search                  # search scores
pytest tests/test_busy_line.py -s       # 100 calls at once
```

## Run the dashboard

This part needs no accounts. You need Python 3.12 or newer and Node.js 22.12 or newer. The first start
downloads the search model (90 MB).

```bash
# Terminal 1: the API, at http://localhost:8000
cd backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn server:app --reload

# Terminal 2: the dashboard, at http://localhost:3000
cd frontend
npm install
npm start
```

To see a question arrive, open the dashboard and run this in a third terminal:

```bash
curl -X POST http://localhost:8000/help-requests \
  -H "Content-Type: application/json" \
  -d '{"question": "Do you do bridal makeup?", "caller": "Priya"}'
```

## Run the voice agent

The agent needs API keys from [LiveKit](https://livekit.io), [OpenAI](https://platform.openai.com),
[Deepgram](https://deepgram.com) and [Cartesia](https://cartesia.ai). Keep the API from the last step running.

```bash
cd backend
source venv/bin/activate
pip install -r requirements-agent.txt
cp .env.example .env            # then fill in your keys
python agent.py download-files
python agent.py console         # talk to it from your terminal
python agent.py dev             # or take calls through LiveKit
```

To keep data after a restart, add the path of a Firebase service account file to `.env`. Without it,
everything stays in memory.

## Test

```bash
cd backend
pip install -r requirements-dev.txt
pytest

cd ../frontend
npm test
```

The backend tests run the real agent against the real API. Only the language model is replaced with a
scripted one, so they need no keys and make no real calls.

## Limits

- **There is no login yet.** Anyone who can open the dashboard can answer callers, so keep it on your own
  computer or a private network.
- The agent answers questions. It can't book or change appointments.
- The search model only understands English.

## Project layout

```
backend/
  agent.py        the voice agent and its two tools
  server.py       the API and live updates
  knowledge.py    finds the saved answers closest in meaning
  store.py        keeps data in memory or Firebase
  evals/          the test questions, and the search scores
  tests/
frontend/
  src/HelpRequests.jsx    questions waiting for a supervisor
  src/SavedAnswers.jsx    what the agent knows
  src/useSalon.js         loads data and listens for updates
```

**Built with:** Python, FastAPI, LiveKit Agents, OpenAI, FastEmbed, Deepgram, Cartesia, Firebase, React, Material UI

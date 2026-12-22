import asyncio
import socket
import threading
import time
from types import SimpleNamespace

import pytest
import uvicorn
from fastapi.testclient import TestClient

import server
from store import MemoryStore


@pytest.fixture
def client():
    server.app.state.store = MemoryStore()
    with TestClient(server.app) as client:
        yield client


@pytest.fixture
def api():
    """The real API, running in the background so that real agents can connect to it."""
    server.app.state.store = MemoryStore()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    running = uvicorn.Server(uvicorn.Config(server.app, port=port, log_level="error"))
    loop = asyncio.new_event_loop()
    threading.Thread(target=loop.run_until_complete, args=(running.serve(),), daemon=True).start()
    while not running.started:
        time.sleep(0.05)
    yield SimpleNamespace(url=f"http://127.0.0.1:{port}", loop=loop)
    running.should_exit = True

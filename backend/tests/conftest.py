import pytest
from fastapi.testclient import TestClient

import server
from store import MemoryStore


@pytest.fixture
def client():
    server.app.state.store = MemoryStore()
    with TestClient(server.app) as client:
        yield client

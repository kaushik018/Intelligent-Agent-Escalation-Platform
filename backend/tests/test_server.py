import pytest
from starlette.websockets import WebSocketDisconnect

from knowledge import closest


def ask(client, question="Do you do bridal makeup?"):
    return client.post("/help-requests", json={"question": question, "caller": "Priya"}).json()


def test_an_answered_request_is_saved_for_the_next_call(client):
    request = ask(client)
    assert request["status"] == "pending"

    reply = client.post(f"/help-requests/{request['id']}/answer", json={"answer": "Yes, from $120."})
    assert reply.status_code == 200
    assert reply.json()["status"] == "resolved"

    found = client.get("/knowledge/search", params={"question": "how much is bridal makeup"}).json()
    assert found[0]["answer"] == "Yes, from $120."
    assert found[0]["source"] == "learned"


def test_live_updates_reach_the_dashboard(client):
    with client.websocket_connect("/ws") as socket:
        request = ask(client)
        assert socket.receive_json() == {"type": "request_created", "data": request}
        client.post(f"/help-requests/{request['id']}/answer", json={"answer": "Yes"})
        update = socket.receive_json()
        assert update["type"] == "request_answered"
        assert update["data"]["supervisor_response"] == "Yes"


def test_a_request_can_only_be_answered_once(client):
    url = f"/help-requests/{ask(client)['id']}/answer"
    assert client.post(url, json={"answer": "Yes"}).status_code == 200
    assert client.post(url, json={"answer": "No"}).status_code == 409


def test_missing_items_return_404(client):
    assert client.post("/help-requests/nope/answer", json={"answer": "Hi"}).status_code == 404
    assert client.put("/knowledge/learned/nope", json={"question": "Q", "answer": "A"}).status_code == 404
    assert client.delete("/knowledge/predefined/nope").status_code == 404


@pytest.mark.parametrize("body", [{}, {"question": ""}, {"question": "   "}, {"question": "x" * 2001}])
def test_bad_questions_are_rejected(client, body):
    assert client.post("/help-requests", json=body).status_code == 422


def test_saved_answers_can_be_added_edited_and_deleted(client):
    entry = client.post("/knowledge", json={"question": "Is there parking?", "answer": "Yes"}).json()
    url = f"/knowledge/predefined/{entry['id']}"

    assert client.put(url, json={"question": "Is there parking?", "answer": "Behind the building"}).status_code == 200
    assert "Behind the building" in [item["answer"] for item in client.get("/knowledge").json()]

    assert client.delete(url).status_code == 204
    assert entry["id"] not in [item["id"] for item in client.get("/knowledge").json()]


def test_other_websites_cannot_listen_in(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws", headers={"origin": "https://somewhere-else.example"}):
            pass


def test_search_goes_by_meaning_not_shared_words():
    entries = [
        {"question": "Can I bring my dog?", "answer": "Only service animals, sorry."},
        {"question": "Where are you located?", "answer": "We're at 210 Main Street."},
        {"question": "How much does a haircut cost?", "answer": "From $45."},
    ]
    assert closest("which road can I find you on", entries)[0]["question"] == "Where are you located?"
    assert closest("anything", []) == []

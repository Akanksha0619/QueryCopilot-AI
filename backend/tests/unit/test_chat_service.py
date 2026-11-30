"""ChatService with an in-memory repository and the test walker standing in for LangGraph."""
import asyncio

import pytest

from app.core.config import Settings
from app.core.exceptions import Conflict
from app.graph.nodes import Nodes
from app.graph.routing import END, ENTRY, edges
from app.services import chat_service
from app.services.model_service import MockLLM


def fake_build_graph(deps, retries, checkpointer=None):
    class Graph:
        async def ainvoke(self, state, config):
            nodes, topology, current = Nodes(deps).all(), edges(retries), ENTRY
            while current != END:
                state.update(await nodes[current](state))
                current = topology[current][0](state)
            return state
    return Graph()


class Repo:
    def __init__(self, fail=None):
        self.saved, self.released, self.fail = [], [], fail

    async def begin_request(self, *a):
        return None

    async def thread_id(self, _):
        return "thread"

    async def messages(self, _, last=None):
        return []

    async def save_turn(self, key, cid, user, assistant, response, audit):
        if self.fail:
            raise self.fail
        self.saved.append((key, user, assistant, response, audit))

    async def release_request(self, key):
        self.released.append(key)


def send(monkeypatch, repo, message="compound interest in python"):
    monkeypatch.setattr(chat_service, "build_graph", fake_build_graph)
    service = chat_service.ChatService(Settings(), repo, MockLLM(), type("S", (), {"load": None})(), None)
    return asyncio.run(service.handle(request_id="r" * 64, idempotency_key="k" * 64, conversation_id="c",
                                      message=message, requested_output="python", input_mode="text"))


def test_saved_identifiers_fit_database_columns(monkeypatch):
    repo = Repo()
    response = send(monkeypatch, repo)
    key, _, _, stored, audit = repo.saved[0]
    assert response == stored and len(audit["request_id"]) <= 64 and len(key) <= 64
    assert response["request_id"] == "r" * 64


@pytest.mark.parametrize("failure", [Conflict("superseded"), RuntimeError("db down")])
def test_persistence_failure_is_never_reported_as_success(monkeypatch, failure):
    repo = Repo(fail=failure)
    with pytest.raises(Exception) as raised:
        send(monkeypatch, repo)
    assert type(raised.value).__name__ in ("Conflict", "AppError") and repo.released
    assert "db down" not in str(raised.value)


def test_secret_never_reaches_storage(monkeypatch):
    repo = Repo()
    send(monkeypatch, repo, "python with password=Sup3rSecretValue")
    assert "Sup3rSecretValue" not in str(repo.saved)

"""Test-only walker over the production topology. It does NOT verify LangGraph itself."""
import asyncio

from app.graph.nodes import Dependencies, Nodes
from app.graph.routing import END, ENTRY, edges
from app.graph.state import new_state
from app.security.pii_detection import BLOCKING, detect, redact
from app.services.model_service import Generation, MockLLM
from app.workers.schema.models import Catalog, Column, Table

CATALOG = Catalog(tables=[Table(schema_name="demo", name="employees", columns=[
    Column(name="id", type="INTEGER"), Column(name="full_name", type="TEXT"), Column(name="salary", type="NUMERIC")])])


class ScriptedLLM(MockLLM):
    def __init__(self, *outputs):
        self.outputs, self.calls = list(outputs), []

    async def generate(self, kind, messages):
        self.calls.append((kind, messages))
        if not self.outputs:
            return await super().generate(kind, messages)
        item = self.outputs.pop(0) if len(self.outputs) > 1 else self.outputs[0]
        if isinstance(item, Exception):
            raise item
        return Generation(code=item)


def run(text, selected=None, llm=None, context=None, max_retries=2, sql_validator=None, schema_error=None):
    llm = llm or ScriptedLLM()
    saved, schema_calls = [], []

    async def load_context(_):
        return context or {"history": []}

    async def load_catalog():
        schema_calls.append(1)
        if schema_error:
            raise schema_error
        return CATALOG

    async def persist(state):
        saved.append(dict(state))

    deps = Dependencies(llm=llm, load_context=load_context, load_catalog=load_catalog, persist=persist)
    if sql_validator:
        deps.sql_validator = sql_validator
    nodes, topology = Nodes(deps).all(), edges(max_retries)
    kinds = detect(text)
    state = new_state(request_id="r1", conversation_id="c1", thread_id="t1",
                      user_input=redact(text, BLOCKING), requested_output=selected, sensitive_kinds=sorted(kinds))

    async def walk():
        current = ENTRY
        for _ in range(60):
            state.update(await nodes[current](state))
            router, targets = topology[current]
            nxt = router(state)
            assert nxt in targets, (current, nxt)
            if nxt == END:
                return state
            current = nxt
        raise AssertionError("graph did not terminate")

    asyncio.run(walk())
    return state, llm, saved, schema_calls

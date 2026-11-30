"""Small async nodes. Each returns only the state keys it changes. Dependencies are injected."""
import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.agents.super_agent.planner import build_planning_messages, conversational_reply, resolve_output_type
from app.agents.super_agent.prompts import build_messages
from app.core.exceptions import AppError
from app.governance.output_checks import check_output
from app.governance.policy_engine import evaluate_input
from app.security.input_guardrails import validate_text
from app.security.prompt_injection import normalize
from app.workers.python.validator import validate_python
from app.workers.schema.models import Catalog
from app.workers.schema.retriever import render, retrieve
from app.workers.sql.validator import validate_sql

log = logging.getLogger("graph")


@dataclass
class Dependencies:
    llm: object  # .generate(kind, messages) -> Generation; .model_id(kind) -> str
    load_context: Callable[[str], Awaitable[dict]]
    load_catalog: Callable[[], Awaitable[Catalog]]
    persist: Callable[[dict], Awaitable[None]]
    max_input_chars: int = 4000
    sql_validator: Callable = validate_sql
    python_validator: Callable = validate_python


class Nodes:
    def __init__(self, deps: Dependencies):
        self.deps = deps

    def all(self) -> dict:
        names = ["input_validation", "guardrails", "governance", "load_context", "super_agent",
                 "output_routing", "schema_retrieval", "sql_generation", "sql_validation", "python_generation",
                 "python_validation", "output_governance", "retry_handling", "finalize", "persistence"]
        return {n: self._wrap(n, getattr(self, n)) for n in names}

    def _wrap(self, name: str, fn):
        async def node(state: dict) -> dict:
            if name == "persistence":
                # Errors propagate: never report success when nothing was saved.
                return {**await fn(state), "trace": [*state["trace"], name]}
            try:
                update = await fn(state)
            except AppError as exc:
                update = {"error": exc.message, "error_code": exc.code}
            except Exception:
                log.error("node failed: %s", name, exc_info=True)
                update = {"error": "The request could not be processed.", "error_code": "workflow_error"}
            return {**update, "trace": [*state["trace"], name]}
        return node

    async def input_validation(self, state):
        problem = validate_text(state["user_input"], self.deps.max_input_chars)
        if state["requested_output"] not in (None, "sql", "python"):
            problem = "Output type must be 'sql' or 'python'."
        return {"error": problem, "error_code": "invalid_input"} if problem else {}

    async def guardrails(self, state):
        return {"user_input": normalize(state["user_input"]).strip()}

    async def governance(self, state):
        return {"governance_result": evaluate_input(state["user_input"], state["sensitive_kinds"])}

    async def load_context(self, state):
        return {"conversation_context": await self.deps.load_context(state["conversation_id"])}

    async def super_agent(self, state):
        reply = conversational_reply(state["user_input"])
        if reply:
            return {"conversational_reply": reply}
        context = state["conversation_context"]
        plan = await self.deps.llm.plan(build_planning_messages(
            state["user_input"], state["requested_output"], context))
        if plan.intent == "conversation":
            return {"conversational_reply": plan.response or "How can I help you?"}
        previous = context.get("last_output_type") if plan.is_follow_up else None
        output, question = resolve_output_type(
            state["user_input"], state["requested_output"], previous, follow_up=plan.is_follow_up)
        if output and plan.output_type and output != plan.output_type:
            question = f"I understood both SQL and Python possibilities. Which output do you want?"
            output = None
        return {"output_type": output, "clarification": question, "is_follow_up": plan.is_follow_up}

    async def output_routing(self, state):
        return {}

    async def schema_retrieval(self, state):
        context = state["conversation_context"]
        follow_up = state["is_follow_up"]
        query = state["user_input"] + (" " + context.get("last_request", "") if follow_up else "")
        # Metadata is re-read each turn so revoked tables are never reused from history.
        selected = retrieve(await self.deps.load_catalog(), query,
                            context.get("last_tables") if follow_up else None)
        if not selected.tables:
            return {"clarification": "I could not match your request to any approved table. "
                                     "Name the tables or business terms involved."}
        return {"catalog": selected.model_dump(), "schema_context": render(selected)}

    async def _generate(self, state, kind: str):
        if state.get("clarification"):
            return {}
        context = state["conversation_context"]
        previous = context.get("last_code", "") if (
            context.get("last_output_type") == kind and state["is_follow_up"]) else ""
        feedback = (state.get("validation_result") or {}).get("errors")
        result = await self.deps.llm.generate(kind, build_messages(
            kind, state["user_input"], context.get("history", []), state["schema_context"], previous, feedback))
        return {"generated_code": result.code, "explanation": result.explanation,
                "validation_result": None}

    async def sql_generation(self, state):
        return await self._generate(state, "sql")

    async def python_generation(self, state):
        return await self._generate(state, "python")

    async def sql_validation(self, state):
        if state.get("clarification"):
            return {}
        catalog = Catalog.model_validate(state["catalog"])
        return {"validation_result": await asyncio.to_thread(self.deps.sql_validator, state["generated_code"], catalog)}

    async def python_validation(self, state):
        return {"validation_result": await asyncio.to_thread(self.deps.python_validator, state["generated_code"])}

    async def output_governance(self, state):
        if state.get("clarification"):
            return {"governance_result": {**state["governance_result"], "output_approved": True}}
        verdict = check_output(state["generated_code"], state["explanation"], state["validation_result"])
        validation = dict(state["validation_result"] or {"errors": [], "warnings": [], "checks": []})
        known = {(e["code"], e["message"]) for e in validation["errors"]}
        validation["errors"] = validation["errors"] + [
            e for e in verdict["errors"] if e["code"] != "not_validated" and (e["code"], e["message"]) not in known]
        validation["passed"] = verdict["approved"]
        return {"validation_result": validation,
                "governance_result": {**state["governance_result"], "output_approved": verdict["approved"]}}

    async def retry_handling(self, state):
        return {"retry_count": state["retry_count"] + 1}

    async def finalize(self, state):
        governance = state.get("governance_result") or {}
        response = {"status": "failed", "output_type": state.get("output_type"), "code": None,
                    "validation": None, "retry_count": state["retry_count"], "message": ""}
        if state.get("conversational_reply"):
            response.update(status="conversation", message=state["conversational_reply"])
        elif state.get("error"):
            response.update(status="error", message=state["error"], error_code=state["error_code"])
        elif governance.get("decision") == "block":
            response.update(status="blocked", message="This request was blocked by the governance policy.",
                            policy_reasons=governance["reasons"])
        elif state.get("clarification"):
            response.update(status="clarification", message=state["clarification"])
        elif governance.get("output_approved") is True and (state.get("validation_result") or {}).get("passed") is True:
            response.update(status="approved", code=state["generated_code"], validation=state["validation_result"],
                            message=state["explanation"] or "Generated code passed static validation.")
        else:
            # Rejected code is deliberately not returned or stored.
            response.update(validation=state.get("validation_result"),
                            message="No output passed validation within the retry limit.")
        # Drop rejected code from state so later checkpoints do not carry it forward.
        cleanup = {} if response["code"] else {"generated_code": "", "explanation": ""}
        return {"final_response": response, **cleanup}

    async def persistence(self, state):
        await self.deps.persist(state)
        return {}

"""Graph topology as data. workflow.py compiles exactly this into LangGraph."""

ENTRY = "input_validation"
END = "__end__"


def _stopped(state: dict) -> bool:
    return bool(state.get("error"))


def next_or_final(target: str):
    return lambda state: "finalize" if _stopped(state) else target


def after_governance(state: dict) -> str:
    blocked = (state.get("governance_result") or {}).get("decision") == "block"
    return "finalize" if blocked or _stopped(state) else "load_context"


def after_routing(state: dict) -> str:
    if _stopped(state) or state.get("clarification") or state.get("conversational_reply"):
        return "finalize"
    return {"sql": "schema_retrieval", "python": "python_generation"}.get(state.get("output_type"), "finalize")


def make_after_output_governance(max_retries: int):
    def route(state: dict) -> str:
        approved = (state.get("governance_result") or {}).get("output_approved")
        if approved or _stopped(state) or state["retry_count"] >= max_retries:
            return "finalize"
        return "retry_handling"
    return route


def after_retry(state: dict) -> str:
    return "sql_generation" if state["output_type"] == "sql" else "python_generation"


def edges(max_retries: int) -> dict:
    """node -> (router, possible_targets)"""
    def to(router, *targets):
        return router, list(targets)
    return {
        "input_validation": to(next_or_final("guardrails"), "guardrails", "finalize"),
        "guardrails": to(next_or_final("governance"), "governance", "finalize"),
        "governance": to(after_governance, "load_context", "finalize"),
        "load_context": to(next_or_final("super_agent"), "super_agent", "finalize"),
        "super_agent": to(next_or_final("output_routing"), "output_routing", "finalize"),
        "output_routing": to(after_routing, "schema_retrieval", "python_generation", "finalize"),
        "schema_retrieval": to(next_or_final("sql_generation"), "sql_generation", "finalize"),
        "sql_generation": to(next_or_final("sql_validation"), "sql_validation", "finalize"),
        "sql_validation": to(next_or_final("output_governance"), "output_governance", "finalize"),
        "python_generation": to(next_or_final("python_validation"), "python_validation", "finalize"),
        "python_validation": to(next_or_final("output_governance"), "output_governance", "finalize"),
        "output_governance": to(make_after_output_governance(max_retries), "retry_handling", "finalize"),
        "retry_handling": to(after_retry, "sql_generation", "python_generation"),
        "finalize": to(lambda s: "persistence", "persistence"),
        "persistence": to(lambda s: END, END),
    }

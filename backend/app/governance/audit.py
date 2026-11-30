"""Audit event construction. Only identifiers, codes and decisions: never prompts or code."""
from .policies import POLICY_VERSION, PROMPT_VERSION


def build_event(state: dict, model_id: str | None) -> dict:
    response = state["final_response"]
    validation = response.get("validation") or {}
    return {
        "event_type": f"chat.{response['status']}",
        "policy_decision": (state.get("governance_result") or {}).get("decision", "not_evaluated"),
        "request_id": state["request_id"],
        "conversation_id": state["conversation_id"],
        "metadata": {
            "model": model_id, "policy_version": POLICY_VERSION, "prompt_version": PROMPT_VERSION,
            "output_type": state.get("output_type"), "retry_count": state.get("retry_count", 0),
            "policy_reasons": (state.get("governance_result") or {}).get("reasons", []),
            "validation_codes": sorted({e["code"] for e in validation.get("errors", [])}),
            "worker_trace": state.get("trace", []), "error_code": state.get("error_code"),
        },
    }

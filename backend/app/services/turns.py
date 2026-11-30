"""Pure mapping from a finished graph state to what is stored."""
import uuid

from app.security.pii_detection import redact


def build_turn(state: dict) -> tuple[dict, dict, dict]:
    response = dict(state["final_response"])
    turn_id, user_id, assistant_id = str(uuid.uuid4()), uuid.uuid4(), uuid.uuid4()
    response.update(conversation_id=state["conversation_id"], request_id=state["request_id"],
                    user_message_id=str(user_id), assistant_message_id=str(assistant_id))
    content = state["user_input"]  # secrets were already redacted before the graph ran
    if response["status"] == "blocked":
        content = redact(content)
    user = {"id": user_id, "content": content, "requested_output": state["requested_output"],
            "meta": {"turn_id": turn_id, "input_mode": state["input_mode"]}}
    assistant = {"id": assistant_id, "content": response["message"], "requested_output": response["output_type"],
                 "generated_code": response["code"], "validation_status": response["status"],
                 "meta": {"turn_id": turn_id, "output_type": response["output_type"],
                          "validation": response["validation"], "retry_count": response["retry_count"],
                          "policy_reasons": response.get("policy_reasons", []),
                          "tables": [f"{t['schema_name']}.{t['name']}" for t in (state.get("catalog") or {}).get("tables", [])],
                          "request": content[:500]}}
    return user, assistant, response

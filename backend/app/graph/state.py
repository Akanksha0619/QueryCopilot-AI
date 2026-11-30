from typing import Any, TypedDict


class AgentState(TypedDict):
    request_id: str
    conversation_id: str
    thread_id: str
    user_input: str
    sensitive_kinds: list[str]
    input_mode: str
    requested_output: str | None
    output_type: str | None
    is_follow_up: bool
    conversation_context: dict[str, Any]
    catalog: dict | None
    schema_context: str
    generated_code: str
    explanation: str
    validation_result: dict | None
    retry_count: int
    governance_result: dict | None
    final_response: dict | None
    error: str | None
    error_code: str | None
    clarification: str | None
    conversational_reply: str | None
    trace: list[str]


def new_state(*, request_id: str, conversation_id: str, thread_id: str, user_input: str,
              requested_output: str | None, sensitive_kinds: list[str], input_mode: str = "text") -> AgentState:
    """Every key is set so nothing leaks between turns on the same checkpoint thread."""
    return AgentState(
        request_id=request_id, conversation_id=conversation_id, thread_id=thread_id,
        user_input=user_input, sensitive_kinds=sensitive_kinds, input_mode=input_mode,
        requested_output=requested_output, output_type=None, is_follow_up=False, conversation_context={}, catalog=None,
        schema_context="", generated_code="", explanation="", validation_result=None, retry_count=0,
        governance_result=None, final_response=None, error=None, error_code=None, clarification=None,
        conversational_reply=None, trace=[])

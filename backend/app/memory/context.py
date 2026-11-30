"""Builds bounded model context from stored messages. Full history stays in PostgreSQL."""
MAX_MESSAGES = 6
MAX_CHARS = 6000


def build_context(messages: list[dict]) -> dict:
    """`messages` is chronological. Blocked and errored exchanges never re-enter a prompt."""
    excluded = {m["metadata"].get("turn_id") for m in messages if m.get("validation_status") in ("blocked", "error")}
    usable = [m for m in messages if m["metadata"].get("turn_id") not in excluded]
    history, size = [], 0
    for message in reversed(usable[-MAX_MESSAGES:]):
        size += len(message["content"])
        if size > MAX_CHARS:
            break
        history.append({"role": message["role"], "content": message["content"]})
    context: dict = {"history": history[::-1]}
    for message in reversed(usable):
        meta = message["metadata"]
        if message["role"] == "assistant" and meta.get("output_type"):
            context["last_output_type"] = meta["output_type"]
            break
    for message in reversed(usable):
        if message["role"] == "assistant" and message.get("generated_code"):
            meta = message["metadata"]
            if meta.get("output_type") == context.get("last_output_type"):
                context.update(last_code=message["generated_code"], last_tables=meta.get("tables", []),
                               last_request=meta.get("request", ""))
            break
    return context

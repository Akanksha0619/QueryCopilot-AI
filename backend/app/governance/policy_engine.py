from app.security import input_guardrails
from app.security.pii_detection import BLOCKING

from .policies import POLICY_VERSION


def evaluate_input(text: str, sensitive_kinds: list[str]) -> dict:
    """Deterministic allow/block decision. `sensitive_kinds` is computed before redaction."""
    reasons = input_guardrails.screen(text)
    reasons += [f"sensitive_data:{k}" for k in sorted(set(sensitive_kinds) & BLOCKING)]
    return {"decision": "block" if reasons else "allow", "reasons": reasons, "policy_version": POLICY_VERSION}

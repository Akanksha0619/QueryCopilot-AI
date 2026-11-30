from app.security.pii_detection import BLOCKING, detect


def check_output(code: str, explanation: str, validation: dict | None) -> dict:
    """Final gate. Anything not positively validated is rejected (fail closed)."""
    errors: list[dict] = []
    if not validation or validation.get("passed") is not True:
        errors.append({"code": "not_validated", "message": "Output did not pass static validation."})
    if not code.strip():
        errors.append({"code": "empty_output", "message": "No code was generated."})
    for kind in sorted(detect(f"{code}\n{explanation}") & BLOCKING):
        errors.append({"code": "sensitive_output", "message": f"Output contains a possible {kind.replace('_', ' ')}."})
    return {"approved": not errors, "errors": errors}

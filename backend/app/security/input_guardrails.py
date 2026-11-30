import re

from app.security.prompt_injection import detect_injection

_MALICIOUS = re.compile(
    r"\b(keylogger|ransomware|reverse shell|credential stealer|steal (passwords?|credentials|cookies)|sql injection (attack|payload)|ddos)\b", re.I)


def validate_text(text: str, max_chars: int) -> str | None:
    if not text.strip():
        return "The request is empty."
    if len(text) > max_chars:
        return f"The request exceeds {max_chars} characters."
    if "\x00" in text:
        return "The request contains invalid characters."
    return None


def screen(text: str) -> list[str]:
    reasons = [f"prompt_injection:{r}" for r in detect_injection(text)]
    if _MALICIOUS.search(text):
        reasons.append("unsupported_request:malicious_tooling")
    return reasons

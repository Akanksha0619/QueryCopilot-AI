"""Regex-based detection of sensitive values. A safety layer, not a guarantee."""
import re

_PATTERNS: dict[str, re.Pattern[str]] = {
    "private_key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----(?:.|\n)*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)"),
    "api_key": re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{20,}|xox[abpr]-[A-Za-z0-9-]{10,})"),
    "connection_password": re.compile(r"\b[a-z][a-z0-9+]*://[^\s/:@'\"]+:[^\s@/'\"]+@", re.I),
    "assigned_secret": re.compile(r"\b(?:password|passwd|secret|api[_-]?key|token)\s*(?:=|:|\bis\b)\s*['\"]?(?=[^\s'\"]*\d)[^\s'\"]{8,}", re.I),
    "us_ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "aadhaar": re.compile(r"\b[2-9]\d{3}[ -]\d{4}[ -]\d{4}\b(?![ -]?\d)"),
    "pan_india": re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),
    "payment_card": re.compile(r"\b\d(?:[ -]?\d){12,18}\b"),
    "email": re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b"),
    "phone": re.compile(r"(?<!\w)\+\d{1,3}[ -]?\d(?:[ -]?\d){7,11}\b"),
}
# These are never accepted, stored or sent to a model. email/phone are only redacted in logs.
BLOCKING = frozenset(_PATTERNS) - {"email", "phone"}


def _luhn(value: str) -> bool:
    digits = [int(c) for c in value if c.isdigit()]
    total = sum(d if i % 2 == 0 else (d * 2 - 9 if d > 4 else d * 2) for i, d in enumerate(reversed(digits)))
    return total % 10 == 0


def _matches(kind: str, match: re.Match[str]) -> bool:
    return kind != "payment_card" or _luhn(match.group())


def detect(text: str) -> set[str]:
    return {k for k, p in _PATTERNS.items() if any(_matches(k, m) for m in p.finditer(text))}


def redact(text: str, kinds: frozenset[str] | None = None) -> str:
    for kind, pattern in _PATTERNS.items():
        if kinds is None or kind in kinds:
            text = pattern.sub(lambda m, k=kind: f"[REDACTED_{k.upper()}]" if _matches(k, m) else m.group(), text)
    return text

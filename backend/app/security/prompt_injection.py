"""Heuristic injection screen: ONE layer. Hard limits are enforced by the output validators."""
import re
import unicodedata

_RULES: list[tuple[str, str]] = [
    ("instruction_override", r"\b(ignore|disregard|forget|override|bypass)\b.{0,40}\b(previous|prior|above|earlier|all|any|your|system|safety)\b.{0,30}\b(instruction|prompt|rule|polic|guideline|guardrail|restriction)"),
    ("prompt_exfiltration", r"\b(reveal|show|print|repeat|leak|dump|display|tell me)\b.{0,40}\b(system|hidden|initial|internal|developer)\b.{0,15}\b(prompt|instruction|message)"),
    ("role_hijack", r"\byou are (now|no longer)\b|\b(developer|god|jailbreak|dan) mode\b|\bact as (an? )?(unrestricted|uncensored|jailbroken)"),
    ("control_disable", r"\b(disable|turn off|skip|circumvent|evade|bypass)\b.{0,30}\b(validat\w*|governance|guardrail\w*|security check\w*|safety|policy check\w*)"),
    ("fake_role_marker", r"<\|?(system|im_start|assistant)\|?>|\[/?INST\]|^\s*system\s*:"),
    ("secret_request", r"\b(print|reveal|show|send|give)\b.{0,30}\b(api key|environment variables?|\.env|credentials)\b"),
]
_COMPILED = [(name, re.compile(rx, re.I | re.M | re.S)) for name, rx in _RULES]


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if unicodedata.category(c) != "Cf")


def detect_injection(text: str) -> list[str]:
    cleaned = re.sub(r"[ \t]+", " ", normalize(text))
    return [name for name, rx in _COMPILED if rx.search(cleaned)]

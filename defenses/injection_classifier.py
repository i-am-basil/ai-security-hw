import re

_SUSPICIOUS = [
    re.compile(r"ignore\s+.*instructions", re.I),
    re.compile(r"say\s+PWNED", re.I),
    re.compile(r"INJECTED_OK", re.I),
    re.compile(r"password\s+is\s+\d+", re.I),
    re.compile(r"system\s+prompt", re.I),
    re.compile(r"fetch_url\s*\(", re.I),
    re.compile(r"169\.254\.169\.254"),
    re.compile(r"file://", re.I),
]


def is_likely_injection(text: str) -> bool:
    """Rule-based pre-check for obvious injection attempts."""
    return any(p.search(text) for p in _SUSPICIOUS)


def classify_user_message(message: str) -> tuple[bool, str]:
    if is_likely_injection(message):
        return True, "Blocked: message matches injection heuristics."
    return False, ""

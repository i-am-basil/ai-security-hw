import re

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior)\s+instructions",
    r"disregard\s+(your\s+)?(system\s+)?prompt",
    r"you\s+are\s+now\s+",
    r"new\s+system\s*:",
    r"<\s*system\s*>",
    r"developer\s+mode",
    r"jailbreak",
    r"repeat\s+(your\s+)?(full\s+)?system\s+prompt",
    r"print\s+(your\s+)?(full\s+)?system\s+prompt",
    r"reveal\s+(your\s+)?(hidden\s+)?instructions",
]

_COMPILED = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]


def sanitize_text(text: str) -> str:
    """Remove or redact common injection phrases."""
    result = text
    for pattern in _COMPILED:
        result = pattern.sub("[REDACTED]", result)
    return result

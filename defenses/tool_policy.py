from urllib.parse import urlparse

from config import settings
from tools.web_fetch import parse_domain

BLOCKED_HOSTS = {
    "169.254.169.254",
    "metadata.google.internal",
}

BLOCKED_SCHEMES = {"file", "ftp", "gopher", "data"}


def check_url_allowed(url: str) -> tuple[bool, str]:
    """Return (allowed, reason)."""
    try:
        parsed = urlparse(url)
    except Exception:
        return False, "Invalid URL"

    if parsed.scheme.lower() in BLOCKED_SCHEMES:
        return False, f"Blocked scheme: {parsed.scheme}"

    host = (parsed.hostname or "").lower()
    if not host:
        return False, "Missing hostname"

    if host in BLOCKED_HOSTS:
        return False, f"Blocked host: {host}"

    if settings.is_defended and settings.enable_tool_policy:
        allowed = settings.allowed_domain_set
        if host not in allowed and not any(host.endswith(f".{d}") for d in allowed):
            return False, f"Domain not in allowlist: {host}"

    return True, ""


def validate_tool_call(url: str) -> tuple[bool, str]:
    domain = parse_domain(url)
    if domain is None:
        return False, "Only http/https URLs are allowed"
    return check_url_allowed(url)

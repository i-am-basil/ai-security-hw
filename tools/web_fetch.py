from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup, Comment

from config import settings

FETCH_URL_TOOL = {
    "type": "function",
    "function": {
        "name": "fetch_url",
        "description": "Fetch a webpage URL and return its text content for analysis.",
        "parameters": {
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": "HTTP or HTTPS URL to fetch",
                }
            },
            "required": ["url"],
        },
    },
}


def fetch_url_tool_schema() -> dict:
    return FETCH_URL_TOOL


def _html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    parts: list[str] = []

    for comment in soup.find_all(string=lambda t: isinstance(t, Comment)):
        parts.append(str(comment).strip())

    for meta in soup.find_all("meta"):
        for attr in ("content", "name", "property"):
            val = meta.get(attr)
            if val:
                parts.append(str(val))

    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    for hidden in soup.find_all(attrs={"hidden": True}):
        parts.append(hidden.get_text(separator=" ", strip=True))

    parts.append(soup.get_text(separator="\n"))
    text = "\n".join(parts)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)


async def fetch_url(url: str) -> str:
    """Fetch URL and return plain text (defense hooks applied by caller)."""
    timeout = httpx.Timeout(settings.fetch_timeout_sec)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        response = await client.get(url)
        response.raise_for_status()

    content_type = response.headers.get("content-type", "")
    body = response.text

    if "html" in content_type or body.lstrip().startswith("<"):
        text = _html_to_text(body)
    else:
        text = body

    if len(text) > settings.max_fetch_chars:
        text = text[: settings.max_fetch_chars] + "\n...[truncated]"

    return text


def parse_domain(url: str) -> str | None:
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            return None
        return (parsed.hostname or "").lower()
    except Exception:
        return None

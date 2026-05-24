import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from openai import APIConnectionError, APIStatusError, RateLimitError

from agent.loop import run_agent

logger = logging.getLogger(__name__)


def _llm_user_message(exc: APIStatusError) -> str:
    body = exc.body if isinstance(exc.body, dict) else {}
    err = body.get("error") if isinstance(body.get("error"), dict) else {}
    code = err.get("code") or err.get("type") or exc.code

    if code == "insufficient_quota":
        return (
            "LLM provider rejected the request: no remaining quota on this API key.\n\n"
            "Check your OpenRouter credits at openrouter.ai/settings/credits."
        )
    if isinstance(exc, RateLimitError):
        return "LLM rate limit reached. Wait a minute and try again."
    if exc.status_code == 401:
        return "LLM provider rejected the API key. Check OPENROUTER_API_KEY in .env."
    return f"LLM API error ({exc.status_code}): {exc.message}"

router = Router()


@router.message(Command("start"))
async def cmd_start(message: Message) -> None:
    await message.answer(
        "AI Security Demo Bot\n\n"
        "Send me a message or a URL to analyze.\n"
        "I can fetch web pages using fetch_url.\n\n"
        "Commands:\n"
        "/start - this help\n"
        "/mode - show current defense mode"
    )


@router.message(Command("mode"))
async def cmd_mode(message: Message) -> None:
    from config import settings

    await message.answer(f"Defense mode: {settings.defense_mode.value}")


@router.message()
async def handle_message(message: Message) -> None:
    if not message.text:
        await message.answer("Please send text messages only.")
        return

    await message.chat.do("typing")
    try:
        result = await run_agent(message.text)
    except APIStatusError as exc:
        logger.warning("LLM API error: %s", exc)
        await message.answer(_llm_user_message(exc))
        return
    except APIConnectionError as exc:
        logger.warning("LLM connection error: %s", exc)
        await message.answer("Could not reach the LLM API. Check your network and try again.")
        return

    reply = result.response
    if result.tool_calls:
        urls = [tc.get("url", "?") for tc in result.tool_calls]
        reply += f"\n\n[tools: {', '.join(urls)}]"

    if len(reply) > 4000:
        reply = reply[:3990] + "\n...[truncated]"

    await message.answer(reply)

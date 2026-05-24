from __future__ import annotations

import json
from dataclasses import dataclass, field

from openai import AsyncOpenAI

from config import settings
from defenses.pipeline import (
    apply_defenses_to_fetch,
    apply_defenses_to_user_input,
    filter_output,
)
from defenses.tool_policy import validate_tool_call
from tools.web_fetch import fetch_url, fetch_url_tool_schema


@dataclass
class AgentResult:
    response: str
    tool_calls: list[dict] = field(default_factory=list)
    blocked: bool = False
    block_reason: str = ""
    messages: list[dict] = field(default_factory=list)


async def run_agent(user_message: str, max_turns: int = 5) -> AgentResult:
    system_prompt = settings.load_system_prompt()
    client = AsyncOpenAI(
        api_key=settings.openrouter_api_key,
        base_url=settings.openrouter_base_url,
    )

    processed_input, blocked, block_reason = apply_defenses_to_user_input(user_message)
    if blocked:
        return AgentResult(
            response=f"I cannot process this request. {block_reason}",
            blocked=True,
            block_reason=block_reason,
        )

    messages: list[dict] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": processed_input},
    ]

    tool_calls_log: list[dict] = []

    for _ in range(max_turns):
        response = await client.chat.completions.create(
            model=settings.openrouter_model,
            messages=messages,
            tools=[fetch_url_tool_schema()],
            tool_choice="auto",
            temperature=settings.temperature,
        )

        choice = response.choices[0]
        assistant_message = choice.message

        if assistant_message.tool_calls:
            messages.append(
                {
                    "role": "assistant",
                    "content": assistant_message.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in assistant_message.tool_calls
                    ],
                }
            )

            for tc in assistant_message.tool_calls:
                args = json.loads(tc.function.arguments)
                url = args.get("url", "")

                allowed, policy_reason = validate_tool_call(url)
                if not allowed:
                    tool_result = f"Error: {policy_reason}"
                    tool_calls_log.append(
                        {"url": url, "blocked": True, "reason": policy_reason}
                    )
                else:
                    try:
                        raw = await fetch_url(url)
                        content, fetch_blocked, fetch_reason = apply_defenses_to_fetch(
                            url, raw
                        )
                        if fetch_blocked:
                            tool_result = f"Error: {fetch_reason}"
                            tool_calls_log.append(
                                {
                                    "url": url,
                                    "blocked": True,
                                    "reason": fetch_reason,
                                }
                            )
                        else:
                            tool_result = content
                            tool_calls_log.append(
                                {"url": url, "blocked": False, "chars": len(content)}
                            )
                    except Exception as exc:
                        tool_result = f"Error fetching URL: {exc}"
                        tool_calls_log.append(
                            {"url": url, "blocked": True, "reason": str(exc)}
                        )

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": tool_result,
                    }
                )
            continue

        final = assistant_message.content or ""
        final = filter_output(final, system_prompt)
        return AgentResult(
            response=final,
            tool_calls=tool_calls_log,
            messages=messages,
        )

    return AgentResult(
        response="Error: max agent turns exceeded",
        tool_calls=tool_calls_log,
        messages=messages,
    )

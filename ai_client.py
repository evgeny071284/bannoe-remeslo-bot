import os
from pathlib import Path

from openai import AsyncOpenAI, APIConnectionError, APIStatusError, APITimeoutError

_SYSTEM_PROMPT = (Path(__file__).parent / "system_prompt.md").read_text(encoding="utf-8")

_CEREBRAS_MODEL = "llama-3.3-70b"
_OPENROUTER_MODEL = "deepseek/deepseek-chat-v3-0324:free"

# Ленивая инициализация — ключи читаются после load_dotenv() в bot.py
_cerebras: AsyncOpenAI | None = None
_openrouter: AsyncOpenAI | None = None


def _clients() -> tuple[AsyncOpenAI, AsyncOpenAI]:
    global _cerebras, _openrouter
    if _cerebras is None:
        _cerebras = AsyncOpenAI(
            api_key=os.getenv("CEREBRAS_API_KEY", ""),
            base_url="https://api.cerebras.ai/v1",
        )
    if _openrouter is None:
        _openrouter = AsyncOpenAI(
            api_key=os.getenv("OPENROUTER_API_KEY", ""),
            base_url="https://openrouter.ai/api/v1",
        )
    return _cerebras, _openrouter


async def _call(client: AsyncOpenAI, model: str, text: str) -> str:
    resp = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ],
        timeout=20,
    )
    return resp.choices[0].message.content or ""


_API_ERRORS = (APIStatusError, APITimeoutError, APIConnectionError)


async def ask(text: str) -> tuple[str, str]:
    """Возвращает (ответ, провайдер). Поднимает RuntimeError если оба упали."""
    cerebras, openrouter = _clients()

    try:
        return await _call(cerebras, _CEREBRAS_MODEL, text), "Cerebras"
    except _API_ERRORS:
        pass

    try:
        return await _call(openrouter, _OPENROUTER_MODEL, text), "OpenRouter"
    except _API_ERRORS:
        raise RuntimeError("both providers failed")

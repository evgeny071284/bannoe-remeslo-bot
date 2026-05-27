import os
from pathlib import Path

from openai import AsyncOpenAI, APIConnectionError, APIStatusError, APITimeoutError

_SYSTEM_PROMPT = (Path(__file__).parent / "system_prompt.md").read_text(encoding="utf-8")

_CEREBRAS_MODEL = "llama3.1-8b"
_OPENROUTER_MODEL = "meta-llama/llama-3.3-70b-instruct:free"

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

    print(f"[AI] → Cerebras: {text[:50]!r}")
    try:
        result = await _call(cerebras, _CEREBRAS_MODEL, text)
        print(f"[Cerebras] ✓ ответ получен")
        return result, "Cerebras"
    except _API_ERRORS as e:
        print(f"[Cerebras] ✗ {type(e).__name__}: {e}")
    except Exception as e:
        print(f"[Cerebras] ✗ неожиданная ошибка {type(e).__name__}: {e}")

    print(f"[AI] → OpenRouter (резерв)")
    try:
        result = await _call(openrouter, _OPENROUTER_MODEL, text)
        print(f"[OpenRouter] ✓ ответ получен")
        return result, "OpenRouter"
    except _API_ERRORS as e:
        print(f"[OpenRouter] ✗ {type(e).__name__}: {e}")
        raise RuntimeError("both providers failed")
    except Exception as e:
        print(f"[OpenRouter] ✗ неожиданная ошибка {type(e).__name__}: {e}")
        raise RuntimeError("both providers failed")

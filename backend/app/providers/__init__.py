"""Adapters with explicit dispatch. Ollama never falls through to a paid model."""

import asyncio
import os
import re
from dataclasses import dataclass
from typing import Any

import httpx

MODELS = {
    "fast": "llama3.2:latest",
    "code": "deepseek-coder:6.7b",
    "strong": "deepseek-r1:14b",
    "cloud": "gemini-2.5-flash",
}
RATES = {"fast": (0.10, 0.30), "code": (0.25, 0.75), "strong": (1.50, 6.0), "cloud": (0.30, 2.50)}


def cost(tier: str, inp: int, out: int) -> float:
    a, b = RATES[tier]
    return (a * inp + b * out) / 1_000_000


@dataclass(frozen=True)
class Reply:
    text: str
    input_tokens: int
    output_tokens: int
    truncated: bool = False


class UpstreamError(Exception):
    """Safe to log. Never include upstream payloads."""


class Provider:
    def __init__(self, mode: str = "fixture", url: str = "http://127.0.0.1:11434", timeout: float = 120):
        if mode not in {"fixture", "ollama"}:
            raise ValueError("unknown provider")
        self.mode = mode
        self.client = httpx.AsyncClient(base_url=url, timeout=timeout, trust_env=False)
        self.timeout = timeout

    async def close(self) -> None:
        await self.client.aclose()

    async def invoke(
        self,
        tier: str,
        messages: list[dict[str, str]],
        temperature: float,
        max_tokens: int,
        schema: dict[str, Any] | None = None,
    ) -> Reply:
        try:
            if tier == "cloud":
                if not os.environ.get("GEMINI_API_KEY") or self.mode == "fixture":
                    raise UpstreamError("cloud disabled")
                async with asyncio.timeout(self.timeout):
                    return await self._gemini(messages, temperature, max_tokens, schema)
            if self.mode == "fixture":
                from .fixtures import respond

                prompt = messages[-1]["content"]
                answer = respond(tier, prompt)
                await asyncio.sleep({"fast": 0.005, "code": 0.010, "strong": 0.020}[tier])
                return Reply(
                    answer[: 4 * max_tokens],
                    sum((len(m["content"]) + 3) // 4 for m in messages),
                    min((len(answer) + 3) // 4, max_tokens),
                    len(answer) > 4 * max_tokens,
                )
            body: dict[str, Any] = {
                "model": MODELS[tier],
                "messages": messages,
                "stream": False,
                "think": False,
                "options": {"seed": 42, "temperature": temperature, "num_predict": max_tokens},
            }
            if schema is not None:
                body["format"] = schema
            async with asyncio.timeout(self.timeout):
                response = await self.client.post("/api/chat", json=body)
            response.raise_for_status()
            data = response.json()
            text = re.sub(r"^\s*<think>.*?</think>", "", data["message"]["content"], flags=re.DOTALL).strip()
            if data.get("done") is not True or "<think>" in text:
                raise UpstreamError("incomplete response")
            return Reply(
                text,
                int(data["prompt_eval_count"]),
                int(data["eval_count"]),
                data.get("done_reason") == "length",
            )
        except UpstreamError:
            raise
        except Exception:  # noqa: BLE001 - sanitize third-party exception payloads
            raise UpstreamError("upstream request failed") from None

    async def _gemini(
        self,
        messages: list[dict[str, str]],
        temperature: float,
        max_tokens: int,
        schema: dict[str, Any] | None,
    ) -> Reply:
        from google import genai

        config: dict[str, Any] = {
            "temperature": temperature,
            "max_output_tokens": max_tokens,
            "system_instruction": "\n".join(m["content"] for m in messages if m["role"] == "system") or None,
        }
        if schema is not None:
            config.update(response_mime_type="application/json", response_json_schema=schema)
        contents = [
            {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
            for m in messages
            if m["role"] != "system"
        ]
        async with genai.Client(api_key=os.environ["GEMINI_API_KEY"]).aio as client:
            result = await client.models.generate_content(
                model=MODELS["cloud"], contents=contents, config=config
            )
            usage = result.usage_metadata
            return Reply(
                result.text or "",
                usage.prompt_token_count,
                usage.total_token_count - usage.prompt_token_count,
                result.candidates[0].finish_reason == "MAX_TOKENS",
            )

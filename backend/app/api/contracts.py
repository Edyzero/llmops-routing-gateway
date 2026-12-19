"""OpenAI chat subset and tenant-scoped management payloads."""

import json
import time
from typing import Any, Literal

from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from app.providers import MODELS

Policy = Literal["static_fast", "static_strong", "heuristic_router", "learned_cascade_router"]
Tier = Literal["fast", "strong", "code"]


class Message(BaseModel):
    role: Literal["user", "assistant", "system", "developer"]
    content: str = Field(min_length=1, max_length=16000)


class Chat(BaseModel):
    model_config = ConfigDict(extra="forbid")
    messages: list[Message] = Field(min_length=1, max_length=32)
    model: Policy | Literal["auto"] = "auto"
    stream: bool = False
    temperature: float = Field(default=0, ge=0, le=2)
    max_tokens: int = Field(default=512, ge=1, le=4096)
    response_format: dict[str, Any] | None = None


class Config(BaseModel):
    policy: Policy | None = None
    threshold: float | None = Field(default=None, ge=0, le=1)
    tier: Tier | None = None
    fault: Literal["none", "503", "429", "bad_json", "timeout", "latency"] | None = None


def completion(row, reply, stream):
    meta = dict(id="chatcmpl-" + row["id"], created=int(time.time()), model=MODELS[row["tier"]])
    headers = {
        "X-Gateway-" + k: str(v)
        for k, v in {
            "Trace-Id": row["id"],
            "Model-Used": meta["model"],
            "Cache-Status": row["cache"],
            "Route-Reason": row["reason"],
            "Latency-Ms": round(row["latency_ms"], 3),
        }.items()
    }
    finish = "length" if reply.truncated else "stop"
    if not stream:
        return JSONResponse(
            dict(
                **meta,
                object="chat.completion",
                choices=[
                    dict(index=0, message=dict(role="assistant", content=reply.text), finish_reason=finish)
                ],
                usage=dict(
                    prompt_tokens=reply.input_tokens,
                    completion_tokens=reply.output_tokens,
                    total_tokens=reply.input_tokens + reply.output_tokens,
                ),
            ),
            headers=headers,
        )

    async def events():
        # Buffer until the entire answer passes output checks.
        deltas = [{"role": "assistant"}] + [
            {"content": reply.text[i : i + 32]} for i in range(0, len(reply.text), 32)
        ]
        for delta in [*deltas, {}]:
            packet = dict(
                **meta,
                object="chat.completion.chunk",
                choices=[dict(index=0, delta=delta, finish_reason=None if delta else finish)],
            )
            yield "data: " + json.dumps(packet) + "\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(events(), media_type="text/event-stream", headers=headers)

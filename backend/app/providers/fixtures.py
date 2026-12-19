"""Small deterministic demo double. CI replays real captures for quality."""

import json
import re


def respond(tier: str, prompt: str) -> str:
    if "json" in prompt.lower():
        return json.dumps({"status": "ok", "tier": tier})
    match = re.search(r"(\d{1,8})\s*%\s+of\s+(\d{1,8})", prompt, re.IGNORECASE)
    if match:
        return f"{int(match[1]) * int(match[2]) / 100:g}"
    if tier == "code":
        return "def square(x):\n    return x * x"
    return f"Fixture ({tier}) · {prompt[:160]}"

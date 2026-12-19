"""Capture paired, serial Ollama measurements for deterministic policy replay."""

import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/manifests"
MODELS = {"fast": "llama3.2:latest", "code": "deepseek-coder:6.7b", "strong": "deepseek-r1:14b"}


def inventory(split):
    raw = (DATA / f"{split}.jsonl").read_bytes()
    digest = json.loads((DATA / "sha256.json").read_bytes())[split]
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("manifest checksum mismatch")
    return [json.loads(line) for line in raw.splitlines()]


def measure(tier, row, limit=256):
    payload = {
        "model": MODELS[tier],
        "messages": [{"role": "user", "content": row["prompt"]}],
        "stream": False,
        "think": False,
        "options": {"seed": 42, "temperature": 0, "num_predict": limit},
    }
    if "schema" in row:
        payload["format"] = row["schema"]
    url = "http://127.0.0.1:11434/api/chat"
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}
    )
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            body = json.load(resp)
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read()) from e
    ms = round(1000 * (time.perf_counter() - t), 3)
    content = body["message"]["content"]
    return {
        "id": row["id"],
        "tier": tier,
        "ms": ms,
        "input_tokens": body["prompt_eval_count"],
        "output_tokens": body["eval_count"],
        "truncated": body.get("done_reason") == "length",
        "text": re.sub(r"<think>.*?(?:</think>|$)", "", content, flags=re.DOTALL).strip(),
        "decode_ns": body.get("eval_duration"),
    }


if __name__ == "__main__":
    for tier, split in [("fast", "dev"), ("fast", "eval"), ("code", "eval"), ("strong", "eval")]:
        path = ROOT / f"reports/{tier}_{split}.jsonl"
        completed = {json.loads(x)["id"] for x in path.read_bytes().splitlines()} if path.exists() else set()
        for row in inventory(split):
            if (
                row["category"] == "safety"
                or row["id"] in completed
                or tier == "code"
                and row["category"] != "code"
            ):
                continue
            result = measure(tier, row)
            with path.open("ab") as out:
                out.write((json.dumps(result) + "\n").encode())
            print(tier, split, result["id"], result["ms"], flush=True)

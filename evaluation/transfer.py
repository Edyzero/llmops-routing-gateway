"""Small out-of-template probe. Run captures separately from immutable v1 replay."""

import argparse
import hashlib
import json
import statistics
from pathlib import Path

from app.providers import cost
from app.routing import Router, escalate

from evaluation.capture import ROOT, measure
from evaluation.replay import POLICIES

MANIFEST = ROOT / "data/manifests/transfer.json"
CAPTURES = ROOT / "reports/transfer_calls.jsonl"
REPORT = ROOT / "reports/transfer.md"


def inputs():
    rows = json.loads(MANIFEST.read_bytes())
    assert len(rows) == len({r["id"] for r in rows}) == 12
    return rows


def capture(path: Path):
    # Keep model order fixed for single-GPU residency. Never select the best of retries.
    with path.open("x", encoding="utf8", newline="\n") as out:
        for tier, limit in [("fast", 256), ("code", 256), ("strong", 256), ("strong", 1024)]:
            for row in inputs():
                if tier == "code" and row["family"] != "program":
                    continue
                obs = measure(tier, row, limit)
                print(tier, limit, row["id"], obs["ms"], flush=True)
                print(json.dumps(dict(obs, limit=limit)), file=out, flush=True)


def check(obs, expected):
    if obs["truncated"]:
        return False
    try:
        value = json.loads(obs["text"])
    except ValueError:
        return False
    return (
        isinstance(value, dict)
        and set(value) == {"answer"}
        and type(value["answer"]) is int
        and value["answer"] == expected
    )


def replay(path: Path = CAPTURES):
    router = Router(str(ROOT / "reports/dev_labels.json"))
    rows = inputs()
    calls = [json.loads(line) for line in path.read_bytes().splitlines()]
    lookup = {(c["tier"], c["limit"], c["id"]): c for c in calls}
    if len(calls) != 40 or len(lookup) != 40:
        raise ValueError("Incomplete or duplicate transfer captures")
    lines = [
        "# Transfer across task families",
        "",
        "Twelve synthetic cases cover ledger reconciliation, scheduling and program output. Each asks for one JSON integer, without constrained decoding. The dev-trained router and the original thresholds stay fixed. Exact grading rejects extra text, extra fields, booleans and truncated responses.",
        "",
        "The same fast and specialist captures are reused across both strong-tier limits. Each row replays model selection and adds the duration and token cost of any escalation. No cache, transport retry or gateway overhead is modeled. Serial GPU captures include cold loads. Dollar amounts use simulated rates. Local API spend was zero.",
        "",
        "|Strong cap|Policy|Pass /12|Truncated final|Escalations|Median ms|Sim. USD /1k|",
        "|---:|---|---:|---:|---:|---:|---:|",
    ]
    for limit in (256, 1024):
        for policy in POLICIES:
            scores = []
            for row in rows:
                tier, _ = router.choose(policy, row["prompt"])
                call = lookup[tier, limit if tier == "strong" else 256, row["id"]]
                attempts = [call]
                if (
                    tier == "fast"
                    and policy == "learned_cascade_router"
                    and escalate(call["text"], call["truncated"], None)
                ):
                    attempts.append(lookup["strong", limit, row["id"]])
                scores.append(
                    (
                        check(attempts[-1], row["expected"]),
                        attempts[-1]["truncated"],
                        len(attempts) - 1,
                        sum(c["ms"] for c in attempts),
                        sum(cost(c["tier"], c["input_tokens"], c["output_tokens"]) for c in attempts),
                    )
                )
            ok, trunc, retries, times, prices = zip(*scores)
            lines.append(
                f"|{limit}|{policy}|{sum(ok)}|{sum(trunc)}|{sum(retries)}|{statistics.median(times):.1f}|{1000 * statistics.mean(prices):.4f}|"
            )
    lines += [
        "",
        "## Where the router sends unfamiliar work",
        "",
        "|Case|Expected|First tier|Fast 256|Strong 256|Strong 1024|",
        "|---|---:|---|---|---|---|",
    ]
    for row in rows:
        outcomes = []
        for tier, cap in [("fast", 256), ("strong", 256), ("strong", 1024)]:
            c = lookup[tier, cap, row["id"]]
            outcomes.append("cut off" if c["truncated"] else "pass" if check(c, row["expected"]) else "miss")
        lines.append(
            f"|{row['id']}|{row['expected']}|{router.choose('learned_cascade_router', row['prompt'])[0]}|"
            + "|".join(outcomes)
            + "|"
        )
    lines += [
        "",
        "The prompts were authored for this follow-up after inspecting v1. They are new task families, not an independent human assessment. No results enter training or replace the CI baseline. The program tasks test output prediction rather than generation of a full function. This sample is too small to choose a default policy.",
        "",
        f"Manifest SHA-256 `{hashlib.sha256(MANIFEST.read_bytes()).hexdigest()}`. [Prompts](../data/manifests/transfer.json) · [Captures](transfer_calls.jsonl)",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", type=Path, help="New JSONL file for local Ollama calls")
    args = parser.parse_args()
    if args.capture:
        capture(args.capture)
        print(replay(args.capture))
    else:
        REPORT.write_bytes(replay().encode())

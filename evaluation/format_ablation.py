"""Post-hoc formatting intervention. Keep prompts and token limits fixed."""

import argparse
import json
import re
from pathlib import Path

from evaluation.capture import measure
from evaluation.transfer import CAPTURES, ROOT, check, inputs

CONSTRAINED = ROOT / "reports/transfer_structured.jsonl"
SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "integer"}},
    "required": ["answer"],
    "additionalProperties": False,
}
ARMS = [("fast", 256), ("code", 256), ("strong", 1024)]


def capture(path):
    with path.open("x", encoding="utf8", newline="\n") as out:
        for tier, cap in ARMS:
            for row in inputs():
                if tier == "code" and row["family"] != "program":
                    continue
                obs = measure(tier, dict(row, schema=SCHEMA), cap)
                print(json.dumps(dict(obs, limit=cap)), file=out, flush=True)
                print(row["id"], tier, obs["ms"], flush=True)


def checked(path):
    calls = [json.loads(line) for line in path.read_bytes().splitlines()]
    data = {(c["tier"], c["limit"], c["id"]): c for c in calls}
    if len(data) != len(calls):
        raise ValueError("duplicate capture")
    return data


def summarize(path=CONSTRAINED):
    raw, formatted = checked(CAPTURES), checked(path)
    table = []
    for tier, cap in ARMS:
        strict = embedded = constrained = count = 0
        for row in inputs():
            if tier == "code" and row["family"] != "program":
                continue
            key = tier, cap, row["id"]
            obs = raw[key]
            passes = check(obs, row["expected"])
            fragments = re.findall(r"\{[^{}]*\}", obs["text"])
            strict += passes
            embedded += passes or (
                len(fragments) == 1 and check(dict(obs, text=fragments[0]), row["expected"])
            )
            constrained += check(formatted[key], row["expected"])
            count += 1
        table.append(
            dict(
                tier=tier,
                limit=cap,
                cases=count,
                strict=strict,
                single_object=embedded,
                constrained=constrained,
            )
        )
    return table


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", type=Path)
    args = parser.parse_args()
    if args.capture:
        capture(args.capture)
    print(json.dumps(summarize(args.capture or CONSTRAINED), indent=2))

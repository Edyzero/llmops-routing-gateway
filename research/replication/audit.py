"""Standalone Strata audit. Run with Python 3.11+ from any directory."""

import hashlib
import json
import re
import statistics
from pathlib import Path

PRICES = {"fast": (0.10, 0.30), "code": (0.25, 0.75), "strong": (1.50, 6.0)}
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data/manifests"
RAW = ROOT / "reports"


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def index(path):
    records = rows(path)
    by_id = {r["id"]: r for r in records}
    if len(by_id) != len(records):
        raise ValueError(f"Duplicate IDs in {path}")
    return by_id


def grade(case, answer):
    """Never execute generated code. Recognize canonical equivalent forms."""
    kind = case["category"]
    if kind == "json":
        try:
            return json.dumps(json.loads(answer), sort_keys=True) == json.dumps(
                case["expected"], sort_keys=True
            )
        except ValueError:
            return False
    if kind in ("math", "cache"):
        numbers = re.findall(r"-?\d+(?:\.\d+)?", answer.replace(",", ""))
        return bool(numbers) and float(numbers[-1]) == case["expected"]
    if kind != "code":
        raise ValueError(kind)
    block = re.search(r"```(?:python|sql|sqlite)?\s*([^`]+)```", answer, re.I)
    code = block[1] if block else answer
    n = case["n"]
    if case["language"] == "sql":
        return bool(
            re.fullmatch(
                rf"select (?:x|\*) from items where x ?> ?{n} order by x(?: asc)?;?",
                " ".join(code.lower().split()),
            )
        )
    compact = "".join(code.split())
    return any(
        compact == f"deff(x):return({expr})%{case['k']}"
        for square in ("x*x", "x**2")
        for expr in (f"{n}+{square}", f"{square}+{n}")
    )


def summary(records, prices):
    times = [r["ms"] for r in records]
    tokens = [sum(r[field] for r in records) for field in ("input_tokens", "output_tokens")]
    return dict(
        count=len(times),
        token_totals=tokens,
        median_ms=statistics.median(times),
        mean_ms=statistics.mean(times),
        dollars=sum(t * p for t, p in zip(tokens, prices, strict=True)) / 1e6,
    )


def main():
    hashes = json.loads((DATA / "sha256.json").read_text())
    for name, digest in hashes.items():
        if hashlib.sha256((DATA / f"{name}.jsonl").read_bytes()).hexdigest() != digest:
            raise ValueError(name)
    dev, test = (index(DATA / f"{name}.jsonl") for name in ("dev", "eval"))
    prompts = {case["prompt"] for case in dev.values()}
    templates = {re.sub(r"\d+", "#", p) for p in prompts}
    output = dict(
        id_overlap=len(dev.keys() & test.keys()),
        exact_overlap=sum(c["prompt"] in prompts for c in test.values()),
        digit_masked_overlap=sum(re.sub(r"\d+", "#", c["prompt"]) in templates for c in test.values()),
        eval_size=len(test),
    )
    for tier, rates in PRICES.items():
        records = index(RAW / f"{tier}_eval.jsonl")
        expected = {
            key
            for key, case in test.items()
            if case["category"] in ("code", "json", "math") and (tier != "code" or case["category"] == "code")
        }
        records = {key: row for key, row in records.items() if not key.startswith("cache-")}
        if records.keys() != expected or any(r["tier"] != tier for r in records.values()):
            raise ValueError(f"{tier} coverage mismatch {records.keys() ^ expected}")
        passed = sorted(
            key for key, row in records.items() if not row["truncated"] and grade(test[key], row["text"])
        )
        exact = [
            key
            for key in passed
            if not key.startswith("math-")
            or re.fullmatch(r"[+-]?\d+(?:\.\d+)?", records[key]["text"].strip())
        ]
        bare = [key for key in exact if not key.startswith("code-") or "```" not in records[key]["text"]]
        output[tier] = dict(
            **summary(records.values(), rates),
            passed=len(passed),
            pass_ids=passed,
            strict_math_ids=exact,
            bare_code_ids=bare,
            truncated=sum(r["truncated"] for r in records.values()),
        )
    (HERE / "audit.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()

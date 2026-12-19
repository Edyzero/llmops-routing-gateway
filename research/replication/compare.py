"""Replay arithmetic from raw captures and the declared route of each decision."""

import json
import math
from statistics import median, quantiles

from audit import HERE, PRICES, RAW, index, rows


def check(name, observed, expected):
    if not math.isclose(observed, expected, rel_tol=1e-8, abs_tol=1e-10):
        raise ValueError((name, observed, expected))


def reconcile(policy, benchmark, decisions, audit, raw, controls):
    cohort = [r for r in decisions if r["policy"] == policy]
    expected = {key for key in raw["fast"] if not key.startswith("cache-")}
    if len(cohort) != len(expected) or {d["id"] for d in cohort} != expected:
        raise ValueError(policy)
    times, costs = [], []
    strict = relaxed = tokens = 0
    for d in cohort:
        key = d["id"]
        tier = d["tier"]
        if policy.startswith("static_") and (tier != policy[7:] or d["escalated"]):
            raise ValueError(d)
        calls = [raw[tier][key]]
        if d["escalated"]:
            calls.append(raw["fast"][key])
        duration = sum(r["ms"] for r in calls)
        cost = sum(
            (r["input_tokens"] * PRICES[r["tier"]][0] + r["output_tokens"] * PRICES[r["tier"]][1]) / 1e6
            for r in calls
        )
        count = sum(r["output_tokens"] for r in calls)
        passed = key in audit[tier]["strict_math_ids"]
        if key.startswith("code-") and calls[0]["text"].count("```") > 2:
            passed = False
        check(key, d["passed"], passed)
        check(key, d["usd"], cost)
        check(key, d["ms"], duration)
        check(key, d["tokens"], count)
        times.append(duration)
        costs.append(cost)
        tokens += count
        strict += key in audit[tier]["bare_code_ids"]
        relaxed += key in audit[tier]["pass_ids"]
    n = len(cohort)
    metrics = dict(
        accuracy=(sum(r["passed"] for r in cohort) + sum(c["passed"] for c in controls))
        / (n + len(controls)),
        model_accuracy=sum(r["passed"] for r in cohort) / n,
        usd_per_1k=sum(costs) * 1000 / n,
        p50_ms=median(times),
        p95_ms=quantiles(times, n=20, method="inclusive")[-1],
        escalation_rate=sum(r["escalated"] for r in cohort) / n,
        output_tokens_per_sec=1000 * tokens / sum(times),
    )
    for field, value in metrics.items():
        check(field, benchmark[field], value)
    return dict(
        **metrics,
        n=n,
        strict_math_and_bare_code_passes=strict,
        last_number_and_fenced_code_passes=relaxed,
    )


def main():
    audit = json.loads((HERE / "audit.json").read_text())
    raw = {tier: index(RAW / f"{tier}_eval.jsonl") for tier in PRICES}
    decisions = rows(RAW / "decisions.jsonl")
    report = json.loads((RAW / "pareto_benchmark.json").read_text())
    controls = json.loads((RAW / "controls.json").read_text())
    if len({c["id"] for c in controls}) != 44 or len(controls) != 44:
        raise ValueError("Control coverage")
    results = {
        b["policy"]: reconcile(b["policy"], b, decisions, audit, raw, controls) for b in report["policies"]
    }
    if len(results) != 4 or len(decisions) != 304:
        raise ValueError("Incomplete comparison")
    (HERE / "comparison.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()

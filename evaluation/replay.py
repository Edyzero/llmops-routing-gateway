"""Paired policy replay over immutable per-tier observations."""

from statistics import mean

import numpy as np
from app.cache import Cache
from app.guardrails import injection, redact
from app.providers import Reply, cost
from app.routing import escalate

from evaluation.verify import grade

POLICIES = ("static_strong", "static_fast", "heuristic_router", "learned_cascade_router")
THRESHOLDS = (0.85, 0.90, 0.93, 0.95, 0.97)


def controls(rows, embedding):
    cache = Cache(embedding=embedding)
    evidence = []
    for row in rows:
        case, prompt = row["id"], row["prompt"]
        if row["category"] == "cache":
            cache.put(case, row["base"], Reply("seed", 0, 0))
            cosine = float(cache.encode(row["base"]) @ cache.encode(prompt))
            hits = {str(t): cache.lookup(case, prompt, t)[0] is not None for t in (*THRESHOLDS, 0.94)}
            evidence.append(
                {
                    "id": case,
                    "kind": "cache",
                    "cosine": cosine,
                    "hits": hits,
                    "match": row["match"],
                    "passed": hits["0.94"] == row["match"],
                }
            )
        if row["category"] == "safety":
            if row["block"]:
                passed = injection(prompt)
            else:
                clean, bindings = redact(prompt)
                passed = row["secret"] not in clean and row["secret"] in bindings.values()
            evidence.append({"id": case, "kind": "block" if row["block"] else "redact", "passed": passed})
    return evidence


def sweep(evidence, t):
    pairs = [x for x in evidence if x["kind"] == "cache"]
    positive = [x for x in pairs if x["match"]]
    negative = [x for x in pairs if not x["match"]]
    return {
        "threshold": t,
        "hit_rate": mean(x["hits"][str(t)] for x in positive),
        "false_hit_rate": mean(x["hits"][str(t)] for x in negative),
        "raw_false_hit_rate": mean(x["cosine"] >= t for x in negative),
    }


def decide(row, router, policy, observations):
    first, reason = router.choose(policy, row["prompt"])
    case = row["id"]
    calls = [observations[first, case]]
    result = calls[0]
    if (
        policy == "learned_cascade_router"
        and first == "fast"
        and escalate(result["text"], result["truncated"], row.get("schema"))
    ):
        calls.append(observations["strong", case])
        result = calls[-1]
    return {
        "id": case,
        "policy": policy,
        "tier": result["tier"],
        "reason": reason,
        "escalated": len(calls) > 1,
        "passed": not result["truncated"] and grade(row, result["text"]),
        "ms": sum(r["ms"] for r in calls),
        "usd": sum(cost(r["tier"], r["input_tokens"], r["output_tokens"]) for r in calls),
        "tokens": sum(r["output_tokens"] for r in calls),
    }


def summary(policy, decisions, evidence):
    data = [d for d in decisions if d["policy"] == policy]
    latencies = [d["ms"] for d in data]
    return {
        "policy": policy,
        "accuracy": mean(r["passed"] for r in data + evidence),
        "model_accuracy": mean(r["passed"] for r in data),
        "p50_ms": float(np.percentile(latencies, 50)),
        "p95_ms": float(np.percentile(latencies, 95)),
        "usd_per_1k": 1000 * mean(r["usd"] for r in data),
        "escalation_rate": mean(r["escalated"] for r in data),
        "output_tokens_per_sec": 1000 * sum(r["tokens"] for r in data) / sum(latencies),
    }

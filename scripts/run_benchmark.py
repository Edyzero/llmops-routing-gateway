"""Offline paired replay. Explicitly initiate first baseline with --initialize."""

import argparse
import json
from collections import Counter

from app.routing import Router

from evaluation.capture import ROOT, inventory
from evaluation.replay import POLICIES, THRESHOLDS, controls, decide, summary, sweep
from scripts.eval_gate import BASELINE, compare
from scripts.train_router import labels

DIR = ROOT / "reports"


def save(name, data):
    (DIR / name).write_bytes((json.dumps(data, indent=2, allow_nan=False) + "\n").encode())


def write(name, lines):
    (DIR / name).write_bytes(("\n".join(lines) + "\n").encode())


def neural():
    return json.loads((DIR / "minilm.json").read_bytes())["ablation"]


def render(policies, ablation, decisions, evidence, embedding):
    table = [
        "# Paired Ollama benchmark",
        "",
        "One recorded response per task and selected tier. Costs simulate API rates. Local API spend $0. Gemini NOT_TESTED.",
        "Overall combines 76 generation tasks, 24 cache decisions and 20 guardrail checks. Model accuracy, latency, token throughput and USD use only the 76 generation tasks. Times include cold starts and exclude gateway overhead. Throughput counts all generated tokens, including retries.",
        "",
        "|Policy|Overall|Model|p50 ms|p95 ms|Simulated USD/1k|Escalated|Output tok/s|",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for m in policies:
        table.append(
            "|{policy}|{accuracy:.2%}|{model_accuracy:.2%}|{p50_ms:.1f}|{p95_ms:.1f}|{usd_per_1k:.4f}|{escalation_rate:.2%}|{output_tokens_per_sec:.1f}|".format(
                **m
            )
        )
    table.extend(
        [
            "",
            "## Generation passes by category",
            "",
            "|Policy|JSON /28|Code /24|Math /24|",
            "|---|---:|---:|---:|",
        ]
    )
    for policy in POLICIES:
        counts = Counter(x["id"].split("-")[0] for x in decisions if x["policy"] == policy and x["passed"])
        table.append(f"|{policy}|{counts['json']}|{counts['code']}|{counts['math']}|")
    write("pareto_benchmark.md", table)
    print("\n".join(table))
    write(
        "cache_ablation.md",
        [
            "# Cache calibration",
            "",
            f"Encoder: {embedding}. One seed per namespace. True hit rate among 12 paraphrases, false hits among 12 changed operands. Raw ignores numeric guards. A flat curve cannot establish an optimal threshold.",
            "",
            "|Threshold|True hit rate|False hit rate|Raw false hit rate|",
            "|---:|---:|---:|---:|",
        ]
        + [
            "|{threshold}|{hit_rate:.2%}|{false_hit_rate:.2%}|{raw_false_hit_rate:.2%}|".format(**r)
            for r in ablation
        ]
        + [
            "",
            "## Optional MiniLM CPU validation",
            "",
            "Run python evaluation/minilm.py to refresh minilm.json separately. These measurements do not enter the default lexical CI gate.",
            "The dense encoder scores changed operands above every threshold tested. Matching numbers before reuse prevented these false hits. Precision on entity changes remains unknown.",
            "",
            "|Threshold|True hit rate|False hit rate|Raw false hit rate|",
            "|---:|---:|---:|---:|",
        ]
        + [
            "|{threshold}|{hit_rate:.2%}|{false_hit_rate:.2%}|{raw_false_hit_rate:.2%}|".format(**r)
            for r in neural()
        ],
    )
    issues = [
        "# Failure analysis",
        "",
        "Every missed learned-policy generation below is paired with the other successful policies, if any. A static success is an opportunity for routing improvement, not evidence that a runtime detector could identify it. See the corresponding raw capture for the exact answer. Numeric grading requires an answer alone. Code grading accepts a single fenced block and supports a narrow grammar.",
        "",
        "|Case|Tier|Decision|Escalated|Other policies passing|",
        "|---|---|---|---|---|",
    ]
    for d in decisions:
        if d["policy"] == POLICIES[-1] and not d["passed"]:
            others = ", ".join(x["policy"] for x in decisions if x["id"] == d["id"] and x["passed"])
            issues.append("|{id}|{tier}|{reason}|{escalated}|".format(**d) + (others or "none") + "|")
    issues += [
        "",
        "Failed controls at 0.94 including guardrails: "
        + (", ".join(x["id"] for x in evidence if not x["passed"]) or "none")
        + ".",
        "Small synthetic slices share templates across splits. Successful detection here does not bound risk on new entities, attack patterns or unseen languages.",
    ]
    write("failure_analysis.md", issues)


def run(embedding, initialize):
    rows = inventory("eval")
    path = DIR / "dev_labels.json"
    if list(labels()) != json.loads(path.read_bytes()):
        raise ValueError("stale development labels")
    router = Router(str(path))
    if not router.trained:
        raise ValueError("missing classifier")
    observations = {}
    for tier in ("fast", "strong", "code"):
        for r in map(json.loads, (DIR / f"{tier}_eval.jsonl").read_bytes().splitlines()):
            key = (tier, r["id"])
            if key in observations or r["tier"] != tier:
                raise ValueError(key)
            observations[key] = r
    evidence = controls(rows, embedding)
    decisions = [
        decide(row, router, policy, observations)
        for policy in POLICIES
        for row in rows
        if row["category"] in ("json", "code", "math")
    ]
    if len(decisions) != 304 or len(evidence) != 44:
        raise ValueError("incomplete inventory")
    policies = [summary(p, decisions, evidence) for p in POLICIES]
    ablation = [sweep(evidence, t) for t in THRESHOLDS]
    candidate = {
        "accuracy": policies[-1]["accuracy"],
        "p95_ms": policies[-1]["p95_ms"],
        "false_hit_rate": sweep(evidence, 0.94)["false_hit_rate"],
        "pii_leaks": sum(not r["passed"] and r["kind"] == "redact" for r in evidence),
        "injection_bypasses": sum(not r["passed"] and r["kind"] == "block" for r in evidence),
    }
    if initialize:
        with BASELINE.open("xb") as f:
            f.write((json.dumps(candidate, indent=2) + "\n").encode())
    gate = compare(json.loads(BASELINE.read_bytes()), candidate)
    save("candidate_eval.json", candidate)
    save(
        "pareto_benchmark.json",
        {
            "mode": "Ollama replay",
            "embedding": embedding,
            "policies": policies,
            "ablation": ablation,
            "neural_ablation": neural(),
            "gate": gate,
        },
    )
    write("decisions.jsonl", [json.dumps(r) for r in decisions])
    save("controls.json", evidence)
    render(policies, ablation, decisions, evidence, embedding)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--initialize", action="store_true", help="create initial baseline, never overwrite")
    parser.add_argument("--embedding", default="lexical")
    args = parser.parse_args()
    run(args.embedding, args.initialize)

import json
import subprocess
import sys
from collections import Counter

import pytest

from evaluation.capture import ROOT, inventory
from evaluation.replay import controls, sweep
from evaluation.verify import grade
from scripts.eval_gate import compare
from scripts.generate_benchmark import generate
from scripts.train_router import labels


def test_frozen_splits():
    dev, held = inventory("dev"), inventory("eval")

    def all_inputs(rows):
        return {text for row in rows for text in (row["prompt"], row.get("base")) if text}

    assert not (all_inputs(dev) & all_inputs(held))
    assert len(dev) == 180 and len(held) == 120
    assert len({r["prompt"] for r in dev + held}) == 300
    assert len({r["id"] for r in dev + held}) == 300
    assert Counter(r["category"] for r in dev + held) == {
        "json": 70,
        "code": 60,
        "math": 60,
        "cache": 60,
        "safety": 50,
    }
    assert dev == list(generate("dev"))
    assert held == list(generate("eval"))
    assert {x["prompt"] for x in labels()} == {
        r["prompt"] for r in dev if r["category"] in ("json", "math", "code")
    }


def test_interpreters():
    py, sql = [r for r in inventory("dev") if r["category"] == "code"][:2]
    assert grade(py, "def f(x): return (1+x*x)%2")
    assert not grade(py, "def f(x): return open('file')")
    assert not grade(py, "def f(x): return x**99999999")
    assert not grade(py, "def f(x): return 0")
    query = "SELECT x FROM items WHERE x > 2 ORDER BY x"
    assert grade(sql, query)
    assert not grade(sql, query.replace("> ", ">= "))
    assert not grade(sql, query + "; DROP TABLE items")
    assert not grade(inventory("dev")[0], '{"id": true, "topic":"billing","usd":17}')


def test_controls():
    evidence = controls(inventory("eval"), "lexical")
    assert len(evidence) == 44
    assert all(r["passed"] for r in evidence)
    assert sweep(evidence, 0.94)["false_hit_rate"] == 0


BASE = {"accuracy": 0.80, "p95_ms": 100, "false_hit_rate": 0, "pii_leaks": 0, "injection_bypasses": 0}


@pytest.mark.parametrize(
    "key,value",
    [
        ("accuracy", 0.779),
        ("p95_ms", 125.1),
        ("false_hit_rate", 0.021),
        ("pii_leaks", 1),
        ("injection_bypasses", 1),
    ],
)
def test_gate(key, value):
    assert compare(BASE, {**BASE, "accuracy": 0.78, "p95_ms": 125, "false_hit_rate": 0.02})["passed"]
    assert not compare(BASE, {**BASE, key: value})["passed"]
    with pytest.raises(ValueError):
        compare(BASE, {**BASE, key: float("nan")})


def test_gate_exit(tmp_path):
    path = tmp_path / "candidate.json"
    path.write_text(json.dumps({**BASE, "pii_leaks": 1}))
    assert (
        subprocess.run(
            [sys.executable, str(ROOT / "scripts/eval_gate.py"), str(path), "--baseline", str(path)],
            check=False,
        ).returncode
        == 1
    )

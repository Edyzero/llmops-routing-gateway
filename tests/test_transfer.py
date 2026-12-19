import hashlib
import json
import re

from evaluation.capture import ROOT, inventory
from evaluation.format_ablation import summarize
from evaluation.transfer import MANIFEST, REPORT, check, inputs, replay
from evaluation.verify import grade


def test_transfer_frozen_and_reproducible():
    assert (
        hashlib.sha256(MANIFEST.read_bytes()).hexdigest()
        == "47b14dd2e1802669177cd9eef83006b0acfde9ef92cb180de16fa97be81c2d63"
    )

    def mask(row):
        return re.sub(r"\d+", "#", row["prompt"])

    assert not {mask(r) for r in inputs()} & {mask(r) for r in inventory("dev") + inventory("eval")}
    assert REPORT.read_text(encoding="utf8") == replay()
    assert [(r["strict"], r["single_object"], r["constrained"]) for r in summarize()] == [
        (2, 2, 2),
        (0, 1, 1),
        (2, 7, 5),
    ]


def test_numeric_contract():
    for text in ('{"answer":true}', '{"answer":1.0}', "answer: 1", '{"answer":1,"extra":2}'):
        assert not check({"text": text, "truncated": False}, 1)
    assert not check({"text": '{"answer":1}', "truncated": True}, 1)


def test_cascade_observations():
    rows = {row["id"]: row for row in inventory("eval")}
    records = json.loads((ROOT / "reports/cascade_drill.json").read_bytes())
    assert len(records) == 8
    assert {(r["id"], r["fast_cap"]) for r in records} == {
        (f"json-{i}", cap) for i in (101, 104, 105, 108) for cap in (12, 256)
    }
    for r in records:
        assert grade(rows[r["id"]], r["output"]) and r["passed"]
        assert r["status"] == 200
        escalated = r["fast_cap"] == 12
        assert ("cascade.escalate" in r["stages"]) == escalated
        assert r["stages"].count("upstream.invoke") == 1 + int(escalated)
        assert r["tier"] == ("strong" if escalated else "fast")

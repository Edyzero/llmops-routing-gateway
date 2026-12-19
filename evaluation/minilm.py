"""Run a separate CPU sentence-transformers ablation without changing CI's lexical baseline."""

import json

from evaluation.capture import ROOT, inventory
from evaluation.replay import THRESHOLDS, controls, sweep

MODEL = "sentence-transformers/all-MiniLM-L6-v2"


if __name__ == "__main__":
    observations = [r for r in controls(inventory("eval"), MODEL) if r["kind"] == "cache"]
    rows = [sweep(observations, t) for t in sorted((*THRESHOLDS, 0.94))]
    report = {"model": MODEL, "observations": observations, "ablation": rows}
    (ROOT / "reports/minilm.json").write_bytes((json.dumps(report, indent=2) + "\n").encode())
    print(json.dumps(rows, indent=2))

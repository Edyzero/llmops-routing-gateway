"""Convert measured fast-tier development outcomes to supervised training data."""

import json

from evaluation.capture import ROOT, inventory
from evaluation.verify import grade

REPORTS = ROOT / "reports"


def labels():
    results = {r["id"]: r for r in map(json.loads, (REPORTS / "fast_dev.jsonl").read_bytes().splitlines())}
    for row in inventory("dev"):
        if row["category"] in ("json", "math", "code"):
            r = results[row["id"]]
            yield {"prompt": row["prompt"], "passed": not r["truncated"] and grade(row, r["text"])}


if __name__ == "__main__":
    from app.routing import Router

    data = list(labels())
    path = REPORTS / "dev_labels.json"
    path.write_bytes((json.dumps(data, indent=2) + "\n").encode())
    Router(str(path))
    print(f"Fitted on {len(data)} development labels, {sum(item['passed'] for item in data)} passes")

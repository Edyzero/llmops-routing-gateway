"""Estimate fast-model success from development examples and fall back when untrained."""

import json
import re
from pathlib import Path
from typing import Any

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from app.guardrails import valid

_CODE = re.compile(
    r"\b(?:python|sql|javascript|typescript|debug|function|code|pytest|select .+ from)\b|def \w+\(|\x60{3}",
    re.IGNORECASE,
)
_HARD = re.compile(
    r"\b(?:reason|logic|prove|proof|multi-step|calculate|compare|derive|explain why|percent|then|equation)\b|\d\s*[+*/%\-]\s*\d",
    re.IGNORECASE,
)


def _features(prompt: str) -> list[float]:
    return [
        min(len(prompt) / 500, 4),
        float(bool(_CODE.search(prompt))),
        float(bool(_HARD.search(prompt))),
        min(prompt.count("{") / 3, 4),
        min(sum(c.isdigit() for c in prompt) / 10, 4),
    ]


def escalate(text: str, truncated: bool, schema: dict[str, Any] | None) -> bool:
    return (
        truncated
        or not valid(text, schema)
        or bool(
            re.match(
                r"(?i)\s*(?:i (?:cannot|can't|am unable|am not sure|don't know)|as an ai|sorry\b|i'm (?:sorry|unsure)|uncertain\b)",
                text,
            )
        )
    )


class Router:
    def __init__(self, labels: str | None = None):
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        self.classifier = LogisticRegression(random_state=42, max_iter=1000)
        self.trained = False
        if labels:
            data = json.loads(Path(labels).read_text(encoding="utf-8"))
            y = [row["passed"] for row in data]
            if any(type(v) is not bool for v in y):
                raise ValueError("expected boolean dev labels")
            if len(set(y)) == 2:
                prompts = [row["prompt"] for row in data]
                x = hstack(
                    [self.vectorizer.fit_transform(prompts), np.asarray([_features(p) for p in prompts])]
                )
                self.classifier.fit(x, y)
                self.trained = True

    def choose(self, policy: str, prompt: str) -> tuple[str, str]:
        if policy in {"static_fast", "static_strong"}:
            return policy.removeprefix("static_"), "static"
        if _CODE.search(prompt):
            return "code", "code-specialist"
        learned = policy in {"learned_cascade", "learned_cascade_router"}
        if learned and self.trained:
            x = hstack([self.vectorizer.transform([prompt]), np.asarray([_features(prompt)])])
            p = float(self.classifier.predict_proba(x)[0, 1])
            return ("fast" if p >= 0.65 else "strong"), f"fast-pass-p={p:.3f}"
        complex_task = len(prompt.split()) > 120 or prompt.count("{") > 3 or bool(_HARD.search(prompt))
        reason = "complex" if complex_task else "short"
        return ("strong" if complex_task else "fast"), ("cold-start-" if learned else "") + reason

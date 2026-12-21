"""Bounded in-process nearest-neighbour cache. No cross-namespace reuse."""

import hashlib
import re
import time
from collections import OrderedDict
from dataclasses import dataclass
from threading import RLock
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer

from app.providers import Reply


@dataclass
class Entry:
    namespace: str
    prompt: str
    reply: Reply
    vector: np.ndarray
    expiry: float
    hits: int = 0


def _key(namespace: str, prompt: str) -> str:
    return hashlib.sha256(f"{len(namespace)}:{namespace}{prompt.strip()}".encode()).hexdigest()


def _slots(prompt: str) -> list[str]:
    # Cosine alone often fails to distinguish changes to operands or polarity.
    names = re.findall(r"\b[A-Z][\w-]*", prompt)
    protected = [n for n in names if n.lower() not in {"what", "is", "please", "compute", "calculate"}]
    return protected + re.findall(
        r"[-+]?\d+(?:[.,]\d+)*%?|[+*/=<>-]|\b(?:not|never|no|except|without|excluding)\b|n't", prompt.lower()
    )


class Cache:
    def __init__(self, embedding: str = "lexical", ttl: float = 600, capacity: int = 256):
        if capacity < 1:
            raise ValueError("capacity must be positive")
        self.ttl = ttl
        self.capacity = capacity
        self._items: OrderedDict[str, Entry] = OrderedDict()
        self._lock = RLock()
        self.model: Any = None
        if embedding != "lexical":
            from sentence_transformers import SentenceTransformer

            self.model = SentenceTransformer(embedding, device="cpu", trust_remote_code=False)
        self.lexical = HashingVectorizer(
            n_features=384,
            token_pattern=r"\b\w+\b|[^\w\s?.!]",
            stop_words=["please", "what", "is", "calculate", "compute"],
            alternate_sign=False,
        )
        self._tokens = self.lexical.build_analyzer()

    def encode(self, prompt: str) -> np.ndarray:
        if self.model is not None:
            return np.asarray(self.model.encode(prompt, normalize_embeddings=True))
        return np.asarray(self.lexical.transform([prompt]).toarray()[0])

    def lookup(self, namespace: str, prompt: str, threshold: float = 0.94) -> tuple[Reply | None, str]:
        key = _key(namespace, prompt)
        status = "exact"
        with self._lock:
            now = time.monotonic()
            entry = self._items.get(key)
            if entry is None or entry.expiry <= now:
                status = "semantic"
                query = self.encode(prompt)
                slots = _slots(prompt)
                best = threshold
                entry = None
                for candidate, item in self._items.items():
                    if item.namespace != namespace or item.expiry <= now or _slots(item.prompt) != slots:
                        continue
                    # Hash collisions and reordered terms can score highly. In lexical
                    # mode, also require the same ordered tokens after normalization.
                    if self.model is None and self._tokens(item.prompt) != self._tokens(prompt):
                        continue
                    score = float(item.vector @ query)
                    if score >= best:
                        best, key, entry = score, candidate, item
            if entry is None:
                return None, "miss"
            entry.hits += 1
            self._items.move_to_end(key)
            return entry.reply, status

    def put(self, namespace: str, prompt: str, reply: Reply) -> None:
        with self._lock:
            key = _key(namespace, prompt)
            self._items[key] = Entry(
                namespace, prompt, reply, self.encode(prompt), time.monotonic() + self.ttl
            )
            self._items.move_to_end(key)
            if len(self._items) > self.capacity:
                self._items.popitem(last=False)

    def entries(self) -> list[dict[str, Any]]:
        with self._lock:
            now = time.monotonic()
            return [
                {
                    "id": k[:12],
                    "prompt": e.prompt,
                    "hits": e.hits,
                    "ttl": int(e.expiry - now),
                    "dimensions": e.vector.size,
                }
                for k, e in reversed(self._items.items())
                if e.expiry > now
            ]

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

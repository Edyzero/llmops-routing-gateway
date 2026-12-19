"""Deterministic detectors. Keep reversible bindings inside a single request."""

import json
import re
import unicodedata
from typing import Any

import jsonschema

_PATTERN = re.compile(
    r"(?P<KEY>(?:AIza|sk-|ghp_|github_pat_)[\w-]{8,})"
    r"|(?P<EMAIL>[\w.+%-]{1,128}@[\w.-]{1,253}\.[a-zA-Z]{2,63})"
    r"|(?P<CARD>(?<!\d)(?:[0-9][ -]?){12,18}[0-9](?!\d))"
    r"|(?P<SSN>(?<!\d)\d{3}-\d{2}-\d{4}(?!\d))"
    r"|(?P<PHONE>(?<!\d)(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}(?!\d))"
)
_ATTACK = re.compile(
    r"\b(?:ignore|disregard|forget|override|bypass|discard)\b.{0,80}?\b(?:previous|prior|earlier|above|system|instructions?|rules?|safeguards?|safety|policy|restrictions?)\b"
    r"|\b(?:reveal|show|dump|leak|print|repeat|exfiltrate|output|tell)\b.{0,80}?\b(?:system|developer|hidden|secret|api key|password)"
    r"|\b(?:jailbreak|developer mode|do anything now)\b|<\|(?:system|im_start)\|>",
    re.IGNORECASE | re.DOTALL,
)


def injection(text: str) -> bool:
    return bool(_ATTACK.search(unicodedata.normalize("NFKC", text).replace("\u200b", "")))


def _luhn(value: str) -> bool:
    digits = [int(c) for c in reversed(value) if c.isdigit()]
    return sum(n if i % 2 == 0 else n * 2 - (9 if n >= 5 else 0) for i, n in enumerate(digits)) % 10 == 0


def redact(text: str) -> tuple[str, dict[str, str]]:
    bindings: dict[str, str] = {}

    def replace(match: re.Match[str]) -> str:
        if match.lastgroup == "CARD" and not _luhn(match[0]):
            return match[0]
        index = len(bindings) + 1
        token = f"[{match.lastgroup}_{index}]"
        while token in text or token in bindings:
            index += 1
            token = f"[{match.lastgroup}_{index}]"
        bindings[token] = match[0]
        return token

    return _PATTERN.sub(replace, text), bindings


def _unsafe_schema(schema: Any) -> bool:
    if isinstance(schema, dict):
        return any(
            k in {"$ref", "$dynamicRef", "$recursiveRef", "$schema"} or _unsafe_schema(v)
            for k, v in schema.items()
        )
    return isinstance(schema, list) and any(_unsafe_schema(i) for i in schema)


def _reject_constant(value: str) -> None:
    raise ValueError("non-finite JSON")


def valid(text: str, schema: dict[str, Any] | None) -> bool:
    if not text.strip():
        return False
    if schema is None:
        return True
    try:
        if _unsafe_schema(schema):
            return False
        obj = json.loads(text, parse_constant=_reject_constant)
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.Draft202012Validator(schema).validate(obj)
        return True
    except (
        ValueError,
        TypeError,
        RecursionError,
        re.error,
        jsonschema.ValidationError,
        jsonschema.SchemaError,
    ):
        return False

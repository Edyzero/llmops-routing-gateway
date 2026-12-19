"""Restricted interpreters for synthetic unit tests. No Python eval/exec or SQL engine."""

import ast
import json
import operator
import re
from decimal import Decimal, InvalidOperation

import jsonschema


def arithmetic(node, x):
    if isinstance(node, ast.Name) and node.id == "x":
        return x
    if isinstance(node, ast.Constant) and type(node.value) is int and abs(node.value) < 10000:
        return node.value
    if isinstance(node, ast.BinOp):
        left, right = arithmetic(node.left, x), arithmetic(node.right, x)
        if type(node.op) is ast.Pow and right != 2:
            raise ValueError
        op = {ast.Add: operator.add, ast.Pow: operator.pow, ast.Mult: operator.mul, ast.Mod: operator.mod}[
            type(node.op)
        ]
        result = op(left, right)
        if abs(result) < 10**12:
            return result
    raise ValueError


def code(row, text):
    """Execute a single arithmetic return or narrow relational plan on unseen boundary inputs."""
    n = row["n"]
    if "```" in text:
        if text.count("```") != 2:
            return False
        block = re.search(r"```(?:python|sql)?\s*(.*?)```", text, re.IGNORECASE | re.DOTALL)
        if not block:
            return False
        text = block[1].strip()
    if row["language"] == "sql":
        match = re.fullmatch(
            r"select\s+(?:x|\*)\s+from\s+items\s+where\s+x\s*(>=|>)\s*(\d+)\s+order\s+by\s+x(?:\s+asc)?\s*;?",
            text.strip(),
            re.IGNORECASE,
        )
        if not match:
            return False
        values = [n + 2, n + 1, n, n - 1, n + 1, -1]
        predicate = operator.gt if match[1] == ">" else operator.ge
        return sorted(v for v in values if predicate(v, int(match[2]))) == [n + 1, n + 1, n + 2]
    (fn,) = ast.parse(text).body
    if (
        not isinstance(fn, ast.FunctionDef)
        or fn.name != "f"
        or fn.decorator_list
        or ast.unparse(fn.args) != "x"
    ):
        return False
    (stmt,) = fn.body
    return isinstance(stmt, ast.Return) and all(
        arithmetic(stmt.value, x) == (n + x * x) % row["k"] for x in range(-12, 13)
    )


def grade(row, text):
    text = text.strip()
    if not text or len(text) > 4096:
        return False
    try:
        if row["category"] == "code":
            return code(row, text)
        if row["category"] == "json":
            obj = json.loads(text)
            jsonschema.validate(obj, row["schema"])
            return obj == row["expected"]
        return bool(re.fullmatch(r"[+-]?\d+(?:\.\d+)?", text)) and Decimal(text) == Decimal(
            str(row["expected"])
        )
    except (
        SyntaxError,
        ValueError,
        RecursionError,
        KeyError,
        ArithmeticError,
        InvalidOperation,
        jsonschema.ValidationError,
    ):
        return False

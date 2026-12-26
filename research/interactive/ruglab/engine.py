"""Exact evaluation, with bounded reuse of immutable basic stages."""

import ast
import json
import operator
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

import numpy as np

from .operations import combine, operation, steps
from .sampling import coordinates
from .specs import resolve

_EXPRESSION_BIN = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Mod: operator.mod,
    ast.BitXor: operator.xor,
    ast.BitAnd: operator.and_,
    ast.BitOr: operator.or_,
    ast.LShift: operator.lshift,
    ast.RShift: operator.rshift,
    ast.FloorDiv: operator.floordiv,
}

_EXPRESSION_COMBINERS = ("and", "or", "xor", "add", "mult", "clmul", "absdiff", "gcd", "min", "max")


def _evaluate_expression(text: str, variables: dict[str, Any]) -> Any:
    tree = ast.parse(text, mode="eval")

    def visit(node: ast.AST) -> Any:
        if isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.Name) and node.id in variables:
            return variables[node.id]
        if isinstance(node, (ast.List, ast.Tuple)):
            return [visit(v) for v in node.elts]
        if isinstance(node, ast.UnaryOp):
            f = {ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Invert: operator.invert}.get(type(node.op))
            if f:
                return f(visit(node.operand))
        if isinstance(node, ast.BinOp):
            a, b = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Pow):
                if isinstance(b, np.ndarray) and b.ndim == 0:
                    b = b.item()
                if np.ndim(b):
                    raise ValueError("The exponent must be scalar")
                return operation(np.asarray(a, dtype=object), "pow", b)
            if type(node.op) in _EXPRESSION_BIN:
                return _EXPRESSION_BIN[type(node.op)](a, b)
            raise ValueError("Unsupported expression operator")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            args = [visit(v) for v in node.args]
            if node.func.id == "abs" and len(args) == 1:
                return abs(args[0])
            if node.func.id in _EXPRESSION_COMBINERS:
                return combine(node.func.id, *args)
        raise ValueError("Unsupported expression: " + ast.dump(node))

    return visit(tree.body)


@dataclass
class Result:
    values: np.ndarray
    modulus: int | None
    spec: dict
    stages: dict = field(default_factory=dict)
    colors: str = "gray"

    def normalized(self, anchored=False):
        a = self.values
        modulus = self.modulus
        if modulus:
            exact = a if a.dtype == object else np.asarray(a, dtype=object)
            a = (exact - int(exact.flat[0])) % modulus if anchored else exact % modulus
            return np.asarray(np.frompyfunc(lambda x: float(int(x) / modulus), 1, 1)(a), dtype=float)
        if anchored:
            raise ValueError("Anchoring requires a declared modulus")
        return np.asarray(a, dtype=float)


@lru_cache(maxsize=8)
def _basic(key):
    s = json.loads(key)
    a, b = coordinates(s["shape"], s["sampling"], s["origin"], checkerboard_axis=s["checkerboard_axis"])
    width = (s["K"] - 1).bit_length()
    pre_axes = s.get("pre_axes", {})
    A = steps(a, pre_axes.get("x", s["pre"]), modulus=s["K"], width=width)
    B = steps(b, pre_axes.get("y", s["pre"]), modulus=s["K"], width=width)
    names = s["combine"] if isinstance(s["combine"], list) else [s["combine"]]
    if not names:
        raise ValueError("combine must contain at least one combiner")
    stages = {"A": A, "B": B}
    for i, name in enumerate(names):
        stages[f"z{i}"] = combine(name, A, B)
    for value in stages.values():
        value.flags.writeable = False
    return stages


def evaluate(spec):
    s = resolve(spec)
    base = {k: s[k] for k in ("shape", "origin", "sampling", "K", "pre", "combine")}
    if "pre_axes" in s:
        base["pre_axes"] = s["pre_axes"]
    base["checkerboard_axis"] = s.get("checkerboard_axis", "horizontal")
    stages = _basic(json.dumps(base, sort_keys=True))
    z = stages["z0"]
    if "expression" in s:
        if any(
            isinstance(node, ast.Div) or (isinstance(node, ast.Constant) and isinstance(node.value, float))
            for node in ast.walk(ast.parse(s["expression"], mode="eval"))
        ):
            raise ValueError(
                "Native expressions use integer arithmetic; use DSL display transforms for fractional values"
            )
        z = _evaluate_expression(s["expression"], {**stages, "z": z})
    out = steps(z, s["post"], modulus=s["M"], width=(s["M"] - 1).bit_length())
    out = np.broadcast_to(np.asarray(out, dtype=object), tuple(s["shape"]))
    return Result(out, s["M"], s, dict(stages), s.get("color", "gray"))


def clear_cache():
    _basic.cache_clear()

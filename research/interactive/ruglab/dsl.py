"""The five-section symbols DSL, evaluated through an explicit AST registry."""

import ast
import math
import operator
from typing import Any

import numpy as np

from .engine import Result
from .operations import combine, operation
from .sampling import LEGACY_SAMPLINGS, legacy_sample

BIN = {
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
    ast.Div: operator.truediv,
}
_NAMED_STEPS = frozenset(
    (*LEGACY_SAMPLINGS, "map01", "map01cyclic", "binary", "discrete", "power_mod", "gray", "bitrev", "rotl", "inv")
)


def _positive_hint(value: object) -> int | None:
    if isinstance(value, np.ndarray) and value.ndim == 0:
        value = value.item()
    if not isinstance(value, bool) and isinstance(value, (int, np.integer)) and int(value) > 0:
        return int(value)
    return None


def _has_float(value: object) -> bool:
    if isinstance(value, (float, np.floating)):
        return True
    if isinstance(value, np.ndarray):
        if value.dtype.kind == "f":
            return True
        if value.dtype == object:
            return any(isinstance(item, (float, np.floating)) for item in value.flat)
    return False


def _is_polynomial_ast(node: ast.AST, variables: dict) -> bool:
    if isinstance(node, ast.Constant):
        return isinstance(node.value, int) and not isinstance(node.value, bool)
    if isinstance(node, ast.Name):
        return node.id in variables and variables[node.id] is not None and not _has_float(variables[node.id])
    if isinstance(node, ast.UnaryOp):
        return isinstance(node.op, (ast.USub, ast.UAdd, ast.Invert)) and _is_polynomial_ast(node.operand, variables)
    if isinstance(node, ast.BinOp):
        if isinstance(node.op, ast.Pow):
            # Exponents are never reduced modulo the hint; only the base uses it.
            return _is_polynomial_ast(node.left, variables)
        if isinstance(node.op, (ast.Add, ast.Sub, ast.Mult)):
            return _is_polynomial_ast(node.left, variables) and _is_polynomial_ast(node.right, variables)
    return False


def expression(text, variables, modulus=None):
    if modulus is not None:
        validated = _positive_hint(modulus)
        if validated is None:
            raise ValueError("modulus must be a positive integer")
        modulus = validated
    tree = ast.parse(text, mode="eval")
    top_modulus = modulus if modulus is not None and _is_polynomial_ast(tree.body, variables) else None

    def visit(node: ast.AST, mod: int | None) -> Any:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.Name) and node.id in variables:
            return variables[node.id]
        if isinstance(node, (ast.List, ast.Tuple)):
            return [visit(v, None) for v in node.elts]
        if isinstance(node, ast.UnaryOp):
            f = {ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Invert: operator.invert}.get(type(node.op))
            if f:
                v = f(visit(node.operand, mod))
                return v % mod if mod is not None else v
        if isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Mod):
                divisor = visit(node.right, None)
                hint = _positive_hint(divisor)
                left_mod = hint if hint is not None and _is_polynomial_ast(node.left, variables) else None
                return visit(node.left, left_mod) % divisor
            if isinstance(node.op, ast.Pow):
                a = visit(node.left, mod)
                b = visit(node.right, None)
                if isinstance(b, np.ndarray) and b.ndim == 0:
                    b = b.item()
                if np.ndim(b):
                    raise ValueError("The exponent must be scalar")
                v = operation(np.asarray(a, dtype=object), "pow", b, modulus=mod)
                return v % mod if mod is not None else v
            a, b = visit(node.left, mod), visit(node.right, mod)
            if type(node.op) in BIN:
                v = BIN[type(node.op)](a, b)
                return v % mod if mod is not None else v
            raise ValueError("Unsupported expression operator")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            args = [visit(v, None) for v in node.args]
            if node.func.id == "abs":
                return abs(args[0])
            if node.func.id in (
                "and",
                "or",
                "xor",
                "add",
                "mult",
                "clmul",
                "absdiff",
                "gcd",
                "min",
                "max",
            ):
                return combine(node.func.id, *args)
        raise ValueError("Unsupported DSL expression: " + ast.dump(node))

    return visit(tree.body, top_modulus)


def _scalar(value: object, role: str) -> int | float | np.integer | np.floating:
    if isinstance(value, np.ndarray) and value.ndim == 0:
        value = value.item()
    if isinstance(value, bool) or not isinstance(value, (int, float, np.integer, np.floating)):
        raise ValueError(f"{role} must be a numeric scalar")
    return value


def _step_source(step: str, variable: str) -> str:
    if step[0] in "*%&|^/+-" or step.startswith("**"):
        return variable + step
    if step[-1] in "*%&|^/+-":
        return step + variable
    return step


def channel(text):
    sections = text.split(";")
    if len(sections) != 5:
        raise ValueError("DSL needs n;pre;combine;post;color")
    size, pre, comb, post, color = sections
    n = int(_scalar(expression(size, {}), "DSL size"))
    if not 1 <= n <= 8192:
        raise ValueError("DSL size must be between 1 and 8192")
    s = np.arange(n, dtype=object)
    variables = {"n": n, "s": s, "l": None}

    def apply(z, part, variable, later):
        variables[variable] = z
        try:
            call = ast.parse(part, mode="eval").body
        except SyntaxError:
            call = None
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Name):
            name = call.func.id
            args = [expression(ast.unparse(a), variables) for a in call.args]
        else:
            name = call.id if isinstance(call, ast.Name) else None
            args = []
        if name in LEGACY_SAMPLINGS:
            return legacy_sample(z, name)
        if name in ("map01", "map01cyclic"):
            if not variables["l"]:
                raise ValueError("map01 requires an earlier %modulus")
            values = Result(z, variables["l"], {}).normalized()
            return values if name == "map01" else np.nextafter(np.sin(values * math.tau) * 0.5 + 0.5, 0.0)
        if name == "binary":
            return (z >= args[0]) * np.nextafter(1.0, 0.0)
        if name == "discrete":
            levels = _scalar(args[0], "Level count")
            if levels < 2:
                raise ValueError("discrete needs at least two levels")
            return np.floor(np.asarray(z, dtype=float) * np.nextafter(float(levels), 0)) / (levels - 1)
        if name == "power_mod":
            power = _scalar(args[0], "Exponent")
            modulus = _positive_hint(_scalar(args[1], "Modulus"))
            if modulus is None:
                raise ValueError("power_mod requires a positive integer modulus")
            return operation(z, "pow", power, modulus=modulus)
        if name in ("gray", "bitrev", "rotl", "inv"):
            arg = _scalar(args[0], "Bit-operation argument") if args else 1
            return operation(z, name, arg, width=(n - 1).bit_length())
        source = _step_source(part, variable)
        future = None
        # Fuse only integer polynomial arithmetic up to a positive integer modulo.
        if not _has_float(z):
            for step in [part, *later]:
                if step.startswith("%"):
                    future = _positive_hint(_scalar(expression(step[1:], variables), "Modulus"))
                    break
                try:
                    raw = ast.parse(step, mode="eval").body
                except SyntaxError:
                    raw = None
                step_name = (
                    raw.func.id
                    if isinstance(raw, ast.Call) and isinstance(raw.func, ast.Name)
                    else raw.id
                    if isinstance(raw, ast.Name)
                    else None
                )
                if step_name in _NAMED_STEPS:
                    break
                try:
                    tree = ast.parse(_step_source(step, variable), mode="eval")
                except SyntaxError:
                    break
                if not _is_polynomial_ast(tree.body, variables):
                    break
        value = expression(source, variables, modulus=future)
        if part.startswith("%"):
            variables["l"] = _positive_hint(_scalar(expression(part[1:], variables), "Modulus"))
        return value

    def apply_steps(value, source, variable):
        items = [v for v in source.split(":") if v]
        for i, item in enumerate(items):
            value = apply(value, item, variable, items[i + 1 :])
        return value

    s = apply_steps(s, pre, "s")
    axis = np.asanyarray(s)
    x, y = np.meshgrid(axis, axis, indexing="ij")
    variables.update(x=x, y=y)
    z = apply_steps(expression("x" + comb + "y", variables), post, "z")
    arr = np.asarray(z)
    floating = _has_float(arr)
    if floating:
        arr = arr.astype(float)
    return Result(arr, None if floating else variables["l"], {"dsl": text}, colors=color)


def render(specs):
    from .plotting import colorize

    results = [channel(s) for s in specs]
    if len(results) == 1:
        return colorize(results[0])
    if len(results) != 3:
        raise ValueError("Use one colormap channel or three RGB/HSV/HSL channels")
    space = "".join(r.colors for r in results).lower()
    values = np.stack([r.normalized() for r in results], axis=-1)
    from .plotting import convert_color

    return convert_color(values, space)

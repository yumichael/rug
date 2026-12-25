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


def _has_float(value: object) -> bool:
    if isinstance(value, (float, np.floating)):
        return True
    if isinstance(value, np.ndarray):
        if value.dtype.kind == "f":
            return True
        if value.dtype == object:
            return any(isinstance(item, (float, np.floating)) for item in value.flat)
    return False


def expression(text, variables):
    tree = ast.parse(text, mode="eval")

    def visit(node: ast.AST) -> Any:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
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
            if type(node.op) in BIN:
                return BIN[type(node.op)](a, b)
            raise ValueError("Unsupported expression operator")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            args = [visit(v) for v in node.args]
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

    return visit(tree.body)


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

    def apply(z, part, variable):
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
            modulus = _scalar(args[1], "Modulus")
            if not isinstance(modulus, (int, np.integer)) or int(modulus) < 1:
                raise ValueError("power_mod requires a positive integer modulus")
            return operation(z, "pow", power, modulus=int(modulus))
        if name in ("gray", "bitrev", "rotl", "inv"):
            arg = _scalar(args[0], "Bit-operation argument") if args else 1
            return operation(z, name, arg, width=(n - 1).bit_length())
        value = expression(_step_source(part, variable), variables)
        if part.startswith("%"):
            divisor = _scalar(expression(part[1:], variables), "Modulus")
            variables["l"] = int(divisor) if isinstance(divisor, (int, np.integer)) and int(divisor) != 0 else None
        return value

    def apply_steps(value, source, variable):
        for item in (v for v in source.split(":") if v):
            value = apply(value, item, variable)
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

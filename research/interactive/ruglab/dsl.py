"""The five-section symbols DSL, evaluated on NumPy arrays through an explicit AST registry."""

import ast
import math
import operator
from typing import Any

import numpy as np

from .engine import Result
from .sampling import LEGACY_SAMPLINGS, legacy_sample

BIN = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.BitXor: operator.xor,
    ast.BitAnd: operator.and_,
    ast.BitOr: operator.or_,
    ast.LShift: operator.lshift,
    ast.RShift: operator.rshift,
    ast.FloorDiv: operator.floordiv,
    ast.Div: operator.truediv,
}

_UINT64_MOD_LIMIT = 1 << 32
_INT64_DYADIC_LIMIT = 1 << 63


def expression(text: str, variables: dict[str, Any]) -> Any:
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
        if isinstance(node, ast.BinOp) and type(node.op) in BIN:
            return BIN[type(node.op)](visit(node.left), visit(node.right))
        raise ValueError("Unsupported DSL expression: " + ast.dump(node))

    return visit(tree.body)


def _scalar(value: object, role: str) -> int | float | np.integer | np.floating:
    if isinstance(value, np.ndarray) and value.ndim == 0:
        value = value.item()
    if isinstance(value, bool) or not isinstance(value, (int, float, np.integer, np.floating)):
        raise ValueError(f"{role} must be a numeric scalar")
    return value


def _int_scalar(value: object, role: str) -> int:
    scalar = _scalar(value, role)
    if not isinstance(scalar, (int, np.integer)):
        raise ValueError(f"{role} must be an integer")
    return int(scalar)


def _power_mod(values: object, exponent: int, modulus: int) -> np.ndarray:
    if exponent < 0:
        raise ValueError("power_mod requires a nonnegative integer exponent")
    if modulus < 1:
        raise ValueError("power_mod requires a positive integer modulus")
    arr = np.asarray(values)
    if arr.dtype.kind not in ("i", "u", "O") or (
        arr.dtype == object and not all(isinstance(v, (int, np.integer)) and not isinstance(v, bool) for v in arr.flat)
    ):
        raise ValueError("power_mod requires integer values")
    if modulus == 1:
        return np.zeros_like(arr, dtype=np.int64)
    if arr.dtype != object and (modulus & (modulus - 1)) == 0 and modulus <= _INT64_DYADIC_LIMIT:
        mask = np.uint64(modulus - 1)
        base = arr.astype(np.uint64) & mask
        result = np.ones_like(base)
        power = exponent
        while power > 0:
            if power & 1:
                result = (result * base) & mask
            base = (base * base) & mask
            power >>= 1
        return result.astype(np.int64)
    if arr.dtype != object and modulus <= _UINT64_MOD_LIMIT:
        mod_u64 = np.uint64(modulus)
        if arr.dtype.kind == "u":
            base = np.remainder(arr.astype(np.uint64, copy=False), mod_u64)
        else:
            base = np.remainder(arr.astype(np.int64, copy=False), np.int64(modulus)).astype(np.uint64)
        result = np.ones_like(base)
        power = exponent
        while power > 0:
            if power & 1:
                result = (result * base) % mod_u64
            base = (base * base) % mod_u64
            power >>= 1
        return result.astype(np.int64)
    exact = np.asarray(np.frompyfunc(lambda x: pow(int(x), exponent, modulus), 1, 1)(arr), dtype=object)
    return exact.astype(np.int64) if modulus <= _INT64_DYADIC_LIMIT else exact


def _step_source(step: str, variable: str) -> str:
    if step == "~":
        return "~" + variable
    if step[0] in "*%&|^/+-" or step.startswith(("<<", ">>")):
        return variable + step
    if step[-1] in "*%&|^/+-" or step.endswith(("<<", ">>")):
        return step + variable
    return step


def channel(text: str) -> Result:
    sections = text.split(";")
    if len(sections) != 5:
        raise ValueError("DSL needs n;pre;combine;post;color")
    size, pre, comb, post, color = sections
    n = _int_scalar(expression(size, {}), "DSL size")
    if not 1 <= n <= 8192:
        raise ValueError("DSL size must be between 1 and 8192")
    s = np.arange(n, dtype=np.int64)
    variables: dict[str, Any] = {"n": n, "s": s, "l": None}

    def apply(z: Any, part: str, variable: str) -> Any:
        variables[variable] = z
        try:
            call = ast.parse(part, mode="eval").body
        except SyntaxError:
            call = None
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and not call.keywords:
            name = call.func.id
            args = [expression(ast.unparse(a), variables) for a in call.args]
        else:
            name = call.id if isinstance(call, ast.Name) else None
            args = []
        if name in LEGACY_SAMPLINGS:
            if args:
                raise ValueError(f"{name} takes no arguments")
            return legacy_sample(z, name)
        if name in ("map01", "map01cyclic"):
            if args:
                raise ValueError(f"{name} takes no arguments")
            divisor = variables["l"]
            if divisor is None:
                raise ValueError("map01 requires an earlier %modulus")
            arr = np.asarray(z)
            if arr.dtype == object or (isinstance(divisor, int) and abs(divisor) >= (1 << 1024)):
                values = np.asarray(np.asarray(arr, dtype=object) / divisor, dtype=float)
            else:
                values = np.asarray(arr / divisor, dtype=float)
            return values if name == "map01" else np.sin(values * math.tau) * 0.5 + 0.5
        if name == "binary":
            if len(args) != 1:
                raise ValueError("binary requires one threshold argument")
            return np.asarray(z >= args[0], dtype=float)
        if name == "discrete":
            if len(args) != 1:
                raise ValueError("discrete requires one level count")
            levels = _int_scalar(args[0], "Level count")
            if levels < 2:
                raise ValueError("discrete needs at least two levels")
            return np.minimum(levels - 1, np.floor(np.asarray(z, dtype=float) * levels)) / (levels - 1)
        if name == "power_mod":
            if len(args) != 2:
                raise ValueError("power_mod requires exponent and modulus")
            power = _int_scalar(args[0], "Exponent")
            modulus = _int_scalar(args[1], "Modulus")
            return _power_mod(z, power, modulus)
        divisor = None
        if variable == "z" and part.startswith("%"):
            divisor = _scalar(expression(part[1:], variables), "Modulus")
            if divisor == 0:
                raise ValueError("Modulus must be nonzero")
        value = expression(_step_source(part, variable), variables)
        if divisor is not None:
            variables["l"] = divisor
        return value

    def apply_steps(value: Any, source: str, variable: str) -> Any:
        for item in (v for v in source.split(":") if v):
            value = apply(value, item, variable)
        return value

    s = apply_steps(s, pre, "s")
    axis = np.asanyarray(s)
    x, y = np.meshgrid(axis, axis, indexing="ij")
    variables.update(x=x, y=y)
    z = apply_steps(expression("x" + comb + "y", variables), post, "z")
    arr = np.asarray(z)
    floating = arr.dtype.kind == "f"
    l_value = variables["l"]
    modulus = int(l_value) if (not floating and isinstance(l_value, (int, np.integer)) and int(l_value) != 0) else None
    return Result(arr, modulus, {"dsl": text}, colors=color)


def render(specs: list[str] | tuple[str, ...]) -> np.ndarray:
    from .plotting import colorize, convert_color

    results = [channel(s) for s in specs]
    if len(results) == 1:
        return colorize(results[0])
    if len(results) != 3:
        raise ValueError("Use one colormap channel or three RGB/HSV/HSL channels")
    space = "".join(r.colors for r in results).lower()
    values = np.stack([r.normalized() for r in results], axis=-1)
    return convert_color(values, space)

"""The five-section symbols DSL, evaluated through an explicit AST registry."""

import ast
import math
import operator

import numpy as np

from .engine import Result
from .operations import combine, operation
from .sampling import legacy_sample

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


def _positive_hint(value: object) -> int | None:
    if isinstance(value, np.ndarray) and value.ndim == 0:
        value = value.item()
    if not isinstance(value, bool) and isinstance(value, (int, np.integer)) and int(value) > 0:
        return int(value)
    return None


def expression(text, variables, modulus=None):
    tree = ast.parse(text, mode="eval")
    if any(
        isinstance(node, ast.Call)
        or (isinstance(node, ast.BinOp) and not isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Pow)))
        for node in ast.walk(tree)
    ):
        modulus = None

    def visit(node):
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
            if isinstance(node.op, ast.Mod):
                divisor = visit(node.right)
                return expression(ast.unparse(node.left), variables, modulus=_positive_hint(divisor)) % divisor
            a, b = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Pow):
                if np.ndim(b):
                    raise ValueError("The exponent must be scalar")
                v = operation(np.asarray(a, dtype=object), "pow", b, modulus=modulus)
            elif type(node.op) in BIN:
                v = BIN[type(node.op)](a, b)
            else:
                raise ValueError("Unsupported expression operator")
            return v % modulus if modulus else v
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
    if not isinstance(value, (int, float, np.integer, np.floating)):
        raise ValueError(f"{role} must be a numeric scalar")
    return value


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
        if name in ("diag0", "diag1", "diag1m", "diag1m_1", "ddiag0", "ddiag1", "skip"):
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
            return np.floor(z * np.nextafter(float(levels), 0)) / (levels - 1)
        if name == "power_mod":
            power = _scalar(args[0], "Exponent")
            modulus = int(_scalar(args[1], "Modulus"))
            return operation(z, "pow", power, modulus=modulus)
        if name in ("gray", "bitrev", "rotl", "inv"):
            arg = _scalar(args[0], "Bit-operation argument") if args else 1
            return operation(z, name, arg, width=(n - 1).bit_length())
        if part[0] in "*%&|^/+-" or part.startswith("**"):
            source = variable + part
        elif part[-1] in "*%&|^/+-":
            source = part + variable
        else:
            source = part
        future = None
        # Fuse only polynomial arithmetic up to an explicit modulo.
        for step in [part, *later]:
            if step.startswith("%"):
                future = _positive_hint(_scalar(expression(step[1:], variables), "Modulus"))
                break
            probe = (variable + step) if step[0] in "*+-" else step
            try:
                tree = ast.parse(probe, mode="eval")
            except SyntaxError:
                break
            if any(
                (isinstance(v, ast.BinOp) and not isinstance(v.op, (ast.Add, ast.Sub, ast.Mult, ast.Pow)))
                or isinstance(v, ast.Call)
                for v in ast.walk(tree)
            ):
                break
        value = expression(source, variables, modulus=future)
        if part.startswith("%"):
            variables["l"] = int(_scalar(expression(part[1:], variables), "Modulus"))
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
    floating = np.asarray(z).dtype.kind == "f"
    return Result(np.asarray(z), None if floating else variables["l"], {"dsl": text}, colors=color)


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

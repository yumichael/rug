"""Exact integer operations extracted and adapted from the symbols experiments."""

import math
from base64 import b64decode, b64encode
from collections.abc import Sequence
from typing import SupportsIndex, SupportsInt

import numpy as np

PACKED_LOOKUP_MIN_ENTRIES = 4096


def elementwise(function, *arrays) -> np.ndarray:
    return np.asarray(np.frompyfunc(function, len(arrays), 1)(*arrays), dtype=object)


def clmul(a, b):
    a, b = int(a), int(b)
    if min(a, b) < 0:
        raise ValueError("clmul requires nonnegative operands")
    result = 0
    while b:
        if b & 1:
            result ^= a
        a <<= 1
        b >>= 1
    return result


def combine(name, a, b):
    if isinstance(name, dict):
        if name.get("name") != "clmul_low" or int(name.get("width", 0)) < 1:
            raise ValueError("Width-specific combiner requires clmul_low and width>=1")
        mask = (1 << int(name["width"])) - 1
        return elementwise(lambda x, y: clmul(x & mask, y & mask) & mask, a, b)
    functions = {
        "and": lambda x, y: x & y,
        "or": lambda x, y: x | y,
        "xor": lambda x, y: x ^ y,
        "add": lambda x, y: x + y,
        "mult": lambda x, y: x * y,
        "absdiff": lambda x, y: abs(x - y),
        "clmul": clmul,
        "gcd": math.gcd,
        "min": min,
        "max": max,
        "subtract": lambda x, y: x - y,
        "xor0": lambda x, y: (x ^ y) if x and y else 0,
    }
    if name not in functions:
        raise ValueError("Unknown combiner: " + name)
    return elementwise(functions[name], a, b)


def pack_lookup_column(values):
    width = np.min_scalar_type(int(values.max())).itemsize
    data = values.astype(f"<u{width}", copy=False).tobytes()
    return [width, b64encode(data).decode("ascii")]


def lookup_step(keys, outputs, packed_keys=None):
    """Serialize a sorted nonnegative lookup, packing large tables for gallery pages."""
    if len(keys) < PACKED_LOOKUP_MIN_ENTRIES:
        return ["lookup", {str(key): hex(int(value)) for key, value in zip(keys, outputs, strict=True)}]

    key_column = list(packed_keys) if packed_keys is not None else pack_lookup_column(keys)
    return ["lookup_packed", [key_column, pack_lookup_column(outputs)]]


def _packed_lookup(values, arg):
    def unpack(column):
        width, data = column
        if width not in (1, 2, 4, 8):
            raise ValueError("Packed lookup columns require unsigned integers of 1, 2, 4 or 8 bytes.")
        return np.frombuffer(b64decode(data, validate=True), dtype=f"<u{width}")

    keys, outputs = map(unpack, arg)
    if not len(keys) or len(keys) != len(outputs) or np.any(keys[1:] <= keys[:-1]):
        raise ValueError("Packed lookup requires increasing keys and one output per key.")
    if np.any(values < 0) or np.any(values > int(keys[-1])):
        raise KeyError("Input outside the packed lookup.")
    inputs = np.asarray(values, dtype=keys.dtype)
    positions = np.searchsorted(keys, inputs)
    if np.any(keys[positions] != inputs):
        raise KeyError("Input missing from the packed lookup.")
    return outputs[positions].astype(object)


def operation(
    values, name, arg: SupportsInt | SupportsIndex | str | Sequence | np.ndarray | dict = 0, *, width=None, modulus=None
) -> np.ndarray:
    if name == "lookup_packed":
        return _packed_lookup(values, arg)
    if name == "lookup":
        if not isinstance(arg, dict):
            raise ValueError("Lookup operations require a table of integer inputs and hexadecimal outputs")
        table = {int(key): int(value, 16) for key, value in arg.items()}
        return elementwise(lambda value: table[int(value)], values)
    if name == "poly":
        if not isinstance(arg, (Sequence, np.ndarray)):
            raise ValueError("Polynomial operations require a coefficient sequence")
        out = np.zeros_like(values, dtype=object)
        for coefficient in reversed(arg):
            out = out * values + int(coefficient)
            if modulus:
                out %= modulus
        return out
    if name == "self" and isinstance(arg, str):
        arg = {"identity": 0, "negative": 1}[arg]
    if isinstance(arg, float) and not arg.is_integer():
        raise ValueError("Integer operations require integer arguments")
    if not isinstance(arg, (str, bytes, bytearray, SupportsInt, SupportsIndex)):
        raise ValueError("Integer operations require integer arguments")
    arg = int(arg)
    if name == "pow":
        if arg < 0:
            raise ValueError("Negative powers are not integer operations")
        return elementwise(lambda x: pow(int(x), arg, modulus) if modulus else pow(int(x), arg), values)
    if name == "expo":
        return elementwise(lambda x: pow(arg, int(x), modulus) if modulus else pow(arg, int(x)), values)
    if name == "add":
        return values + arg
    if name == "mult":
        return values * arg
    if name == "mod":
        return values % arg
    if name == "xor":
        return values ^ arg
    if name == "xor0":
        return elementwise(lambda x: (x ^ arg) if x and arg else 0, values)
    if name == "binary":
        if width is None:
            raise ValueError("binary requires a bit width")
        return (values >= arg) * ((1 << width) - 1)
    if name == "self":
        if arg not in (0, 1):
            raise ValueError("self accepts identity=0 or negative=1")
        return -values if arg else values.copy()
    if name in ("gray", "bitrev", "rotl", "inv"):
        if width is None or width < 1:
            raise ValueError(name + " requires a positive bit width")
        mask = (1 << width) - 1

        def f(x):
            x = int(x) & mask
            if not arg:
                return x
            if name == "gray":
                return (x ^ (x >> arg)) & mask
            if name == "bitrev":
                return int(f"{x:0{width}b}"[::-1], 2)
            if name == "rotl":
                k = arg % width
                return ((x << k) | (x >> (width - k))) & mask
            return pow(x, -1, 1 << width) if x & 1 else 0

        return elementwise(f, values)
    raise ValueError("Unknown operation: " + name)


def steps(values, instructions, *, modulus=None, width=None):
    # Reduction can pass through ordinary integer polynomial operations only.
    for i, item in enumerate(instructions):
        name, arg = item if not isinstance(item, dict) else (item["op"], item["value"])
        safe = all(
            (s[0] if not isinstance(s, dict) else s["op"]) in ("add", "mult", "pow", "poly", "self")
            for s in instructions[i:]
        )
        future = modulus if safe else None
        if name == "pow" and future is None:
            for following in instructions[i + 1 :]:
                op, val = following if not isinstance(following, dict) else (following["op"], following["value"])
                if op == "mod":
                    future = int(val)
                    break
                if op not in ("add", "mult", "pow", "poly", "self"):
                    break
        values = operation(values, name, arg, width=width, modulus=future)
        if future:
            values %= future
    return values % modulus if modulus else values

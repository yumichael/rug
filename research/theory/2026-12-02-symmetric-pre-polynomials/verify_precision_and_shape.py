"""Independent bounded catalogue checks and the half-centered ADD band example."""

from itertools import product
from math import factorial
from random import Random

import numpy as np
from ruglab._orders.combinatorics import pick
from ruglab.exploration import PeriodTargetError, sample_field, symmetric_pre_catalogue
from ruglab.odd_odd import ODD_COMBINERS
from ruglab.operations import clmul, combine
from ruglab.studio import evaluate
from ruglab.symmetric_pre import _set_partitions


def signature(values):
    seen = {}
    return tuple(seen.setdefault(value, len(seen)) for value in values)


def shape_of(raw):
    half = len(raw) // 2
    if np.array_equal(raw, np.roll(raw, half, axis=0)) or np.array_equal(raw, np.roll(raw, half, axis=1)):
        return None
    return "diamond" if np.array_equal(raw, np.roll(raw, (half, half), axis=(0, 1))) else "square"


def operand_words(size, modulus, axis):
    refl = tuple(min(i, (-i - (axis == "-1/2")) % size) for i in range(size))
    return [np.asarray(word)[list(refl)] for word in product(range(modulus), repeat=max(refl) + 1)]


def independent_pool(size, center, moduli, combiners, extra=None):
    square, diamond = set(), set()
    split = center == "split"
    bitwise = {"and": np.bitwise_and, "or": np.bitwise_or, "xor": np.bitwise_xor}
    ops = {
        **bitwise,
        "add": np.add,
        "absdiff": lambda a, b: np.abs(a - b),
        "mult": np.multiply,
        "clmul": np.frompyfunc(clmul, 2, 1),
    }
    for modulus in moduli:
        ys = operand_words(size, modulus, "0" if split else center)
        axes = product(ys, operand_words(size, modulus, "-1/2")) if split else ((y, y) for y in ys)
        for y, x in axes:
            for name in combiners:
                op = ops[name]
                raw = op(y[:, None], x[None, :])
                shape = shape_of(raw)
                if shape is None:
                    continue
                if extra is not None:
                    base = modulus >> extra
                    if base < 2:
                        continue
                    precision = 2
                    while precision <= base:
                        if shape_of(op(y[:, None] % precision, x[None, :] % precision)) is not None:
                            break
                        precision *= 2
                    if precision != base:
                        continue
                (diamond if shape == "diamond" else square).add(signature(raw.flat))
    return {"any": square | diamond, "square": square, "diamond": diamond}


def check_counts(size, center, combiners, strategy, extra, classes, shapes=("any", "square", "diamond")):
    catalogue = symmetric_pre_catalogue()
    for shape in shapes:
        recipe = catalogue.build(
            center,
            "integer_valued",
            extra,
            "equality_equal",
            0,
            combiners,
            pre_modulus_strategy=strategy,
            tile_shape=shape,
        )
        try:
            field = sample_field(recipe, size, "full")
        except PeriodTargetError as error:
            if classes[shape] or not str(error).startswith("Empty sampling space."):
                raise AssertionError((center, shape, error)) from error
            continue
        assert field.spec["symmetric_pre_sample"]["raw_partitions"] == len(classes[shape]), (center, shape, extra)
        native = evaluate(field.spec)
        assert signature(native.stages["z0"].flat) in classes[shape]
        assert np.array_equal(native.values, field.values.expand())


def independent_split_distances(extra):
    """Enumerate side-four diamonds by their midpoint and endpoint codes."""
    diamonds = set()
    for base in (2, 4, 8, 16):
        modulus = base << extra
        for midpoint in range(modulus):
            span = min(midpoint, modulus - 1 - midpoint)
            for v, h in product(range(1, span + 1), repeat=2):
                # The split axes need their own least periods and can reach them at different precisions.
                first = max((2 * d) & -(2 * d) for d in (v, h)) * 2
                if first != base:
                    continue
                for sy, sx in product((-1, 1), repeat=2):
                    y = (midpoint + sy * v, midpoint, midpoint - sy * v, midpoint)
                    x = (midpoint + sx * h, midpoint - sx * h, midpoint - sx * h, midpoint + sx * h)
                    diamonds.add(signature(abs(a - b) for a, b in product(y, x)))
    return {"diamond": diamonds}


def draw_add_bands(size, rng, *, orders=False):
    """Exact draws from the shared half-centered ADD bands described in the report."""
    pairs = size // 4
    if size < 16 or size & (size - 1):
        raise ValueError("Use a dyadic side of at least 16.")
    counts = [_set_partitions(pairs, b) for b in range(3, pairs + 1)]
    weighted = [
        (b, count * (factorial(3 * b * (b + 1) // 2 - 1) if orders else 1)) for b, count in enumerate(counts, 3)
    ]
    blocks = pick(rng, weighted)
    # Count completions of a restricted growth string with a given current width.
    levels = [[int(k == blocks) for k in range(blocks + 2)]]
    for _ in range(pairs):
        last = levels[-1]
        levels.append([k * last[k] + last[k + 1] for k in range(blocks + 1)] + [0])
    width, word = 0, []
    for remaining in range(pairs - 1, -1, -1):
        existing = levels[remaining][width]
        rank = rng.randrange(width * existing + levels[remaining][width + 1])
        if rank < width * existing:
            word.append(rank // existing)
        else:
            word.append(width)
            width += 1
    flags = rng.getrandbits(pairs - 1) << 1
    base = 1 << (2 * blocks)
    half = size // 2
    # Triangular codes turn the coordinate half-shift into adding half their range.
    codes = [i * (i + 1) // 2 % half for i in range(size)]
    values = [3 ** word[i % pairs] + ((i // pairs) ^ ((flags >> (i % pairs)) & 1)) * (base // 2) for i in codes]
    return base, values, sum(counts) << (pairs - 1)


def main():
    for center in ("0", "-1/2", "split"):
        for extra in (0, 1, 2):
            modulus = 2 << extra
            fixed = independent_pool(4, center, (modulus,), ODD_COMBINERS)
            check_counts(4, center, ODD_COMBINERS, "family_minimum", extra, fixed)
        for extra in (0, 1, 2):
            if center == "split":
                diamonds = independent_split_distances(extra)
            else:
                modes = ("xor", "absdiff")
                moduli = tuple(1 << bits for bits in range(1 + extra, 3 + extra))
                diamonds = independent_pool(4, center, moduli, modes, extra)
            check_counts(4, center, ODD_COMBINERS, "polynomial_minimum", extra, diamonds, ("diamond",))
        xor = independent_pool(4, center, (2, 4, 8), ("xor",), 1)
        check_counts(4, center, ("xor",), "polynomial_minimum", 1, xor)
    bitwise = ("and", "or", "xor")
    # Below the trigger the two collapsed zero-center orbits need at most
    # two strictly refining planes, so three bits suffice before the extra bit.
    bitwise_pools = independent_pool(4, "0", (4, 8, 16), bitwise, 1)
    check_counts(4, "0", bitwise, "polynomial_minimum", 1, bitwise_pools)
    base, word, count = draw_add_bands(32, Random(0))
    residues = np.asarray(word)
    assert shape_of(combine("add", residues[:, None], residues[None, :])) == "square"
    assert shape_of(combine("add", residues[:, None] % (base // 2), residues[None, :] % (base // 2))) is None
    print(f"Verified small fixed and polynomial-dependent pools and a draw from {count:,} side-32 ADD band classes.")


if __name__ == "__main__":
    main()

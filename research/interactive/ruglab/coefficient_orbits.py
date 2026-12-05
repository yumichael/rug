"""Sample finite coefficient catalogues modulo affine permutations of reflection orbits."""

from bisect import bisect_right
from pathlib import Path

import numpy as np

from ._orders.combinatorics import pick
from .indexed import byte_lru
from .odd_odd import ODD_COMBINERS, raw_weights
from .sampler_comparison import ComparisonUnavailable


def affine_axis(size, center, slope, shift):
    """Permute triangular codes at the half center, or odd square codes at zero."""
    positions = np.arange(size // 2 + (center == "0"))
    moving = positions[1::2] if center == "0" else positions
    width = len(moving)
    codes = ((moving * moving - 1) // 8 if center == "0" else moving * (moving + 1) // 2) % width
    inverse = np.empty_like(codes)
    inverse[codes] = moving
    permutation = positions.copy()
    permutation[moving] = inverse[(slope * codes + shift) % width]
    return permutation


def _draw_axis(basis, rank, modulus, size, center, rng):
    digits = []
    for bits in basis[:, 0]:
        rank, digit = divmod(rank, 1 << int(bits))
        digits.append(digit)
    word = (np.asarray(digits, dtype=np.int64) @ basis[:, 1:]) % modulus
    width = size // (4 if center == "0" else 2)
    slope = 2 * rng.randrange(width // 2) + 1
    return word[affine_axis(size, center, slope, rng.randrange(width))]


@byte_lru(32, 96 << 20, lambda data: sum(array.nbytes for array in data) if data else 0)
def _catalogue(size, center, extra_bits):
    tag = {"0": "zero", "-1/2": "half", "split": "split"}[center]
    path = Path(__file__).with_name("coefficient_data") / f"{tag}_{size}_{extra_bits}.npz"
    if not path.is_file():
        return None
    with np.load(path, allow_pickle=False) as data:
        return data["classes"], data["rows"], data["cols"]


@byte_lru(16, 64 << 20, lambda buckets: sum(pairs.nbytes + cumulative.nbytes for _, pairs, cumulative in buckets))
def _buckets(size, center, extra_bits, combiners):
    data = _catalogue(size, center, extra_bits)
    assert data is not None
    classes = data[0]
    codes = [ODD_COMBINERS.index(name) for name in combiners]
    witnesses = np.zeros(len(classes), dtype=classes.dtype)
    names = np.zeros(len(classes), dtype=np.uint8)
    # Columns after the orbit size store one plus a witness rank, or zero
    # when that combiner cannot realize this orbit.
    for code in reversed(codes):
        column = classes[:, 2 + code]
        present = column != 0
        witnesses[present] = column[present]
        names[present] = code
    selected = np.flatnonzero(witnesses)
    pairs = np.column_stack((names[selected], witnesses[selected] - 1))
    buckets = []
    groups = classes[selected, 0]
    for indices in np.split(np.arange(len(selected)), np.flatnonzero(groups[1:] != groups[:-1]) + 1):
        if len(indices):
            cumulative = np.cumsum(classes[selected[indices], 1], dtype=np.int64)
            buckets.append((int(groups[indices[0]]), pairs[indices], cumulative))
    return buckets


def coefficient_orbit_draw(recipe, size, modulus, orders, rng):
    data = _catalogue(size, recipe.center, recipe.extra_pre_bits)
    if data is None or data[0].size > recipe.max_cells:
        return None
    _, rows, cols = data
    buckets = _buckets(size, recipe.center, recipe.extra_pre_bits, recipe.combiners)
    if not buckets:
        raise ComparisonUnavailable("No selected combiner retains both requested periods.")
    weights = raw_weights(tuple(g for g, _, _ in buckets)) if orders else {}
    choices = [((pairs, cumulative), int(cumulative[-1]) * weights.get(g, 1)) for g, pairs, cumulative in buckets]
    pairs, cumulative = pick(rng, choices)
    code, rank = map(int, pairs[bisect_right(cumulative, rng.randrange(int(cumulative[-1])))])
    count = sum(int(cumulative[-1]) for _, _, cumulative in buckets)
    name = ODD_COMBINERS[code]
    if recipe.center == "split":
        y, x = divmod(rank, 1 << int(cols[:, 0].sum()))
        vertical = _draw_axis(rows, y, modulus, size, "0", rng)
        horizontal = _draw_axis(cols, x, modulus, size, "-1/2", rng)
    else:
        vertical = horizontal = _draw_axis(rows, rank, modulus, size, recipe.center, rng)
    if name == "or":
        vertical = modulus - 1 - vertical
        horizontal = modulus - 1 - horizontal if recipe.center == "split" else vertical
    return name, count, vertical, horizontal

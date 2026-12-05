"""Exact integer-valued draws from finite orbits of residue equality tables."""

from bisect import bisect_right
from functools import lru_cache
from math import factorial
from pathlib import Path

import numpy as np

from ._orders.combinatorics import pick
from .odd_odd import ODD_COMBINERS
from .symmetric_pre import _reflection_indices, _set_partitions


@lru_cache(maxsize=2)
def _records(split):
    with np.load(Path(__file__).with_suffix(".npz"), allow_pickle=False) as archive:
        return archive["split" if split else "shared"]


@lru_cache(maxsize=32)
def _buckets(split, modulus, combiners):
    records = _records(split)
    codes = [ODD_COMBINERS.index(name) for name in combiners]
    masks = records[:, [4 + code for code in codes]]
    limit = 1 << modulus
    eligible = (masks > 0) & ((masks >> 8) < limit) & ((masks & 255) < limit)
    indices = np.flatnonzero(eligible.any(axis=1))
    first = np.argmax(eligible[indices], axis=1)
    chosen = np.column_stack((np.asarray(codes)[first], masks[indices, first]))
    buckets = []
    # Rows in each bucket can have different stabilizers. Their prefix sums
    # count the labeled tables in the union of the selected combiners.
    dimensions, inverse = np.unique(records[indices, :3], axis=0, return_inverse=True)
    for index, (rows, cols, groups) in enumerate(dimensions):
        select = inverse == index
        cumulative = np.cumsum(records[indices[select], 3], dtype=np.int64)
        buckets.append((int(rows), int(cols), int(groups), chosen[select], cumulative))
    return tuple(buckets)


@lru_cache(maxsize=128)
def _choices(size, center, modulus, combiners, orders):
    split = center == "split"

    def counts(axis):
        orbits = size // 2 + (axis == "0")
        collapsed = size // 4 + (axis == "0")
        return [_set_partitions(orbits, k) - _set_partitions(collapsed, k) for k in range(modulus + 1)]

    y = counts("0" if split else center)
    x = counts("-1/2") if split else None
    total = 0
    choices = []
    for rows, cols, groups, witnesses, cumulative in _buckets(split, modulus, combiners):
        spatial = y[rows] * (x[cols] if x is not None else 1)
        if spatial:
            count = spatial * int(cumulative[-1])
            total += count
            choices.append(((witnesses, cumulative), count * (factorial(groups - 1) if orders else 1)))
    return choices, total


def _axis_draw(size, center, mask, rng):
    values = np.array([i for i in range(mask.bit_length()) if mask & (1 << i)])
    positions = _reflection_indices(size, center)
    orbits = int(positions.max()) + 1
    width = len(values)
    while True:
        word = np.array([rng.randrange(width) for _ in range(orbits)])
        if len(np.unique(word)) < width:
            continue
        field = values[word[positions]]
        if not np.array_equal(field[: size // 2], field[size // 2 :]):
            return field


def residue_orbit_draw(recipe, size, modulus, orders, rng):
    split = recipe.center == "split"
    # A small custom budget can still use the on-demand tables for small scopes.
    if not Path(__file__).with_suffix(".npz").is_file() or _records(split).size > recipe.max_cells:
        return None
    choices, count = _choices(size, recipe.center, modulus, recipe.combiners, orders)
    witnesses, cumulative = pick(rng, choices)
    index = bisect_right(cumulative, rng.randrange(int(cumulative[-1])))
    code, masks = map(int, witnesses[index])
    vertical = _axis_draw(size, "0" if split else recipe.center, masks >> 8, rng)
    horizontal = _axis_draw(size, "-1/2", masks & 255, rng) if split else vertical
    return ODD_COMBINERS[code], count, vertical, horizontal

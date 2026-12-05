"""Count tile shapes through the half-shift action on residue classes."""

from functools import lru_cache
from math import comb, factorial

import numpy as np

from ._orders.combinatorics import pick
from .symmetric_pre import (
    SPLIT_CENTER,
    _active_combiners,
    _orbit_half_shift,
    _reflection_indices,
    _residue_tables,
    _set_partitions,
    symmetric_empty,
    symmetric_limit,
)
from .symmetric_split import _residue_rectangles


def _cycles(involution):
    fixed = tuple(i for i, j in enumerate(involution) if i == j)
    pairs = tuple((i, j) for i, j in enumerate(involution) if i < j)
    return fixed, pairs


@lru_cache(maxsize=256)
def _equivariant_count(fixed, pairs, target_fixed, target_pairs):
    """Count surjections intertwining the source and target involutions."""
    return sum(
        (-1) ** (i + j)
        * comb(target_fixed, i)
        * comb(target_pairs, j)
        * (target_fixed - i) ** fixed
        * (target_fixed - i + 2 * (target_pairs - j)) ** pairs
        for i in range(target_fixed + 1)
        for j in range(target_pairs + 1)
    )


def _actions(name, rows, cols):
    if name == "xor":
        offsets = [rows[0] ^ value for value in rows[1:]]
    elif name == "absdiff":
        offsets = [min(rows) + max(rows)]
    else:
        return
    for d in offsets:
        permutations = []
        for codes in (rows,) if cols is rows else (rows, cols):
            index = {value: i for i, value in enumerate(codes)}
            moved = [value ^ d if name == "xor" else d - value for value in codes]
            if moved == list(codes) or any(value not in index for value in moved):
                break
            permutations.append(tuple(index[value] for value in moved))
        else:
            yield tuple(permutations)


def _axis_count(shift, width):
    fixed, pairs = _cycles(shift)
    return factorial(width) * (_set_partitions(len(shift), width) - _set_partitions(len(fixed) + len(pairs), width))


def _axis_word(shift, width, rng, action=None):
    if action is None:
        while True:
            word = tuple(rng.randrange(width) for _ in shift)
            if len(set(word)) == width and any(word[i] != word[j] for i, j in enumerate(shift)):
                return word
    source_fixed, source_pairs = _cycles(shift)
    fixed, _ = _cycles(action)
    while True:
        word = [0] * len(shift)
        for i in source_fixed:
            word[i] = rng.choice(fixed)
        for i, j in source_pairs:
            word[i] = rng.randrange(width)
            word[j] = action[word[i]]
        if len(set(word)) == width:
            return tuple(word)


@lru_cache(maxsize=8)
def _shape_choices(size, center, modulus, combiners, max_cells, tile_shape):
    return _table_shape_choices(size, center, modulus, combiners, max_cells, tile_shape)


def _table_shape_choices(size, center, modulus, combiners, max_cells, tile_shape, tables=None):
    split = center == SPLIT_CENTER
    positions = (
        (_reflection_indices(size, "0"), _reflection_indices(size, "-1/2"))
        if split
        else (_reflection_indices(size, center),)
    )
    shifts = tuple(tuple(map(int, _orbit_half_shift(p))) for p in positions)
    widths = tuple(min(modulus, len(shift)) for shift in shifts)
    if tables is None:
        if split:
            tables = _residue_rectangles(modulus, widths[0], widths[1], combiners, max_cells)
        else:
            tables = tuple((k, k, buckets) for k, buckets in _residue_tables(modulus, widths[0], combiners, max_cells))
    if sum(entries.size for _, _, buckets in tables for _, entries in buckets) > min(max_cells, 3_000_000):
        raise symmetric_limit("There are too many reduced tables to count each tile shape.")
    active = _active_combiners(combiners)
    denominator = factorial(widths[0]) * (factorial(widths[1]) if split else 1)
    choices = []
    total = 0
    for r, c, buckets in tables:
        axis_widths = (r, c) if split else (r,)
        multiplier = denominator // (factorial(r) * (factorial(c) if split else 1))
        all_words = _axis_count(shifts[0], r) * (_axis_count(shifts[1], c) if split else 1)
        if not all_words:
            continue
        for groups, entries in buckets:
            for entry in entries:
                name = active[entry[0]]
                rows = tuple(map(int, entry[1 : r + 1]))
                cols = tuple(map(int, entry[r + 1 :])) if split else rows
                actions = []
                for action in _actions(name, rows, cols):
                    count = 1
                    for shift, partners in zip(shifts, action, strict=True):
                        sf, sp = _cycles(shift)
                        tf, tp = _cycles(partners)
                        count *= _equivariant_count(len(sf), len(sp), len(tf), len(tp))
                    if count:
                        actions.append((action, count))
                diamonds = sum(count for _, count in actions)
                eligible = diamonds if tile_shape == "diamond" else all_words - diamonds
                if tile_shape == "square" and 0 < eligible * 1_024 < all_words:
                    raise symmetric_limit("A reduced table has too few square assignments for exact rejection.")
                count = eligible * multiplier
                if count:
                    choices.append(((name, groups, axis_widths, rows, cols, actions), count))
                    total += count
    if not choices:
        raise symmetric_empty("No selected combiner yields the requested tile shape and axis periods.")
    assert total % denominator == 0
    return positions, shifts, choices, total // denominator


def residue_shape_draw(recipe, size, modulus, orders, rng):
    if recipe.center != SPLIT_CENTER and recipe.tile_shape == "diamond" and modulus > 8:
        from .symmetric_dependent import fixed_diamond_draw

        return fixed_diamond_draw(recipe, size, modulus, orders, rng)
    if recipe.center != SPLIT_CENTER and recipe.combiners == ("xor",) and modulus > 8:
        from .symmetric_dependent import fixed_xor_draw

        return fixed_xor_draw(size, recipe.center, modulus, recipe.tile_shape, orders, rng, recipe.max_cells)
    if recipe.center != SPLIT_CENTER and recipe.tile_shape == "square" and modulus == 16 and size <= 32:
        from .residue_orbits import unordered_residue_draw

        return unordered_residue_draw(
            size, recipe.center, modulus, recipe.combiners, "square", orders, rng, recipe.max_cells
        )
    data = _shape_choices(size, recipe.center, modulus, recipe.combiners, recipe.max_cells, recipe.tile_shape)
    return _draw_shape(data, recipe.tile_shape, orders, rng)


def _draw_shape(data, tile_shape, orders, rng):
    positions, shifts, choices, total = data
    name, _, widths, rows, cols, actions = pick(
        rng, [(item, count * (factorial(item[1] - 1) if orders else 1)) for item, count in choices]
    )
    if tile_shape == "diamond":
        selected = pick(rng, actions)
        words = tuple(
            _axis_word(shift, width, rng, action) for shift, width, action in zip(shifts, widths, selected, strict=True)
        )
    else:
        while True:
            words = tuple(_axis_word(shift, width, rng) for shift, width in zip(shifts, widths, strict=True))
            if all(
                any(
                    any(word[j] != p[word[i]] for i, j in enumerate(shift))
                    for word, shift, p in zip(words, shifts, action, strict=True)
                )
                for action, _ in actions
            ):
                break
    vertical = np.asarray(rows)[np.asarray(words[0])[positions[0]]]
    horizontal = np.asarray(cols)[np.asarray(words[1])[positions[1]]] if len(words) == 2 else vertical
    return name, total, vertical, horizontal

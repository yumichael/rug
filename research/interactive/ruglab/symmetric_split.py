"""Exact split-center rectangular raw equality samplers."""

from itertools import combinations, islice, permutations, product
from math import factorial, perm, prod
from sys import getsizeof

import numpy as np

from ._orders.combinatorics import pick
from .indexed import combination_table, combined_pairs
from .odd_odd import raw_weights
from .sampler_comparison import bounded_cache
from .symmetric_pre import (
    MAX_SIGNATURE_BYTES,
    _active_combiners,
    _canonical_tables,
    _operand_batches,
    _orbit_half_shift,
    _partition_key,
    _reflection_indices,
    _set_partitions,
    _signature_budget_error,
    symmetric_empty,
    symmetric_limit,
)

_VERTICAL_CENTER = "0"
_HORIZONTAL_CENTER = "-1/2"
_LOW_BIT_CASES = {
    "and": ((0, 0), (1, 1)),
    "or": ((0, 0), (1, 0)),
    "xor": ((0, 0), (1, 0)),
    "add": ((0, 0), (1, 0)),
}
_COEFFICIENT_DIVISORS = {"and": 32, "or": 32, "xor": 128, "add": 64, "absdiff": 2}


def _half_pairs(positions):
    half = len(positions) // 2
    return positions[:half], positions[half:]


def _readable_axes(raw, row_pairs, col_pairs):
    return np.any(raw[:, row_pairs[0], :] != raw[:, row_pairs[1], :], axis=(1, 2)) & np.any(
        raw[:, :, col_pairs[0]] != raw[:, :, col_pairs[1]], axis=(1, 2)
    )


def _distinct_axis_classes(raw):
    valid = np.ones(len(raw), dtype=bool)
    for oriented in (raw, raw.swapaxes(1, 2)):
        for a, b in combinations(range(oriented.shape[1]), 2):
            valid &= np.any(oriented[:, a] != oriented[:, b], axis=1)
    return valid


def _packed_buckets(entries, dtype, width):
    groups = {}
    for label_count, witness in entries.values():
        groups.setdefault(label_count, bytearray()).extend(witness)
    return tuple(
        (count, np.frombuffer(packed, dtype=dtype).reshape(-1, width)) for count, packed in sorted(groups.items())
    )


def _bucket_bytes(buckets):
    return sum(entries.nbytes for _, entries in buckets)


def _work_error(max_cells):
    return symmetric_limit(
        f"Exact split union exceeds the {max_cells:,}-cell work limit. Choose fewer pre bits, fewer combiners, "
        "or a smaller field."
    )


def _store(entries, keys, counts, witnesses, retained, prior=0):
    for key, count, witness in zip(keys, counts, witnesses, strict=True):
        if key not in entries:
            retained += getsizeof(key) + getsizeof(witness) + 96
            if prior + retained > MAX_SIGNATURE_BYTES:
                raise _signature_budget_error()
            entries[key] = int(count), witness
    return retained


def _normalized_xor_words(modulus, nrows, ncols):
    """Ordered injective words modulo translations and a joint linear basis."""

    def extend(word, length, span):
        if len(word) == length:
            yield word, span
            return
        for value in range(1, span):
            if value not in word:
                yield from extend((*word, value), length, span)
        if span < modulus:
            yield from extend((*word, span), length, 2 * span)

    for rows, span in extend((0,), nrows, 1):
        for cols, _ in extend((0,), ncols, span):
            yield rows + cols


def _rectangle_work(modulus, nrows, ncols, combiner):
    if combiner != "xor":
        return perm(modulus, nrows) * perm(modulus, ncols) * nrows * ncols
    rank = (max(nrows, ncols) - 1).bit_length()
    orbit = prod(modulus - (1 << i) for i in range(rank))
    return perm(modulus - 1, nrows - 1) * perm(modulus - 1, ncols - 1) // orbit * nrows * ncols


@bounded_cache(12, lambda tables: sum(_bucket_bytes(buckets) for _, _, buckets in tables), MAX_SIGNATURE_BYTES)
def _residue_rectangles(modulus, max_rows, max_cols, combiners, max_cells):
    """Enumerate tables over distinct effective rows and columns at small K."""
    if modulus > 256 or max_rows * max_cols > 256:
        raise symmetric_limit("The split residue catalogue supports up to 256 codes and reduced table cells.")
    active = _active_combiners(combiners)
    shapes = tuple(product(range(2, max_rows + 1), range(2, max_cols + 1)))
    if sum(_rectangle_work(modulus, r, c, name) for r, c in shapes for name in active) > max_cells:
        raise _work_error(max_cells)
    domain = np.arange(modulus, dtype=np.int64)
    tables = {name: combination_table(domain, domain, name).indices for name in active}
    result = []
    prior = 0
    for nrows, ncols in shapes:
        entries = {}
        retained = 0
        for code, (name, table) in enumerate(tables.items()):
            if name == "xor":
                words = _normalized_xor_words(modulus, nrows, ncols)
            else:
                words = (
                    a + b for a, b in product(permutations(range(modulus), nrows), permutations(range(modulus), ncols))
                )
            while block := list(islice(words, 1024)):
                values = np.asarray(block)
                raw = table[values[:, :nrows, None], values[:, None, nrows:]]
                if name != "xor":
                    valid = _distinct_axis_classes(raw)
                    raw, values = raw[valid], values[valid]
                labels, counts = _canonical_tables(raw.reshape(len(raw), nrows * ncols))
                witnesses = (bytes((code, *word)) for word in values)
                retained = _store(
                    entries, (row.tobytes() for row in labels.astype(np.uint8)), counts, witnesses, retained, prior
                )
        buckets = _packed_buckets(entries, np.uint8, 1 + nrows + ncols)
        prior += _bucket_bytes(buckets)
        result.append((nrows, ncols, buckets))
    return tuple(result)


def _axis_counts(positions, center, max_groups):
    orbits = int(positions.max()) + 1
    collapsed = int(_reflection_indices(len(positions) // 2, center).max()) + 1
    return [_set_partitions(orbits, k) - _set_partitions(collapsed, k) for k in range(max_groups + 1)]


def _spatial_word(positions, values, rng):
    orbits = int(positions.max()) + 1
    before, after = _half_pairs(positions)
    pairs = [(a, b) for a, b in zip(before.tolist(), after.tolist(), strict=True) if a != b]
    width = len(values)
    while True:
        labels = [rng.randrange(width) for _ in range(orbits)]
        if len(set(labels)) == width and any(labels[a] != labels[b] for a, b in pairs):
            break
    first = {}
    return values[[first.setdefault(label, len(first)) for label in labels]][positions]


def _residue_draw(modulus, combiners, orders, max_cells, rows, cols, rng):
    max_rows, max_cols = min(modulus, int(rows.max()) + 1), min(modulus, int(cols.max()) + 1)
    pairs = _residue_rectangles(modulus, max_rows, max_cols, combiners, max_cells)
    vertical = _axis_counts(rows, _VERTICAL_CENTER, max_rows)
    horizontal = _axis_counts(cols, _HORIZONTAL_CENTER, max_cols)
    choices = []
    total = 0
    for r, c, buckets in pairs:
        spatial = vertical[r] * horizontal[c]
        for groups, tables in buckets:
            count = spatial * len(tables)
            total += count
            choices.append(((r, tables), count * (factorial(groups - 1) if orders else 1)))
    r, tables = pick(rng, choices)
    entry = tables[rng.randrange(len(tables))]
    name = _active_combiners(combiners)[entry[0]]
    return name, total, _spatial_word(rows, entry[1 : r + 1], rng), _spatial_word(cols, entry[r + 1 :], rng)


def _coefficient_count(side, center, modulus):
    total, _ = _operand_batches(side, center, "integer_coefficients", modulus)
    collapsed, _ = _operand_batches(side // 2, center, "integer_coefficients", modulus)
    return total - collapsed


def _coefficient_words(side, center, modulus, positions):
    _, batches = _operand_batches(side, center, "integer_coefficients", modulus)
    a, b = _half_pairs(positions)
    return np.concatenate([batch[np.any(batch[:, a] != batch[:, b], axis=1)] for batch in batches])


def _coefficient_jobs(rows, cols, modulus, combiner):
    if combiner not in _LOW_BIT_CASES:
        # Simultaneous complementation preserves absolute differences.
        yield rows, cols[cols[:, 0] < modulus // 2] if combiner == "absdiff" else cols
        return
    top_bit = modulus // 2
    if combiner == "xor":
        rows = rows[rows[:, 0] < top_bit]
    if combiner in ("xor", "add"):
        cols = cols[cols[:, 0] < top_bit]
    # The horizontal word has two common low bits. The vertical low bits
    # depend only on parity, so restrict to the two relevant parity relations.
    rows = rows[(rows[:, 0] & 3) == 0]
    for odd, low in _LOW_BIT_CASES[combiner]:
        yield rows[(rows[:, 1] & 3) == odd], cols[(cols[:, 0] & 3) == low]


@bounded_cache(8, _bucket_bytes, MAX_SIGNATURE_BYTES)
def _coefficient_rectangles(size, modulus, combiners, max_cells, tile_shape="any"):
    if modulus > 1 << 32:
        raise symmetric_limit("The split coefficient catalogue supports up to 32 pre bits.")
    active = _active_combiners(combiners)
    row_count = _coefficient_count(size, _VERTICAL_CENTER, modulus)
    col_count = _coefficient_count(size, _HORIZONTAL_CENTER, modulus)
    orbits_y, orbits_x = size // 2 + 1, size // 2
    width = orbits_y * orbits_x
    if width * sum(row_count * col_count // _COEFFICIENT_DIVISORS.get(name, 1) for name in active) > max_cells:
        raise _work_error(max_cells)
    positions_y = _reflection_indices(size, _VERTICAL_CENTER)
    positions_x = _reflection_indices(size, _HORIZONTAL_CENTER)
    rows = _coefficient_words(size, _VERTICAL_CENTER, modulus, positions_y)
    cols = _coefficient_words(size, _HORIZONTAL_CENTER, modulus, positions_x)
    dtype = np.min_scalar_type(modulus - 1)
    labels_dtype = np.min_scalar_type(width - 1)
    entries = {}
    retained = 0
    row_pairs, col_pairs = _half_pairs(positions_y), _half_pairs(positions_x)
    half_rows, half_cols = _orbit_half_shift(positions_y), _orbit_half_shift(positions_x)
    for code, name in enumerate(active):
        for left, right in _coefficient_jobs(rows, cols, modulus, name):
            pairs = len(left) * len(right)
            for start in range(0, pairs, 512):
                pair = np.arange(start, min(start + 512, pairs))
                a, b = left[pair // len(right)], right[pair % len(right)]
                raw = combined_pairs(a[:, :, None], b[:, None, :], name)
                valid = _readable_axes(raw, row_pairs, col_pairs)
                if tile_shape != "any":
                    diagonal = np.all(raw == raw[:, half_rows[:, None], half_cols], axis=(1, 2))
                    valid &= diagonal == (tile_shape == "diamond")
                count = np.count_nonzero(valid)
                if not count:
                    continue
                labels, counts = _canonical_tables(raw[valid].reshape(count, width))
                packed = np.column_stack((np.full(count, code), a[valid], b[valid])).astype(dtype)
                retained = _store(
                    entries,
                    (_partition_key(row.tobytes()) for row in labels.astype(labels_dtype)),
                    counts,
                    (row.tobytes() for row in packed),
                    retained,
                )
    if not entries:
        raise symmetric_empty("No selected combiner yields the requested tile shape and axis periods.")
    return _packed_buckets(entries, dtype, 1 + orbits_y + orbits_x)


def _coefficient_draw(size, modulus, combiners, orders, max_cells, rows, cols, rng, tile_shape):
    buckets = _coefficient_rectangles(size, modulus, combiners, max_cells, tile_shape)
    weights = raw_weights(tuple(groups for groups, _ in buckets)) if orders else {}
    tables = pick(rng, [(tables, len(tables) * weights.get(groups, 1)) for groups, tables in buckets])
    entry = tables[rng.randrange(len(tables))]
    name = _active_combiners(combiners)[entry[0]]
    split = int(rows.max()) + 2
    return name, sum(len(tables) for _, tables in buckets), entry[1:split][rows], entry[split:][cols]


@bounded_cache(4, _bucket_bytes, MAX_SIGNATURE_BYTES)
def _global_rectangles(size, modulus, combiners, max_cells, tile_shape):
    """Test full raw periods even when one polynomial has a longer period."""
    period_y, period_x = max(size, modulus // 2), modulus
    width = (period_y // 2 + 1) * (period_x // 2)
    if width * modulus**2 > max_cells:
        raise _work_error(max_cells)
    ny, y_batches = _operand_batches(period_y, _VERTICAL_CENTER, "integer_coefficients", modulus)
    nx, x_batches = _operand_batches(period_x, _HORIZONTAL_CENTER, "integer_coefficients", modulus)
    active = _active_combiners(combiners)
    if ny * nx * width * len(active) > max_cells:
        raise _work_error(max_cells)
    y, x = np.concatenate(list(y_batches)), np.concatenate(list(x_batches))
    iy, ix = _reflection_indices(period_y, _VERTICAL_CENTER), _reflection_indices(period_x, _HORIZONTAL_CENTER)
    dy, dx = size // 2 + 1, size // 2
    dy_shift = np.roll(iy, -size // 2)[:dy]
    dx_shift = np.roll(ix, -size // 2)[:dx]
    entries, retained = {}, 0
    operand_dtype = np.min_scalar_type(modulus - 1)
    labels_dtype = np.min_scalar_type(dy * dx - 1)
    rows = _reflection_indices(size, _VERTICAL_CENTER)[np.arange(y.shape[1]) % size]
    cols = _reflection_indices(size, _HORIZONTAL_CENTER)[np.arange(x.shape[1]) % size]
    batch_size = max(1, min(512, 512_000 // width))
    for code, name in enumerate(active):
        for start in range(0, ny * nx, batch_size):
            pairs = np.arange(start, min(start + batch_size, ny * nx))
            a, b = y[pairs // nx], x[pairs % nx]
            raw = combined_pairs(a[:, :, None], b[:, None, :], name)
            # Checking every residue against its representative detects a global period.
            valid = np.all(raw == raw[:, rows, :], axis=(1, 2))
            valid &= np.all(raw == raw[:, :, cols], axis=(1, 2))
            valid &= np.any(raw[:, :dy, :dx] != raw[:, dy_shift, :dx], axis=(1, 2))
            valid &= np.any(raw[:, :dy, :dx] != raw[:, :dy, dx_shift], axis=(1, 2))
            if tile_shape != "any":
                diagonal = np.all(raw[:, :dy, :dx] == raw[:, dy_shift[:, None], dx_shift], axis=(1, 2))
                valid &= diagonal == (tile_shape == "diamond")
            count = np.count_nonzero(valid)
            if count:
                labels, groups = _canonical_tables(raw[valid, :dy, :dx].reshape(count, dy * dx))
                witnesses = np.column_stack((np.full(count, code), a[valid], b[valid])).astype(operand_dtype)
                retained = _store(
                    entries,
                    (_partition_key(row.tobytes()) for row in labels.astype(labels_dtype)),
                    groups,
                    (row.tobytes() for row in witnesses),
                    retained,
                )
    if not entries:
        raise symmetric_empty("No selected combiner yields the requested tile shape and axis periods.")
    return _packed_buckets(entries, operand_dtype, 1 + len(iy) // 2 + 1 + len(ix) // 2)


def _global_coefficient_draw(recipe, size, modulus, orders, rng):
    buckets = _global_rectangles(size, modulus, recipe.combiners, recipe.max_cells, recipe.tile_shape)
    weights = raw_weights(tuple(groups for groups, _ in buckets)) if orders else {}
    tables = pick(rng, [(tables, len(tables) * weights.get(groups, 1)) for groups, tables in buckets])
    entry = tables[rng.randrange(len(tables))].astype(np.int64)
    iy = _reflection_indices(max(size, modulus // 2), _VERTICAL_CENTER)
    ix = _reflection_indices(modulus, _HORIZONTAL_CENTER)
    split = int(iy.max()) + 2
    y, x = entry[1:split][iy], entry[split:][ix]
    name = _active_combiners(recipe.combiners)[entry[0]]
    return name, sum(len(tables) for _, tables in buckets), y[:size], x[:size], (y, x)


def split_pre_draw(recipe, size, modulus, orders, rng, split_lattice):
    if split_lattice and recipe.polynomial_family == "integer_coefficients":
        return _global_coefficient_draw(recipe, size, modulus, orders, rng)
    rows = _reflection_indices(size, _VERTICAL_CENTER)
    cols = _reflection_indices(size, _HORIZONTAL_CENTER)
    if recipe.polynomial_family == "integer_valued":
        name, count, vertical, horizontal = _residue_draw(
            modulus, recipe.combiners, orders, recipe.max_cells, rows, cols, rng
        )
    else:
        name, count, vertical, horizontal = _coefficient_draw(
            size, modulus, recipe.combiners, orders, recipe.max_cells, rows, cols, rng, recipe.tile_shape
        )
    return name, count, vertical.astype(np.int64), horizontal.astype(np.int64)

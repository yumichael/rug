"""Exact unions over polynomial-dependent dyadic pre-moduli."""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations, permutations, product
from math import comb, factorial, prod
from operator import and_, or_, xor
from random import Random

import numpy as np

from ._orders.combinatorics import pick
from .operations import clmul
from .symmetric_pre import (
    MAX_SIGNATURE_BYTES,
    SPLIT_CENTER,
    _active_combiners,
    _draw_key,
    _orbit_half_shift,
    _reflection_indices,
    _sample_from_operands,
    _tile_combiner_pool,
    symmetric_empty,
    symmetric_limit,
    symmetric_unsupported,
)
from .symmetric_shapes import _actions, _cycles, _draw_shape, _equivariant_count, _table_shape_choices

_BITWISE = {"and": and_, "or": or_, "xor": xor}
_OPERATIONS = {**_BITWISE, "add": int.__add__, "absdiff": lambda a, b: abs(a - b), "mult": int.__mul__, "clmul": clmul}


def _signature(values):
    labels = {}
    return tuple(labels.setdefault(value, len(labels)) for value in values)


def _rows_and_cols(size, center):
    if center == SPLIT_CENTER:
        return _reflection_indices(size, "0"), _reflection_indices(size, "-1/2")
    shared = _reflection_indices(size, center)
    return shared, shared


def _select_catalogue(catalogue, orders, rng):
    if not catalogue:
        raise symmetric_empty("No selected combiner yields the requested tile shape and axis periods.")
    return pick(rng, [(entry, factorial(max(key)) if orders else 1) for key, entry in catalogue.items()])


def _raw_tests(sy, sx):
    r, c = len(sy), len(sx)
    y = tuple(sy[i] * c + j for i, j in product(range(r), range(c)))
    x = tuple(i * c + sx[j] for i, j in product(range(r), range(c)))
    diagonal = tuple(sy[i] * c + sx[j] for i, j in product(range(r), range(c)))
    return y, x, diagonal


def _moves(word, permutation):
    return any(word[i] != word[j] for i, j in enumerate(permutation))


def _correct_shape(word, diagonal, tile_shape):
    return tile_shape == "any" or _moves(word, diagonal) == (tile_shape == "square")


def _two_orbit_draw(combiners, extra, tile_shape, orders, rng):
    catalogue = {}
    for name in combiners:
        op = _OPERATIONS[name]
        for a, b in product(range(4), repeat=2):
            if a == b:
                continue
            base = (a ^ b) & -(a ^ b)
            base *= 2
            if max(a, b) >= base << extra:
                continue
            raw = op(a, a), op(a, b), op(b, a), op(b, b)
            if _correct_shape(raw, (3, 2, 1, 0), tile_shape):
                catalogue.setdefault(_signature(raw), (name, base, (a, b), (a, b)))
    return *_select_catalogue(catalogue, orders, rng), len(catalogue)


def _bit_planes(name, r, c, split):
    op = _BITWISE[name]
    words = tuple(product((0, 1), repeat=r))
    pairs = product(words, product((0, 1), repeat=c)) if split else ((word, word) for word in words)
    planes = {}
    for y, x in pairs:
        key = _signature(op(a, b) for a, b in product(y, x))
        if any(key):
            planes.setdefault(key, (y, x))
    return planes


def _attach_bits(y, x, plane, bit):
    py, px = plane
    return tuple(a | (b << bit) for a, b in zip(y, py, strict=True)), tuple(
        a | (b << bit) for a, b in zip(x, px, strict=True)
    )


@lru_cache(maxsize=8)
def _bitwise_catalogue(sy, sx, split, combiners, extra, tile_shape, max_cells):
    r, c = len(sy), len(sx)
    width = r * c
    work = len(combiners) * width * (1 << (r + c if split else r))
    limit = min(max_cells, 8_000_000)
    if work > limit:
        raise symmetric_limit("The exact bit-plane union exceeds the work limit.")
    dy, dx, diagonal = _raw_tests(sy, sx)
    constant = (0,) * width
    catalogue = {}
    for name in combiners:
        planes = _bit_planes(name, r, c, split)
        low = {constant: (0, (0,) * r, (0,) * c)}
        high = {}
        frontier = [constant]
        while frontier:
            old, frontier = frontier, []
            work += len(old) * len(planes) * width
            if work > limit:
                raise symmetric_limit("The exact bit-plane union exceeds the work limit.")
            for key in old:
                bits, y, x = low[key]
                for plane, codes in planes.items():
                    refined = _signature(zip(key, plane, strict=True))
                    if refined in low or refined in high:
                        continue
                    yn, xn = _attach_bits(y, x, codes, bits)
                    if _moves(refined, dy) and _moves(refined, dx):
                        high[refined] = (1 << (bits + 1), yn, xn)
                    else:
                        low[refined] = (bits + 1, yn, xn)
                        frontier.append(refined)
        frontier = list(high)
        for step in range(extra):
            old, frontier = frontier, []
            work += len(old) * len(planes) * width
            if work > limit:
                raise symmetric_limit("The exact bit-plane union exceeds the work limit.")
            for key in old:
                base, y, x = high[key]
                for plane, codes in planes.items():
                    refined = _signature(zip(key, plane, strict=True))
                    if refined not in high:
                        yn, xn = _attach_bits(y, x, codes, base.bit_length() + step - 1)
                        high[refined] = (base, yn, xn)
                        frontier.append(refined)
            if not frontier:
                break
        for key, (base, y, x) in high.items():
            if _correct_shape(key, diagonal, tile_shape):
                catalogue.setdefault(key, (name, base, y, x))
        if len(catalogue) * (width + r + c) * 16 > MAX_SIGNATURE_BYTES:
            raise symmetric_limit("The exact bit-plane union exceeds the partition budget.")
    return catalogue


def _basis(vectors):
    rows = {}
    for v in vectors:
        while v:
            pivot = v.bit_length() - 1
            if pivot not in rows:
                rows[pivot] = v
                break
            v ^= rows[pivot]
    return tuple(rows[p] for p in sorted(rows, reverse=True))


def _reduce(value, basis):
    for row in basis:
        if value & (1 << (row.bit_length() - 1)):
            value ^= row
    return value


def _subspaces(bits, start=0, basis=(), span=(0,), pivots=0):
    """Enumerate row-reduced bases with distinct highest pivots."""
    yield basis, span
    for pivot in range(start, bits):
        available = ((1 << pivot) - 1) ^ pivots
        low = available
        while True:
            row = (1 << pivot) | low
            yield from _subspaces(
                bits, pivot + 1, (row, *basis), span + tuple(v ^ row for v in span), pivots | (1 << pivot)
            )
            if not low:
                break
            low = (low - 1) & available


def _linear_codes(sy, sx):
    a = (0, *(1 << j for j in range(len(sy) - 1)))
    if sy is sx:
        return a, a
    return a, (0, *(1 << j for j in range(len(sy) - 1, len(sy) + len(sx) - 2)))


def _packed_quotient(value, basis, free):
    reduced = _reduce(value, basis)
    return sum(((reduced >> i) & 1) << j for j, i in enumerate(free))


def _xor_minimum_codes(formal_y, formal_x, sy, sx, kernel, n):
    free = tuple(i for i in range(n) if all(row.bit_length() - 1 != i for row in kernel))
    quotient = [_packed_quotient(v, kernel, free) for v in (*formal_y, *formal_x)]
    y, x = quotient[: len(sy)], quotient[len(sy) :]
    hy = _basis(y[i] ^ y[j] for i, j in enumerate(sy))
    hx = _basis(x[i] ^ x[j] for i, j in enumerate(sx))
    short, other = (hy, hx) if len(hy) <= len(hx) else (hx, hy)
    # If both axes live in the chosen subspace, select a first direction from
    # the other axis so that the first exposed bit triggers both periods.
    high = short
    if all(_reduce(v, short) == 0 for v in other):
        high = (other[0],)
        for v in short:
            if _reduce(v, _basis(high)):
                high += (v,)
    low = ()
    for i in range(len(free)):
        v = 1 << i
        if _reduce(v, _basis((*high, *low))):
            low += (v,)
    coordinates = {0: 0}
    for i, vector in enumerate((*low, *high)):
        coordinates.update({v ^ vector: code | (1 << i) for v, code in coordinates.items()})
    return 1 << (len(low) + 1), tuple(coordinates[v] for v in y), tuple(coordinates[v] for v in x)


@lru_cache(maxsize=8)
def _xor_choices(sy, sx, split, extra, tile_shape, max_cells):
    a, b = _linear_codes(sy, sx if split else sy)
    n = max(*a, *b).bit_length()
    if n > 7:
        raise symmetric_limit("The exact XOR kernel enumeration exceeds seven independent directions.")
    pair_codes = {x ^ y for x, y in product(a, b)}
    differences = {x ^ y for x, y in product(pair_codes, repeat=2)}
    hy = _basis(a[i] ^ a[j] for i, j in enumerate(sy))
    hx = _basis(b[i] ^ b[j] for i, j in enumerate(sx))
    work = 0
    choices = defaultdict(list)
    for kernel, span in _subspaces(n):
        work += len(span) + len(pair_codes)
        if work > max_cells:
            raise symmetric_limit("The exact XOR kernel enumeration exceeds the work limit.")
        ry = {_reduce(v, kernel) for v in hy}
        rx = {_reduce(v, kernel) for v in hx}
        if not any(ry) or not any(rx) or min(len(_basis(ry)), len(_basis(rx))) > extra + 1:
            continue
        if len(_basis(v for v in span if v in differences)) < len(kernel):
            continue
        if tile_shape != "any":
            shifts = {_reduce(a[i] ^ a[j], kernel) for i, j in enumerate(sy)}
            shifts.update(_reduce(b[i] ^ b[j], kernel) for i, j in enumerate(sx))
            if (len(shifts) == 1) != (tile_shape == "diamond"):
                continue
        groups = len({_reduce(v, kernel) for v in pair_codes})
        choices[groups].append(kernel)
    return a, b, n, tuple(choices.items())


@lru_cache(maxsize=8)
def _xor_diamond_choices(pair_count, max_cells):
    n = pair_count - 1
    if n > 7:
        raise symmetric_limit("The exact diamond XOR kernel enumeration exceeds seven independent pair directions.")
    a = (0, *(1 << j for j in range(n)))
    pairs = {x ^ y for x, y in product(a, repeat=2)}
    choices = defaultdict(list)
    work = 0
    for kernel, span in _subspaces(n):
        work += len(span) + len(pairs)
        if work > max_cells:
            raise symmetric_limit("The exact diamond XOR kernel enumeration exceeds the work limit.")
        if len(_basis(v for v in span if v.bit_count() <= 4)) == len(kernel):
            groups = 2 * len({_reduce(v, kernel) for v in pairs})
            choices[groups].append(kernel)
    return a, n, tuple(choices.items())


def _xor_diamond_population(shift, max_cells, orders):
    source_pairs = [(i, j) for i, j in enumerate(shift) if i < j]
    formal, n, buckets = _xor_diamond_choices(len(source_pairs), max_cells)
    weighted = [(groups, kernels, sum(1 << len(kernel) for kernel in kernels)) for groups, kernels in buckets]
    total = sum(count for _, _, count in weighted)
    mass = sum(count * (factorial(groups - 1) if orders else 1) for groups, _, count in weighted)
    return total, mass, (source_pairs, formal, n, weighted)


def _sample_xor_diamond(data, orders, rng):
    source_pairs, formal, n, weighted = data
    kernels = pick(
        rng, [(kernels, count * (factorial(groups - 1) if orders else 1)) for groups, kernels, count in weighted]
    )
    kernel = pick(rng, [(kernel, 1 << len(kernel)) for kernel in kernels])
    full = tuple((row << 1) | rng.getrandbits(1) for row in kernel)
    free = tuple(i for i in range(1, n + 1) if all(row.bit_length() - 1 != i for row in full))
    delta = 1 << len(free)
    word = [0] * (2 * len(source_pairs))
    for v, (i, j) in zip(formal, source_pairs, strict=True):
        reduced = _reduce(v << 1, full)
        word[i] = _packed_quotient(reduced, (), free) | ((reduced & 1) * delta)
        word[j] = word[i] ^ delta
    return "xor", 2 * delta, tuple(word), tuple(word)


def _is_shared_xor(raw, size):
    formal = (0, *(1 << k for k in range(size - 1)))
    first, equations = {}, []
    for value, (a, b) in zip(raw, product(formal, repeat=2), strict=True):
        code = a ^ b
        equations.append(code ^ first.setdefault(value, code))
    kernel = _basis(equations)
    return len({_reduce(code, kernel) for code in first.values()}) == len(first)


def _distance_code_count(width, limit, step, divisor):
    pairs = width // 2
    return comb(limit // step, pairs) - comb(limit // divisor, pairs)


def _distance_code_sets(width, limit, step, divisor):
    for magnitudes in combinations(range(step, limit + 1, step), width // 2):
        if any(j % divisor for j in magnitudes):
            codes = tuple(limit + sign * j for j in magnitudes for sign in (-1, 1))
            yield (*codes, limit) if width % 2 else codes


def _distance_codes(width, limit, step, divisor):
    for codes in _distance_code_sets(width, limit, step, divisor):
        yield from permutations(codes)


def _distance_orbit(raw, width, budget):
    """Canonicalize a shared distance table up to vertex permutations."""
    sizes = Counter(raw)
    vertex_classes = defaultdict(list)
    for i in range(width):
        signature = tuple(sorted(sizes[d] for d in raw[i * width : (i + 1) * width]))
        vertex_classes[signature].append(i)
    order = [vertex_classes[signature] for signature in sorted(vertex_classes)]
    work = width**2 * prod(factorial(len(group)) for group in order)
    if work > budget:
        raise symmetric_limit("Canonicalizing the diamond distance tables exceeds the work limit.")
    canonical, automorphisms = (), 0
    for blocks in product(*(permutations(group) for group in order)):
        indices = tuple(i for block in blocks for i in block)
        key = _signature(raw[i * width + j] for i, j in product(indices, repeat=2))
        if not canonical or key < canonical:
            canonical, automorphisms = key, 1
        elif key == canonical:
            automorphisms += 1
    return canonical, automorphisms, work


def _shared_distance_choices(size, center, extra, exclude_xor, max_cells):
    positions = _reflection_indices(size, center)
    shift = tuple(map(int, _orbit_half_shift(positions)))
    source_fixed, source_pairs = _cycles(shift)
    magnitude = (1 << (extra + 1)) - 1
    budget = min(max_cells, 8_000_000)
    choices, seen = [], set()
    total = 0
    for width in range(2, min(len(shift), 2 * magnitude + 1) + 1):
        if len(source_fixed) > 0 and width % 2 == 0:
            continue
        count = _distance_code_count(width, magnitude, 1, 2)
        if count * width**2 > budget:
            raise symmetric_limit("The exact diamond distance catalogue exceeds the reduced-table work limit.")
        for codes in _distance_code_sets(width, magnitude, 1, 2):
            raw = tuple(abs(a - b) for a, b in product(codes, repeat=2))
            if exclude_xor and _is_shared_xor(raw, width):
                budget -= width**2
                continue
            key, automorphisms, work = _distance_orbit(raw, width, budget)
            budget -= work
            if key in seen:
                continue
            seen.add(key)
            action = next(_actions("absdiff", codes, codes))
            target_fixed, target_pairs = _cycles(action[0])
            equivariant = _equivariant_count(len(source_fixed), len(source_pairs), len(target_fixed), len(target_pairs))
            if equivariant:
                assert equivariant % automorphisms == 0
                mass = equivariant // automorphisms
                choices.append((("absdiff", max(key) + 1, (width,), codes, codes, ((action, equivariant),)), mass))
                total += mass
    return (4, ((positions,), (shift,), choices, total)) if total else None


@lru_cache(maxsize=8)
def _distance_choices(size, center, extra, exclude_xor, max_cells):
    if extra > 3:
        raise symmetric_limit("The exact diamond distance catalogue exceeds the supported precision budget.")
    if center != SPLIT_CENTER:
        return _shared_distance_choices(size, center, extra, exclude_xor, max_cells)
    rows, cols = _rows_and_cols(size, center)
    max_rows, max_cols = int(rows.max()) + 1, int(cols.max()) + 1
    # On a split pair retain f, 1-f, and integer-part equality on the faster
    # axis by allocating a distinct dyadic fraction in (0, 1/2) to each class.
    grid = 1 << (2 * (max(max_rows, max_cols) // 2)).bit_length()
    limit = (grid << (extra + 1)) - 1
    divisor = 2 * grid
    steps = ((grid, 1), (1, grid))
    shapes = product(range(2, max_rows + 1), range(2, max_cols + 1))
    work = 0
    jobs = []
    for r, c in shapes:
        for y_step, x_step in steps:
            ny = _distance_code_count(r, limit, y_step, divisor)
            nx = _distance_code_count(c, limit, x_step, divisor)
            if ny and nx:
                work += r * c * ny * nx * factorial(r) * factorial(c)
                if work > min(max_cells, 3_000_000):
                    raise symmetric_limit("The exact diamond distance catalogue exceeds the reduced-table work limit.")
                jobs.append((r, c, y_step, x_step))
    witnesses_by_shape = defaultdict(dict)
    for r, c, y_step, x_step in jobs:
        witnesses = witnesses_by_shape[r, c]
        for y in _distance_codes(r, limit, y_step, divisor):
            for x in _distance_codes(c, limit, x_step, divisor):
                key = _signature(abs(a - b) for a, b in product(y, x))
                witnesses.setdefault(key, (0, *y, *x))
    tables = []
    dtype = np.min_scalar_type(2 * limit)
    for (r, c), witnesses in witnesses_by_shape.items():
        by_groups = defaultdict(list)
        for key, entry in witnesses.items():
            by_groups[max(key) + 1].append(entry)
        tables.append((r, c, tuple((g, np.asarray(entries, dtype=dtype)) for g, entries in by_groups.items())))
    base = 4 * grid
    return base, _table_shape_choices(size, center, base << extra, ("absdiff",), max_cells, "diamond", tables)


def _diamond_draw(recipe, size, sy, combiners, orders, rng):
    choices = []
    total = 0
    xor_selected = "xor" in combiners
    if xor_selected:
        count, mass, data = _xor_diamond_population(sy, recipe.max_cells, orders)
        choices.append((("xor", data), mass))
        total += count
    if "absdiff" in combiners:
        distance = _distance_choices(size, recipe.center, recipe.extra_pre_bits, xor_selected, recipe.max_cells)
        if distance is not None:
            _, (_, _, tables, count) = distance
            # The labeled-word weights have a shared denominator for dividing out block labels.
            denominator = sum(weight for _, weight in tables) // count
            mass = sum(weight * (factorial(item[1] - 1) if orders else 1) for item, weight in tables) // denominator
            choices.append((("absdiff", distance), mass))
            total += count
    if not total:
        raise symmetric_empty("No selected combiner yields a diamond with the requested axis periods.")
    name, data = pick(rng, choices)
    if name == "xor":
        return *_sample_xor_diamond(data, orders, rng), total
    base, distance = data
    _, _, y, x = _draw_shape(distance, "diamond", orders, rng)
    return "absdiff", base, y, x, total


def _dependent_witness(recipe, size, base, word):
    # Clearing denominators shifts every precision by the same amount.
    lift = 0
    if recipe.polynomial_family == "integer_coefficients":
        final_bits = base.bit_length() - 1 + recipe.extra_pre_bits
        degree = size * (final_bits + 1) - 1
        lift = 1 + degree - degree.bit_count()
    values = [int(v) << lift for v in word]
    return base << lift, np.asarray(
        values, dtype=object if lift or base << recipe.extra_pre_bits > 1 << 32 else np.int64
    )


def dependent_draw(recipe, size):
    rows, cols = _rows_and_cols(size, recipe.center)
    sy = tuple(map(int, _orbit_half_shift(rows)))
    sx = tuple(map(int, _orbit_half_shift(cols))) if rows is not cols else sy
    combiners, _ = _tile_combiner_pool(recipe, size, None)
    orders = recipe.strategy.startswith("order_")
    draw_key = f"{_draw_key(recipe, size, 0)}:{recipe.extra_pre_bits}:{recipe.tile_shape}"
    rng = Random(f"symmetric-dependent:{draw_key}:{orders}")
    if rows is cols and len(sy) == 2:
        name, base, y, x, count = _two_orbit_draw(combiners, recipe.extra_pre_bits, recipe.tile_shape, orders, rng)
        y, x = np.asarray(y)[rows], np.asarray(x)[cols]
    elif recipe.tile_shape == "diamond":
        name, base, y, x, count = _diamond_draw(recipe, size, sy, combiners, orders, rng)
        if name == "xor":
            y, x = np.asarray(y)[rows], np.asarray(x)[cols]
    elif combiners == ("xor",):
        a, b, n, buckets = _xor_choices(
            sy, sx, rows is not cols, recipe.extra_pre_bits, recipe.tile_shape, recipe.max_cells
        )
        count = sum(len(kernels) for _, kernels in buckets)
        if not count:
            raise symmetric_empty("XOR cannot yield the requested shape and axis periods.")
        kernels = pick(rng, [(ks, len(ks) * (factorial(g - 1) if orders else 1)) for g, ks in buckets])
        kernel = rng.choice(kernels)
        base, y, x = _xor_minimum_codes(a, b, sy, sx, kernel, n)
        name, y, x = "xor", np.asarray(y)[rows], np.asarray(x)[cols]
    elif _BITWISE.keys() >= set(combiners):
        catalogue = _bitwise_catalogue(
            sy,
            sx,
            rows is not cols,
            _active_combiners(combiners),
            recipe.extra_pre_bits,
            recipe.tile_shape,
            recipe.max_cells,
        )
        name, base, y, x = _select_catalogue(catalogue, orders, rng)
        count = len(catalogue)
        y, x = np.asarray(y, dtype=object)[rows], np.asarray(x, dtype=object)[cols]
    else:
        raise symmetric_unsupported(
            "The complete polynomial-dependent union is unavailable for this shape and combiner pool."
        )
    lifted_base, y = _dependent_witness(recipe, size, base, y)
    _, x = _dependent_witness(recipe, size, base, x) if rows is not cols else (lifted_base, y)
    return _sample_from_operands(
        recipe, size, lifted_base << recipe.extra_pre_bits, lifted_base, draw_key, name, count, y, x
    )

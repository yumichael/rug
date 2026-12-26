"""Exact unions over polynomial-dependent dyadic pre-moduli."""

from bisect import bisect_right
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations, permutations, product
from math import comb, factorial, gcd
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
    limit = min(max_cells, 32_000_000)
    if work > limit:
        raise symmetric_limit("The exact bit-plane union exceeds the work limit.")
    dy, dx, diagonal = _raw_tests(sy, sx)
    constant = (0,) * width
    catalogue = {}
    for name in combiners:
        planes = _bit_planes(name, r, c, split)
        low_planes = planes if split else {k: v for k, v in planes.items() if not _moves(k, dy)}
        high_planes = None if split else {k: v for k, v in planes.items() if _moves(k, dy)}
        low = {constant: (0, (0,) * r, (0,) * c)}
        high = {}
        frontier = [constant]
        while frontier:
            old, frontier = frontier, []
            work += len(old) * len(low_planes) * width
            if work > limit:
                raise symmetric_limit("The exact bit-plane union exceeds the work limit.")
            for key in old:
                bits, y, x = low[key]
                for plane, codes in low_planes.items():
                    refined = _signature(zip(key, plane, strict=True))
                    if refined in low or refined in high:
                        continue
                    yn, xn = _attach_bits(y, x, codes, bits)
                    if split and _moves(refined, dy) and _moves(refined, dx):
                        high[refined] = (1 << (bits + 1), yn, xn)
                    else:
                        low[refined] = (bits + 1, yn, xn)
                        frontier.append(refined)
        if high_planes is not None:
            work += len(low) * len(high_planes) * width
            if work > limit:
                raise symmetric_limit("The exact bit-plane union exceeds the work limit.")
            for key, (bits, y, x) in low.items():
                for plane, codes in high_planes.items():
                    refined = _signature(zip(key, plane, strict=True))
                    if refined not in high:
                        yn, xn = _attach_bits(y, x, codes, bits)
                        high[refined] = (1 << (bits + 1), yn, xn)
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
    seen = {}
    for kernel, span in _subspaces(n):
        work += len(span) + len(pair_codes)
        if work > max_cells:
            raise symmetric_limit("The exact XOR kernel enumeration exceeds the work limit.")
        ry = {_reduce(v, kernel) for v in hy}
        rx = {_reduce(v, kernel) for v in hx}
        if not any(ry) or not any(rx) or min(len(_basis(ry)), len(_basis(rx))) > extra + 1:
            continue
        u_obs = _basis(v for v in span if v in differences)
        if u_obs in seen:
            continue
        if tile_shape != "any":
            shifts = {_reduce(a[i] ^ a[j], kernel) for i, j in enumerate(sy)}
            shifts.update(_reduce(b[i] ^ b[j], kernel) for i, j in enumerate(sx))
            if (len(shifts) == 1) != (tile_shape == "diamond"):
                continue
        seen[u_obs] = (len({_reduce(v, kernel) for v in pair_codes}), kernel)
    choices = defaultdict(list)
    for groups, kernel in seen.values():
        choices[groups].append(kernel)
    return a, b, n, tuple(choices.items())


@lru_cache(maxsize=8)
def _xor_diamond_choices(pair_count, max_cells):
    n = pair_count - 1
    if n > 7:
        raise symmetric_limit("The exact diamond XOR kernel enumeration exceeds seven independent pair directions.")
    a = (0, *(1 << j for j in range(n)))
    pairs = {x ^ y for x, y in product(a, repeat=2)}
    best_super = {}
    work = 0
    for kernel, span in _subspaces(n):
        work += len(span) + len(pairs)
        if work > max_cells:
            raise symmetric_limit("The exact diamond XOR kernel enumeration exceeds the work limit.")
        u_obs = _basis(v for v in span if v.bit_count() <= 4)
        prev = best_super.get(u_obs)
        if prev is None or len(kernel) > len(prev):
            best_super[u_obs] = kernel
    choices = defaultdict(list)
    for u_obs, u_super in best_super.items():
        groups = 2 * len({_reduce(v, u_obs) for v in pairs})
        choices[groups].append((u_obs, u_super))
    return a, n, tuple(choices.items())


@lru_cache(maxsize=8)
def _xor_zero_h_choices(sy, extra, max_cells):
    """Exact H-decomposition for shared center-0 XOR kernels with up to 4 pairs (N <= 16)."""
    source_fixed, source_pairs = _cycles(sy)
    t = len(source_pairs)
    if len(source_fixed) != 1 or t > 4:
        raise symmetric_limit("The exact XOR kernel enumeration exceeds four independent pair directions.")
    h_mask = (1 << t) - 1
    formal = [0] * len(sy)
    for k, (i, j) in enumerate(source_pairs):
        formal[i] = 1 << (t + k)
        formal[j] = (1 << (t + k)) | (1 << k)
    formal_t = tuple(formal)
    pair_codes = tuple(sorted({x ^ y for x in formal_t for y in formal_t}))
    seen = {}
    work = 0
    for uh_basis, uh_span in _subspaces(t):
        d = t - len(uh_basis)
        if not 1 <= d <= extra + 1:
            continue
        uh_pivs = {row.bit_length() - 1 for row in uh_basis}
        h_free = tuple(i for i in range(t) if i not in uh_pivs)
        hf_vecs = [0]
        for bit in h_free:
            hf_vecs += [v | (1 << bit) for v in hf_vecs]
        for w_basis, _ in _subspaces(t):
            w_dim = len(w_basis)
            w_shifted = tuple(row << t for row in w_basis)

            def lift(idx, cur_basis, cur_span, dim=w_dim, shifted=w_shifted, hvs=hf_vecs):
                nonlocal work
                if idx == dim:
                    work += len(cur_span) + len(pair_codes)
                    if work > max_cells:
                        raise symmetric_limit("The exact XOR kernel enumeration exceeds the work limit.")
                    u_obs = _basis(
                        v for v in cur_span if (v >> t).bit_count() + 2 * ((v & h_mask) & ~(v >> t)).bit_count() <= 4
                    )
                    if u_obs not in seen:
                        groups = len({_reduce(v, cur_basis) for v in pair_codes})
                        seen[u_obs] = (groups, cur_basis)
                    return
                base_row = shifted[idx]
                for hv in hvs:
                    row = base_row | hv
                    lift(idx + 1, (row, *cur_basis), cur_span + tuple(v ^ row for v in cur_span), dim, shifted, hvs)

            lift(0, uh_basis, uh_span)
    choices = defaultdict(list)
    for groups, kernel in seen.values():
        choices[groups].append(kernel)
    return formal_t, 2 * t, tuple(choices.items())


@lru_cache(maxsize=8)
def _xor_extra0_half_choices(pair_count, tile_shape, max_cells):
    """Exact V / U_H quotient enumeration for half-centered polynomial-minimum XOR at extra=0."""
    n = pair_count - 1
    if n > 7:
        raise symmetric_limit("The exact XOR kernel enumeration exceeds seven independent pair directions.")
    valid_w = []
    work = 0
    for wb, wspan in _subspaces(n):
        work += len(wspan)
        if work > max_cells:
            raise symmetric_limit("The exact XOR kernel enumeration exceeds the work limit.")
        if len(_basis(x for x in wspan if ((x << 1) | (x.bit_count() & 1)).bit_count() <= 4)) == len(wb):
            valid_w.append((wb, wspan))
    a_vecs = [0 if i == 0 else (1 << (i - 1)) for i in range(pair_count)]
    by_groups = defaultdict(list)
    for w in range(1, pair_count + 1):
        is_dia = w == pair_count
        if (tile_shape == "diamond" and not is_dia) or (tile_shape == "square" and is_dia):
            continue
        c_mask = (1 << w) - 1
        mult = comb(pair_count, w)
        both_pairs = sorted(
            {a_vecs[i] ^ a_vecs[j] for i in range(pair_count) for j in range(i, pair_count) if i < w or j < w}
        )
        inact_pairs = [a_vecs[i] ^ a_vecs[j] for i in range(w, pair_count) for j in range(i + 1, pair_count)]
        if is_dia:
            for wb, _ in valid_w:
                g = 2 * len({_reduce(x, wb) for x in both_pairs})
                by_groups[g].append(((w, wb, (), 0), mult * (1 << len(wb))))
            continue
        for wb, wspan in valid_w:
            work += len(both_pairs) + len(wspan)
            if work > max_cells:
                raise symmetric_limit("The exact XOR kernel enumeration exceeds the work limit.")
            k = len(wb)
            good_x = []
            zero_x = []
            for x in wspan:
                if not x:
                    continue
                fx = (x << 1) | (x.bit_count() & 1)
                wt = fx.bit_count()
                if wt == 2 or (wt == 4 and (fx & c_mask) != 0):
                    good_x.append(x)
                elif wt == 4:
                    zero_x.append(x)
            good_basis = _basis(good_x)
            all_good = len(good_basis) == k
            a_both = {_reduce(x, wb) for x in both_pairs}
            by_coset = defaultdict(list)
            for v in inact_pairs:
                r = _reduce(v, wb)
                if r not in a_both:
                    by_coset[r].append(v)
            conn_lists = []
            fixed_zero_cosets = 0
            for vecs in by_coset.values():
                v0 = vecs[0]
                diffs = _basis(v ^ v0 for v in vecs[1:])
                if diffs:
                    conn_lists.append(diffs)
                else:
                    fixed_zero_cosets += 1
            base_g = 2 * len(a_both) + fixed_zero_cosets
            if all_good and not conn_lists:
                by_groups[base_g].append(((w, wb, (), 0), mult * (1 << k)))
                continue
            rel_vecs = list(zero_x) if not all_good else []
            for diffs in conn_lists:
                rel_vecs.extend(diffs)
            z_basis = _basis(rel_vecs)
            z_dim = len(z_basis)
            free_mult = mult * (1 << (k - z_dim))
            z_pivs = [row.bit_length() - 1 for row in z_basis]

            def to_z_mask(v, zb=z_basis, zp=z_pivs):
                mask = 0
                for idx_z, (row, piv) in enumerate(zip(zb, zp, strict=True)):
                    if (v >> piv) & 1:
                        v ^= row
                        mask |= 1 << idx_z
                return mask

            conn_masks = [tuple(to_z_mask(v) for v in diffs) for diffs in conn_lists]
            zero_items = () if all_good else tuple((x, to_z_mask(x)) for x in zero_x)
            for z_lam in range(1 << z_dim):
                if not all_good:
                    kept = list(good_basis)
                    for x, zm in zero_items:
                        if ((z_lam & zm).bit_count() & 1) == 0:
                            kept.append(x)
                    if len(_basis(kept)) < k:
                        continue
                extra_g = sum(2 if any((z_lam & dm).bit_count() & 1 for dm in dmasks) else 1 for dmasks in conn_masks)
                by_groups[base_g + extra_g].append(((w, wb, z_basis, z_lam), free_mult))
    packed = []
    total = 0
    for g, items in sorted(by_groups.items()):
        entries = tuple(it for it, _ in items)
        cumulative = np.cumsum([wt for _, wt in items], dtype=object)
        total += int(cumulative[-1])
        packed.append((g, entries, cumulative))
    return n, tuple(packed), total


def _sample_xor_extra0_half(sy, tile_shape, orders, max_cells, rng):
    source_pairs = [(i, j) for i, j in enumerate(sy) if i < j]
    t = len(source_pairs)
    n, buckets, total = _xor_extra0_half_choices(t, tile_shape, max_cells)
    if not total:
        raise symmetric_empty("XOR cannot yield the requested shape and axis periods.")
    entries, cumulative = pick(
        rng, [((ent, cum), int(cum[-1]) * (factorial(g - 1) if orders else 1)) for g, ent, cum in buckets]
    )
    w, wb, z_basis, z_lam = entries[bisect_right(cumulative, rng.randrange(int(cumulative[-1])))]
    # Extend z_lam on z_basis uniformly to all of W = span(wb).
    cur_rows = list(z_basis)
    cur_basis = _basis(cur_rows)
    bits_list = [(z_lam >> i) & 1 for i in range(len(z_basis))]
    for row in wb:
        if _reduce(row, cur_basis):
            cur_rows.append(row)
            cur_basis = _basis(cur_rows)
            bits_list.append(rng.getrandbits(1))
    full_b = _basis(((row << 1) | bit) for row, bit in zip(cur_rows, bits_list, strict=True))
    free = tuple(i for i in range(1, n + 1) if all(row.bit_length() - 1 != i for row in full_b))
    delta = 1 << len(free)
    active = sorted(rng.sample(range(t), w))
    active_set = set(active)
    order = active + [i for i in range(t) if i not in active_set]
    word = [0] * (2 * t)
    for pos, pair_idx in enumerate(order):
        v = 0 if pos == 0 else (1 << (pos - 1))
        reduced = _reduce(v << 1, full_b)
        code = _packed_quotient(reduced, (), free) | ((reduced & 1) * delta)
        i, j = source_pairs[pair_idx]
        word[i] = code
        word[j] = code ^ delta if pos < w else code
    return 2 * delta, tuple(word), total


@lru_cache(maxsize=8)
def _xor_fixed_choices(sy, max_bits, tile_shape, max_cells):
    """Exact fixed-K canonical XOR kernels for shared centers (dim <= 7)."""
    a = (0, *(1 << j for j in range(len(sy) - 1)))
    n = len(sy) - 1
    if n > 7:
        raise symmetric_limit("The exact fixed-K XOR kernel enumeration exceeds seven independent directions.")
    pair_codes = {x ^ y for x, y in product(a, repeat=2)}
    differences = {x ^ y for x, y in product(pair_codes, repeat=2)}
    hy = _basis(a[i] ^ a[j] for i, j in enumerate(sy))
    work = 0
    seen = {}
    for kernel, span in _subspaces(n):
        work += len(span) + len(pair_codes)
        if work > max_cells:
            raise symmetric_limit("The exact fixed-K XOR kernel enumeration exceeds the work limit.")
        if n - len(kernel) > max_bits:
            continue
        if not any(_reduce(v, kernel) for v in hy):
            continue
        u_obs = _basis(v for v in span if v in differences)
        if u_obs in seen:
            continue
        if tile_shape != "any":
            shifts = {_reduce(a[i] ^ a[j], kernel) for i, j in enumerate(sy)}
            if (len(shifts) == 1) != (tile_shape == "diamond"):
                continue
        seen[u_obs] = (len({_reduce(v, kernel) for v in pair_codes}), kernel)
    choices = defaultdict(list)
    for groups, kernel in seen.values():
        choices[groups].append(kernel)
    return a, n, tuple(choices.items())


@lru_cache(maxsize=8)
def _xor_zero_fixed_choices(sy, max_bits, max_cells):
    """Exact H-decomposition for fixed-K center-0 XOR kernels with up to 4 pairs (N <= 16)."""
    source_fixed, source_pairs = _cycles(sy)
    t = len(source_pairs)
    if len(source_fixed) != 1 or t > 4:
        raise symmetric_limit("The exact fixed-K XOR kernel enumeration exceeds four independent pair directions.")
    h_mask = (1 << t) - 1
    formal = [0] * len(sy)
    for k, (i, j) in enumerate(source_pairs):
        formal[i] = 1 << (t + k)
        formal[j] = (1 << (t + k)) | (1 << k)
    formal_t = tuple(formal)
    pair_codes = tuple(sorted({x ^ y for x in formal_t for y in formal_t}))
    seen = {}
    work = 0
    for uh_basis, uh_span in _subspaces(t):
        d = t - len(uh_basis)
        if not 1 <= d <= max_bits:
            continue
        uh_pivs = {row.bit_length() - 1 for row in uh_basis}
        h_free = tuple(i for i in range(t) if i not in uh_pivs)
        hf_vecs = [0]
        for bit in h_free:
            hf_vecs += [v | (1 << bit) for v in hf_vecs]
        min_w = max(0, t + d - max_bits)
        for w_basis, _ in _subspaces(t):
            w_dim = len(w_basis)
            if w_dim < min_w:
                continue
            w_shifted = tuple(row << t for row in w_basis)

            def lift(idx, cur_basis, cur_span, dim=w_dim, shifted=w_shifted, hvs=hf_vecs):
                nonlocal work
                if idx == dim:
                    work += len(cur_span) + len(pair_codes)
                    if work > max_cells:
                        raise symmetric_limit("The exact fixed-K XOR kernel enumeration exceeds the work limit.")
                    u_obs = _basis(
                        v for v in cur_span if (v >> t).bit_count() + 2 * ((v & h_mask) & ~(v >> t)).bit_count() <= 4
                    )
                    if u_obs not in seen:
                        groups = len({_reduce(v, cur_basis) for v in pair_codes})
                        seen[u_obs] = (groups, cur_basis)
                    return
                base_row = shifted[idx]
                for hv in hvs:
                    row = base_row | hv
                    lift(idx + 1, (row, *cur_basis), cur_span + tuple(v ^ row for v in cur_span), dim, shifted, hvs)

            lift(0, uh_basis, uh_span)
    choices = defaultdict(list)
    for groups, kernel in seen.values():
        choices[groups].append(kernel)
    return formal_t, 2 * t, tuple(choices.items())


def fixed_xor_draw(size, center, modulus, tile_shape, orders, rng, max_cells):
    """Exact fixed-modulus draw for integer-valued XOR using canonical linear kernels."""
    rows = _reflection_indices(size, center)
    sy = tuple(map(int, _orbit_half_shift(rows)))
    max_bits = modulus.bit_length() - 1
    if center == "0" and len(sy) == 9 and tile_shape != "diamond":
        a, n, buckets = _xor_zero_fixed_choices(sy, max_bits, max_cells)
    else:
        a, n, buckets = _xor_fixed_choices(sy, max_bits, tile_shape, max_cells)
    count = sum(len(kernels) for _, kernels in buckets)
    if not count:
        raise symmetric_empty("XOR cannot yield the requested shape and axis periods at this precision.")
    kernels = pick(rng, [(ks, len(ks) * (factorial(g - 1) if orders else 1)) for g, ks in buckets])
    kernel = rng.choice(kernels)
    free = tuple(i for i in range(n) if all(row.bit_length() - 1 != i for row in kernel))
    word = tuple(_packed_quotient(v, kernel, free) for v in a)
    operands = np.asarray(word, dtype=np.int64)[rows]
    return "xor", count, operands, operands


def _xor_diamond_fixed_population(shift, max_bits, max_cells, orders):
    """Count fixed-K half-centered XOR diamonds realizing a superspace of codimension <= max_bits - 1."""
    source_pairs = [(i, j) for i, j in enumerate(shift) if i < j]
    formal, n, buckets = _xor_diamond_choices(len(source_pairs), max_cells)
    weighted = []
    for groups, entries in buckets:
        eligible = [(u_obs, u_super) for u_obs, u_super in entries if n - len(u_super) <= max_bits - 1]
        if eligible:
            weighted.append((groups, eligible, sum(1 << len(u_obs) for u_obs, _ in eligible)))
    total = sum(count for _, _, count in weighted)
    mass = sum(count * (factorial(groups - 1) if orders else 1) for groups, _, count in weighted)
    return total, mass, (source_pairs, formal, n, weighted)


def _xor_diamond_population(shift, max_cells, orders):
    source_pairs = [(i, j) for i, j in enumerate(shift) if i < j]
    formal, n, buckets = _xor_diamond_choices(len(source_pairs), max_cells)
    weighted = [
        (groups, [(u_obs, u_obs) for u_obs, _ in entries], sum(1 << len(u_obs) for u_obs, _ in entries))
        for groups, entries in buckets
    ]
    total = sum(count for _, _, count in weighted)
    mass = sum(count * (factorial(groups - 1) if orders else 1) for groups, _, count in weighted)
    return total, mass, (source_pairs, formal, n, weighted)


def _sample_xor_diamond(data, orders, rng):
    source_pairs, formal, n, weighted = data
    entries = pick(
        rng, [(entries, count * (factorial(groups - 1) if orders else 1)) for groups, entries, count in weighted]
    )
    u_obs, u_super = pick(rng, [(entry, 1 << len(entry[0])) for entry in entries])
    full_rows = [(row << 1) | rng.getrandbits(1) for row in u_obs]
    if len(u_super) > len(u_obs):
        cur = u_obs
        for row in u_super:
            if _reduce(row, cur):
                cur = _basis((*cur, row))
                full_rows.append(row << 1)
    full = _basis(full_rows)
    free = tuple(i for i in range(1, n + 1) if all(row.bit_length() - 1 != i for row in full))
    delta = 1 << len(free)
    word = [0] * (2 * len(source_pairs))
    for v, (i, j) in zip(formal, source_pairs, strict=True):
        reduced = _reduce(v << 1, full)
        word[i] = _packed_quotient(reduced, (), free) | ((reduced & 1) * delta)
        word[j] = word[i] ^ delta
    return "xor", 2 * delta, tuple(word), tuple(word)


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
    """Canonicalize a symmetric distance table via WL-refined pair backtracking.

    Input raw is a flattened width x width distance matrix whose indices
    (0, 1), ..., (2p-2, 2p-1) are reflection pairs and 2p (for odd width) is the midpoint.
    Returns (canonical_key, groups, automorphisms, nodes_used).
    """
    p = width // 2
    has_mid = width % 2
    sizes = Counter(raw)
    groups = len(sizes)
    max_g = 1 + p + 2 * comb(p, 2) + p * has_mid
    if groups == max_g:
        # Collision-free symmetric distance table: unique canonical class per width.
        return (-1, width), groups, factorial(p) * (1 << p), width * width

    mat = [raw[i * width : (i + 1) * width] for i in range(width)]
    sigs = [tuple(sorted(sizes[d] for d in mat[i])) for i in range(width)]
    uniq = {s: idx for idx, s in enumerate(sorted(set(sigs)))}
    col = [uniq[s] for s in sigs]
    for _ in range(2):
        nsigs = [(col[i], tuple(sorted((sizes[mat[i][j]], col[j]) for j in range(width)))) for i in range(width)]
        nuniq = {s: idx for idx, s in enumerate(sorted(set(nsigs)))}
        ncol = [nuniq[s] for s in nsigs]
        if len(nuniq) == len(uniq):
            break
        col, uniq = ncol, nuniq

    pair_classes = defaultdict(list)
    for k in range(p):
        pair_classes[col[2 * k]].append(k)
    slot_pool = [blk for c in sorted(pair_classes) for blk in (pair_classes[c],) for _ in blk]

    best = None
    best_gen = 0
    ties = 0
    nodes = 0
    used = [False] * p
    placed = [0] * width
    if has_mid:
        placed[width - 1] = 2 * p
    sig_buf = [0] * (width * (width - 1) // 2)

    def place_vertex(b, v, label_map, nxt, rel, gen):
        row = mat[v]
        offset = b * (b - 1) // 2
        if best is not None and gen != best_gen:
            rel = 0
            for idx_p in range(offset):
                if sig_buf[idx_p] != best[idx_p]:
                    if sig_buf[idx_p] > best[idx_p]:
                        return None
                    rel = -1
                    break
            gen = best_gen
        added = []
        for a in range(b):
            val = row[placed[a]]
            lbl = label_map.get(val)
            if lbl is None:
                lbl = nxt
                label_map[val] = lbl
                added.append(val)
                nxt += 1
            if rel == 0 and best is not None:
                bv = best[offset + a]
                if lbl > bv:
                    for key in added:
                        del label_map[key]
                    return None
                if lbl < bv:
                    rel = -1
            sig_buf[offset + a] = lbl
        placed[b] = v
        return nxt, rel, gen, added

    def dfs(pos, label_map, nxt, rel, gen):
        nonlocal best, best_gen, ties, nodes
        nodes += 1
        if nodes > budget:
            return
        if pos == p:
            if has_mid:
                res = place_vertex(2 * p, 2 * p, label_map, nxt, rel, gen)
                if res is None:
                    return
                _, rel, gen, added = res
                for key in added:
                    del label_map[key]
            elif best is not None and gen != best_gen:
                rel = 0
                for idx_p, val in enumerate(sig_buf):
                    if val != best[idx_p]:
                        rel = -1 if val < best[idx_p] else 1
                        break
            if best is None or rel < 0:
                best = tuple(sig_buf)
                best_gen += 1
                ties = 1
            elif rel == 0:
                ties += 1
            return
        b0 = 2 * pos
        b1 = b0 + 1
        for k in slot_pool[pos]:
            if used[k]:
                continue
            used[k] = True
            orientations = ((2 * k, 2 * k + 1),) if pos == 0 else ((2 * k, 2 * k + 1), (2 * k + 1, 2 * k))
            for u, v in orientations:
                r0 = place_vertex(b0, u, label_map, nxt, rel, gen)
                if r0 is not None:
                    nxt0, rel0, gen0, add0 = r0
                    r1 = place_vertex(b1, v, label_map, nxt0, rel0, gen0)
                    if r1 is not None:
                        nxt1, rel1, gen1, add1 = r1
                        dfs(pos + 1, label_map, nxt1, rel1, gen1)
                        for key in add1:
                            del label_map[key]
                    for key in add0:
                        del label_map[key]
            used[k] = False

    dfs(0, {}, 0, 0, 0)
    if nodes > budget or best is None:
        raise symmetric_limit("Canonicalizing the diamond distance tables exceeds the work limit.")
    return best, groups, ties * (2 if p >= 1 else 1), nodes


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
        # For width >= 3, reflection-pair distances are distinct (or midpoint distances tie),
        # so an ABSDIFF diamond table is never realizable by XOR.
        if exclude_xor and width == 2:
            continue
        count = _distance_code_count(width, magnitude, 1, 2)
        if count * width**2 > budget:
            raise symmetric_limit("The exact diamond distance catalogue exceeds the reduced-table work limit.")
        for codes in _distance_code_sets(width, magnitude, 1, 2):
            raw = tuple(abs(a - b) for a, b in product(codes, repeat=2))
            key, groups, automorphisms, work = _distance_orbit(raw, width, budget)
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
                choices.append((("absdiff", groups, (width,), codes, codes, ((action, equivariant),)), mass))
                total += mass
    return (4, ((positions,), (shift,), choices, total)) if total else None


@lru_cache(maxsize=8)
def _fixed_distance_choices(size, center, modulus, exclude_xor, max_cells):
    """Exact fixed-K ABSDIFF diamond orbit catalogue for shared centers."""
    positions = _reflection_indices(size, center)
    shift = tuple(map(int, _orbit_half_shift(positions)))
    source_fixed, source_pairs = _cycles(shift)
    has_fixed = len(source_fixed) > 0
    t = len(source_pairs)
    budget = min(max_cells, 20_000_000)
    m_even = modulus // 2 - 1
    half_k = modulus // 2
    est = sum(comb(m_even, p) * (2 * p + 1) ** 2 for p in range(1, min(t, m_even) + 1))
    if not has_fixed:
        est += sum(comb(half_k, p) * (2 * p) ** 2 for p in range(1, min(t, half_k) + 1))
    if est > budget:
        raise symmetric_limit("The exact fixed-K diamond distance catalogue exceeds the reduced-table work limit.")
    choices, seen = [], set()
    total = 0
    for p in range(1, min(t, m_even) + 1):
        for include_mid in (True,) if has_fixed else (False, True):
            width = 2 * p + int(include_mid)
            if exclude_xor and width == 2:
                continue
            for mags in combinations(range(1, m_even + 1), p):
                if gcd(*mags) > 1:
                    continue
                codes = tuple(m_even + sign * j for j in mags for sign in (-1, 1))
                if include_mid:
                    codes = (*codes, m_even)
                raw = tuple(abs(a - b) for a, b in product(codes, repeat=2))
                key, groups, automorphisms, work = _distance_orbit(raw, width, budget)
                budget -= work
                if key in seen:
                    continue
                seen.add(key)
                action = next(_actions("absdiff", codes, codes))
                equivariant = _equivariant_count(len(source_fixed), t, int(include_mid), p)
                if equivariant:
                    assert equivariant % automorphisms == 0
                    mass = equivariant // automorphisms
                    choices.append((("absdiff", groups, (width,), codes, codes, ((action, equivariant),)), mass))
                    total += mass
    if not has_fixed:
        for p in range(1, min(t, half_k) + 1):
            width = 2 * p
            if exclude_xor and width == 2:
                continue
            for odds in combinations(range(1, modulus, 2), p):
                if gcd(*odds) > 1:
                    continue
                codes = tuple(v for d in odds for v in (half_k - 1 - (d - 1) // 2, half_k + (d - 1) // 2))
                raw = tuple(abs(a - b) for a, b in product(codes, repeat=2))
                key, groups, automorphisms, work = _distance_orbit(raw, width, budget)
                budget -= work
                if key in seen:
                    continue
                seen.add(key)
                action = next(_actions("absdiff", codes, codes))
                equivariant = _equivariant_count(0, t, 0, p)
                if equivariant:
                    assert equivariant % automorphisms == 0
                    mass = equivariant // automorphisms
                    choices.append((("absdiff", groups, (width,), codes, codes, ((action, equivariant),)), mass))
                    total += mass
    return ((positions,), (shift,), choices, total) if total else None


def fixed_diamond_group_counts(size, center, modulus, combiners, max_cells):
    """Exact per-group-count diamond populations for shared centers at fixed modulus."""
    rows = _reflection_indices(size, center)
    sy = tuple(map(int, _orbit_half_shift(rows)))
    by_groups = defaultdict(int)
    xor_selected = "xor" in combiners and (center == "-1/2" or size == 2)
    if xor_selected:
        _, _, (_, _, _, weighted) = _xor_diamond_fixed_population(sy, modulus.bit_length() - 1, max_cells, False)
        for groups, _, count in weighted:
            by_groups[groups] += count
    if "absdiff" in combiners:
        distance = _fixed_distance_choices(size, center, modulus, xor_selected, max_cells)
        if distance is not None:
            for item, weight in distance[2]:
                by_groups[item[1]] += weight
    return dict(by_groups)


def fixed_diamond_draw(recipe, size, modulus, orders, rng):
    """Exact fixed-modulus draw for shared-center integer-valued diamonds."""
    rows = _reflection_indices(size, recipe.center)
    sy = tuple(map(int, _orbit_half_shift(rows)))
    combiners = recipe.combiners
    choices = []
    total = 0
    xor_selected = "xor" in combiners and (recipe.center == "-1/2" or size == 2)
    if xor_selected:
        count, mass, data = _xor_diamond_fixed_population(sy, modulus.bit_length() - 1, recipe.max_cells, orders)
        if count:
            choices.append((("xor", data), mass))
            total += count
    if "absdiff" in combiners:
        distance = _fixed_distance_choices(size, recipe.center, modulus, xor_selected, recipe.max_cells)
        if distance is not None:
            _, _, tables, count = distance
            mass = sum(weight * (factorial(item[1] - 1) if orders else 1) for item, weight in tables)
            choices.append((("absdiff", distance), mass))
            total += count
    if not total:
        raise symmetric_empty("No selected combiner yields a diamond with the requested axis periods.")
    name, data = pick(rng, choices)
    if name == "xor":
        _, _, word, _ = _sample_xor_diamond(data, orders, rng)
        operands = np.asarray(word, dtype=np.int64)[rows]
        return "xor", total, operands, operands
    _, _, y, x = _draw_shape(data, "diamond", orders, rng)
    return "absdiff", total, y, x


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
        if rows is cols and recipe.center == "-1/2" and recipe.extra_pre_bits == 0 and len(sy) > 8:
            base, word, count = _sample_xor_extra0_half(sy, recipe.tile_shape, orders, recipe.max_cells, rng)
            name, y, x = "xor", np.asarray(word)[rows], np.asarray(word)[cols]
        elif rows is cols and recipe.center == "0" and len(sy) == 9:
            a, n, buckets = _xor_zero_h_choices(sy, recipe.extra_pre_bits, recipe.max_cells)
            count = sum(len(kernels) for _, kernels in buckets)
            if not count:
                raise symmetric_empty("XOR cannot yield the requested shape and axis periods.")
            kernels = pick(rng, [(ks, len(ks) * (factorial(g - 1) if orders else 1)) for g, ks in buckets])
            kernel = rng.choice(kernels)
            base, y, x = _xor_minimum_codes(a, a, sy, sy, kernel, n)
            name, y, x = "xor", np.asarray(y)[rows], np.asarray(x)[cols]
        else:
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

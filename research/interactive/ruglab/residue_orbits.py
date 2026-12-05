"""Exact integer-valued draws from finite orbits of residue equality tables."""

from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations, permutations
from math import comb, factorial, gcd
from pathlib import Path
from sys import getsizeof

import numpy as np

from ._orders.combinatorics import pick
from .indexed import combination_table
from .odd_odd import ODD_COMBINERS
from .sampler_comparison import bounded_cache
from .symmetric_pre import (
    MAX_SIGNATURE_BYTES,
    _active_combiners,
    _reflection_indices,
    _set_partitions,
    symmetric_empty,
    symmetric_limit,
)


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


@lru_cache(maxsize=4096)
def _stirling2(n, k):
    if k < 0 or k > n:
        return 0
    if k == 0:
        return 1 if n == 0 else 0
    if k == 1 or k == n:
        return 1
    return _stirling2(n - 1, k - 1) + k * _stirling2(n - 1, k)


def _uniform_surjection(orbit_count, width, pairs, rng):
    """Draw a uniformly random exact-period surjection {0..orbit_count-1} -> {0..width-1}."""
    if orbit_count <= 64:
        while True:
            if width == orbit_count:
                labels = rng.sample(range(width), width)
            else:
                block_of = [0] * orbit_count
                j = width
                deferred = []
                for i in range(orbit_count, 0, -1):
                    if j == i:
                        for t in range(i):
                            block_of[t] = t
                        break
                    s_new = _stirling2(i - 1, j - 1)
                    s_tot = _stirling2(i, j)
                    if rng.randrange(s_tot) < s_new:
                        j -= 1
                        block_of[i - 1] = j
                    else:
                        deferred.append((i - 1, rng.randrange(j)))
                for pos, choice in deferred:
                    block_of[pos] = choice
                perm = list(range(width))
                rng.shuffle(perm)
                labels = [perm[b] for b in block_of]
            if any(labels[a] != labels[b] for a, b in pairs):
                return labels
    while True:
        labels = [rng.randrange(width) for _ in range(orbit_count)]
        if len(set(labels)) == width and any(labels[a] != labels[b] for a, b in pairs):
            return labels


def _wl_canon_and_aut(tbl_py, subset, k):
    """Twin-collapsed WL-refined S_k canonicalization and automorphism count."""
    seen_v = {}
    lbl = [[0] * k for _ in range(k)]
    counts = []
    for i in range(k):
        si = tbl_py[subset[i]]
        row_i = lbl[i]
        v = si[subset[i]]
        c = seen_v.get(v)
        if c is None:
            c = len(counts)
            seen_v[v] = c
            counts.append(1)
        else:
            counts[c] += 1
        row_i[i] = c
        for j in range(i + 1, k):
            v = si[subset[j]]
            c = seen_v.get(v)
            if c is None:
                c = len(counts)
                seen_v[v] = c
                counts.append(2)
            else:
                counts[c] += 2
            row_i[j] = c
            lbl[j][i] = c
    g = len(counts)

    zero_lbl = -1
    for i in range(k):
        row = lbl[i]
        c0 = row[0]
        if counts[c0] == 2 * k - 1 and all(c == c0 for c in row):
            zero_lbl = c0
            break

    twins = []
    for i in range(k):
        row = lbl[i]
        if counts[row[i]] != 1:
            continue
        ok = True
        for j in range(k):
            if j != i:
                c = row[j]
                if c != zero_lbl and counts[c] != 2:
                    ok = False
                    break
        if ok:
            twins.append(i)

    twin_set = set(twins)
    fps = []
    for i in range(k):
        row = lbl[i]
        s1 = 0
        s2 = 0
        for c in row:
            m = counts[c]
            s1 += m
            s2 += m * m
        fps.append((1 if i in twin_set else 0, counts[row[i]], s1, s2))
    uniq = sorted(set(fps))
    col_map = {u: idx for idx, u in enumerate(uniq)}
    col = [col_map[f] for f in fps]
    n_cols = len(uniq)
    for _ in range(2):
        if n_cols == k:
            break
        ls1 = [0] * g
        ls2 = [0] * g
        for i in range(k):
            ci = col[i] + 1
            row = lbl[i]
            for j in range(k):
                cj = col[j] + 1
                c = row[j]
                ls1[c] += ci + cj
                ls2[c] += ci * cj
        fps2 = []
        for i in range(k):
            row = lbl[i]
            v1 = 0
            v2 = 0
            v3 = 0
            for j in range(k):
                c = row[j]
                a = ls1[c]
                v1 += a
                v2 += ls2[c]
                v3 += a * (col[j] + 1)
            fps2.append((col[i], v1, v2, v3))
        uniq2 = sorted(set(fps2))
        if len(uniq2) == n_cols:
            break
        col_map = {u: idx for idx, u in enumerate(uniq2)}
        col = [col_map[f] for f in fps2]
        n_cols = len(uniq2)

    classes = [[] for _ in range(n_cols)]
    for i, c in enumerate(col):
        classes[c].append(i)

    twin_mult = factorial(len(twins)) if len(twins) > 1 else 1
    if len(twins) > 1:
        new_classes = []
        for cls in classes:
            if cls[0] in twin_set:
                for v in cls:
                    new_classes.append([v])
            else:
                new_classes.append(cls)
        classes = new_classes
        n_cols = len(classes)

    if n_cols == k:
        order = [cls[0] for cls in classes]
        out = []
        mapping = [-1] * g
        nxt = 0
        for ii in range(k):
            row = lbl[order[ii]]
            for jj in range(ii + 1):
                raw = row[order[jj]]
                val = mapping[raw]
                if val == -1:
                    val = nxt
                    mapping[raw] = val
                    nxt += 1
                out.append(val)
        return bytes(out), twin_mult, g

    best = None
    best_count = 0
    best_gen = 0
    perm = [0] * k
    used = [False] * k
    cur = [0] * (k * (k + 1) // 2)
    mapping = [-1] * g

    def dfs(pos, cls_idx, rem_in_cls, offset, nxt_lbl, rel, gen):
        nonlocal best, best_count, best_gen
        if pos == k:
            if best is None or rel < 0:
                best = bytes(cur)
                best_count = 1
                best_gen += 1
            else:
                best_count += 1
            return
        if rem_in_cls == 0:
            cls_idx += 1
            rem_in_cls = len(classes[cls_idx])
        for v in classes[cls_idx]:
            if used[v]:
                continue
            used[v] = True
            perm[pos] = v
            row = lbl[v]
            added = []
            r = rel
            if r != 0 and gen != best_gen and best is not None:
                r = 0
                for t in range(offset):
                    if cur[t] != best[t]:
                        r = -1 if cur[t] < best[t] else 1
                        break
            cur_gen = best_gen
            ok = True
            off = offset
            nl = nxt_lbl
            for i in range(pos + 1):
                raw = row[perm[i]]
                val = mapping[raw]
                if val == -1:
                    val = nl
                    mapping[raw] = val
                    added.append(raw)
                    nl += 1
                cur[off] = val
                if best is not None and r == 0:
                    bv = best[off]
                    if val < bv:
                        r = -1
                    elif val > bv:
                        ok = False
                        break
                off += 1
            if ok:
                dfs(pos + 1, cls_idx, rem_in_cls - 1, off, nl, r, cur_gen)
            for raw in added:
                mapping[raw] = -1
            used[v] = False

    dfs(0, 0, len(classes[0]), 0, 0, 0, 0)
    assert best is not None
    return best, best_count * twin_mult, g


@dataclass(frozen=True)
class _UnorderedResidueCatalogue:
    active: tuple[str, ...]
    by_width: tuple[tuple[int, tuple[tuple[int, tuple[tuple[int, tuple[int, ...]], ...], np.ndarray], ...]], ...]
    nbytes: int


_XOR_HIGH_AUT_16 = {13: 576, 14: 2688, 15: 20160, 16: 322560}


@bounded_cache(16, lambda cat: cat.nbytes, MAX_SIGNATURE_BYTES)
def _unordered_residue_orbits(modulus, max_width, combiners, max_cells):
    """Source-only S_k-orbit catalogue over unordered k-subsets of Z/modulus Z (modulus <= 16)."""
    if modulus not in (4, 8, 16):
        raise symmetric_limit("The unordered residue orbit catalogue supports moduli 4, 8, and 16.")
    active = _active_combiners(combiners)
    est = sum(comb(modulus, k) * (k * (k + 1) // 2) for k in range(2, max_width + 1)) * len(active)
    if est > max_cells:
        raise symmetric_limit(
            f"Exact symmetric union exceeds the {max_cells:,}-cell work limit. Choose fewer pre bits or combiners."
        )
    bits = modulus.bit_length() - 1
    ops = np.arange(modulus, dtype=np.int64)
    tables = {c: combination_table(ops, ops, c).indices for c in active}
    tables_py = {c: tables[c].tolist() for c in active}

    generic_elems = {}
    for c in ("mult", "clmul"):
        if c not in active:
            continue
        tbl = tables_py[c]
        bad = set()
        seen_p = {}
        for a in range(1, modulus):
            for b in range(a, modulus):
                val = tbl[a][b]
                if val in seen_p:
                    bad.update((a, b, *seen_p[val]))
                else:
                    seen_p[val] = (a, b)
        generic_elems[c] = sorted(x for x in range(1, modulus) if x not in bad)

    bit_perms = [
        [sum(((v >> b) & 1) << i for i, b in enumerate(p)) for v in range(modulus)] for p in permutations(range(bits))
    ]
    need_bit = bool({"and", "or", "xor"}.intersection(active))
    need_add = bool({"add", "absdiff"}.intersection(active))

    by_width = []
    nbytes = 0
    for k in range(2, max_width + 1):
        subs = list(combinations(range(modulus), k))
        s_bit_reps = (
            sorted({min(tuple(sorted(lut[v] for v in s)) for lut in bit_perms) for s in subs}) if need_bit else []
        )
        s_xor_reps = [s for s in s_bit_reps if s[0] == 0] if "xor" in active else []
        s_add_reps = (
            [s for s in subs if s[0] == 0 and gcd(*s[1:]) <= 1 and s <= tuple(s[-1] - v for v in reversed(s))]
            if need_add
            else []
        )

        def prod_reps(name, extra_filter, width=k):
            gen = generic_elems[name]
            gen_set = set(gen)
            non_gen = [x for x in range(modulus) if x not in gen_set]
            out = []
            for m_gen in range(min(width, len(gen)) + 1):
                need = width - m_gen
                if need > len(non_gen):
                    continue
                prefix = tuple(gen[:m_gen])
                for sub_ng in combinations(non_gen, need):
                    s = tuple(sorted(sub_ng + prefix))
                    if extra_filter(s):
                        out.append(s)
            return out

        rep_map = {
            "and": s_bit_reps,
            "or": s_bit_reps,
            "xor": s_xor_reps,
            "add": s_add_reps,
            "absdiff": s_add_reps,
            "mult": prod_reps("mult", lambda s: gcd(*(v for v in s if v)) <= 1) if "mult" in active else [],
            "clmul": prod_reps("clmul", lambda s: any(v & 1 for v in s)) if "clmul" in active else [],
        }

        tri_i, tri_j = np.triu_indices(k)
        n_tri = k * (k + 1) // 2
        fact_k = factorial(k)
        seen = set()
        by_g = defaultdict(list)

        for code, c in enumerate(active):
            if c == "xor" and modulus == 16 and k in _XOR_HIGH_AUT_16:
                by_g[16].append(((code, tuple(range(k))), fact_k // _XOR_HIGH_AUT_16[k]))
                continue
            reps = rep_map[c]
            if not reps:
                continue
            tbl = tables[c]
            tbl_py = tables_py[c]
            arr = np.asarray(reps, dtype=np.int64)
            vals = tbl[arr[:, tri_i], arr[:, tri_j]]
            sv = np.sort(vals, axis=1)
            g_arr = 1 + np.sum(sv[:, 1:] != sv[:, :-1], axis=1)
            full_mask = g_arr == n_tri
            if np.any(full_mask):
                canon_full = bytes(range(n_tri))
                if canon_full not in seen:
                    seen.add(canon_full)
                    first_idx = int(np.flatnonzero(full_mask)[0])
                    by_g[n_tri].append(((code, reps[first_idx]), 1))
            rem_idx = np.flatnonzero(~full_mask)
            if c in ("mult", "clmul") and len(rem_idx):
                zero_only = (arr[rem_idx, 0] == 0) & (g_arr[rem_idx] == k * (k - 1) // 2 + 1)
                if np.any(zero_only):
                    idx0 = int(rem_idx[np.flatnonzero(zero_only)[0]])
                    canon0, aut0, g0 = _wl_canon_and_aut(tbl_py, reps[idx0], k)
                    if canon0 not in seen:
                        seen.add(canon0)
                        by_g[g0].append(((code, reps[idx0]), fact_k // aut0))
                rem_idx = rem_idx[~zero_only]
            for idx in rem_idx.tolist():
                canon, aut, g_val = _wl_canon_and_aut(tbl_py, reps[idx], k)
                if canon not in seen:
                    seen.add(canon)
                    by_g[g_val].append(((code, reps[idx]), fact_k // aut))

        g_buckets = []
        for g_val, items in sorted(by_g.items()):
            entries = tuple(w for w, _ in items)
            cumulative = np.cumsum([wt for _, wt in items], dtype=object)
            nbytes += getsizeof(entries) + sum(getsizeof(e[1]) for e in entries) + len(cumulative) * 32
            g_buckets.append((g_val, entries, cumulative))
        by_width.append((k, tuple(g_buckets)))
    return _UnorderedResidueCatalogue(active, tuple(by_width), nbytes)


def _is_diamond_word(tbl_py, word, sy):
    """Test whether a shared-center reflection-orbit word has diagonal half-shift symmetry."""
    m = len(word)
    fwd = {}
    rev = {}
    for i in range(m):
        ri = tbl_py[word[i]]
        rsi = tbl_py[word[sy[i]]]
        for j in range(i, m):
            a = ri[word[j]]
            b = rsi[word[sy[j]]]
            fa = fwd.get(a)
            if fa is None:
                if b in rev:
                    return False
                fwd[a] = b
                rev[b] = a
            elif fa != b:
                return False
    return True


def unordered_residue_draw(size, center, modulus, combiners, tile_shape, orders, rng, max_cells):
    """Exact source-only draw for shared-center integer-valued tiles at modulus in {4, 8, 16}."""
    positions = _reflection_indices(size, center)
    pos_list = positions.tolist()
    orbit_count = max(pos_list) + 1
    half = size // 2
    half_orbits = int(_reflection_indices(half, center).max()) + 1
    pairs = tuple((a, b) for a, b in zip(pos_list[:half], pos_list[half:], strict=True) if a != b)
    max_width = min(modulus, orbit_count)
    catalogue = _unordered_residue_orbits(modulus, max_width, combiners, max_cells)

    any_by_g = defaultdict(int)
    items_by_g = defaultdict(list)
    for k, g_buckets in catalogue.by_width:
        spatial = _set_partitions(orbit_count, k) - _set_partitions(half_orbits, k)
        if not spatial:
            continue
        for g_val, entries, cumulative in g_buckets:
            mass = spatial * int(cumulative[-1])
            any_by_g[g_val] += mass
            items_by_g[g_val].append((k, entries, cumulative, mass))

    if tile_shape == "square":
        from .symmetric_dependent import fixed_diamond_group_counts
        from .symmetric_shapes import _orbit_half_shift

        diamond_by_g = fixed_diamond_group_counts(size, center, modulus, combiners, max_cells)
        net_by_g = {g_val: cnt - diamond_by_g.get(g_val, 0) for g_val, cnt in any_by_g.items()}
        net_by_g = {g_val: cnt for g_val, cnt in net_by_g.items() if cnt > 0}
        sy = tuple(map(int, _orbit_half_shift(positions)))
    else:
        net_by_g = dict(any_by_g)
        sy = ()

    total = sum(net_by_g.values())
    if not total:
        raise symmetric_empty("No selected combiner yields the requested tile shape and axis periods.")
    g_chosen = pick(rng, [(g_val, cnt * (factorial(g_val - 1) if orders else 1)) for g_val, cnt in net_by_g.items()])
    g_items = items_by_g[g_chosen]

    tables_py = None
    if tile_shape == "square":
        ops = np.arange(modulus, dtype=np.int64)
        tables_py = {c: combination_table(ops, ops, c).indices.tolist() for c in catalogue.active}

    while True:
        k, entries, cumulative, _ = pick(rng, [((k, e, cum, m), m) for k, e, cum, m in g_items])
        code, subset = entries[bisect_right(cumulative, rng.randrange(int(cumulative[-1])))]
        name = catalogue.active[code]
        labels = _uniform_surjection(orbit_count, k, pairs, rng)
        word = tuple(subset[lbl] for lbl in labels)
        if tile_shape != "square" or (tables_py is not None and not _is_diamond_word(tables_py[name], word, sy)):
            operands = np.asarray(word, dtype=np.int64)[positions]
            return name, total, operands, operands

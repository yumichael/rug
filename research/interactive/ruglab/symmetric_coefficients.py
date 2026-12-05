"""Exact direct and group-orbit samplers for shared integer-coefficient pre-polynomials."""

from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from math import comb
from sys import getsizeof

import numpy as np

from ._orders.combinatorics import pick
from ._orders.coordinates import image
from .indexed import combination_table
from .odd_odd import raw_weights
from .sampler_comparison import bounded_cache
from .symmetric_pre import (
    MAX_SIGNATURE_BYTES,
    Witness,
    _active_combiners,
    _canonical_tables,
    coefficient_space,
    minimum_pre_modulus,
    symmetric_empty,
    symmetric_limit,
)

# Certified orbit data for center -1/2 at K = 2*N (+1 bit).
# Side -> (xor_stab_A, xor_stab_B, mult_A_groups, clmul_A_groups, mult_B_groups, clmul_B_groups).
_HALF_PLUS1_ORBITS = {
    32: (
        128,
        16,
        (90, 132, 123, 131),
        (79, 125, 103, 125),
        (26, 36, 35, 36, 33, 36, 36, 36),
        (23, 36, 34, 36, 30, 36, 35, 36),
    ),
    64: (
        64,
        16,
        (340, 491, 446, 500),
        (272, 461, 378, 466),
        (90, 134, 132, 135, 123, 135, 131, 136),
        (79, 133, 125, 134, 103, 133, 125, 134),
    ),
    128: (
        64,
        32,
        (1238, 1905, 1689, 1900),
        (991, 1755, 1386, 1755),
        (340, 517, 491, 519, 446, 520, 500, 518),
        (272, 507, 461, 507, 378, 507, 466, 507),
    ),
    256: (
        64,
        32,
        (4647, 7389, 6436, 7390),
        (3587, 6708, 5271, 6738),
        (1238, 2016, 1905, 2014, 1689, 2023, 1900, 2023),
        (991, 1946, 1755, 1951, 1386, 1946, 1755, 1951),
    ),
    512: (
        64,
        32,
        (17578, 28769, 24962, 28696),
        (13499, 25959, 20056, 25959),
        (4647, 7881, 7389, 7906, 6436, 7904, 7390, 7874),
        (3587, 7565, 6708, 7565, 5271, 7569, 6738, 7569),
    ),
    1024: (
        64,
        32,
        (67592, 112378, 96502, 112490),
        (50838, 100750, 77250, 100758),
        (17578, 31022, 28769, 31047, 24962, 31010, 28696, 30994),
        (13499, 29498, 25959, 29525, 20056, 29498, 25959, 29521),
    ),
    2048: (
        64,
        32,
        (259768, 440939, 375379, 440412),
        (194251, 392762, 298760, 392762),
        (67592, 122332, 112378, 122364, 96502, 122161, 112490, 121998),
        (50838, 115614, 100750, 115593, 77250, 115593, 100758, 115614),
    ),
    4096: (
        64,
        32,
        (1004348, 1735213, 1465621, 1730770),
        (745754, 1535921, 1160993, 1534495),
        (259768, 483434, 440939, 483170, 375379, 482223, 440412, 482059),
        (194251, 453828, 392762, 453847, 298760, 453907, 392762, 453847),
    ),
}

_DIRECT_NON_PRODUCTS = frozenset(("and", "or", "add", "absdiff"))


def _half_plus1_buckets(size, combiners):
    """Exact disjoint orbit counts for center -1/2 at K = 2*size."""
    bits, _ = coefficient_space(size, "-1/2", 2 * size)
    # Half of all words have exact period N; half of those lie in Branch A (r mod 4)
    # and half lie in Branch B (s mod 8).
    total_bits = sum(bits)
    g1_size = 1 << (total_bits - 4)
    h1_size = 1 << (total_bits - 5)
    width_a = size // 2
    width_b = size // 4
    xa, xb, mult_a, clmul_a, mult_b, clmul_b = _HALF_PLUS1_ORBITS[size]
    active = _active_combiners(combiners)
    types = []  # ((combiner, groups, branch, residue), count)
    collision_free_b_added = False
    for combiner in active:
        if combiner in ("and", "or"):
            types.append(((combiner, width_a, 0, 0), g1_size))
            types.append(((combiner, width_b, 1, 0), h1_size))
        elif combiner == "xor":
            types.append(((combiner, width_a, 0, 0), g1_size // xa))
            types.append(((combiner, width_b, 1, 0), h1_size // xb))
        elif combiner == "add":
            types.append(((combiner, 2 * width_a - 1, 0, 0), g1_size // 2))
            types.append(((combiner, 2 * width_b - 1, 1, 0), h1_size // 2))
        elif combiner == "absdiff":
            types.append(((combiner, width_a, 0, 0), g1_size // 2))
            types.append(((combiner, width_b, 1, 0), h1_size // 2))
        elif combiner == "mult":
            for r, g in enumerate(mult_a):
                types.append(((combiner, g, 0, r), g1_size))
            if size == 32:
                types.append(((combiner, mult_b[0], 1, 0), h1_size))
                types.append(((combiner, mult_b[2], 1, 2), h1_size // 2))
                types.append(((combiner, mult_b[4], 1, 4), h1_size))
                if not collision_free_b_added:
                    types.append(((combiner, mult_b[1], 1, 1), h1_size // 32))
                    collision_free_b_added = True
            elif size == 64:
                for s in (0, 1, 2, 4, 6):
                    types.append(((combiner, mult_b[s], 1, s), h1_size))
                types.append(((combiner, mult_b[3], 1, 3), h1_size // 2))
                types.append(((combiner, mult_b[7], 1, 7), h1_size // 128))
            else:
                for s, g in enumerate(mult_b):
                    types.append(((combiner, g, 1, s), h1_size))
        elif combiner == "clmul":
            if size == 32:
                for r in (0, 1, 2):
                    types.append(((combiner, clmul_a[r], 0, r), g1_size))
                for s in (0, 2, 4):
                    types.append(((combiner, clmul_b[s], 1, s), h1_size))
                types.append(((combiner, clmul_b[6], 1, 6), h1_size // 2))
                if not collision_free_b_added:
                    types.append(((combiner, clmul_b[1], 1, 1), h1_size // 32))
                    collision_free_b_added = True
            else:
                for r, g in enumerate(clmul_a):
                    types.append(((combiner, g, 0, r), g1_size))
                for s, g in enumerate(clmul_b):
                    types.append(((combiner, g, 1, s), h1_size))
    return types


def half_plus1_supported(size):
    return size in _HALF_PLUS1_ORBITS


def half_plus1_draw(size, combiners, orders, rng):
    """Direct exact draw for center -1/2 integer coefficients at K = 2*size."""
    types = _half_plus1_buckets(size, combiners)
    total = sum(count for _, count in types)
    if orders and not _DIRECT_NON_PRODUCTS.issuperset(combiners):
        largest = max(entry[1] for entry, _ in types)
        while True:
            combiner, groups, branch, residue = pick(rng, types)
            if all(rng.randrange(k) == 0 for k in range(largest - 1, groups - 1, -1)):
                break
    else:
        weights = raw_weights(tuple(sorted({entry[1] for entry, _ in types}))) if orders else {}
        combiner, groups, branch, residue = pick(
            rng, [(entry, count * weights.get(entry[1], 1)) for entry, count in types]
        )
    modulus = 2 * size
    bits, generators = coefficient_space(size, "-1/2", modulus)
    matrix = np.asarray(generators, dtype=np.int64)
    mask = ~3 if branch == 0 else ~7
    while True:
        coefficients = np.asarray([rng.getrandbits(b) for b in bits], dtype=np.int64)
        word = (coefficients @ matrix) % modulus
        # Half-shift toggles the top bit of every code iff exact period holds.
        if word[0] == word[-1]:
            continue
        is_branch_b = ((int(word[1]) - int(word[0])) & 4) == 0
        if int(is_branch_b) != branch:
            continue
        operands = tuple((int(v) & mask) | residue for v in word)
        return Witness(operands, combiner, groups), total


# ---------------------------------------------------------------------------
# Center -1/2 at K = 4*N (+2 bits) via G_0(Z/TZ)-orbit lifting
# ---------------------------------------------------------------------------


@lru_cache(maxsize=16)
def _newton_basis_g0(width):
    m = width.bit_length() - 1
    vals = [0]
    j = 1
    while (depth := 2 * j - 1 - j.bit_count()) < m:
        vals.append(depth)
        j += 1
    basis = np.array([[comb(x, j) % width for x in range(width)] for j in range(len(vals))], dtype=np.int64)
    return tuple(vals), basis


def _half_plus2_f_space(half_width):
    modulus = 8 * half_width
    bits, gens = coefficient_space(2 * half_width, "-1/2", modulus)
    u = np.array([x * (x + 1) // 2 % half_width for x in range(half_width)], dtype=np.int64)
    inv_u = np.argsort(u)
    mat = np.asarray(gens, dtype=np.int64)[:, inv_u]
    f_bits = (bits[0] - 2, *bits[1:])
    f_gens = np.vstack((np.ones((1, half_width), dtype=np.int64), mat[1:] >> 2))
    return f_bits, f_gens


@lru_cache(maxsize=8)
def _half_plus2_g0_orbits(size):
    """Lift exact G_0(Z/TZ)-orbit representatives of eligible F(u) mod 2T from side 16."""
    cur_t = 8
    f_bits, f_gens = _half_plus2_f_space(cur_t)
    total = 1 << sum(f_bits)
    shifts = np.cumsum([0, *f_bits[:-1]])
    masks = np.array([(1 << b) - 1 for b in f_bits], dtype=np.int64)
    ranks = np.arange(total, dtype=np.int64)[:, None]
    words = (((ranks >> shifts) & masks) @ f_gens) % (2 * cur_t)
    elig = words[np.any(words[:, : cur_t // 2] != words[:, cur_t // 2 :], axis=1)]

    _, b0 = _newton_basis_g0(cur_t)
    g0 = np.array(
        [
            (d0 * b0[0] + d1 * b0[1] + 4 * d2 * b0[2]) % cur_t
            for d0 in range(cur_t)
            for d1 in range(1, cur_t, 2)
            for d2 in range(2)
        ],
        dtype=np.int64,
    )
    rem = {tuple(row.tolist()) for row in elig}
    orbits = []
    while rem:
        rep = np.array(min(rem), dtype=np.int64)
        orb = {tuple(row.tolist()) for row in rep[g0]}
        rem -= orb
        stab = g0[np.all(rep[g0] == rep, axis=1)]
        orbits.append((rep, stab))

    target_t = size // 2
    while 2 * cur_t <= target_t:
        next_t = 2 * cur_t
        mod = 2 * next_t
        old_mod = 2 * cur_t
        _, fg_new = _half_plus2_f_space(next_t)
        n_gen = len(fg_new)
        fg_sub = fg_new[:, :cur_t] % old_mod
        r_mat = fg_sub.T.copy()
        u_row = np.eye(cur_t, dtype=np.int64)
        v_col = np.eye(n_gen, dtype=np.int64)
        piv_depths = []
        for k in range(min(cur_t, n_gen)):
            best = None
            for i in range(k, cur_t):
                for j in range(k, n_gen):
                    val = int(r_mat[i, j]) % old_mod
                    if val:
                        d = (val & -val).bit_length() - 1
                        if best is None or d < best[0]:
                            best = (d, i, j)
            if best is None:
                break
            d, i, j = best
            r_mat[[k, i]] = r_mat[[i, k]]
            u_row[[k, i]] = u_row[[i, k]]
            r_mat[:, [k, j]] = r_mat[:, [j, k]]
            v_col[:, [k, j]] = v_col[:, [j, k]]
            inv = pow(int(r_mat[k, k]) >> d, -1, old_mod)
            r_mat[:, k] = (r_mat[:, k] * inv) % old_mod
            v_col[:, k] = (v_col[:, k] * inv) % old_mod
            for row_i in range(cur_t):
                if row_i != k and r_mat[row_i, k] % old_mod:
                    fac = (int(r_mat[row_i, k]) % old_mod) >> d
                    r_mat[row_i] = (r_mat[row_i] - fac * r_mat[k]) % old_mod
                    u_row[row_i] = (u_row[row_i] - fac * u_row[k]) % old_mod
            for col_j in range(k + 1, n_gen):
                if r_mat[k, col_j] % old_mod:
                    fac = (int(r_mat[k, col_j]) % old_mod) >> d
                    r_mat[:, col_j] = (r_mat[:, col_j] - fac * r_mat[:, k]) % old_mod
                    v_col[:, col_j] = (v_col[:, col_j] - fac * v_col[:, k]) % old_mod
            piv_depths.append(d)

        tg = (v_col.T @ fg_new) % mod
        kern_gens = []
        for j in range(n_gen):
            if j < len(piv_depths):
                bits_j = (old_mod.bit_length() - 1) - piv_depths[j]
                vec = ((1 << bits_j) * tg[j]) % mod
            else:
                vec = tg[j] % mod
            if np.any(vec):
                kern_gens.append(vec)
        k_basis = []
        pivots = {}
        for vec in kern_gens:
            bv = (vec // old_mod).copy()
            for p, row in pivots.items():
                if bv[p]:
                    bv ^= row
            nz = np.flatnonzero(bv)
            if len(nz):
                pivots[int(nz[0])] = bv
                k_basis.append(bv * old_mod)
        k_arr = np.array(k_basis, dtype=np.int64)
        k_dim = len(k_arr)
        k_idx = (np.arange(1 << k_dim, dtype=np.int64)[:, None] >> np.arange(k_dim)) & 1
        k_shifts = (k_idx @ k_arr) % mod

        v_new, b_new = _newton_basis_g0(next_t)
        g_dim = len(v_new)
        g_idx = (np.arange(1 << g_dim, dtype=np.int64)[:, None] >> np.arange(g_dim)) & 1
        g_shifts = ((g_idx @ (b_new & 1)) & 1) * cur_t

        next_orbits = []
        for rep_old, stab_old in orbits:
            z = (u_row @ rep_old) % old_mod
            t_vec = np.zeros(n_gen, dtype=np.int64)
            for k, d in enumerate(piv_depths):
                t_vec[k] = int(z[k]) >> d
            x_vec = (v_col @ t_vec) % old_mod
            f_base = (x_vec @ fg_new) % mod
            cands = (f_base[None, :] + k_shifts) % mod
            stab_lifts = []
            for g_old in stab_old:
                diffs = g_old.copy()
                coeffs = []
                for _ in range(g_dim):
                    coeffs.append(int(diffs[0]) % cur_t)
                    diffs = np.diff(diffs)
                g_base = (np.array(coeffs, dtype=np.int64) @ b_new) % next_t
                stab_lifts.append((g_base[None, :] + g_shifts) % next_t)
            stab_all = np.vstack(stab_lifts)
            cand_set = {tuple(row.tolist()) for row in cands}
            while cand_set:
                c_rep = np.array(min(cand_set), dtype=np.int64)
                moved = c_rep[stab_all]
                orb = {tuple(row.tolist()) for row in moved}
                cand_set -= orb
                new_stab = stab_all[np.all(moved == c_rep, axis=1)]
                next_orbits.append((c_rep, new_stab))

        cur_t = next_t
        orbits = next_orbits

    return tuple((rep, len(stab)) for rep, stab in orbits)


def _wl_colors(labels, groups, fibers):
    """Two-round Weisfeiler-Lehman refinement on a symmetric raw-label table."""
    counts = np.bincount(labels.ravel(), minlength=groups)
    mult = counts[labels].astype(np.int64)
    fib_sz = np.bincount(fibers)[fibers]
    fp0 = np.stack((np.diag(mult), mult.sum(axis=1), (mult * mult).sum(axis=1), fib_sz), axis=1)
    _, col = np.unique(fp0, axis=0, return_inverse=True)
    fp = fp0
    c1 = col + 1
    for _ in range(2):
        ls1 = np.bincount(labels.ravel(), weights=(c1[:, None] + c1[None, :]).ravel(), minlength=groups).astype(
            np.int64
        )
        ls2 = np.bincount(labels.ravel(), weights=(c1[:, None] * c1[None, :]).ravel(), minlength=groups).astype(
            np.int64
        )
        v1 = ls1[labels].sum(axis=1)
        v2 = ls2[labels].sum(axis=1)
        v3 = (ls1[labels] * c1[None, :]).sum(axis=1)
        fp = np.stack((col, v1, v2, v3), axis=1)
        _, new_col = np.unique(fp, axis=0, return_inverse=True)
        if len(np.unique(new_col)) == len(np.unique(col)):
            break
        col = new_col
        c1 = col + 1
    inv = (groups, tuple(sorted(counts.tolist())), tuple(sorted(map(tuple, fp.tolist()))))
    return fp, inv


@dataclass(frozen=True)
class _HalfPlus2Catalogue:
    buckets: tuple[tuple[int, tuple[tuple[str, int, tuple[int, ...], bool], ...], np.ndarray], ...]
    total: int
    nbytes: int


@bounded_cache(8, lambda cat: cat.nbytes, MAX_SIGNATURE_BYTES)
def _half_plus2_catalogue(size, combiners, diamond_only, max_cells):
    """Exact G_0-orbit catalogue for center -1/2 integer coefficients at K = 4*size."""
    width = size // 2
    modulus = 4 * size
    max_side = 64
    if size < 16 or size > max_side:
        raise symmetric_limit(f"The G_0-orbit catalogue at +2 bits supports sides 16 through {max_side}.")
    orbits = _half_plus2_g0_orbits(size)
    active = ("xor",) if diamond_only else _active_combiners(combiners)
    if diamond_only and "xor" not in combiners:
        raise symmetric_empty("No selected combiner yields a diamond at this coefficient precision.")
    if diamond_only:
        half = width // 2
        orbits = tuple(
            (rep, st)
            for rep, st in orbits
            if np.all(np.bitwise_xor(4 * rep[:half], 4 * rep[half:]) == (4 * int(rep[0]) ^ 4 * int(rep[half])))
        )
    # Estimate candidate table work so custom small max_cells budgets behave consistently.
    job_reps = sum(4 if name in ("mult", "clmul") else 1 for name in active) * len(orbits)
    if job_reps * (width * (width + 1) // 2) > max_cells:
        raise symmetric_limit(
            f"Exact symmetric union exceeds the {max_cells:,}-cell work limit. Choose a smaller side or fewer pre bits."
        )

    v_g0, b_g0 = _newton_basis_g0(width)
    n_digits = len(v_g0)
    g0_size = 1 << (sum(width.bit_length() - 1 - v for v in v_g0) - 1)
    steps = [1 << v for v in v_g0]
    domain = np.arange(modulus, dtype=np.int64)

    def iso_count_g0(l1, g, fp1, fib1, l2, fp2, fib2, stop_after_one=False, fiber_only=False):
        both = np.vstack((fp1, fp2))
        _, inv = np.unique(both, axis=0, return_inverse=True)
        c1, c2 = inv[:width], inv[width:]
        by_color = defaultdict(list)
        for idx, col in enumerate(c2.tolist()):
            by_color[col].append(idx)
        c1_list = c1.tolist()
        fib1_list = fib1.tolist()
        fib2_list = fib2.tolist()
        l1_py = None if fiber_only else l1.tolist()
        l2_py = None if fiber_only else l2.tolist()
        chosen = [0] * n_digits
        fwd = None if fiber_only else [-1] * g
        rev = None if fiber_only else [-1] * g
        k_fib = int(fib1.max()) + 1

        def extend(j, word):
            if j == n_digits:
                if not np.array_equal(c1, c2[word]):
                    return 0
                if fiber_only:
                    moved_f = fib2[word]
                    fmap = np.empty(k_fib, dtype=fib2.dtype)
                    fmap[fib1] = moved_f
                    return int(np.array_equal(fmap[fib1], moved_f))
                moved = l2[word[:, None], word]
                image_map = np.empty(g, dtype=l2.dtype)
                image_map[l1] = moved
                return int(np.array_equal(image_map[l1], moved))
            total_c = 0
            step_j = steps[j]
            wj = int(word[j])
            f1j = fib1_list[j]
            row1 = None if l1_py is None else l1_py[j]
            for val in by_color[c1_list[j]]:
                digit = (val - wj) % width
                if digit & (step_j - 1):
                    continue
                if j == 1 and (digit & 1) == 0:
                    continue
                f2v = fib2_list[val]
                ok = True
                for i in range(j):
                    if (fib1_list[i] == f1j) != (fib2_list[chosen[i]] == f2v):
                        ok = False
                        break
                if not ok:
                    continue
                chosen[j] = val
                if fiber_only:
                    total_c += extend(j + 1, (word + digit * b_g0[j]) % width)
                else:
                    added = []
                    assert l2_py is not None and row1 is not None and fwd is not None and rev is not None
                    row2 = l2_py[val]
                    for i in range(j + 1):
                        a = row1[i]
                        b = row2[chosen[i]]
                        fa = fwd[a]
                        if fa == -1:
                            if rev[b] != -1:
                                ok = False
                                break
                            fwd[a] = b
                            rev[b] = a
                            added.append((a, b))
                        elif fa != b:
                            ok = False
                            break
                    if ok:
                        total_c += extend(j + 1, (word + digit * b_g0[j]) % width)
                    for a, b in added:
                        fwd[a] = -1
                        rev[b] = -1
                if stop_after_one and total_c:
                    return 1
            return total_c

        return extend(0, np.zeros(width, dtype=np.int64))

    buckets = defaultdict(list)
    for name in active:
        full_table = combination_table(domain, domain, name).indices
        rs = range(4) if name in ("mult", "clmul") else (0,)
        if name == "xor":
            seen_w = set()
            reps_list = []
            for rep, st_len in orbits:
                is_diamond = len({int(a ^ b) for a, b in zip(rep[: width // 2], rep[width // 2 :], strict=True)}) == 1
                if diamond_only and not is_diamond:
                    continue
                key = tuple((rep ^ rep[0]).tolist())
                if key not in seen_w:
                    seen_w.add(key)
                    reps_list.append((rep, st_len, is_diamond))
        elif name in ("add", "absdiff"):
            seen_w = set()
            reps_list = []
            for rep, st_len in orbits:
                s1 = tuple((rep - rep.min()).tolist())
                s2 = tuple((rep.max() - rep).tolist())
                key = min(s1, s2)
                if key not in seen_w:
                    seen_w.add(key)
                    reps_list.append((rep, st_len, False))
        else:
            reps_list = [(rep, st_len, False) for rep, st_len in orbits]

        for r in rs:
            for rep, st_len, is_diamond in reps_list:
                word = r + 4 * rep
                raw = full_table[word[:, None], word[None, :]]
                _, inv_raw = np.unique(raw, return_inverse=True)
                l_mat = inv_raw.reshape(width, width)
                g = int(l_mat.max()) + 1
                uniq_vals, fib = np.unique(word, return_inverse=True)
                k_fib = len(uniq_vals)
                fiber_only = g == k_fib * (k_fib + 1) // 2
                if fiber_only:
                    fib_sz = np.bincount(fib)
                    fp = fib_sz[fib][:, None]
                    inv_key = (g, tuple(sorted(fib_sz.tolist())), "FREE")
                else:
                    fp, inv_key = _wl_colors(l_mat, g, fib)
                dup = False
                for l0, _, fp0, fib0, _, _, _, _, _ in buckets[inv_key]:
                    if iso_count_g0(l0, g, fp0, fib0, l_mat, fp, fib, stop_after_one=True, fiber_only=fiber_only) > 0:
                        dup = True
                        break
                if not dup:
                    if not fiber_only and len(np.unique(fp, axis=0)) == k_fib:
                        stab = st_len
                    else:
                        stab = iso_count_g0(
                            l_mat, g, fp, fib, l_mat, fp, fib, stop_after_one=False, fiber_only=fiber_only
                        )
                    buckets[inv_key].append(
                        (l_mat, g, fp, fib, g0_size // stab, name, r, tuple(rep.tolist()), is_diamond)
                    )

    by_groups = defaultdict(list)
    total = 0
    for entries in buckets.values():
        for _, g, _, _, orb_sz, name, r, rep_t, is_diamond in entries:
            by_groups[g].append(((name, r, rep_t, is_diamond), orb_sz))
            total += orb_sz
    if not total:
        raise symmetric_empty("No selected combiner yields the requested tile shape and axis periods.")
    packed = []
    nbytes = 0
    for g, items in sorted(by_groups.items()):
        witnesses = tuple(w for w, _ in items)
        cumulative = np.cumsum([sz for _, sz in items], dtype=np.int64)
        nbytes += cumulative.nbytes + sum(getsizeof(w) + getsizeof(w[2]) for w in witnesses)
        packed.append((g, witnesses, cumulative))
    return _HalfPlus2Catalogue(tuple(packed), total, nbytes)


def half_plus2_supported(size, tile_shape="any"):
    return size in (32, 64)


def half_plus2_draw(size, combiners, tile_shape, orders, rng, max_cells):
    """Exact draw for center -1/2 integer coefficients at K = 4*size."""
    catalogue = _half_plus2_catalogue(size, combiners, tile_shape == "diamond", max_cells)
    if tile_shape == "square":
        buckets = []
        total = 0
        for g, witnesses, cumulative in catalogue.buckets:
            sizes = np.diff(cumulative, prepend=0)
            kept_w = tuple(w for w in witnesses if not w[3])
            if kept_w:
                kept_s = np.cumsum([int(s) for w, s in zip(witnesses, sizes, strict=True) if not w[3]], dtype=np.int64)
                buckets.append((g, kept_w, kept_s))
                total += int(kept_s[-1])
        if not total:
            raise symmetric_empty("No selected combiner yields a square at this coefficient precision.")
    else:
        buckets = catalogue.buckets
        total = catalogue.total
    weights = raw_weights(tuple(g for g, _, _ in buckets)) if orders else {}
    choices = [
        ((g, witnesses, cumulative), int(cumulative[-1]) * weights.get(g, 1)) for g, witnesses, cumulative in buckets
    ]
    groups, witnesses, cumulative = pick(rng, choices)
    name, r, rep_t, _ = witnesses[bisect_right(cumulative, rng.randrange(int(cumulative[-1])))]
    width = size // 2
    v_g0, b_g0 = _newton_basis_g0(width)
    m = width.bit_length() - 1
    digits = []
    for j, depth in enumerate(v_g0):
        if j == 1:
            digits.append(2 * rng.randrange(1 << (m - 1)) + 1)
        else:
            digits.append(rng.randrange(1 << (m - depth)) << depth)
    perm = (np.asarray(digits, dtype=np.int64) @ b_g0) % width
    moved = np.asarray(rep_t, dtype=np.int64)[perm]
    u_of_x = np.array([x * (x + 1) // 2 % width for x in range(width)], dtype=np.int64)
    operands = r + 4 * moved[u_of_x]
    return Witness(tuple(map(int, operands)), name, groups), total


# ---------------------------------------------------------------------------
# Center 0 integer coefficients via direct product F_even x F_odd and H_even x H_odd
# ---------------------------------------------------------------------------


@lru_cache(maxsize=16)
def _center0_axes(size, extra_bits):
    """Build exact H_even and H_odd orbit representatives for center 0."""
    modulus = minimum_pre_modulus(size, "0", "integer_coefficients") << extra_bits
    _, gens = coefficient_space(size, "0", modulus)
    mat = np.asarray(gens, dtype=np.int64)
    eb, eg_rows = image([tuple(int(v) for v in row) for row in mat[:, 0::2]], modulus)
    ob, og_rows = image([tuple(int(v) for v in row) for row in mat[:, 1::2]], modulus)
    eg = np.asarray(eg_rows, dtype=np.int64)
    og = np.asarray(og_rows, dtype=np.int64)

    _, ev_rep, ev_inv = np.unique(eg.T, axis=0, return_index=True, return_inverse=True)
    _, od_rep, od_inv = np.unique(og.T, axis=0, return_index=True, return_inverse=True)

    ev_pos = np.arange(0, size // 2 + 1, 2)
    ev_perms_list = []
    seen_p = set()
    for a in range(1, size, 2):
        mapped = tuple(int(min((a * x) % size, (-a * x) % size) // 2) for x in ev_pos)
        if mapped not in seen_p:
            seen_p.add(mapped)
            ev_perms_list.append(mapped)
    ev_perms = np.asarray(ev_perms_list, dtype=np.int64)

    w_odd = size // 4
    od_pos = np.arange(1, size // 2, 2)
    u = ((od_pos * od_pos - 1) // 8) % w_odd
    inv_u = np.argsort(u)
    od_perms = np.asarray(
        [inv_u[(a * u + b) % w_odd] for a in range(1, w_odd, 2) for b in range(w_odd)], dtype=np.int64
    )

    def reduce_axis(ab, ag, arep, ainv, aperms):
        n = 1 << sum(ab)
        shifts = np.cumsum([0, *ab[:-1]])
        masks = np.array([(1 << b) - 1 for b in ab], dtype=np.int64)
        words = (((np.arange(n, dtype=np.int64)[:, None] >> shifts) & masks) @ ag) % modulus
        proj = ainv[aperms[:, arep]]
        red = words[:, arep].astype(np.uint16)
        is_min = np.ones(n, dtype=bool)
        stab = np.ones(n, dtype=np.int32)
        idx = np.arange(n)
        for p in proj[1:]:
            moved = red[:, p]
            diff = red != moved
            any_d = diff.any(axis=1)
            stab += ~any_d
            first = np.argmax(diff, axis=1)
            is_min &= ~(any_d & (moved[idx, first] < red[idx, first]))
        reps = words[is_min]
        reps_red = reps[:, arep]
        moves = np.any(reps != reps[:, ::-1], axis=1)
        return reps, reps_red, moves, stab[is_min], aperms, proj

    e_data = reduce_axis(eb, eg, ev_rep, ev_inv, ev_perms)
    o_data = reduce_axis(ob, og, od_rep, od_inv, od_perms)
    return modulus, e_data, o_data


def _best_perms(fp_sub, perms):
    moved = fp_sub[:, perms]
    active = np.ones((len(fp_sub), len(perms)), dtype=bool)
    max_i64 = np.iinfo(np.int64).max
    for col in range(fp_sub.shape[1]):
        vals = np.where(active, moved[:, :, col], max_i64)
        mins = vals.min(axis=1, keepdims=True)
        active &= moved[:, :, col] == mins
    return active


@dataclass(frozen=True)
class _Center0Catalogue:
    buckets: tuple[tuple[int, tuple[tuple[str, int, int], ...], np.ndarray], ...]
    total: int
    nbytes: int


@bounded_cache(6, lambda cat: cat.nbytes, MAX_SIGNATURE_BYTES)
def _center0_catalogue(size, extra_bits, combiners, max_cells):
    """Exact (H_even x H_odd)-orbit catalogue for center 0 integer coefficients."""
    modulus, e_data, o_data = _center0_axes(size, extra_bits)
    e_reps, e_red, e_moves, e_stab, _, ev_proj = e_data
    _, o_red, o_moves, o_stab, _, od_proj = o_data
    re, ro = e_red.shape[1], o_red.shape[1]
    r_tot = re + ro
    e_ex = np.flatnonzero(e_moves)
    o_ex = np.flatnonzero(o_moves)
    o_hf = np.flatnonzero(~o_moves)
    pe_list, po_list = [], []
    if len(o_ex):
        ee, oo = np.meshgrid(np.arange(len(e_reps)), o_ex, indexing="ij")
        pe_list.append(ee.ravel())
        po_list.append(oo.ravel())
    if len(e_ex) and len(o_hf):
        ee, oo = np.meshgrid(e_ex, o_hf, indexing="ij")
        pe_list.append(ee.ravel())
        po_list.append(oo.ravel())
    pairs_e = np.concatenate(pe_list)
    pairs_o = np.concatenate(po_list)

    e_low_mask = 0
    for b in range(modulus.bit_length() - 1):
        if np.all(((e_red >> b) & 1) == ((e_red[:, :1] >> b) & 1)):
            e_low_mask |= 1 << b
        else:
            break
    o_low_mask = 0
    for b in range(modulus.bit_length() - 1):
        if np.all(((o_red >> b) & 1) == ((o_red[:, :1] >> b) & 1)):
            o_low_mask |= 1 << b
        else:
            break
    low_mask = e_low_mask & o_low_mask

    tri_r, tri_c = np.triu_indices(r_tot)
    tri_len = len(tri_r)
    active = _active_combiners(combiners)
    re_low = e_red[pairs_e, 0] & low_mask
    ro_low = o_red[pairs_o, 0] & low_mask
    jobs = []
    total_work = 0
    for name in active:
        keep = np.ones(len(pairs_e), dtype=bool)
        if low_mask:
            if name == "xor":
                keep &= (re_low == 0) & ((ro_low == 0) | (ro_low == 1))
            elif name in ("and", "or"):
                if low_mask == 1:
                    keep &= (re_low == 0) | ((re_low == 1) & (ro_low == 0))
                else:
                    keep &= ((re_low == 0) & ((ro_low == 0) | (ro_low == 1))) | (
                        (re_low == 1) & ((ro_low == 0) | (ro_low == 2))
                    )
            elif name in ("add", "absdiff"):
                keep &= (re_low == 0) | (ro_low == 0)
        if name in ("xor", "add", "absdiff"):
            keep &= e_red[pairs_e, 0] < modulus // 2
        idx = np.flatnonzero(keep)
        total_work += len(idx) * tri_len
        jobs.append((name, idx))
    if total_work > max_cells:
        raise symmetric_limit(
            f"Exact symmetric union exceeds the {max_cells:,}-cell work limit. Choose a smaller side or fewer pre bits."
        )

    key_dtype = np.uint8 if tri_len <= 256 else np.uint16
    domain = np.arange(modulus, dtype=np.int64)
    group_size = len(ev_proj) * len(od_proj)
    raw_seen = {}
    retained = 0
    batch_sz = 2048
    for name, idx in jobs:
        table = combination_table(domain, domain, name).indices
        for start in range(0, len(idx), batch_sz):
            sl = idx[start : start + batch_sz]
            ei_b = pairs_e[sl]
            oi_b = pairs_o[sl]
            w = np.concatenate((e_red[ei_b], o_red[oi_b]), axis=1)
            tri = table[w[:, tri_r], w[:, tri_c]]
            can, grps = _canonical_tables(tri)
            can_typed = can.astype(key_dtype)
            uniq_keys, uniq_idx = np.unique(can_typed, axis=0, return_index=True)
            for uk, ui in zip(uniq_keys, uniq_idx.tolist(), strict=True):
                kb = uk.tobytes()
                if kb not in raw_seen:
                    retained += getsizeof(kb) + uk.nbytes + 128
                    if retained > MAX_SIGNATURE_BYTES:
                        raise symmetric_limit(
                            f"Exact symmetric union exceeds the {MAX_SIGNATURE_BYTES >> 20} MiB partition budget."
                        )
                    raw_seen[kb] = (name, int(ei_b[ui]), int(oi_b[ui]), uk, int(grps[ui]))

    items = list(raw_seen.values())
    del raw_seen
    seen = {}
    for start in range(0, len(items), 1024):
        chunk = items[start : start + 1024]
        chunk_len = len(chunk)
        mat = np.empty((chunk_len, r_tot, r_tot), dtype=key_dtype)
        tris = np.stack([it[3] for it in chunk])
        mat[:, tri_r, tri_c] = tris
        mat[:, tri_c, tri_r] = tris
        grps = np.array([it[4] for it in chunk], dtype=np.int64)
        max_g = int(grps.max())
        flat = mat.reshape(chunk_len, r_tot * r_tot).astype(np.int64)
        offsets = (np.arange(chunk_len, dtype=np.int64) * max_g)[:, None]
        counts_all = np.bincount((flat + offsets).ravel(), minlength=chunk_len * max_g).reshape(chunk_len, max_g)
        mult = np.take_along_axis(counts_all, flat, axis=1).reshape(chunk_len, r_tot, r_tot)
        diag = np.diagonal(mult, axis1=1, axis2=2)
        fp = (mult * mult).sum(axis=2) * (r_tot * r_tot + 1) + diag

        best_e = _best_perms(fp[:, :re], ev_proj)
        best_o = _best_perms(fp[:, re:], od_proj)
        cnt_e = best_e.sum(axis=1)
        cnt_o = best_o.sum(axis=1)
        ei_b = np.array([it[1] for it in chunk], dtype=np.int64)
        oi_b = np.array([it[2] for it in chunk], dtype=np.int64)
        fast_mask = (cnt_e == e_stab[ei_b]) & (cnt_o == o_stab[oi_b])

        if fast_mask.any():
            u_idx = np.flatnonzero(fast_mask)
            pe = np.argmax(best_e[u_idx], axis=1)
            po = np.argmax(best_o[u_idx], axis=1)
            perm = np.concatenate((ev_proj[pe], re + od_proj[po]), axis=1)
            tri = mat[u_idx[:, None], perm[:, tri_r], perm[:, tri_c]]
            can, _ = _canonical_tables(tri)
            orbs_u = group_size // (cnt_e[u_idx] * cnt_o[u_idx])
            for k_arr, orb_sz, idx_c in zip(can.astype(key_dtype), orbs_u.tolist(), u_idx.tolist(), strict=True):
                kb = k_arr.tobytes()
                if kb not in seen:
                    it = chunk[idx_c]
                    seen[kb] = (it[4], orb_sz, it[0], it[1], it[2])

        for t_i in np.flatnonzero(~fast_mask).tolist():
            es = np.flatnonzero(best_e[t_i])
            os = np.flatnonzero(best_o[t_i])
            ee, oo = np.meshgrid(es, os, indexing="ij")
            perm = np.concatenate((ev_proj[ee.ravel()], re + od_proj[oo.ravel()]), axis=1)
            tri = mat[t_i][perm[:, tri_r], perm[:, tri_c]]
            can, _ = _canonical_tables(tri)
            rows_b = [row.tobytes() for row in can.astype(key_dtype)]
            best_b = min(rows_b)
            ties = rows_b.count(best_b)
            if best_b not in seen:
                it = chunk[t_i]
                seen[best_b] = (it[4], group_size // ties, it[0], it[1], it[2])

    by_groups = defaultdict(list)
    total = 0
    for g, orb_sz, name, ei, oi in seen.values():
        by_groups[g].append(((name, ei, oi), orb_sz))
        total += orb_sz
    packed = []
    nbytes = 0
    for g, entries in sorted(by_groups.items()):
        witnesses = tuple(w for w, _ in entries)
        cumulative = np.cumsum([sz for _, sz in entries], dtype=np.int64)
        nbytes += cumulative.nbytes + len(witnesses) * 64
        packed.append((g, witnesses, cumulative))
    return _Center0Catalogue(tuple(packed), total, nbytes)


def center0_orbit_supported(size, extra_bits):
    # Requires side >= 8 (so odd half-shift orbits exist) and modulus small enough
    # for the precomputed K x K combination table.
    return size >= 8 and extra_bits <= 2 and (2 * size) << extra_bits <= 512


def center0_orbit_draw(size, extra_bits, combiners, orders, rng, max_cells):
    """Exact draw for center 0 integer coefficients using H_even x H_odd orbits."""
    catalogue = _center0_catalogue(size, extra_bits, combiners, max_cells)
    weights = raw_weights(tuple(g for g, _, _ in catalogue.buckets)) if orders else {}
    choices = [
        ((g, witnesses, cumulative), int(cumulative[-1]) * weights.get(g, 1))
        for g, witnesses, cumulative in catalogue.buckets
    ]
    groups, witnesses, cumulative = pick(rng, choices)
    name, ei, oi = witnesses[bisect_right(cumulative, rng.randrange(int(cumulative[-1])))]
    _, e_data, o_data = _center0_axes(size, extra_bits)
    e_reps, _, _, _, ev_perms, _ = e_data
    o_reps, _, _, _, od_perms, _ = o_data
    e_word = e_reps[ei][ev_perms[rng.randrange(len(ev_perms))]]
    o_word = o_reps[oi][od_perms[rng.randrange(len(od_perms))]]
    word = np.empty(size // 2 + 1, dtype=np.int64)
    word[0::2] = e_word
    word[1::2] = o_word
    return Witness(tuple(map(int, word)), name, groups), catalogue.total

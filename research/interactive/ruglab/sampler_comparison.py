"""Complete finite-base unions and alternative color assignments for comparison."""

from dataclasses import dataclass
from functools import cached_property, lru_cache, wraps
from itertools import islice, product
from math import factorial
from random import Random
from zlib import compress

import numpy as np

from ._orders.combinatorics import pick
from ._orders.coordinates import image, twist_space
from ._orders.core import Basic, interpolation_depth, nu, pre_values, twist_degree_bound
from ._orders.sampler import stirling
from ._preview_work import check_preview_cancelled
from .indexed import IndexedValues, byte_lru, combination_table
from .order_classes import ORDER_COMBINERS, _interpolated_targets, _map_structure, _model, head_powers, tail_power


def function_strategies(prefix, label):
    return {
        f"{prefix}_iid": f"{label} / IID levels",
        f"{prefix}_equal": f"{label} / equal spacing",
        f"{prefix}_dirichlet": f"{label} / Dirichlet gaps",
        f"{prefix}_cell_mass": f"{label} / cell-mass spacing",
    }


PRE_FUNCTION_STRATEGIES = function_strategies("pre_function", "Uniform pre-functions")
STRATEGIES = {
    "polynomial_orders": "Polynomial order union (minimum M)",
    "equality_iid": "Uniform raw equalities / IID levels",
    "order_iid": "Uniform nonmerging orders / IID levels",
    "equality_equal": "Uniform raw equalities / equal spacing",
    "order_equal": "Uniform nonmerging orders / equal spacing",
    "equality_dirichlet": "Uniform raw equalities / Dirichlet gaps",
    "order_dirichlet": "Uniform nonmerging orders / Dirichlet gaps",
    "isometric_equalities": "Isometric equality union / identity spacing",
    "isometric_orders": "Isometric order union (all post-precisions)",
    "isometric_window": "Isometric orders / finite precision window",
    "cell_mass": "Uniform raw equalities / cell-mass spacing",
    "polynomial_all_orders": "Polynomial order union / all precisions",
    "polynomial_equalities": "Polynomial equality union / all precisions",
    **PRE_FUNCTION_STRATEGIES,
}

MAX_BASES = 131_072
MAX_PAIRS = 144_000_000
MAX_ISOMETRY_TABLES = 1_000_000
SIGNATURE_BYTES = 192 << 20


class ComparisonUnavailable(ValueError):
    """An exact comparison exceeds the configured finite-work limits."""


def bounded_cache(size, measure, max_bytes=192 << 20):
    """Cache exact results and feasibility failures across gallery draws."""

    def decorate(function):
        @byte_lru(size, max_bytes, lambda result: len(result) if isinstance(result, str) else measure(result))
        def cached(args, kwargs):
            try:
                return function(*args, **dict(kwargs))
            except ComparisonUnavailable as error:
                return str(error)

        @wraps(function)
        def call(*args, **kwargs):
            result = cached(args, tuple(kwargs.items()))
            if isinstance(result, str):
                raise ComparisonUnavailable(result)
            return result

        return call

    return decorate


@dataclass(frozen=True)
class PowerGroup:
    powers: tuple[int, ...]
    tail: bool = False

    def __str__(self):
        return "Tail" if self.tail else "Pre " + " & ".join(map(str, self.powers))


def power_groups(size):
    if size < 2 or size > 4096 or size & (size - 1):
        raise ComparisonUnavailable("Comparison requires a power-of-two side from 2 to 4096.")
    depths = {}
    for q in head_powers(size):
        d = q - (q & -q).bit_length() - 1
        depths.setdefault(d, []).append(q)
    groups = tuple(PowerGroup(tuple(qs)) for _, qs in sorted(depths.items()))
    if size == 4:
        # The odd branch is constant. Only head powers have a varying even branch.
        return groups
    return (*groups, PowerGroup((tail_power(size),), True))


def canonical_partition(indices):
    flat = np.asarray(indices).ravel()
    _, first, inverse = np.unique(flat, return_index=True, return_inverse=True)
    remap = np.empty(len(first), dtype=np.uint32)
    remap[np.argsort(first)] = np.arange(len(first), dtype=np.uint32)
    return remap[inverse].reshape(indices.shape)


def _compact_partition(indices, groups):
    first = np.full(groups, indices.size, dtype=np.intp)
    np.minimum.at(first, indices.ravel(), np.arange(indices.size))
    order = np.argsort(first)
    remap = np.empty(groups, dtype=np.min_scalar_type(groups - 1))
    remap[order] = np.arange(groups, dtype=remap.dtype)
    return remap[indices], order


@dataclass(frozen=True)
class PairDomain:
    # The untwisted pre-functions determine which coordinates are interchangeable
    # across all bases. Every admissible twist is an invertible postcomposition.
    odd: np.ndarray
    even: np.ndarray
    odd_index: np.ndarray
    even_index: np.ndarray
    powers: tuple[int, ...]

    @property
    def shape(self):
        return len(self.odd), len(self.even)

    def operands(self, basic):
        odd, even = _powered_pairs(basic.N, basic.q, self.powers)
        if basic.Q:

            def twist(values):
                polynomial = np.zeros_like(values)
                for coefficient in reversed(basic.Q):
                    polynomial = (polynomial * values + coefficient) % basic.K
                return (values + 2 * values * (values - 1) * polynomial) % basic.K

            odd, even = twist(odd), twist(even)
        return odd, even

    def table(self, basic):
        return combination_table(*self.operands(basic), basic.combiner)

    def project(self, indices, size, sampling):
        field = np.empty((size, size), dtype=indices.dtype)
        columns = np.arange(size)
        for start in range(0, size, 128):
            rows = np.arange(start, min(start + 128, size))[:, None]
            if sampling == "doubled_checkerboard_opposite":
                a, b = (columns + ((columns + rows) % 2 == 0)) % size, rows
            else:
                a, b = (columns + rows) % size, (rows - columns - 1) % size
            odd = self.odd_index[np.where(a & 1, a, b) // 2]
            even = self.even_index[np.where(a & 1, b, a) // 2]
            field[start : start + len(rows)] = indices[odd, even]
        return field

    def minimum_bits(self, values):
        differences = values - values[self.half_period_indices]
        return 1 + int(nu(np.bitwise_or.reduce(differences, axis=None)))

    @cached_property
    def half_period_indices(self):
        size = 2 * len(self.odd_index)
        rows = self.odd_index[((self.odd + size // 2) % size) // 2]
        cols = self.even_index[((self.even + size // 2) % size) // 2]
        return rows[:, None], cols

    @cached_property
    def cell_counts(self):
        # Each representative stands for both operand orders and two
        # checkerboard positions per ordered pair.
        return 4 * np.bincount(self.odd_index)[:, None] * np.bincount(self.even_index)


@lru_cache(maxsize=32)
def _powered_pairs(size, power, powers):
    pre = np.array(pre_values(size, power), dtype=np.int64)
    domain = _pair_domain(size, powers)
    return pre[domain.odd], pre[domain.even]


@lru_cache(maxsize=24)
def _pair_domain(size, powers):
    pre = np.array([pre_values(size, q) for q in powers], dtype=np.int64).T

    def axis(parity):
        _, first, inverse = np.unique(pre[parity::2], axis=0, return_index=True, return_inverse=True)
        return 2 * first + parity, inverse

    odd, odd_index = axis(1)
    even, even_index = axis(0)
    return PairDomain(odd, even, odd_index, even_index, powers)


@dataclass
class Entry:
    basic: Basic
    partition: np.ndarray
    groups: int
    key: bytes

    @cached_property
    def first(self):
        flat = self.partition.ravel()
        first = np.full(self.groups, flat.size, dtype=np.intp)
        np.minimum.at(first, flat, np.arange(flat.size))
        return first.astype(np.min_scalar_type(flat.size - 1))


def _pool_bytes(pool):
    entries, bases = pool
    return sum(
        e.partition.nbytes + e.groups * np.min_scalar_type(e.partition.size - 1).itemsize + 256 for e in entries
    ) + 256 * len(bases)


@bounded_cache(6, _pool_bytes, 384 << 20)
def base_pool(size, group, max_bases, tail_twists=False, *, combiners=ORDER_COMBINERS):
    if group not in power_groups(size):
        raise ComparisonUnavailable("This power group is absent at the selected size.")
    reduced_tail = group.tail and not tail_twists
    spaces = [(group.powers[0], [], [])] if reduced_tail else [(q, *twist_space(size, q)) for q in group.powers]
    # In the erased tail every combiner returns the same surviving operand.
    combiners = combiners[:1] if group.tail else combiners
    descriptions = sum(len(combiners) * (1 << sum(bits)) for _, bits, _ in spaces)
    if descriptions > max_bases:
        raise ComparisonUnavailable(
            f"Exact all-twist union needs {descriptions:,} bases; limit is {max_bases:,}. No restricted subset was sampled."
        )
    domain = _pair_domain(size, group.powers)
    if descriptions * domain.odd.size * domain.even.size > MAX_PAIRS:
        raise ComparisonUnavailable(
            f"Exact union exceeds the {MAX_PAIRS:,} distinct operand-pair work budget; choose a smaller field or a higher power group."
        )
    all_bases, partitions = [], {}
    for q, bits, transform in spaces:
        check_preview_cancelled()
        K = size * (q & -q)
        for coordinate in product(*(range(1 << b) for b in bits)):
            check_preview_cancelled()
            Q = tuple(sum(a * transform[j][i] for i, a in enumerate(coordinate)) % K for j in range(len(transform)))
            odd, even = domain.operands(Basic(size, q, Q, combiners[0]))
            for c in combiners:
                basic = Basic(size, q, Q, c)
                all_bases.append(basic)
                table = combination_table(odd, even, c)
                groups = table.labels.size
                partition, _ = _compact_partition(table.indices, groups)
                key = partition.tobytes()
                if key not in partitions:
                    partitions[key] = Entry(
                        basic, np.frombuffer(key, dtype=partition.dtype).reshape(domain.shape), groups, key
                    )
    return tuple(partitions.values()), tuple(all_bases)


def component_model(basic):
    components = sorted(basic.components, key=lambda g: (len(g), g))
    nodes = tuple(node for component in components for node in component)
    return _model(tuple(map(len, components))), nodes


def _component_profile(entry, half_period_indices):
    labels = entry.partition.ravel()
    partners = entry.partition[half_period_indices].ravel()
    parent = np.arange(entry.groups, dtype=entry.partition.dtype)
    # Repeatedly hook the larger root to the smaller root of each edge and
    # compress paths until the connected-component labels stop changing.
    while True:
        check_preview_cancelled()
        before = parent.copy()
        np.minimum.at(parent, before[labels], before[partners])
        parent = parent[parent]
        if np.array_equal(parent, before):
            break
    counts = np.bincount(parent)
    return tuple(map(int, np.sort(counts[counts != 0])))


@lru_cache(maxsize=8)
def _profiles(size, group, max_bases, combiners):
    entries, _ = base_pool(size, group, max_bases, combiners=combiners)
    half_period_indices = _pair_domain(size, group.powers).half_period_indices
    unique = {}
    profiles = []
    for entry in entries:
        profile = _component_profile(entry, half_period_indices)
        profiles.append(unique.setdefault(profile, profile))
    return tuple(profiles)


def _multiplicity(field, entries):
    return sum(np.array_equal(field, field[e.first][e.partition.ravel()]) for e in entries)


def draw_union(entries, domain, profiles, rng):
    totals = {profile: _model(profile).total for profile in dict.fromkeys(profiles)}
    weights = list(enumerate(totals[profile] for profile in profiles))
    while True:
        check_preview_cancelled()
        i = pick(rng, weights)
        source = entries[i]
        basic = source.basic
        model, nodes = component_model(basic)
        rank, structure = model.draw(rng, anchor=nodes.index(basic.anchor))
        original = np.empty(len(nodes), dtype=np.int64)
        original[list(nodes)] = rank
        field = original[domain.table(basic).indices].ravel()
        multiplicity = _multiplicity(field, entries)
        if rng.randrange(multiplicity) == 0:
            values, modulus = _interpolated_targets(basic, _map_structure(structure, nodes))
            return basic, values, modulus, multiplicity


def partition_count(n, ordered, rows=None):
    rows = stirling(n) if rows is None else rows
    return sum(rows[n][k] * (factorial(k - 1) if ordered else 1) for k in range(1, n + 1))


def partition_draw(n, rng, ordered, rows=None):
    S = stirling(n) if rows is None else rows
    k = pick(rng, [(k, S[n][k] * (factorial(k - 1) if ordered else 1)) for k in range(1, n + 1)])
    decisions = []
    for remaining in range(n, 0, -1):
        singleton = S[remaining - 1][k - 1]
        together = k * (S[remaining - 1][k] if k < remaining else 0)
        alone = rng.randrange(singleton + together) < singleton
        decisions.append((remaining - 1, alone))
        k -= alone
    groups = []
    for node, alone in reversed(decisions):
        if alone:
            groups.append([node])
        else:
            groups[rng.randrange(len(groups))].append(node)
    if ordered:
        rng.shuffle(groups)
    rank = np.empty(n, dtype=np.int64)
    for i, nodes in enumerate(groups):
        rank[nodes] = i
    return rank


def draw_all_precision(entries, domain, profiles, rng, ordered):
    rows = stirling(max(e.groups for e in entries))
    sizes = {e.groups for e in entries} | {len(profile) for profile in profiles}
    counts = {n: partition_count(n, ordered, rows) for n in sizes}
    weights = [
        (i, counts[e.groups] - counts[len(profile)])
        for i, (e, profile) in enumerate(zip(entries, profiles, strict=True))
    ]
    while True:
        check_preview_cancelled()
        source = entries[pick(rng, weights)]
        basic = source.basic
        # Rejection conditions the uniform partition draw on full period.
        while True:
            rank = partition_draw(source.groups, rng, ordered, rows)
            if basic.full(rank):
                break
        rank = (rank - rank[basic.anchor]) % (int(rank.max()) + 1)
        field = rank[domain.table(basic).indices].ravel()
        multiplicity = _multiplicity(field, entries)
        if rng.randrange(multiplicity) == 0:
            if not ordered:
                order = list(range(int(rank.max()) + 1))
                rng.shuffle(order)
                rank = np.array(order)[rank]
                rank = (rank - rank[basic.anchor]) % len(order)
            depth = interpolation_depth(basic.nodes)
            levels = 1 << int(rank.max()).bit_length()
            return basic, rank.astype(object) << depth, levels << depth, multiplicity


def minimum_bits(basic):
    return 1 + min(int(nu(basic.nodes[a] - basic.nodes[b])) for a, b in basic.edges if a != b)


def isometric_bases(size, group, max_bases, *, combiners=ORDER_COMBINERS):
    if not group.tail:
        return base_pool(size, group, max_bases, combiners=combiners)[1]
    # At low (merging) precision all twists and odd exponent parts are
    # absorbed by global post-isometries. Valuations stabilize at r-4.
    r = size.bit_length() - 1
    powers = []
    for w in range(1, max(1, r - 4) + 1):
        u = 1
        while (1 << w) * u < r + w:
            u += 2
        powers.append((1 << w) * u)
    return tuple(Basic(size, q, (), combiners[0]) for q in powers)


def _choice_bytes(choices):
    bases = {id(basic) for basic, _, _ in choices}
    return 256 * len(bases) + sum(values.nbytes + 160 for _, values, _ in choices)


def _check_signature_budget(retained):
    if retained > SIGNATURE_BYTES:
        raise ComparisonUnavailable(
            f"Complete isometric union exceeds the {SIGNATURE_BYTES >> 20} MiB signature and witness budget; no partial union was sampled."
        )


@dataclass(frozen=True)
class EqualityWitness:
    basic: Basic
    modulus: int

    def outputs(self):
        return self.basic, np.asarray(self.basic.nodes) % self.modulus, self.modulus


@bounded_cache(8, lambda choices: len(choices) * 320)
def isometric_equalities(size, group, max_bases, *, combiners=ORDER_COMBINERS):
    bases = isometric_bases(size, group, max_bases, combiners=combiners)
    domain = _pair_domain(size, group.powers)
    result, retained = {}, 0
    for basic in bases:
        check_preview_cancelled()
        table = domain.table(basic)
        nodes = table.labels.astype(np.int64, copy=False)
        first = domain.minimum_bits(nodes[table.indices])
        for bits in range(first, int(nodes[-1]).bit_length() + 1):
            modulus = 1 << bits
            residues, inverse = np.unique(nodes % modulus, return_inverse=True)
            field, _ = _compact_partition(inverse[table.indices], len(residues))
            key = field.tobytes()
            if field.size >= 256:
                key = compress(key, level=1)
            if key not in result:
                retained += len(key) + 144
                _check_signature_budget(retained)
                result[key] = EqualityWitness(basic, modulus)
    return tuple(result.values())


@lru_cache(maxsize=128)
def isometric_coordinates(nodes, modulus):
    # Rivest parity conditions: a1 odd; even-degree coefficient sum even;
    # odd-degree sum above degree one even. Null falling factorials of
    # degree >=4 preserve these conditions, so this degree bound is complete.
    m = modulus.bit_length() - 1
    degree = 4
    while int(nu(factorial(degree))) < m:
        degree += 1
    columns = []
    anchor = nodes[0]
    for j in range(1, degree):
        if j <= 3:
            column = tuple(2 * (pow(z, j, modulus) - pow(anchor, j, modulus)) % modulus for z in nodes)
        else:
            base_degree = 2 if j % 2 == 0 else 3
            column = tuple(
                (
                    pow(z, j, modulus)
                    - pow(z, base_degree, modulus)
                    - pow(anchor, j, modulus)
                    + pow(anchor, base_degree, modulus)
                )
                % modulus
                for z in nodes
            )
        columns.append(column)
    bits, generators = image(columns, modulus)
    return bits, generators


def _orbit_key(base, generators, modulus):
    """Lexicographically minimize the anchored affine image over dyadic residues."""
    least = base.copy()
    columns = np.array(generators, dtype=np.int64).reshape(-1, len(base))
    while columns.size and np.any(columns):
        index = int(np.flatnonzero(np.any(columns, axis=0))[0])
        values = columns[:, index]
        pivot = min(np.flatnonzero(values), key=lambda i: nu(values[i]))
        depth = int(nu(values[pivot]))
        generator = columns[pivot] * pow(int(values[pivot]) >> depth, -1, modulus) % modulus
        least = (least - (least[index] >> depth) * generator) % modulus
        columns = (columns - (values >> depth)[:, None] * generator) % modulus
        # Pivot multiples that vanish in this coordinate can still change the suffix.
        columns[pivot] = (generator * (modulus >> depth)) % modulus
    return least.astype(np.min_scalar_type(modulus - 1)).tobytes()


@dataclass(frozen=True)
class IsometryJob:
    basic: Basic
    modulus: int
    bits: tuple
    generators: np.ndarray
    base: np.ndarray
    inverse: np.ndarray

    @property
    def tables(self):
        return 1 << sum(self.bits)

    @property
    def nbytes(self):
        return self.generators.nbytes + self.base.nbytes + self.inverse.nbytes + 512


def _job_bytes(buckets):
    return sum(job.nbytes for jobs in buckets for job in jobs)


@bounded_cache(8, _job_bytes)
def _isometric_jobs(size, group, max_bases, limit, offsets, combiners):
    raw_keys = set()
    if offsets is None:
        entries, _ = base_pool(size, group, max_bases, combiners=combiners)
        raw_keys = {e.key for e in entries}
        bases = isometric_bases(size, group, max_bases, combiners=combiners)
    elif group.tail and any(offsets):
        _, bases = base_pool(size, group, max_bases, True, combiners=combiners)
    else:
        _, bases = base_pool(size, group, max_bases, combiners=combiners)
    domain = _pair_domain(size, group.powers)
    buckets, partitions, checked, seen, orbits = [], {}, [], set(), set()
    retained = 0
    for basic in bases:
        check_preview_cancelled()
        table = domain.table(basic)
        indices = table.indices
        nodes = table.labels.astype(np.int64, copy=False)
        field = nodes[indices]
        first = domain.minimum_bits(field)
        precisions = (
            (first + offset for offset in offsets) if offsets is not None else range(first, int(nodes[-1]).bit_length())
        )
        for m in precisions:
            if m > 60:
                raise ComparisonUnavailable("The finite isometry window exceeds the supported integer precision.")
            modulus = 1 << m
            residues, lookup = np.unique(nodes % modulus, return_inverse=True)
            if offsets is None and len(nodes) == len(residues):
                break
            field, order = _compact_partition(lookup[indices], len(residues))
            key = field.tobytes()
            if key in raw_keys:
                continue
            if field.size >= 256:
                key = compress(key, level=1)
            if key not in partitions:
                retained += len(key) + 96
                _check_signature_budget(retained)
                partitions[key] = len(partitions)
                buckets.append([])
                checked.append(0)
            partition = partitions[key]
            # The group of polynomial isometries is closed under composition
            # with an odd affine input map. Normalize that orbit before
            # enumerating post-functions in canonical spatial group order.
            canonical = residues[order]
            differences = (canonical - canonical[0]) % modulus
            depth = int(nu(np.bitwise_or.reduce(differences, axis=None)))
            shifted = differences >> depth
            unit = int(shifted[np.flatnonzero(shifted & 1)[0]])
            multiplier = pow(unit, -1, modulus)
            normalized = (differences * multiplier) % modulus
            value_dtype = np.min_scalar_type(modulus - 1)
            signature = (partition, m, normalized.astype(value_dtype).tobytes())
            if signature in seen:
                continue
            seen.add(signature)
            retained += len(signature[2]) + 104
            _check_signature_budget(retained)
            # Cache the affine image by its numeric nodes, which are often
            # shared by many different spatial partitions and permutations.
            numeric_order = np.argsort(normalized)
            bits, generators = isometric_coordinates(tuple(map(int, normalized[numeric_order])), modulus)
            matrix = np.asarray(generators, dtype=np.int64).reshape(len(bits), len(normalized))
            matrix = matrix[:, np.argsort(numeric_order)]
            orbit = (partition, m, _orbit_key(normalized, matrix, modulus))
            if orbit in orbits:
                continue
            orbits.add(orbit)
            inverse = np.argsort(order)[lookup].astype(np.min_scalar_type(len(residues) - 1))
            job = IsometryJob(
                basic, modulus, tuple(bits), matrix.astype(value_dtype), normalized.astype(value_dtype), inverse
            )
            checked[partition] += job.tables
            if checked[partition] > limit or checked[partition] * len(residues) > MAX_PAIRS:
                raise ComparisonUnavailable(
                    f"An isometric equality partition exceeds {limit:,} tables or "
                    f"{MAX_PAIRS:,} ranks; no partial union was sampled."
                )
            retained += job.nbytes + len(orbit[2]) + 104
            _check_signature_budget(retained)
            buckets[partition].append(job)
    return tuple(tuple(bucket) for bucket in buckets)


def _enumerate_orders(jobs):
    retained = 0
    orders = {}
    for job in jobs:
        check_preview_cancelled()
        groups = len(job.base)
        rank_dtype = np.min_scalar_type(groups - 1)
        value_dtype = np.min_scalar_type(job.modulus - 1)
        matrix = job.generators.astype(np.int64)
        base = job.base.astype(np.int64)
        coefficients = product(*(range(1 << b) for b in job.bits))
        while batch := list(islice(coefficients, 512)):
            check_preview_cancelled()
            values = (base + np.array(batch, dtype=np.int64) @ matrix) % job.modulus
            ranks = np.argsort(np.argsort(values, axis=1), axis=1)
            ranks = ((ranks - ranks[:, :1]) % groups).astype(rank_dtype)
            for rank, row in zip(ranks, values, strict=True):
                key = rank.tobytes()
                if key not in orders:
                    witness = row[job.inverse].astype(value_dtype)
                    retained += len(key) + witness.nbytes + 160
                    _check_signature_budget(retained)
                    orders[key] = job.basic, witness, job.modulus
    return tuple(orders.values())


def _all_isometric_orders(size, group, max_bases, limit, offsets, combiners):
    buckets = _isometric_jobs(size, group, max_bases, limit, offsets, combiners)
    if sum(job.tables for bucket in buckets for job in bucket) > limit:
        raise ComparisonUnavailable(f"Listing the complete isometric catalogue exceeds {limit:,} tables.")
    return tuple(choice for bucket in buckets for choice in _enumerate_orders(bucket))


def isometric_window_orders(size, group, max_bases, offsets, limit, *, combiners=ORDER_COMBINERS):
    return _all_isometric_orders(size, group, max_bases, limit, offsets, combiners)


def isometric_order_extras(size, group, max_bases, limit, *, combiners=ORDER_COMBINERS):
    """List the coarse orders outside the symbolic nonmerging-order union."""
    return _all_isometric_orders(size, group, max_bases, limit, None, combiners)


@bounded_cache(16, _choice_bytes, 64 << 20)
def _isometric_bucket(size, group, max_bases, limit, offsets, combiners, index):
    return _enumerate_orders(_isometric_jobs(size, group, max_bases, limit, offsets, combiners)[index])


def _draw_isometric(entries, size, recipe, offsets, rng):
    args = (size, recipe.group, recipe.max_bases, recipe.max_isometry_tables, offsets, recipe.combiners)
    buckets = _isometric_jobs(*args)
    bounds = [min(factorial(len(bucket[0].base) - 1), sum(job.tables for job in bucket)) for bucket in buckets]
    raw_weights = _order_weights(entries)
    weights = list(enumerate([*raw_weights, *bounds]))
    # The buckets have disjoint equality partitions. Propose using an upper
    # bound on each bucket's order count, then accept exactly its occupied ranks.
    while True:
        check_preview_cancelled()
        index = pick(rng, weights)
        if index < len(entries):
            return _nonmerging_isometry(entries[index].basic, rng)
        bucket = index - len(entries)
        rank = rng.randrange(bounds[bucket])
        choices = _isometric_bucket(*args, bucket)
        if rank < len(choices):
            return choices[rank]


def draw_isometric_union(entries, size, recipe, rng):
    return _draw_isometric(entries, size, recipe, None, rng)


def _nonmerging_isometry(basic, rng):
    ranks = list(range(len(basic.nodes)))
    rng.shuffle(ranks)
    ranks = [(v - ranks[basic.anchor]) % len(ranks) for v in ranks]
    depth = interpolation_depth(basic.nodes)
    stride = 1 << max(depth + 2, max(basic.nodes).bit_length() + 1)
    modulus = 1 << (stride * (len(ranks) + 1)).bit_length()
    values = np.array([z + stride * r for z, r in zip(basic.nodes, ranks, strict=True)], dtype=object)
    return basic, values, modulus


def _minimum_tail_isometry(basic, rng):
    # The tail fills one residue progression at its first usable modulus.
    # Anchoring leaves a unique numeric table for each circular order on
    # that progression. At this modulus all pre-twists are absorbed into
    # the post-isometry, so one uniform affine-image draw is sufficient.
    modulus = basic.K
    nodes = basic.nodes
    bits, generators = isometric_coordinates(nodes, modulus)
    coefficients = [rng.randrange(1 << b) for b in bits]
    values = [
        (z - nodes[0] + sum(a * g[i] for a, g in zip(coefficients, generators, strict=True))) % modulus
        for i, z in enumerate(nodes)
    ]
    return basic, np.asarray(values), modulus


def _order_weights(entries):
    counts = {k: factorial(k - 1) for k in {entry.groups for entry in entries}}
    return [counts[entry.groups] for entry in entries]


def _pair_counts(domain, table):
    counts = np.zeros(len(table.labels), dtype=np.int64)
    np.add.at(counts, table.indices.ravel(), domain.cell_counts.ravel())
    return counts


@dataclass(frozen=True)
class ComparisonRecipe:
    group: PowerGroup
    strategy: str
    draw: int
    seed: int
    concentration: float = 1.0
    max_bases: int = MAX_BASES
    isometry_offsets: tuple[int, ...] = (0, 1, 2)
    max_isometry_tables: int = MAX_ISOMETRY_TABLES
    combiners: tuple[str, ...] = ORDER_COMBINERS

    def __post_init__(self):
        selected = set(self.combiners)
        if not selected or selected.difference(ORDER_COMBINERS):
            raise ValueError("Choose a nonempty subset of the checkerboard comparison combiners.")
        object.__setattr__(self, "combiners", tuple(c for c in ORDER_COMBINERS if c in selected))


def group_levels(strategy, counts, rng, concentration):
    k = len(counts)
    modulus = 1 << 53
    if strategy.endswith("_equal"):
        modulus = k
        values = list(range(k))
        rng.shuffle(values)
    elif strategy.endswith("_dirichlet"):
        gaps = [rng.gammavariate(concentration, 1) for _ in range(k)]
        total = sum(gaps)
        if not total or not np.isfinite(total):
            raise ComparisonUnavailable("Dirichlet concentration is below useful numerical precision.")
        gaps = [max(1, int(g / total * (modulus - k))) for g in gaps]
        # Integer positive gaps retain every group despite finite precision.
        modulus = sum(gaps)
        values = np.cumsum([0, *gaps[:-1]]).tolist()
        rng.shuffle(values)
    elif strategy.endswith("cell_mass"):
        order = list(range(k))
        rng.shuffle(order)
        values = [0] * k
        position = 0
        modulus = 2 * int(counts.sum())
        for i in order:
            values[i] = 2 * position + int(counts[i])
            position += int(counts[i])
    else:
        values = rng.sample(range(modulus), k)
    return np.array(values, dtype=np.int64), modulus


def level_statistics(values, counts, modulus, offset):
    if values.dtype == np.int64 and modulus <= 1 << 53:
        levels = np.sort(values)
        levels = levels[np.r_[True, levels[1:] != levels[:-1]]]
        gaps = np.diff(levels, append=levels[0] + modulus)
        indices = (((values / modulus + offset) % 1) * 16).astype(np.intp)
        bins = np.bincount(indices, weights=counts, minlength=16)
        return {
            "min_gap_ratio": int(gaps.min()) * len(levels) / modulus,
            "max_gap_ratio": int(gaps.max()) * len(levels) / modulus,
            "largest_bin_fraction": int(bins.max()) / int(counts.sum()),
        }
    levels = sorted(set(map(int, values)))
    gaps = [b - a for a, b in zip(levels, [*levels[1:], levels[0] + modulus], strict=True)]
    bins = [0] * 16
    for value, count in zip(values, counts, strict=True):
        bins[int(((int(value) / modulus + offset) % 1) * 16)] += int(count)
    return {
        "min_gap_ratio": min(gaps) * len(levels) / modulus,
        "max_gap_ratio": max(gaps) * len(levels) / modulus,
        "largest_bin_fraction": max(bins) / int(counts.sum()),
    }


def comparison_sample(recipe, size, sampling="checkerboard_opposite"):
    group = recipe.group
    if group not in power_groups(size):
        raise ComparisonUnavailable("This power group is absent at the selected size.")
    domain = _pair_domain(size, recipe.group.powers)
    strategy = recipe.strategy
    if size == 2:
        basic = Basic(size, group.powers[0], (), recipe.combiners[0])
        placement = np.zeros(1, dtype=np.int64), 1
        partitions = {"raw_partitions": 1, "multiplicity": 1}
    elif strategy in PRE_FUNCTION_STRATEGIES:
        rng = Random(f"comparison:{recipe.seed}:{size}:{group}:pre_function:{recipe.draw}")
        if group.tail:
            basic = Basic(size, group.powers[0], (), recipe.combiners[0])
        else:
            q = rng.choice(group.powers)
            combiner = rng.choice(recipe.combiners)
            modulus = size * (q & -q)
            # Uniform coefficients map onto the finite function image with equal-sized fibers.
            twist = tuple(rng.randrange(modulus) for _ in range(sum(twist_degree_bound(size, q))))
            basic = Basic(size, q, twist, combiner)
        placement = None
        partitions = {"raw_partitions": 1, "multiplicity": 1} if group.tail else {}
    else:
        basic, placement, partitions = _comparison_class_draw(recipe, size, domain)

    table = domain.table(basic)
    counts = _pair_counts(domain, table)
    if placement is None:
        levels_rng = Random(f"comparison-levels:{recipe.seed}:{size}:{group}:{recipe.draw}")
        placement = group_levels(strategy, counts, levels_rng, recipe.concentration)
    anchor = table.indices[domain.odd_index[-1], domain.even_index[0]]
    values, modulus = placement
    values = np.asarray(values, dtype=object)
    values = (values - values[anchor]) % modulus
    offset = Random(f"comparison-rotation:{recipe.seed}:{size}:{group}:{recipe.draw}").random()
    spec = {
        "n": size,
        "K": basic.K,
        "M": int(modulus),
        "pre": [["pow", basic.q], ["poly", _pre_polynomial(basic.Q)]],
        "combine": basic.combiner,
        "sampling": sampling,
        "checkerboard_axis": "vertical",
        "post": [["lookup", {str(z): hex(int(value)) for z, value in zip(table.labels, values, strict=True)}]],
        "color": "cmr.emergency",
        "color_offset": offset,
        "comparison_sample": {
            "strategy": STRATEGIES[strategy],
            "group": str(group),
            "combiners": list(recipe.combiners),
            "draw": recipe.draw,
            **partitions,
            **level_statistics(values, counts, modulus, offset),
            "pre_power": basic.q,
            "twist": list(basic.Q),
            "concentration": recipe.concentration,
            "isometry_offsets": list(recipe.isometry_offsets),
        },
    }
    return IndexedValues(table.labels, domain.project(table.indices, size, sampling)), values, counts, spec


def _comparison_class_draw(recipe, size, domain):
    group, strategy = recipe.group, recipe.strategy
    entries, _ = base_pool(size, group, recipe.max_bases, combiners=recipe.combiners)
    rng = Random(f"comparison:{recipe.seed}:{size}:{group}:{strategy}:{recipe.draw}")
    multiplicity = 1
    if strategy.startswith("polynomial_"):
        profiles = _profiles(size, recipe.group, recipe.max_bases, recipe.combiners)
        if strategy == "polynomial_orders":
            basic, values, modulus, multiplicity = draw_union(entries, domain, profiles, rng)
        else:
            basic, values, modulus, multiplicity = draw_all_precision(
                entries, domain, profiles, rng, strategy == "polynomial_all_orders"
            )
    elif strategy == "isometric_orders":
        basic, values, modulus = draw_isometric_union(entries, size, recipe, rng)
    elif strategy == "isometric_equalities":
        choices = isometric_equalities(size, recipe.group, recipe.max_bases, combiners=recipe.combiners)
        basic, values, modulus = choices[rng.randrange(len(choices))].outputs()
    elif strategy == "isometric_window":
        if recipe.group.tail and not any(recipe.isometry_offsets):
            basic, values, modulus = _minimum_tail_isometry(entries[0].basic, rng)
        else:
            basic, values, modulus = _draw_isometric((), size, recipe, recipe.isometry_offsets, rng)
    else:
        choice = (
            pick(rng, list(enumerate(_order_weights(entries))))
            if strategy.startswith("order_")
            else rng.randrange(len(entries))
        )
        source = entries[choice]
        basic = source.basic
        counts = _pair_counts(domain, domain.table(basic))
        values, modulus = group_levels(strategy, counts, rng, recipe.concentration)
    return basic, (values, modulus), {"raw_partitions": len(entries), "multiplicity": multiplicity}


def _pre_polynomial(Q):
    coefficients = [0, 1] + [0] * len(Q)
    for j, c in enumerate(Q):
        coefficients[j + 1] -= 2 * c
        coefficients[j + 2] += 2 * c
    return coefficients

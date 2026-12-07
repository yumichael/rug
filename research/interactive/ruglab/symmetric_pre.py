"""Exact raw partitions of shared symmetric pre-polynomials on Cartesian tiles."""

from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import islice, permutations, product
from math import comb, factorial, perm
from random import Random
from sys import getsizeof
from zlib import compress, decompress

import numpy as np

from . import sampler_comparison
from ._orders.combinatorics import pick
from ._orders.coordinates import diagonalize, image
from ._preview_work import check_preview_cancelled
from .indexed import IndexedValues, byte_lru, combination_table, combined_pairs
from .odd_odd import raw_weights
from .operations import PACKED_LOOKUP_MIN_ENTRIES, lookup_step, pack_lookup_column
from .sampler_comparison import (
    STRATEGIES,
    bounded_cache,
    function_strategies,
    group_levels,
    level_statistics,
)

CENTERS = ("0", "-1/2")
SPLIT_CENTER = "split"
CENTER_OPTIONS = (*CENTERS, SPLIT_CENTER)
CENTER_LABELS = {SPLIT_CENTER: "Split (vertical 0, horizontal -1/2)"}
FAMILIES = ("integer_coefficients", "integer_valued")
PRE_MODULUS_STRATEGIES = {
    "family_minimum": "Fixed at family minimum",
    "tile_side": "Fixed at N",
    "polynomial_minimum": "Polynomial-dependent",
}
TILE_SHAPES = ("any", "square", "diamond")
DIAMOND_COMBINERS = frozenset(("xor", "absdiff"))
OPERAND_FUNCTION_STRATEGIES = function_strategies("operand_function", "Uniform operand functions")
SYMMETRIC_STRATEGIES = {
    **{
        key: label for key, label in STRATEGIES.items() if key.startswith(("equality_", "order_")) or key == "cell_mass"
    },
    **OPERAND_FUNCTION_STRATEGIES,
}
MAX_CELLS = 224_000_000
MAX_SIGNATURE_BYTES = 96 << 20
_DIRECT_HALF_COMBINERS = frozenset(("and", "or", "add", "absdiff"))
_PRODUCTS = ("mult", "clmul")
_COMPLEMENT_INVARIANT = ("xor", "add", "absdiff")

# Finite orbit certificates from the symmetric pre-polynomial report's verify_orbits.py.
# Side -> (XOR stabilizer, ordinary product groups by parity, carryless product groups by parity).
_HALF_ORBITS = {
    32: (64, (90, 123), (79, 103)),
    64: (64, (340, 446), (272, 378)),
    128: (32, (1238, 1689), (991, 1386)),
    256: (64, (4647, 6436), (3587, 5271)),
    512: (64, (17578, 24962), (13499, 20056)),
    1024: (64, (67592, 96502), (50838, 77250)),
    2048: (64, (259768, 375379), (194251, 298760)),
    4096: (64, (1004348, 1465621), (745754, 1160993)),
}


@dataclass(frozen=True)
class SymmetricPreRecipe:
    center: str
    polynomial_family: str
    extra_pre_bits: int
    combiners: tuple[str, ...]
    strategy: str
    draw: int
    seed: int
    concentration: float
    max_cells: int
    pre_modulus_strategy: str = "family_minimum"
    tile_shape: str = "any"


def minimum_pre_modulus(size, center, family):
    """Smallest dyadic modulus attaining the requested Cartesian axis periods."""
    if size < 2 or size & (size - 1) or center not in CENTER_OPTIONS or family not in FAMILIES:
        raise ValueError("Choose a dyadic side of at least 2 and a known center and polynomial family.")
    if size == 2 and center == SPLIT_CENTER:
        raise symmetric_empty("At side 2, split-center reflection forces horizontal period 1.")
    if family == "integer_valued" or size == 2:
        return 2
    return size if center == "-1/2" else 2 * size


def symmetric_empty(detail):
    return sampler_comparison.ComparisonUnavailable(f"Empty sampling space. {detail}")


def symmetric_limit(detail):
    return sampler_comparison.ComparisonUnavailable(f"Computational limit. {detail}")


def symmetric_unsupported(detail):
    return sampler_comparison.ComparisonUnavailable(f"Unsupported configuration. {detail}")


def _reflection_indices(size, center):
    x = np.arange(size)
    return np.minimum(x, (-x - (center == "-1/2")) % size)


def _orbit_half_shift(positions):
    return np.roll(positions, len(positions) // 2)[: int(positions.max()) + 1]


def _newton_values(x, center, width, modulus):
    t = x * (x + (center == "-1/2"))
    value = 1
    result = []
    for j in range(width):
        result.append(value)
        value = value * (t - j * (j + (center == "-1/2"))) % modulus
    return result


@lru_cache(maxsize=64)
def coefficient_space(size, center, modulus):
    """Independent dyadic coordinates for orbit values of period dividing size."""
    if size < 1 or size & (size - 1) or center not in CENTERS:
        raise ValueError("Choose a positive dyadic side and a known center.")
    if modulus < 2 or modulus & (modulus - 1):
        raise ValueError("Choose a dyadic pre-modulus of at least 2.")
    # Newton products with j factors are divisible at every integer by
    # (2j)! (half center) or (2j)!/2 (zero center, j > 0).
    m = modulus.bit_length() - 1
    width = 1
    while 2 * width - width.bit_count() - (center == "0") < m:
        width += 1

    # The forward difference under x -> x+size has degree below 2*width.
    # Vanishing modulo K on 2*width-1 consecutive integers is sufficient.
    samples = range(2 * width - 1)
    values = [_newton_values(x, center, width, modulus) for x in samples]
    shifted = [_newton_values(x + size, center, width, modulus) for x in samples]
    differences = [tuple((b[j] - a[j]) % modulus for a, b in zip(values, shifted, strict=True)) for j in range(width)]
    constraints, transform = diagonalize(differences, modulus)
    orbits = size // 2 + (center == "0")
    rows = [_newton_values(x, center, width, modulus) for x in range(orbits)]
    columns = []
    for j in range(width):
        factor = 1 << constraints[j] if j < len(constraints) else 1
        columns.append(tuple(factor * sum(v * transform[i][j] for i, v in enumerate(row)) % modulus for row in rows))
    bits, generators = image(columns, modulus)
    return tuple(bits), tuple(generators)


def _coefficient_batches(generators, bits, modulus, count):
    matrix = np.asarray(generators, dtype=np.int64)
    shifts = np.cumsum([0, *bits[:-1]])
    masks = np.array([(1 << b) - 1 for b in bits], dtype=np.int64)
    for start in range(0, count, 512):
        ranks = np.arange(start, min(start + 512, count), dtype=np.int64)[:, None]
        # Machine-word wrap preserves the low bits for these dyadic moduli.
        yield (((ranks >> shifts) & masks) @ matrix) % modulus


def _residue_words(modulus, orbits):
    yield from product(range(modulus), repeat=orbits)


def _operand_space(size, center, family, modulus):
    count, batches = _operand_batches(size, center, family, modulus)
    return count, (tuple(map(int, word)) for batch in batches for word in batch)


def _residue_batches(modulus, orbits):
    words = _residue_words(modulus, orbits)
    while block := list(islice(words, 512)):
        yield np.asarray(block, dtype=np.int64)


def _operand_batches(size, center, family, modulus):
    orbits = size // 2 + (center == "0")
    if family == "integer_valued":
        return modulus**orbits, _residue_batches(modulus, orbits)
    bits, generators = coefficient_space(size, center, modulus)
    count = 1 << sum(bits)
    return count, _coefficient_batches(generators, bits, modulus, count)


@dataclass(frozen=True)
class Witness:
    operands: tuple[int, ...]
    combiner: str
    groups: int


@dataclass(frozen=True, slots=True)
class _PackedWitness:
    operands: bytes
    combiner: str
    groups: int


@dataclass(frozen=True)
class _CoefficientCatalogue:
    partitions: dict[bytes, _PackedWitness]
    buckets: tuple[tuple[int, tuple[_PackedWitness, ...]], ...]
    nbytes: int


def _partition_key(raw):
    if len(raw) >= 256:
        packed = compress(raw, level=1)
        if len(packed) < len(raw):
            return b"\x01" + packed
    return b"\x00" + raw


def partition_labels(key, groups):
    data = decompress(key[1:]) if key[0] else key[1:]
    return np.frombuffer(data, dtype=np.min_scalar_type(groups - 1))


def _active_combiners(combiners):
    # Operand complement exchanges AND and OR at every fixed modulus.
    return tuple(c for c in combiners if c != "or" or "and" not in combiners)


def _signature_budget_error():
    return symmetric_limit(
        f"Exact symmetric union exceeds the {MAX_SIGNATURE_BYTES >> 20} MiB partition budget. Choose a smaller scope."
    )


@bounded_cache(8, lambda catalogue: catalogue.nbytes, MAX_SIGNATURE_BYTES)
def _coefficient_catalogue(size, center, family, modulus, combiners, max_cells, tile_shape="any"):
    """Enumerate the complete fixed-precision union on the reflection triangle."""
    if not 2 <= modulus <= 1 << 32 or modulus & (modulus - 1):
        raise symmetric_limit("The fixed-modulus catalogue supports up to 32 pre bits.")
    count, batches = _operand_batches(size, center, family, modulus)
    orbits = size // 2 + (center == "0")
    half = size // 2
    contracted, _ = _operand_batches(half, center, family, modulus)
    if count == contracted:
        raise symmetric_empty("No polynomial yields the requested least axis periods.")
    common_parity = center == "-1/2" and family == "integer_coefficients"
    jobs = tuple(
        (c, c in _COMPLEMENT_INVARIANT, common_parity and c not in _PRODUCTS) for c in _active_combiners(combiners)
    )
    candidates = sum((count - contracted) >> (complement + parity) for _, complement, parity in jobs)
    if candidates * (orbits * (orbits + 1) // 2) > max_cells:
        raise symmetric_limit(
            f"Exact symmetric union exceeds the {max_cells:,}-cell work limit. Choose a smaller side or fewer pre bits."
        )
    rows, cols = np.triu_indices(orbits)
    positions = _reflection_indices(size, center)
    partner = _orbit_half_shift(positions)
    shift_rows, shift_cols = np.minimum(partner[rows], partner[cols]), np.maximum(partner[rows], partner[cols])
    shifted = shift_rows * (2 * orbits - shift_rows - 1) // 2 + shift_cols
    result = {}
    retained = 0
    operand_dtype = np.min_scalar_type(modulus - 1)
    for batch in batches:
        check_preview_cancelled()
        words = batch[np.any(batch[:, positions[:half]] != batch[:, positions[half:]], axis=1)]
        for combiner, complement, parity in jobs:
            values = words
            # A common low bit leaves the five non-product partitions invariant.
            if parity:
                values = values[(values[:, 0] & 1) == 0]
            if complement:
                values = values[values[:, 0] < modulus // 2]
            if not len(values):
                continue
            raw = combined_pairs(values[:, rows], values[:, cols], combiner)
            if tile_shape != "any":
                keep = np.all(raw == raw[:, shifted], axis=1) == (tile_shape == "diamond")
                raw, values = raw[keep], values[keep]
                if not len(raw):
                    continue
            canonical, counts = _canonical_tables(raw)
            for dtype, lower, upper in ((np.uint8, 0, 256), (np.uint16, 256, 65536), (np.uint32, 65536, 1 << 32)):
                selected = np.flatnonzero((counts > lower) & (counts <= upper))
                if not len(selected):
                    continue
                labels = canonical[selected].astype(dtype)
                for key_array, index in zip(labels, selected, strict=True):
                    key = _partition_key(key_array.tobytes())
                    if key not in result:
                        word = values[index].astype(operand_dtype).tobytes()
                        witness = _PackedWitness(word, combiner, int(counts[index]))
                        # Account for the dictionary entry and bucket reference as well as their objects.
                        retained += getsizeof(key) + getsizeof(witness) + getsizeof(word) + 72
                        if retained > MAX_SIGNATURE_BYTES:
                            raise _signature_budget_error()
                        result[key] = witness
    if not result:
        raise symmetric_empty("No selected combiner yields the requested tile shape and axis periods.")
    groups = {}
    for witness in result.values():
        groups.setdefault(witness.groups, []).append(witness)
    buckets = tuple((k, tuple(entries)) for k, entries in sorted(groups.items()))
    return _CoefficientCatalogue(result, buckets, retained)


def partition_pool(size, center, family, modulus, combiners, max_cells):
    return _coefficient_catalogue(size, center, family, modulus, combiners, max_cells).partitions


def _canonical_tables(values):
    """Label each raw pair table in first-occurrence order."""
    width = values.shape[1]
    positions = np.arange(width)
    order = np.argsort(values, axis=1, kind="stable")
    sorted_values = np.take_along_axis(values, order, axis=1)
    starts = np.empty(values.shape, dtype=bool)
    starts[:, 0] = True
    starts[:, 1:] = sorted_values[:, 1:] != sorted_values[:, :-1]
    runs = np.maximum.accumulate(np.where(starts, positions, 0), axis=1)
    first = np.empty_like(order)
    np.put_along_axis(first, order, np.take_along_axis(order, runs, axis=1), axis=1)
    labels = np.cumsum(first == positions, axis=1) - 1
    return np.take_along_axis(labels, first, axis=1), labels[:, -1] + 1


def _residue_catalogue_bytes(catalogue):
    return sum(entries.nbytes for _, buckets in catalogue for _, entries in buckets)


@bounded_cache(16, _residue_catalogue_bytes, MAX_SIGNATURE_BYTES)
def _residue_tables(modulus, max_width, combiners, max_cells):
    """Complete raw tables over ordered lists of distinct operand values."""
    if modulus > 256 or max_width * (max_width + 1) // 2 > 256:
        raise symmetric_limit("The shared residue catalogue supports up to 256 codes and reduced table cells.")
    active = _active_combiners(combiners)
    work_per_assignment = 2 * len(active) - sum(c in _COMPLEMENT_INVARIANT for c in active)
    work = sum(perm(modulus, k) * (k * (k + 1) // 2) for k in range(2, max_width + 1))
    if work * work_per_assignment // 2 > max_cells:
        raise symmetric_limit(
            f"Exact symmetric union exceeds the {max_cells:,}-cell work limit. Choose fewer pre bits or combiners."
        )
    operands = np.arange(modulus, dtype=np.int64)
    tables = {c: combination_table(operands, operands, c).indices for c in active}
    catalogue = []
    retained = 0
    for k in range(2, max_width + 1):
        check_preview_cancelled()
        left, right = np.triu_indices(k)
        result = {}
        work_bytes = 0
        assignments = permutations(range(modulus), k)
        while block := list(islice(assignments, 1024)):
            check_preview_cancelled()
            words = np.asarray(block)
            for code, (combiner, table) in enumerate(tables.items()):
                # Complement pairs contain exactly one assignment in this half.
                selected = (
                    np.flatnonzero(words[:, 0] < modulus // 2)
                    if combiner in _COMPLEMENT_INVARIANT
                    else np.arange(len(words))
                )
                values = words[selected]
                canonical, _ = _canonical_tables(table[values[:, left], values[:, right]])
                for key, index in zip(*np.unique(canonical.astype(np.uint8), axis=0, return_index=True), strict=True):
                    signature = key.tobytes()
                    if signature not in result:
                        witness = bytes((code, *block[selected[index]]))
                        work_bytes += getsizeof(signature) + getsizeof(witness) + 64
                        if retained + work_bytes > MAX_SIGNATURE_BYTES:
                            raise _signature_budget_error()
                        result[signature] = witness
        groups = {}
        for key, witness in result.items():
            groups.setdefault(max(key) + 1, bytearray()).extend(witness)
        buckets = tuple(
            (count, np.frombuffer(packed, dtype=np.uint8).reshape(-1, k + 1))
            for count, packed in sorted(groups.items())
        )
        retained += sum(entries.nbytes for _, entries in buckets)
        catalogue.append((k, buckets))
    return tuple(catalogue)


def _set_partitions(size, groups):
    """Number of partitions into a prescribed small number of nonempty blocks."""
    if groups > size:
        return 0
    return sum((-1) ** j * comb(groups, j) * (groups - j) ** size for j in range(groups + 1)) // factorial(groups)


def _integer_valued_draw(size, center, modulus, combiners, orders, max_cells, rng):
    positions = _reflection_indices(size, center).tolist()
    orbit_count = max(positions) + 1
    half = size // 2
    half_orbits = int(_reflection_indices(half, center).max()) + 1
    pairs = tuple((a, b) for a, b in zip(positions[:half], positions[half:], strict=True) if a != b)
    choices = []
    raw_count = 0
    for width, buckets in _residue_tables(modulus, min(modulus, orbit_count), combiners, max_cells):
        spatial = _set_partitions(orbit_count, width) - _set_partitions(half_orbits, width)
        for groups, entries in buckets:
            count = spatial * len(entries)
            raw_count += count
            choices.append(((width, groups, entries), count * (factorial(groups - 1) if orders else 1)))
    width, groups, entries = pick(rng, choices)
    code, *operands = map(int, entries[rng.randrange(len(entries))])
    active = _active_combiners(combiners)
    while True:
        check_preview_cancelled()
        labels = [rng.randrange(width) for _ in range(orbit_count)]
        if len(set(labels)) == width and any(labels[a] != labels[b] for a, b in pairs):
            break
    first = {}
    word = tuple(operands[first.setdefault(label, len(first))] for label in labels)
    return Witness(word, active[code], groups), raw_count


def _binary_draw(size, center, combiners, orders, rng):
    positions = _reflection_indices(size, center)
    half = size // 2
    orbits = int(positions.max()) + 1
    half_orbits = int(_reflection_indices(half, center).max()) + 1
    bipartitions = (1 << (orbits - 1)) - (1 << (half_orbits - 1))
    types = []
    for equivalents, groups, orientations in (
        (("and", "or", "mult", "clmul"), 2, 2),
        (("xor", "absdiff"), 2, 1),
        (("add",), 3, 1),
    ):
        selected = next((c for c in equivalents if c in combiners), None)
        if selected is not None:
            types.append((selected, groups, orientations))
    count = bipartitions * sum(orientations for _, _, orientations in types)
    combiner, groups, orientations = pick(
        rng, [(item, item[2] * (factorial(item[1] - 1) if orders else 1)) for item in types]
    )
    while True:
        check_preview_cancelled()
        bits = rng.getrandbits(orbits - 1) << 1
        if any(
            (bits >> a ^ bits >> b) & 1
            for a, b in zip(positions[:half].tolist(), positions[half:].tolist(), strict=True)
        ):
            break
    if orientations == 2 and rng.randrange(2):
        bits ^= (1 << orbits) - 1
    return Witness(tuple((bits >> i) & 1 for i in range(orbits)), combiner, groups), count


def _half_minimum_draw(size, combiners, orders, rng):
    bits, generators = coefficient_space(size, "-1/2", size)
    width = size // 2
    code_count = 1 << (sum(bits) - 2)
    types = []
    for combiner in _active_combiners(combiners):
        if combiner in _PRODUCTS:
            _, mult, clmul = _HALF_ORBITS[size]
            groups_by_parity = mult if combiner == "mult" else clmul
            types.extend(((combiner, groups, parity), code_count) for parity, groups in enumerate(groups_by_parity))
        else:
            stabilizer = 2 if combiner in ("add", "absdiff") else 1
            if combiner == "xor":
                stabilizer = _HALF_ORBITS[size][0]
            groups = 2 * width - 1 if combiner == "add" else width
            types.append(((combiner, groups, 0), code_count // stabilizer))
    if orders and not _DIRECT_HALF_COMBINERS.issuperset(combiners):
        # Accept with probability (groups-1)! / (largest-1)!. The first
        # failed factor ends the trial, even for million-group product tables.
        largest = max(entry[1] for entry, _ in types)
        while True:
            combiner, groups, parity = pick(rng, types)
            if all(rng.randrange(k) == 0 for k in range(largest - 1, groups - 1, -1)):
                break
    else:
        weights = raw_weights(tuple(sorted({entry[1] for entry, _ in types}))) if orders else {}
        combiner, groups, parity = pick(rng, [(entry, count * weights.get(entry[1], 1)) for entry, count in types])
    matrix = np.asarray(generators, dtype=np.int64)
    while True:
        check_preview_cancelled()
        coefficients = np.asarray([rng.getrandbits(b) for b in bits])
        word = (coefficients @ matrix) % size
        # The half-shift toggles the top bit of every code or of none.
        if word[0] != word[-1]:
            operands = tuple((int(v) & ~1) + parity for v in word)
            return Witness(operands, combiner, groups), sum(count for _, count in types)


def _tile_combiner_pool(recipe, size, modulus):
    """Certify which combiners can produce a diagonal half-shift."""
    diamond = DIAMOND_COMBINERS
    if recipe.center != "-1/2":
        diamond = diamond - {"xor"}
        if modulus == 2:
            diamond = frozenset()
    if modulus is not None and recipe.polynomial_family == "integer_coefficients" and modulus < (1 << (size // 2)):
        diamond = diamond - {"absdiff"}
    two_orbits = size == 2 or (size == 4 and recipe.center == "-1/2")
    if two_orbits:
        # The half-shift exchanges the two reflection orbits.
        diamond = DIAMOND_COMBINERS
    if recipe.tile_shape == "diamond":
        candidates = tuple(c for c in recipe.combiners if c in diamond)
        if not candidates:
            raise symmetric_empty("The selected combiners cannot produce a diamond at these settings.")
        return candidates, "diamond"
    if recipe.tile_shape == "square" and diamond.isdisjoint(recipe.combiners):
        return recipe.combiners, "any"
    if recipe.tile_shape == "square" and two_orbits:
        candidates = tuple(c for c in recipe.combiners if c not in DIAMOND_COMBINERS)
        if not candidates:
            raise symmetric_empty("The selected combiners yield only diamonds on these two reflection orbits.")
        return candidates, "any"
    return recipe.combiners, recipe.tile_shape


def _operand_word_sampler(size, center, family, modulus):
    positions = _reflection_indices(size, center)
    shift = _orbit_half_shift(positions)
    if family == "integer_valued":

        def draw_residues(rng):
            return np.fromiter((rng.randrange(modulus) for _ in shift), dtype=np.int64, count=len(shift))

        draw_word = draw_residues
    else:
        bits, generators = coefficient_space(size, center, modulus)
        matrix = np.asarray(generators, dtype=np.int64)

        def draw_coefficients(rng):
            coordinates = np.array([rng.randrange(1 << width) for width in bits], dtype=np.int64)
            return coordinates @ matrix % modulus

        draw_word = draw_coefficients

    def draw(rng):
        while True:
            word = draw_word(rng)
            if np.any(word != word[shift]):
                return word[positions]

    return draw


def _split_periods(shift_y, shift_x, y, x, combiner):
    # Each bit is visible in at least one opposite coordinate if that coordinate
    # supplies a 1 for AND or a 0 for OR. The other combiners distinguish
    # operands given at least two distinct opposite codes.
    if combiner == "and":
        mask_y, mask_x = np.bitwise_or.reduce(x), np.bitwise_or.reduce(y)
    elif combiner == "or":
        mask_y, mask_x = ~np.bitwise_and.reduce(x), ~np.bitwise_and.reduce(y)
    else:
        return True
    return bool(np.any(shift_y & mask_y) and np.any(shift_x & mask_x))


def _is_diamond(y, x, half, shift_y, shift_x, combiner):
    if combiner == "xor":
        mask = shift_y[0]
        return bool(mask and np.all(shift_y == mask) and np.all(shift_x == mask))
    if combiner == "absdiff":
        sums_y = y[:half] + y[half:]
        sums_x = x[:half] + x[half:]
        return bool(np.all(sums_y == sums_y[0]) and np.all(sums_x == sums_y[0]))
    return False


def _residue_diamond_draw(size, center, modulus, combiners, rng):
    centers = CENTERS if center == SPLIT_CENTER else (center,)
    positions = tuple(_reflection_indices(size, axis) for axis in centers)
    shifts = tuple(_orbit_half_shift(axis) for axis in positions)
    fixed = tuple(np.flatnonzero(shift == np.arange(len(shift))) for shift in shifts)
    pairs = tuple(np.flatnonzero(np.arange(len(shift)) < shift) for shift in shifts)
    has_fixed = any(len(axis) for axis in fixed)
    # Each diamond determines one action. Give each action the same proposal
    # mass and retain it in proportion to the number of eligible orbit words.
    choices = [(name, modulus - 1 if name == "xor" else 2 * modulus - 1) for name in combiners]
    pair_count = sum(map(len, pairs))
    maximum = (modulus - has_fixed) ** pair_count
    for _ in range(4096):
        check_preview_cancelled()
        name = pick(rng, choices)
        if name == "xor":
            action = rng.randrange(1, modulus)
            lower, width = 0, modulus
        else:
            action = rng.randrange(2 * modulus - 1)
            if has_fixed and action % 2:
                continue
            lower = max(0, action - modulus + 1)
            width = min(modulus - 1, action) - lower + 1
            if rng.randrange(maximum) >= width**pair_count:
                continue
        words = []
        for axis, shift, fixed_indices, first in zip(positions, shifts, fixed, pairs, strict=True):
            word = np.empty(len(shift), dtype=np.int64)
            values = np.fromiter((lower + rng.randrange(width) for _ in first), dtype=np.int64, count=len(first))
            word[first] = values
            word[shift[first]] = values ^ action if name == "xor" else action - values
            word[fixed_indices] = action // 2
            if np.all(word[first] == word[shift[first]]):
                break
            words.append(word[axis])
        else:
            return name, None, words[0], words[-1]
    raise symmetric_limit("No proposal qualified in 4,096 diamond operand-function draws at these settings.")


def _uniform_operand_draw(recipe, size, modulus, rng):
    combiners, tile_shape = _tile_combiner_pool(recipe, size, modulus)
    if (
        tile_shape == "square"
        and recipe.center == "-1/2"
        and recipe.polynomial_family == "integer_coefficients"
        and modulus in (size, 2 * size)
    ):
        combiners = tuple(c for c in combiners if c != "xor")
        if not combiners:
            raise symmetric_empty("No selected combiner gives a square at this coefficient precision.")
    if tile_shape == "diamond" and recipe.polynomial_family == "integer_valued":
        return _residue_diamond_draw(size, recipe.center, modulus, combiners, rng)
    split = recipe.center == SPLIT_CENTER
    y_draw = _operand_word_sampler(size, "0" if split else recipe.center, recipe.polynomial_family, modulus)
    x_draw = _operand_word_sampler(size, "-1/2", recipe.polynomial_family, modulus) if split else y_draw
    half = size // 2
    # Reject whole proposals so conditioning also weights each combiner by its
    # probability of keeping the requested periods and shape.
    for _ in range(4096):
        check_preview_cancelled()
        combiner = rng.choice(combiners)
        y = y_draw(rng)
        x = x_draw(rng) if split else y
        shift_y, shift_x = y[:half] ^ y[half:], x[:half] ^ x[half:]
        if split and not _split_periods(shift_y, shift_x, y, x, combiner):
            continue
        if tile_shape == "any" or _is_diamond(y, x, half, shift_y, shift_x, combiner) == (tile_shape == "diamond"):
            return combiner, None, y, x
    raise symmetric_limit("No proposal qualified in 4,096 operand-function draws at these settings.")


def symmetric_pre_sample(recipe, size):
    if recipe.pre_modulus_strategy not in PRE_MODULUS_STRATEGIES or recipe.tile_shape not in TILE_SHAPES:
        raise symmetric_unsupported("Choose a known pre-modulus strategy and fundamental tile shape.")
    minimum = minimum_pre_modulus(size, recipe.center, recipe.polynomial_family)
    operand_functions = recipe.strategy in OPERAND_FUNCTION_STRATEGIES
    if recipe.pre_modulus_strategy == "polynomial_minimum":
        if operand_functions:
            raise symmetric_unsupported("Uniform operand functions require a fixed pre-modulus.")
        if size != 2 or recipe.center != "-1/2":
            from .symmetric_dependent import dependent_draw

            return dependent_draw(recipe, size)
    base = size if recipe.pre_modulus_strategy == "tile_side" else minimum
    modulus = base << recipe.extra_pre_bits
    if modulus < minimum:
        raise symmetric_empty(f"Evaluation modulus {modulus} is below the family minimum {minimum}.")
    if modulus > 1 << 32:
        raise symmetric_limit("The fixed-modulus sampler supports up to 32 pre bits.")
    if size == 2 and recipe.center == "-1/2":
        if recipe.tile_shape != "any":
            raise symmetric_empty("Choose Any to display the constant side-2 tile.")
        draw_key = _draw_key(recipe, size, modulus)
        rng = Random(f"symmetric-operand-function:{draw_key}")
        value = rng.randrange(modulus) if operand_functions else 0
        combiner = rng.choice(recipe.combiners) if operand_functions else recipe.combiners[0]
        operands = np.full(size, value, dtype=np.int64)
        count = None if operand_functions else 1
        return _sample_from_operands(recipe, size, modulus, base, draw_key, combiner, count, operands, operands)
    if operand_functions:
        draw_key = _draw_key(recipe, size, modulus)
        rng = Random(f"symmetric-operand-function:{draw_key}")
        operands = _uniform_operand_draw(recipe, size, modulus, rng)
        return _sample_from_operands(recipe, size, modulus, base, draw_key, *operands)
    combiners, tile_shape = _tile_combiner_pool(recipe, size, modulus)
    if recipe.center == "-1/2" and recipe.polynomial_family == "integer_coefficients" and modulus in (size, 2 * size):
        if tile_shape == "square":
            combiners = tuple(c for c in combiners if c != "xor")
            if not combiners:
                raise symmetric_empty("No selected combiner gives a square at this coefficient precision.")
            if modulus < (1 << (size // 2)) or "absdiff" not in combiners:
                tile_shape = "any"
        elif tile_shape == "diamond" and combiners == ("xor",):
            tile_shape = "any"
    effective = replace(
        recipe, combiners=combiners, tile_shape=tile_shape, extra_pre_bits=(modulus // minimum).bit_length() - 1
    )
    orders = recipe.strategy.startswith("order_")
    draw_key = _draw_key(recipe, size, modulus)
    rng = Random(f"symmetric-pre:{draw_key}:{orders}")
    if tile_shape != "any" and recipe.polynomial_family == "integer_valued":
        from .symmetric_shapes import residue_shape_draw

        operands = residue_shape_draw(effective, size, modulus, orders, rng)
        return _sample_from_operands(recipe, size, modulus, base, draw_key, *operands)
    if tile_shape == "any" and recipe.polynomial_family == "integer_valued" and modulus in (4, 8, 16):
        from .residue_orbits import residue_orbit_draw, unordered_residue_draw

        if modulus in (4, 8):
            draw = residue_orbit_draw(effective, size, modulus, orders, rng)
            if draw is not None:
                return _sample_from_operands(recipe, size, modulus, base, draw_key, *draw)
        if recipe.center != SPLIT_CENTER:
            draw = unordered_residue_draw(size, recipe.center, modulus, combiners, "any", orders, rng, recipe.max_cells)
            return _sample_from_operands(recipe, size, modulus, base, draw_key, *draw)
    split_lattice = recipe.center == SPLIT_CENTER and modulus > minimum and bool({"and", "or"}.intersection(combiners))
    if tile_shape == "any" and recipe.polynomial_family == "integer_coefficients" and not split_lattice:
        from .coefficient_orbits import coefficient_orbit_draw

        draw = coefficient_orbit_draw(effective, size, modulus, orders, rng)
        if draw is not None:
            name, count, y, x = draw
            vertical = y[_reflection_indices(size, "0" if recipe.center == SPLIT_CENTER else recipe.center)]
            horizontal = x[_reflection_indices(size, "-1/2")] if recipe.center == SPLIT_CENTER else vertical
            return _sample_from_operands(recipe, size, modulus, base, draw_key, name, count, vertical, horizontal)
    if recipe.center == SPLIT_CENTER:
        from .symmetric_split import split_pre_draw

        draw = split_pre_draw(effective, size, modulus, orders, rng, split_lattice)
        return _sample_from_operands(recipe, size, modulus, base, draw_key, *draw)
    if modulus == 2 and tile_shape == "any":
        witness, count = _binary_draw(size, recipe.center, combiners, orders, rng)
    elif recipe.polynomial_family == "integer_valued":
        if combiners == ("xor",) and modulus > 8:
            from .symmetric_dependent import fixed_xor_draw

            operands = fixed_xor_draw(size, recipe.center, modulus, tile_shape, orders, rng, recipe.max_cells)
            return _sample_from_operands(recipe, size, modulus, base, draw_key, *operands)
        witness, count = _integer_valued_draw(size, recipe.center, modulus, combiners, orders, recipe.max_cells, rng)
    elif (
        recipe.center == "-1/2"
        and recipe.polynomial_family == "integer_coefficients"
        and modulus == size
        and (size in _HALF_ORBITS or _DIRECT_HALF_COMBINERS.issuperset(combiners))
    ):
        witness, count = _half_minimum_draw(size, combiners, orders, rng)
    elif (
        recipe.center == "-1/2"
        and recipe.polynomial_family == "integer_coefficients"
        and modulus == 2 * size
        and size >= 32
    ):
        from .symmetric_coefficients import half_plus1_draw, half_plus1_supported

        if half_plus1_supported(size):
            witness, count = half_plus1_draw(size, combiners, orders, rng)
        else:
            raise symmetric_limit("The direct half-centered +1 sampler supports sides up to 4096.")
    elif (
        recipe.center == "-1/2"
        and recipe.polynomial_family == "integer_coefficients"
        and modulus == 4 * size
        and size >= 32
    ):
        from .symmetric_coefficients import half_plus2_draw, half_plus2_supported

        if half_plus2_supported(size, tile_shape):
            witness, count = half_plus2_draw(size, combiners, tile_shape, orders, rng, recipe.max_cells)
        else:
            raise symmetric_limit(
                f"Exact symmetric union exceeds the {recipe.max_cells:,}-cell work limit. Choose a smaller side or fewer pre bits."
            )
    elif (
        recipe.center == "0"
        and recipe.polynomial_family == "integer_coefficients"
        and tile_shape == "any"
        and size >= 16
        and effective.extra_pre_bits <= 2
    ):
        from .symmetric_coefficients import center0_orbit_draw, center0_orbit_supported

        if center0_orbit_supported(size, effective.extra_pre_bits):
            witness, count = center0_orbit_draw(
                size, effective.extra_pre_bits, combiners, orders, rng, recipe.max_cells
            )
        else:
            catalogue = _coefficient_catalogue(
                size, recipe.center, recipe.polynomial_family, modulus, combiners, recipe.max_cells, tile_shape
            )
            count = len(catalogue.partitions)
            weights = raw_weights(tuple(groups for groups, _ in catalogue.buckets)) if orders else {}
            entries = pick(
                rng, [(entries, len(entries) * weights.get(groups, 1)) for groups, entries in catalogue.buckets]
            )
            entry = entries[rng.randrange(len(entries))]
            word = np.frombuffer(entry.operands, dtype=np.min_scalar_type(modulus - 1))
            witness = Witness(tuple(map(int, word)), entry.combiner, entry.groups)
    else:
        catalogue = _coefficient_catalogue(
            size, recipe.center, recipe.polynomial_family, modulus, combiners, recipe.max_cells, tile_shape
        )
        count = len(catalogue.partitions)
        weights = raw_weights(tuple(groups for groups, _ in catalogue.buckets)) if orders else {}
        entries = pick(rng, [(entries, len(entries) * weights.get(groups, 1)) for groups, entries in catalogue.buckets])
        entry = entries[rng.randrange(len(entries))]
        word = np.frombuffer(entry.operands, dtype=np.min_scalar_type(modulus - 1))
        witness = Witness(tuple(map(int, word)), entry.combiner, entry.groups)
    positions = _reflection_indices(size, recipe.center)
    operands = np.asarray(witness.operands, dtype=np.int64)[positions]
    return _sample_from_operands(recipe, size, modulus, base, draw_key, witness.combiner, count, operands, operands)


def _draw_key(recipe, size, modulus):
    # Share equality draws across spacing strategies.
    scope = f"{recipe.center}:{recipe.polynomial_family}:{modulus}:{recipe.combiners}"
    return f"{recipe.seed}:{size}:{scope}:{recipe.draw}"


@bounded_cache(12, lambda result: result[0].nbytes + result[1].nbytes, 64 << 20)
def _half_pair_table(width, step, residue, combiner, cell_weight):
    operands = residue + step * np.arange(width, dtype=np.int64)
    table = combination_table(operands, operands, combiner)
    return table, cell_weight * np.bincount(table.indices.ravel())


@byte_lru(16, 32 << 20, lambda column: len(column[1]))
def _half_lookup_keys(width, step, residue, combiner, cell_weight):
    table, _ = _half_pair_table(width, step, residue, combiner, cell_weight)
    return pack_lookup_column(table.labels)


def _symmetric_levels(recipe, counts, draw_key):
    k = len(counts)
    if k == 1:
        return np.zeros(1, dtype=np.int64), 1
    rng = Random(f"symmetric-levels:{draw_key}")
    if k < 4096:
        return group_levels(recipe.strategy, counts, rng, recipe.concentration)
    generator = np.random.Generator(np.random.PCG64(rng.getrandbits(128)))
    modulus = 1 << 53
    if recipe.strategy.endswith("_equal"):
        return generator.permutation(k), k
    if recipe.strategy.endswith("_iid"):
        return generator.choice(modulus, k, replace=False), modulus
    if recipe.strategy.endswith("cell_mass"):
        order = generator.permutation(k)
        weights = counts[order]
        levels = np.empty(k, dtype=np.int64)
        levels[order] = 2 * np.cumsum(weights) - weights
        return levels, 2 * int(counts.sum())
    gaps = generator.gamma(recipe.concentration, size=k)
    total = gaps.sum()
    if not total or not np.isfinite(total):
        raise sampler_comparison.ComparisonUnavailable("Dirichlet concentration is below useful numerical precision.")
    steps = np.maximum(1, (gaps / total * (modulus - k)).astype(np.int64))
    levels = np.cumsum(steps) - steps
    generator.shuffle(levels)
    return levels, int(steps.sum())


def _sample_from_operands(
    recipe, size, modulus, base, draw_key, combiner, count, vertical, horizontal, witness_axes=None
):
    packed_keys = None
    if (
        recipe.center == "-1/2"
        and recipe.polynomial_family == "integer_coefficients"
        and recipe.pre_modulus_strategy != "polynomial_minimum"
        and modulus == size
    ):
        parity = int(vertical[0]) & 1
        table, counts = _half_pair_table(size // 2, 2, parity, combiner, 4)
        if len(table.labels) >= PACKED_LOOKUP_MIN_ENTRIES:
            packed_keys = _half_lookup_keys(size // 2, 2, parity, combiner, 4)
        row_codes = col_codes = vertical >> 1
    elif (
        recipe.center == "-1/2"
        and recipe.polynomial_family == "integer_coefficients"
        and recipe.pre_modulus_strategy != "polynomial_minimum"
        and modulus == 2 * size
        and size >= 8
    ):
        is_branch_b = ((int(vertical[1]) - int(vertical[0])) & 4) == 0
        if is_branch_b:
            residue, step, width, weight, shift = int(vertical[0]) & 7, 8, size // 4, 16, 3
        else:
            residue, step, width, weight, shift = int(vertical[0]) & 3, 4, size // 2, 4, 2
        table, counts = _half_pair_table(width, step, residue, combiner, weight)
        if len(table.labels) >= PACKED_LOOKUP_MIN_ENTRIES:
            packed_keys = _half_lookup_keys(width, step, residue, combiner, weight)
        row_codes = col_codes = vertical >> shift
    else:
        rows, row_codes = np.unique(vertical, return_inverse=True)
        cols, col_codes = (rows, row_codes) if vertical is horizontal else np.unique(horizontal, return_inverse=True)
        table = combination_table(rows, cols, combiner)
        populations = np.multiply.outer(np.bincount(row_codes), np.bincount(col_codes))
        counts = np.zeros(len(table.labels), dtype=np.int64)
        np.add.at(counts, table.indices.ravel(), populations.ravel())
    indices = table.indices[row_codes[:, None], col_codes]
    levels, color_modulus = _symmetric_levels(recipe, counts, draw_key)
    levels = (levels - levels[indices[0, 0]]) % color_modulus
    offset = Random(f"symmetric-rotation:{draw_key}").random()
    spec = {
        "n": size,
        "K": modulus,
        "M": color_modulus,
        "combine": combiner,
        "sampling": "full",
        "post": [lookup_step(table.labels, levels, packed_keys)],
        "color": "cmr.emergency",
        "color_offset": offset,
        "symmetric_pre_sample": {
            "center": recipe.center,
            "polynomial_family": recipe.polynomial_family,
            "strategy": SYMMETRIC_STRATEGIES[recipe.strategy],
            "combiners": list(recipe.combiners),
            "draw": recipe.draw,
            "minimum_K": minimum_pre_modulus(size, recipe.center, recipe.polynomial_family),
            "base_K": base,
            "pre_modulus_strategy": recipe.pre_modulus_strategy,
            "tile_shape": recipe.tile_shape,
            **({"raw_partitions": count} if count is not None else {}),
            **level_statistics(levels, counts, color_modulus, offset),
        },
    }
    if vertical is horizontal:
        spec["pre"] = _operand_lookup(size, vertical)
    else:
        y, x = witness_axes if witness_axes is not None else (vertical, horizontal)
        spec["pre_axes"] = {"x": _operand_lookup(len(x), x), "y": _operand_lookup(len(y), y)}
        spec["symmetric_pre_sample"]["axis_centers"] = {"x": "-1/2", "y": "0"}
    return IndexedValues(table.labels, indices), levels, counts, spec


def _operand_lookup(size, values):
    return [["mod", size], ["lookup", {str(i): hex(int(value)) for i, value in enumerate(values)}]]

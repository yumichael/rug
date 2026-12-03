"""Exact raw partitions of shared symmetric pre-polynomials on Cartesian tiles."""

from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from math import factorial
from random import Random
from sys import getsizeof

import numpy as np

from . import sampler_comparison
from ._orders.combinatorics import pick
from ._orders.coordinates import diagonalize, image
from .indexed import IndexedValues, combination_table
from .odd_odd import raw_weights
from .sampler_comparison import (
    STRATEGIES,
    _compact_partition,
    bounded_cache,
    group_levels,
    level_statistics,
)

CENTERS = ("0", "-1/2")
FAMILIES = ("integer_coefficients", "integer_valued")
SYMMETRIC_STRATEGIES = {
    key: label for key, label in STRATEGIES.items() if key.startswith(("equality_", "order_")) or key == "cell_mass"
}
MAX_CELLS = 16_000_000
MAX_SIGNATURE_BYTES = 48 << 20
_DIRECT_HALF_COMBINERS = frozenset(("and", "or", "add", "absdiff"))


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


def minimum_pre_modulus(size, center, family):
    """Smallest dyadic modulus attaining the requested Cartesian axis periods."""
    if size < 2 or size & (size - 1) or center not in CENTERS or family not in FAMILIES:
        raise ValueError("Choose a dyadic side of at least 2 and a known center and polynomial family.")
    if size == 2 and center == "-1/2":
        raise sampler_comparison.ComparisonUnavailable("Reflection about -1/2 rules out least period 2.")
    if family == "integer_valued" or size == 2:
        return 2
    return 2 * size if center == "0" else size


def _reflection_indices(size, center):
    x = np.arange(size)
    return np.minimum(x, (-x - (center == "-1/2")) % size)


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


def _coefficient_words(generators, bits, modulus):
    matrix = np.asarray(generators, dtype=np.int64)
    for coefficients in product(*(range(1 << b) for b in bits)):
        # Machine-word wrap preserves the low bits for these dyadic moduli.
        yield tuple(map(int, (np.asarray(coefficients) @ matrix) % modulus))


def _residue_words(modulus, orbits):
    yield from product(range(modulus), repeat=orbits)


def _operand_space(size, center, family, modulus):
    orbits = size // 2 + (center == "0")
    if family == "integer_valued":
        return modulus**orbits, _residue_words(modulus, orbits)
    bits, generators = coefficient_space(size, center, modulus)
    return 1 << sum(bits), _coefficient_words(generators, bits, modulus)


@dataclass(frozen=True)
class Witness:
    operands: tuple[int, ...]
    combiner: str
    groups: int


def _partition_bytes(key, word):
    # Allow for the dictionary entry, key and witness headers, and operand data.
    return len(key) + 256 + getsizeof(word) + sum(getsizeof(value) for value in word if value > 256)


@bounded_cache(
    8, lambda pool: sum(_partition_bytes(key, item.operands) for key, item in pool.items()), MAX_SIGNATURE_BYTES
)
def partition_pool(size, center, family, modulus, combiners, max_cells):
    """Enumerate the complete fixed-precision union on the reflection triangle."""
    if not 2 <= modulus <= 1 << 32 or modulus & (modulus - 1):
        raise sampler_comparison.ComparisonUnavailable("Choose dyadic pre-precision from 1 to 32 bits.")
    count, words = _operand_space(size, center, family, modulus)
    orbits = size // 2 + (center == "0")
    half = size // 2
    # Operand complement exchanges AND and OR at every fixed modulus.
    active = tuple(c for c in combiners if c != "or" or "and" not in combiners)
    if count * (orbits * (orbits + 1) // 2) * len(active) > max_cells:
        raise sampler_comparison.ComparisonUnavailable(
            f"Exact symmetric union exceeds the {max_cells:,}-cell work limit. Choose a smaller side or fewer pre bits."
        )
    rows, cols = np.triu_indices(orbits)
    positions = _reflection_indices(size, center)
    result = {}
    retained = 0
    for word in words:
        if all(word[a] == word[b] for a, b in zip(positions[:half], positions[half:], strict=True)):
            continue
        values, codes = np.unique(np.asarray(word, dtype=np.int64), return_inverse=True)
        left, right = codes[rows], codes[cols]
        for combiner in active:
            # Complement preserves XOR and absolute-difference partitions.
            if combiner in ("xor", "absdiff") and word[0] >= modulus // 2:
                continue
            table = combination_table(values, values, combiner)
            groups = len(table.labels)
            canonical, _ = _compact_partition(table.indices[left, right], groups)
            key = canonical.tobytes()
            if key not in result:
                retained += _partition_bytes(key, word)
                if retained > MAX_SIGNATURE_BYTES:
                    raise sampler_comparison.ComparisonUnavailable(
                        "Exact symmetric union exceeds the 48 MiB partition budget. Choose a smaller scope."
                    )
                result[key] = Witness(word, combiner, groups)
    if not result:
        raise sampler_comparison.ComparisonUnavailable("No polynomial yields the requested least axis periods.")
    return result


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
    # Half the words have full period, and the common low bit leaves these
    # four partitions invariant. ADD and ABSDIFF also identify complements.
    code_count = 1 << (sum(bits) - 2)
    types = []
    for combiner in combiners:
        if combiner == "or" and "and" in combiners:
            continue
        groups = 2 * width - 1 if combiner == "add" else width
        count = code_count if combiner in ("and", "or") else code_count // 2
        types.append(((combiner, groups), count))
    weights = raw_weights(tuple(sorted({groups for (_, groups), _ in types}))) if orders else {}
    combiner, groups = pick(rng, [(entry, count * weights.get(entry[1], 1)) for entry, count in types])
    matrix = np.asarray(generators, dtype=np.int64)
    while True:
        coefficients = np.asarray([rng.getrandbits(b) for b in bits])
        word = (coefficients @ matrix) % size
        # The half-shift toggles the top bit of every code or of none.
        if word[0] != word[-1]:
            return Witness(tuple(int(v) & ~1 for v in word), combiner, groups), sum(count for _, count in types)


def symmetric_pre_sample(recipe, size):
    minimum = minimum_pre_modulus(size, recipe.center, recipe.polynomial_family)
    modulus = minimum << recipe.extra_pre_bits
    scope = f"{recipe.center}:{recipe.polynomial_family}:{modulus}:{recipe.combiners}"
    # Share an equality draw across spacing strategies. Order draws use a
    # distinct stream with the factorial weighting appropriate to that space.
    orders = recipe.strategy.startswith("order_")
    draw_key = f"{recipe.seed}:{size}:{scope}:{recipe.draw}"
    rng = Random(f"symmetric-pre:{draw_key}:{orders}")
    if modulus == 2:
        witness, count = _binary_draw(size, recipe.center, recipe.combiners, orders, rng)
    elif (
        recipe.center == "-1/2"
        and recipe.polynomial_family == "integer_coefficients"
        and recipe.extra_pre_bits == 0
        and _DIRECT_HALF_COMBINERS.issuperset(recipe.combiners)
    ):
        witness, count = _half_minimum_draw(size, recipe.combiners, orders, rng)
    else:
        entries = tuple(
            partition_pool(
                size, recipe.center, recipe.polynomial_family, modulus, recipe.combiners, recipe.max_cells
            ).values()
        )
        count = len(entries)
        if orders:
            weights = raw_weights(tuple(sorted({item.groups for item in entries})))
            witness = pick(rng, [(item, weights[item.groups]) for item in entries])
        else:
            witness = entries[rng.randrange(count)]
    values, codes = np.unique(np.asarray(witness.operands, dtype=np.int64), return_inverse=True)
    table = combination_table(values, values, witness.combiner)
    positions = _reflection_indices(size, recipe.center)
    coordinates = codes[positions]
    indices = table.indices[coordinates[:, None], coordinates]
    populations = np.bincount(coordinates)
    counts = np.zeros(len(table.labels), dtype=np.int64)
    np.add.at(counts, table.indices.ravel(), np.multiply.outer(populations, populations).ravel())
    levels, color_modulus = group_levels(
        recipe.strategy, counts, Random(f"symmetric-levels:{draw_key}"), recipe.concentration
    )
    levels = (levels - levels[indices[0, 0]]) % color_modulus
    offset = Random(f"symmetric-rotation:{draw_key}").random()
    spec = {
        "n": size,
        "K": modulus,
        "M": color_modulus,
        "pre": [["mod", size], ["lookup", {str(x): hex(witness.operands[i]) for x, i in enumerate(positions)}]],
        "combine": witness.combiner,
        "sampling": "full",
        "post": [["lookup", {str(z): hex(int(value)) for z, value in zip(table.labels, levels, strict=True)}]],
        "color": "cmr.emergency",
        "color_offset": offset,
        "symmetric_pre_sample": {
            "center": recipe.center,
            "polynomial_family": recipe.polynomial_family,
            "strategy": SYMMETRIC_STRATEGIES[recipe.strategy],
            "combiners": list(recipe.combiners),
            "draw": recipe.draw,
            "minimum_K": minimum,
            "raw_partitions": count,
            **level_statistics(levels, counts, color_modulus, offset),
        },
    }
    return IndexedValues(table.labels, indices), levels, counts, spec

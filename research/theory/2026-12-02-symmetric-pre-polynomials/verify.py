"""Independent bounded checks for the symmetric pre-polynomial report."""

from itertools import combinations, product
from math import comb
from random import Random

import numpy as np
from ruglab import evaluate, periods
from ruglab.exploration import sample_field, symmetric_pre_catalogue
from ruglab.odd_odd import ODD_COMBINERS
from ruglab.operations import combine
from ruglab.sampler_comparison import ComparisonUnavailable
from ruglab.symmetric_pre import (
    CENTERS,
    FAMILIES,
    MAX_CELLS,
    SYMMETRIC_STRATEGIES,
    _binary_draw,
    _half_minimum_draw,
    _integer_valued_draw,
    _operand_space,
    minimum_pre_modulus,
    partition_labels,
    partition_pool,
)


def canonical(values):
    seen = {}
    return tuple(seen.setdefault(int(value), len(seen)) for value in values)


def raw_key(word, combiner):
    operands = np.array(word, dtype=object)
    raw = combine(combiner, operands[:, None], operands)
    return canonical(raw[np.triu_indices(len(word))])


def pool_key(key, groups):
    return tuple(partition_labels(key, groups).tolist())


def orbit_positions(side, center):
    return [min(x, ((-x if center == "0" else -1 - x) % side)) for x in range(side)]


def exact_period(word, positions):
    half = len(positions) // 2
    return any(word[positions[i]] != word[positions[i + half]] for i in range(half))


def brute_integer_coefficients(side, center, modulus):
    """Close the monomial span on all K residues before imposing the period."""
    nodes = tuple(x * (x if center == "0" else x + 1) % modulus for x in range(modulus))
    # The product over the distinct nodes is a monic null polynomial.
    functions = {(0,) * modulus}
    for degree in range(len(set(nodes))):
        generator = tuple(pow(t, degree, modulus) for t in nodes)
        if generator in functions:
            continue
        multiples = [tuple(a * value % modulus for value in generator) for a in range(modulus)]
        functions = {
            tuple((a + b) % modulus for a, b in zip(word, vector, strict=True))
            for word in functions
            for vector in multiples
        }
    orbits = side // 2 + (center == "0")
    return {
        tuple(word[i % modulus] for i in range(orbits))
        for word in functions
        if all(word[i] == word[(i + side) % modulus] for i in range(modulus))
    }


def verify_fixed_precision():
    cases = words_checked = 0
    for side, center, modulus in product((4, 8), CENTERS, (2, 4, 8, 16, 32)):
        expected = brute_integer_coefficients(side, center, modulus)
        count, words = _operand_space(side, center, "integer_coefficients", modulus)
        actual = set(words)
        assert count == len(actual) and actual == expected, (side, center, modulus)
        at_minimum = minimum_pre_modulus(side, center, "integer_coefficients")
        positions = orbit_positions(side, center)
        assert any(exact_period(word, positions) for word in actual) == (modulus >= at_minimum)
        cases += 1
        words_checked += count
    for center, family in product(CENTERS, FAMILIES):
        side = 8
        positions = orbit_positions(side, center)
        previous = set()
        for offset in (0, 1):
            modulus = minimum_pre_modulus(side, center, family) << offset
            orbit_count = max(positions) + 1
            words = (
                brute_integer_coefficients(side, center, modulus)
                if family == "integer_coefficients"
                else product(range(modulus), repeat=orbit_count)
            )
            expected = {
                raw_key(word, combiner)
                for word in words
                if exact_period(word, positions)
                for combiner in ODD_COMBINERS
            }
            pool = partition_pool(side, center, family, modulus, ODD_COMBINERS, MAX_CELLS)
            actual = {pool_key(key, entry.groups) for key, entry in pool.items()}
            assert actual == expected and previous <= actual
            previous = actual
    print(f"Checked {words_checked:,} distinct integer-coefficient maps in {cases} exact module comparisons.")


def verify_binary():
    rng = Random(0)
    checks = 0
    for side, center in product((4, 8), CENTERS):
        positions = orbit_positions(side, center)
        words = [
            word for word in product((0, 1), repeat=max(positions) + 1) if exact_period(word, positions)
        ]
        per_combiner = {c: {raw_key(word, c) for word in words} for c in ODD_COMBINERS}
        for length in range(1, 8):
            for subset in combinations(ODD_COMBINERS, length):
                expected = set.union(*(per_combiner[c] for c in subset))
                for orders in (False, True):
                    witness, count = _binary_draw(side, center, subset, orders, rng)
                    assert count == len(expected)
                    assert witness.combiner in subset and raw_key(witness.operands, witness.combiner) in expected
                    checks += 1
    print(f"Checked {checks:,} binary equality and order draws across every nonempty combiner subset.")


def verify_half_minimum():
    checks = 0
    rng = Random(2)
    combiners = ("and", "or", "add", "absdiff")
    for size in (4, 8, 16, 32):
        for length in range(1, 5):
            for subset in combinations(combiners, length):
                pool = partition_pool(size, "-1/2", "integer_coefficients", size, subset, MAX_CELLS)
                keys = {pool_key(key, entry.groups) for key, entry in pool.items()}
                for orders in (False, True):
                    witness, count = _half_minimum_draw(size, subset, orders, rng)
                    assert count == len(keys)
                    assert raw_key(witness.operands, witness.combiner) in keys
                    checks += 1
    print(f"Checked {checks:,} direct half-centered minimum-modulus draws through side 32.")


def verify_integer_valued_tables():
    checks = 0
    rng = Random(3)
    for center, modulus in product(CENTERS, (4, 8)):
        size = 8
        positions = orbit_positions(size, center)
        expected = {
            raw_key(word, combiner)
            for word in product(range(modulus), repeat=max(positions) + 1)
            if exact_period(word, positions)
            for combiner in ODD_COMBINERS
        }
        # Check the partition image independently of the random draw.
        for ordered in (False, True):
            for _ in range(16):
                witness, count = _integer_valued_draw(size, center, modulus, ODD_COMBINERS, ordered, MAX_CELLS, rng)
                assert count == len(expected)
                assert raw_key(witness.operands, witness.combiner) in expected
                checks += 1
    for center in CENTERS:
        size, modulus = 4, 4
        positions = orbit_positions(size, center)
        words = tuple(
            word for word in product(range(modulus), repeat=max(positions) + 1) if exact_period(word, positions)
        )
        per_combiner = {c: {raw_key(word, c) for word in words} for c in ODD_COMBINERS}
        for length in range(1, 8):
            for subset in combinations(ODD_COMBINERS, length):
                expected = set.union(*(per_combiner[c] for c in subset))
                witness, count = _integer_valued_draw(size, center, modulus, subset, False, MAX_CELLS, rng)
                assert count == len(expected)
                assert witness.combiner in subset and raw_key(witness.operands, witness.combiner) in expected
                checks += 1
    print(f"Checked {checks:,} multilevel integer-valued draws against exhaustive small fields.")


def binomial(x, j):
    return comb(x, j) if x >= 0 else (-1) ** j * comb(j - x - 1, j)


def symmetric_lift(word, positions, center, modulus):
    size = len(positions)
    degree = size * modulus.bit_length() - 1
    differences = [word[i] for i in positions]
    coefficients = []
    for _ in range(degree + 1):
        coefficients.append(differences[0])
        differences = [(differences[(i + 1) % size] - value) % (2 * modulus) for i, value in enumerate(differences)]
    assert not any(differences)

    def witness(x):
        reflected = -x if center == "0" else -1 - x
        twice = sum(c * (binomial(x, j) + binomial(reflected, j)) for j, c in enumerate(coefficients))
        assert twice % 2 == 0
        return twice // 2

    return witness


def verify_lifts_and_equivalences():
    rng = Random(1)
    checks = 0
    for size, center, modulus in product((4, 8, 16), CENTERS, (2, 4, 8)):
        positions = orbit_positions(size, center)
        for _ in range(4):
            word = tuple(rng.randrange(modulus) for _ in range(max(positions) + 1))
            witness = symmetric_lift(word, positions, center, modulus)
            for x in range(-2 * size, 2 * size):
                assert witness(x) % modulus == word[positions[x % size]]
                checks += 1
    for side in (4, 8, 16, 32):
        triangular = tuple(x * (x + 1) % side for x in range(side))
        odd_square = tuple((2 * x + 1) ** 2 % (4 * side) for x in range(side))
        for combiner in ODD_COMBINERS:
            assert (raw_key(triangular, combiner) == raw_key(odd_square, combiner)) == (
                combiner not in ("mult", "clmul")
            )
    print(f"Checked {checks:,} polynomial lift evaluations and the odd-square equivalences through side 32.")


def xor_span(vectors):
    span = frozenset({0})
    for v in vectors:
        span |= frozenset(v ^ u for u in span)
    return span


def gaussian_subspaces(dimension, rank):
    if not 0 <= rank <= dimension:
        return 0
    result = 1
    for i in range(rank):
        result = result * ((1 << (dimension - i)) - 1) // ((1 << (i + 1)) - 1)
    return result


def verify_xor_kernels():
    for size, center in product((4, 8), CENTERS):
        positions = orbit_positions(size, center)
        dimension = max(positions)
        basis = (0, *(1 << i for i in range(dimension)))
        half = size // 2
        shift = xor_span(basis[positions[i]] ^ basis[positions[i + half]] for i in range(half))
        subspaces = {frozenset({0})}
        for v in range(1, 1 << dimension):
            subspaces.update(u | frozenset(x ^ v for x in u) for u in tuple(subspaces))
        kernels = [u for u in subspaces if not shift <= u]
        keys = {raw_key(tuple(min(x ^ v for v in u) for x in basis), "xor") for u in kernels}
        assert len(keys) == len(kernels)
        shift_dimension = len(shift).bit_length() - 1
        assert len(keys) == sum(
            gaussian_subspaces(dimension, j) - gaussian_subspaces(dimension - shift_dimension, j - shift_dimension)
            for j in range(dimension + 1)
        )
        pool = partition_pool(size, center, "integer_valued", 1 << dimension, ("xor",), MAX_CELLS)
        assert keys == {pool_key(key, entry.groups) for key, entry in pool.items()}
        print(f"Side {size}, center {center}: {len(keys)} unrestricted XOR classes.")


def verify_sample_fields():
    catalogue = symmetric_pre_catalogue(draws=2)
    checks = 0
    for center, family, strategy in product(CENTERS, FAMILIES, SYMMETRIC_STRATEGIES):
        for combiners in (ODD_COMBINERS, *((c,) for c in ODD_COMBINERS)):
            recipe = catalogue.build(center, family, 0, strategy, 0, combiners)
            field = sample_field(recipe, 8, "full", centered=True)
            result = evaluate(field.spec)
            assert np.array_equal(result.values, field.values.expand())
            assert periods(result, certified_torus=True) == (8, 8)
            assert result.values[4, 4] == 0
            assert canonical(result.values.flat) == canonical(result.stages["z0"].flat)
            checks += 1
    direct = symmetric_pre_catalogue(max_cells=1).build(
        "-1/2", "integer_coefficients", 0, "equality_equal", 0, ("or", "add", "absdiff")
    )
    result = evaluate(sample_field(direct, 128, "full").spec)
    assert periods(result, certified_torus=True) == (128, 128)
    print("Verified a side-128 direct draw with the enumeration budget set to one cell.")
    print(f"Checked {checks:,} native fields for all nonmerging strategies, equality partitions, and periods.")


def print_counts():
    print("side,center,family,+0 bits,+1 bit,+2 bits")
    for size, center, family in product((4, 8, 16), CENTERS, FAMILIES):
        results = []
        for offset in range(3):
            modulus = minimum_pre_modulus(size, center, family) << offset
            try:
                if family == "integer_valued" and modulus > 2:
                    _, count = _integer_valued_draw(
                        size, center, modulus, ODD_COMBINERS, False, MAX_CELLS, Random(0)
                    )
                else:
                    count = len(partition_pool(size, center, family, modulus, ODD_COMBINERS, MAX_CELLS))
            except ComparisonUnavailable:
                results.append("over budget")
            else:
                results.append(str(count))
        print(",".join([str(size), center, family, *results]))


if __name__ == "__main__":
    verify_fixed_precision()
    verify_binary()
    verify_half_minimum()
    verify_integer_valued_tables()
    verify_lifts_and_equivalences()
    verify_xor_kernels()
    verify_sample_fields()
    print_counts()

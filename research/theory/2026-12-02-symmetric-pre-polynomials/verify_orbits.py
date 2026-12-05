"""Recompute the half-centered orbit certificates and compare with exhaustive small unions."""

from argparse import ArgumentParser
from itertools import combinations
from math import comb
from pathlib import Path
from random import Random
from resource import RUSAGE_SELF, getrusage
from time import perf_counter

import jupytext
import numpy as np
from ruglab.indexed import combination_table
from ruglab.odd_odd import ODD_COMBINERS
from ruglab.symmetric_pre import MAX_CELLS, _HALF_ORBITS, _half_minimum_draw, _partition_key, partition_pool
from verify import raw_key


def newton_basis(width):
    """Return the valuation of each live digit and its binomial basis on consecutive codes."""
    precision = width.bit_length() - 1
    valuations = [0]
    j = 1
    while (depth := 2 * j - 1 - j.bit_count()) < precision:
        valuations.append(depth)
        j += 1
    basis = np.array([[comb(x, j) % width for x in range(width)] for j in range(len(valuations))])
    return valuations, basis


def affine_lifts(old, width):
    """Enumerate every polynomial lift of each lower affine map, retaining exactly the affine lifts."""
    half = width // 2
    valuations, basis = newton_basis(width)
    # Each live Newton digit has one free top bit, including newly live digits.
    digits = np.arange(len(valuations))
    choices = (np.arange(1 << len(digits))[:, None] >> digits) & 1
    corrections = (choices @ (basis[:, :half] & 1)) & 1
    x = np.arange(half)
    result = []
    for word in old:
        differences = word
        coefficients = []
        for _ in valuations:
            coefficients.append(int(differences[0]) % half)
            differences = np.diff(differences)
        baseline = ((coefficients @ basis[:, :half]) // half) & 1
        top = corrections ^ baseline
        # The top output bit is affine iff its values at 0 and the unit
        # vectors predict its value on the whole lower cube.
        predicted = np.repeat(top[:, :1], half, axis=1)
        for bit in range(half.bit_length() - 1):
            unit = 1 << bit
            predicted[:, (x & unit) != 0] ^= (top[:, unit] ^ top[:, 0])[:, None]
        good = top[np.all(top == predicted, axis=1)]
        lower = word + half * good
        result.extend(np.column_stack((lower, lower ^ half)))
    return result


def product_certificate(width, combiner, parity):
    """Count polynomial automorphisms of one product equality table."""
    valuations, basis = newton_basis(width)
    operands = 2 * np.arange(width) + parity
    table = combination_table(operands, operands, combiner)
    labels = table.indices
    multiplicity = np.bincount(labels.ravel())[labels]
    fingerprints = np.stack((np.diag(multiplicity), multiplicity.sum(axis=1), (multiplicity**2).sum(axis=1)), axis=1)
    _, colors = np.unique(fingerprints, axis=0, return_inverse=True)

    def extend(j, word):
        if j == len(valuations):
            if not np.array_equal(colors, colors[word]):
                return 0
            if np.array_equal(word, np.arange(width)):
                return 1
            moved = labels[word[:, None], word]
            image = np.empty(len(table.labels), dtype=labels.dtype)
            image[labels] = moved
            return int(np.array_equal(image[labels], moved))
        count = 0
        # At input j the next binomial basis value is one. Its image
        # determines this digit; every later basis term still vanishes.
        for value in np.flatnonzero(colors == colors[j]):
            digit = (int(value) - int(word[j])) % width
            if digit % (1 << valuations[j]) or (j == 1 and digit % 2 == 0):
                continue
            count += extend(j + 1, (word + digit * basis[j]) % width)
        return count

    return extend(0, np.zeros(width, dtype=np.int64)), len(table.labels)


def verify_certificates():
    affine = [np.array([0, 1]), np.array([1, 0])]
    for precision in range(2, 12):
        width = 1 << precision
        side = 2 * width
        affine = affine_lifts(affine, width)
        if side < 32:
            continue
        product_groups = []
        for name in ("mult", "clmul"):
            groups = []
            for parity in (0, 1):
                stabilizer, count = product_certificate(width, name, parity)
                assert stabilizer == 1, (side, name, parity, stabilizer)
                groups.append(count)
            product_groups.append(tuple(groups))
        counts = (len(affine), *product_groups)
        assert counts == _HALF_ORBITS[side], (side, counts)
        assert len({width, 2 * width - 1, *product_groups[0], *product_groups[1]}) == 6
        print(f"Side {side}: XOR stabilizer {len(affine)}, product group counts {product_groups}.")


def verify_subsets():
    rng = Random(17)
    for size in (32, 64):
        per_combiner = {}
        for name in ODD_COMBINERS:
            pool = partition_pool(size, "-1/2", "integer_coefficients", size, (name,), MAX_CELLS)
            per_combiner[name] = pool.keys()
        for length in range(1, len(ODD_COMBINERS) + 1):
            for subset in combinations(ODD_COMBINERS, length):
                expected = set().union(*(per_combiner[name] for name in subset))
                for orders in (False, True):
                    witness, count = _half_minimum_draw(size, subset, orders, rng)
                    assert count == len(expected)
                    assert witness.combiner in subset
                    labels = np.asarray(
                        raw_key(witness.operands, witness.combiner), dtype=np.min_scalar_type(witness.groups - 1)
                    )
                    assert 1 + int(labels.max()) == witness.groups
                    assert _partition_key(labels.tobytes()) in per_combiner[witness.combiner]
        print(f"Side {size}: checked all 127 subsets in both weighting modes.")


def benchmark_page(side, draws, strategy, center, family, extra):
    """Run the final Explore cell in a fresh process with only the requested overrides."""
    notebook = Path(__file__).resolve().parents[2] / "interactive/notebooks/explore.py"
    cells = jupytext.read(notebook).cells
    namespace = {}
    exec(cells[0].source, namespace)
    namespace["display"] = lambda view: None
    gallery = namespace["recipe_gallery"]
    catalogue = namespace["symmetric_pre_catalogue"]
    overrides = {"draws": draws, **({"strategies": (strategy,)} if strategy else {})}
    settings = {"center": (center,), "polynomial_family": (family,), "extra_pre_bits": (extra,)}
    namespace["recipe_gallery"] = lambda source, **kwargs: gallery(
        source, **(kwargs | {"field_sizes": (side,), "selected_parameters": settings})
    )
    namespace["symmetric_pre_catalogue"] = lambda **kwargs: catalogue(**(kwargs | overrides))
    started = perf_counter()
    exec(cells[-1].source, namespace)
    image = namespace["symmetric_pre_view"].children[1].value
    specs = namespace["symmetric_pre_specs"]
    assert bytes(image).startswith(b"\x89PNG") and len(specs) == draws
    print(
        f"{center} {family} +{extra}, side {side}, {draws} panels: {perf_counter() - started:.3f}s, "
        f"process peak RSS {getrusage(RUSAGE_SELF).ru_maxrss:,} (bytes on macOS)."
    )


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark", type=int, metavar="SIDE")
    parser.add_argument("--draws", type=int, default=64)
    parser.add_argument("--strategy")
    parser.add_argument("--center", default="-1/2")
    parser.add_argument("--family", default="integer_coefficients")
    parser.add_argument("--extra", type=int, default=0)
    args = parser.parse_args()
    if args.benchmark:
        benchmark_page(args.benchmark, args.draws, args.strategy, args.center, args.family, args.extra)
    else:
        verify_certificates()
        verify_subsets()

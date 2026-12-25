"""Check the direct function proposals independently of their color assignments."""

from collections import Counter
from itertools import pairwise, product
from math import ceil

import numpy as np
import pytest
from ruglab.exploration import odd_odd_catalogue, sample_field, sampler_comparison_catalogue, symmetric_pre_catalogue
from ruglab.odd_odd import ODD_COMBINERS, Witness, partition_pool, pre_spaces
from ruglab.sampler_comparison import base_pool, canonical_partition, power_groups
from ruglab.studio import evaluate, periods, recipe_gallery
from ruglab.symmetric_pre import coefficient_space


def test_checkerboard_coefficient_proposals_have_equal_fibers():
    size = 16
    for group in power_groups(size)[:-1]:
        _, bases = base_pool(size, group, 4096)
        for q in group.powers:
            valuation = (q & -q).bit_length() - 1
            modulus = size << valuation
            k = modulus.bit_length() - 1
            width = max(0, ceil((k - 1) / q) - 1) + max(0, ceil((k - 1) / (valuation + 2)) - 1)
            powered = [pow(x, q, modulus) for x in range(size)]
            functions = Counter(
                tuple((t + 2 * t * (t - 1) * sum(c * t**j for j, c in enumerate(coeffs))) % modulus for t in powered)
                for coeffs in product(range(modulus), repeat=width)
            )
            assert functions.keys() == {base.pre for base in bases if base.q == q}
            assert len(set(functions.values())) == 1


@pytest.mark.parametrize("combiner", ODD_COMBINERS)
def test_odd_ranks_cover_each_valuation_and_raw_partition(combiner):
    period = 16
    rows, cols = np.triu_indices(period)
    supports = set()
    for space in pre_spaces(period, product_tail=combiner in ("mult", "clmul")):
        modulus = period << (space.w + 2)
        # On this small coset, every twist reduces to a constant Q(1).
        expected = {
            tuple((t + 2 * t * (t - 1) * c) % modulus for t in powered)
            for q in range(1 << space.w, period << space.w, 2 << space.w)
            for powered in [[pow(x, q, modulus) for x in range(1, 2 * period, 2)]]
            for c in range(period // 2)
        }
        actual = set()
        for rank in range(space.count):
            q, twist = space.unrank(rank)
            witness = Witness(q, twist, combiner)
            actual.add(tuple(map(int, 1 + (modulus // period) * witness.codes(period))))
            field = witness.tile(period).indices
            assert np.any(field != field[::-1]) and np.any(field != field[:, ::-1])
            supports.add(tuple(canonical_partition(field[rows, cols])))
        assert len(actual) == space.count
        assert actual == expected
    assert supports == {
        tuple(canonical_partition(entry.witness.tile(period).indices[rows, cols]))
        for entry in partition_pool(period, (combiner,), False, 10_000_000).values()
    }


@pytest.mark.parametrize("center", ("0", "-1/2"))
def test_symmetric_coefficient_coordinates_match_direct_polynomials(center):
    size, modulus = 4, 8
    orbits = size // 2 + (center == "0")
    expected = set()
    for cs in product(range(modulus), repeat=4):
        values = tuple(
            sum(c * (x * (x + (center == "-1/2"))) ** j for j, c in enumerate(cs)) % modulus for x in range(modulus)
        )
        if values[:size] == values[size:]:
            expected.add(values[:orbits])
    bits, generators = coefficient_space(size, center, modulus)
    actual = {
        tuple(
            sum(a * v for a, v in zip(digits, column, strict=True)) % modulus
            for column in zip(*generators, strict=True)
        )
        for digits in product(*(range(1 << b) for b in bits))
    }
    assert len(actual) == 1 << sum(bits)
    assert actual == expected


@pytest.mark.parametrize("reflection", (0, -1))
def test_symmetric_orbit_words_lift_to_integer_valued_polynomials(reflection):
    size, modulus = 4, 4
    orbit = [min(x, (reflection - x) % size) for x in range(size)]
    for values in product(range(modulus), repeat=max(orbit) + 1):
        word = [values[i] for i in orbit]
        # Interpolate on one complete finite-difference block modulo 2K so
        # reflection averaging remains valid after division by two.
        samples = word * ((2 * modulus).bit_length() - 1)
        differences = []
        while samples:
            differences.append(samples[0])
            samples = [b - a for a, b in pairwise(samples)]

        def newton(x, coefficients):
            result, binomial = 0, 1
            for j, difference in enumerate(coefficients):
                result += difference * binomial
                binomial = binomial * (x - j) // (j + 1)
            return result

        for x in range(-2 * size, 2 * size):
            total = newton(x, differences) + newton(reflection - x, differences)
            assert total % (2 * modulus) == 2 * word[x % size]


def _check_spacing_variants(catalogue, sampling, size, prefix, **parameters):
    raw_partitions = set()
    operands = []
    for suffix in ("iid", "equal", "dirichlet", "cell_mass"):
        strategy = f"{prefix}_{suffix}"
        assert strategy in catalogue.dimensions["strategy"]
        field = sample_field(catalogue.build(strategy=strategy, draw=0, **parameters), size, sampling)
        result = evaluate(field.spec)
        assert np.array_equal(result.values, field.values.expand())
        assert periods(result, certified_torus=True) == (size, size)
        raw_partitions.add(canonical_partition(result.values).tobytes())
        operands.append((field.spec.get("pre_axes", field.spec.get("pre")), field.spec["combine"]))
        if parameters.get("tile_shape") in ("square", "diamond"):
            assert field.repeat_shape == parameters["tile_shape"]
    assert len(raw_partitions) == 1
    assert operands == [operands[0]] * 4


@pytest.mark.parametrize("size", (4, 64))
def test_direct_checkerboard_and_odd_spacing_variants_bypass_union_work_limits(size):
    for group in power_groups(size):
        _check_spacing_variants(
            sampler_comparison_catalogue(size=size, max_bases=1),
            "checkerboard_opposite",
            size,
            "pre_function",
            power_group=group,
        )
    _check_spacing_variants(odd_odd_catalogue(max_cells=1), "odd_odd", size, "pre_function")


@pytest.mark.parametrize(
    ("size", "center", "family", "shape", "extra"),
    [
        (2, "0", "integer_coefficients", "square", 0),
        (2, "0", "integer_coefficients", "diamond", 1),
        (2, "0", "integer_valued", "square", 1),
        (2, "0", "integer_valued", "diamond", 0),
        (64, "0", "integer_coefficients", "square", 0),
        (64, "-1/2", "integer_coefficients", "diamond", 1),
        (64, "split", "integer_coefficients", "any", 2),
        (64, "-1/2", "integer_valued", "diamond", 1),
        (64, "split", "integer_valued", "diamond", 1),
    ],
)
def test_operand_spacing_variants_bypass_union_work_limits(size, center, family, shape, extra):
    _check_spacing_variants(
        symmetric_pre_catalogue(max_cells=1),
        "full",
        size,
        "operand_function",
        center=center,
        polynomial_family=family,
        tile_shape=shape,
        extra_pre_bits=extra,
    )


@pytest.mark.parametrize(
    ("catalogue", "sampling", "strategy", "parameters"),
    [
        (sampler_comparison_catalogue(size=8, draws=1, max_bases=1), "checkerboard_opposite", "pre_function_iid", {}),
        (odd_odd_catalogue(draws=1, max_cells=1), "odd_odd", "pre_function_equal", {}),
        (
            symmetric_pre_catalogue(draws=1, max_cells=1),
            "full",
            "operand_function_cell_mass",
            {"center": ("split",), "polynomial_family": ("integer_valued",), "extra_pre_bits": (1,)},
        ),
    ],
)
def test_gallery_renders_function_samples_without_partition_counts(catalogue, sampling, strategy, parameters):
    gallery, specs = recipe_gallery(
        catalogue,
        field_sizes=(8,),
        selected_samplings=(sampling,),
        selected_parameters={**parameters, "strategy": (strategy,)},
        preview_pixels=16,
    )
    assert specs
    assert bytes(gallery.children[1].value).startswith(b"\x89PNG")


@pytest.mark.parametrize("combiner", ("mult", "clmul"))
def test_odd_odd_code_table_handles_wide_operands_without_overflow(combiner):
    from sys import getsizeof

    from ruglab.odd_odd import _table_bytes, code_table
    from ruglab.operations import clmul

    shift = 1 << 32
    table = code_table(4, shift, combiner)
    operands = [1 + shift * i for i in range(4)]
    expected = np.array(
        [[a * b if combiner == "mult" else clmul(a, b) for b in operands] for a in operands],
        dtype=object,
    )
    assert np.array_equal(table.expand(), expected)
    assert table.labels.dtype == object
    assert _table_bytes(table) == table.nbytes + table.labels.size * getsizeof(int(table.labels[-1]))
    assert _table_bytes(table) > table.nbytes

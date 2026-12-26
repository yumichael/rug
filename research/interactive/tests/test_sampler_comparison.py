"""Exact comparison sample spaces and portable render specifications."""

from fractions import Fraction
from itertools import product
from math import factorial

import ipywidgets as widgets
import numpy as np
import pytest
from ruglab._orders.combinatorics import admissible
from ruglab.exploration import PeriodTargetError, sample_field, sampler_comparison_catalogue
from ruglab.sampler_comparison import (
    STRATEGIES,
    ComparisonRecipe,
    base_pool,
    canonical_partition,
    component_model,
    isometric_coordinates,
    isometric_equalities,
    isometric_order_extras,
    isometric_window_orders,
    partition_count,
    power_groups,
)
from ruglab.studio import evaluate, periods, recipe_gallery


def test_complete_side64_twist_pools_and_domain_groups():
    groups = power_groups(64)
    assert [g.powers for g in groups] == [(2,), (4,), (6, 8), (10,)]
    assert [len(base_pool(64, g, 4096)[0]) for g in groups] == [416, 224, 49, 1]
    assert [len(base_pool(64, g, 4096)[1]) for g in groups[:3]] == [512, 256, 64]
    assert power_groups(1024)[-2].powers == (10,)


def test_subset_unions_deduplicate_partitions_and_isometric_orders():
    size = 16
    group = power_groups(size)[0]
    combiners = ("xor", "add")
    _, all_bases = base_pool(size, group, 4096)
    expected = {canonical_partition(basic.indices).tobytes() for basic in all_bases if basic.combiner in combiners}
    entries, _ = base_pool(size, group, 4096, combiners=combiners)
    assert {canonical_partition(entry.basic.indices).tobytes() for entry in entries} == expected
    assert len(entries) == 3

    def window_keys(scope):
        choices = isometric_window_orders(size, group, 4096, (0, 1, 2), 50000, combiners=scope)
        keys = set()
        for basic, values, _ in choices:
            _, ranks = np.unique(values, return_inverse=True)
            anchored = (ranks - ranks[basic.anchor]) % (int(ranks.max()) + 1)
            keys.add(anchored[basic.indices].tobytes())
        return keys

    xor, add = (window_keys((combiner,)) for combiner in combiners)
    assert xor & add
    assert window_keys(combiners) == xor | add
    # XOR's raw partition already supplies the coarse ADD orders in this pool.
    assert isometric_order_extras(size, group, 4096, 50000, combiners=("add",))
    assert not isometric_order_extras(size, group, 4096, 50000, combiners=combiners)


@pytest.mark.parametrize("sampling", ("checkerboard_opposite", "doubled_checkerboard_opposite"))
@pytest.mark.parametrize("strategy", tuple(STRATEGIES))
@pytest.mark.parametrize(
    "size,group", [(4, group) for group in power_groups(4)] + [(8, group) for group in power_groups(8)]
)
@pytest.mark.parametrize("combiners", [("or", "xor", "add", "absdiff"), ("xor", "add")])
def test_lookup_roundtrips_with_full_period_and_reproducible_rotation(size, strategy, group, sampling, combiners):
    recipe = ComparisonRecipe(group, strategy, 1, 17, combiners=combiners)
    field = sample_field(recipe, size, sampling, centered=True)
    result = evaluate(field.spec)
    assert np.array_equal(result.values, field.values.expand())
    assert periods(result, certified_torus=True) == (size, size)
    assert field.spec["combine"] in combiners
    assert field.spec["comparison_sample"]["combiners"] == list(combiners)
    assert 0 <= field.spec["color_offset"] < 1
    assert sample_field(recipe, size, sampling, centered=True).spec == field.spec

    if sampling == "doubled_checkerboard_opposite":
        from ruglab.sampling import coordinates

        opposite = sample_field(recipe, size, "checkerboard_opposite", centered=True)
        half = size // 2
        x, y = coordinates((size, size), sampling, (-half, -half))
        cols = np.asarray(((x - y - 1) // 2 + half) % size, dtype=np.intp)
        rows = np.asarray(((x + y + 1) // 2 + half - 1) % size, dtype=np.intp)
        assert np.array_equal(field.values.expand(), opposite.values.expand()[rows, cols])
        assert np.array_equal(
            np.unique(field.values.expand(), return_counts=True)[1],
            np.unique(opposite.values.expand(), return_counts=True)[1],
        )
        assert field.spec["color_offset"] == opposite.spec["color_offset"]
        assert field.spec["post"] == opposite.spec["post"]
        assert field.spec["M"] == opposite.spec["M"]


def test_all_precision_counts_match_exhaustive_partitions_and_orders():
    for n in range(2, 6):
        equalities, orders = set(), set()
        for k in range(1, n + 1):
            for rest in product(range(k), repeat=n - 1):
                rank = np.array((0, *rest))
                if len(set(rank)) != k:
                    continue
                orders.add(tuple(rank))
                equalities.add(tuple(canonical_partition(rank)))
        assert partition_count(n, True) == len(orders)
        assert partition_count(n, False) == len(equalities)


def test_union_correction_equalizes_exact_small_spatial_class_masses():
    entries, _ = base_pool(8, power_groups(8)[0], 4096)
    partitions = [canonical_partition(e.basic.indices).ravel() for e in entries]
    representatives = [np.unique(partition, return_index=True)[1] for partition in partitions]
    masses = {}
    for e in entries:
        model, _ = component_model(e.basic)
        classes = set()
        n = len(e.basic.nodes)
        for k in range(2, n + 1):
            for rest in product(range(k), repeat=n - 1):
                rank = (0, *rest)
                if len(set(rank)) != k or not admissible(rank, e.basic.components):
                    continue
                field = np.array(rank)[e.basic.indices]
                classes.add(field.tobytes())
                flat = field.ravel()
                b = sum(
                    np.array_equal(flat, flat[first][p]) for first, p in zip(representatives, partitions, strict=True)
                )
                masses[field.tobytes()] = masses.get(field.tobytes(), 0) + Fraction(1, b)
        assert len(classes) == model.total
    assert set(masses.values()) == {1}
    assert sum(factorial(e.groups - 1) for e in entries) > len(entries)


def test_isometry_coordinates_match_bruteforce_parity_conditions():
    nodes, modulus = (1, 3, 5, 7), 8
    bits, generators = isometric_coordinates(nodes, modulus)
    got = set()
    for a in product(*(range(1 << b) for b in bits)):
        got.add(
            tuple(
                (z - 1 + sum(c * g[i] for c, g in zip(a, generators, strict=True))) % modulus
                for i, z in enumerate(nodes)
            )
        )
    expected = set()
    for a1, a2, a3 in product(range(8), repeat=3):
        if a1 % 2 == 0 or a2 % 2 or a3 % 2:
            continue
        expected.add(tuple((a1 * (z - 1) + a2 * (z * z - 1) + a3 * (z**3 - 1)) % modulus for z in nodes))
    assert got == expected


def test_isometric_equalities_are_full_period_and_deduplicated():
    choices = isometric_equalities(8, power_groups(8)[0], 4096)
    keys = []
    for witness in choices:
        basic, values, _ = witness.outputs()
        keys.append(canonical_partition(values[basic.indices]).tobytes())
        assert basic.full(values)
    assert len(keys) == len(set(keys))
    assert isometric_order_extras(8, power_groups(8)[0], 4096, 50000)


def test_compressed_window_matches_full_grid_enumeration():
    from ruglab.sampler_comparison import minimum_bits

    size = 16
    group = power_groups(size)[0]
    offsets = (0, 1, 2)
    _, bases = base_pool(size, group, 4096)

    def signature(basic, values):
        _, ranks = np.unique(values, return_inverse=True)
        ranks = (ranks - ranks[basic.anchor]) % (int(ranks.max()) + 1)
        return ranks[basic.indices].tobytes()

    expected = set()
    for basic in bases:
        for offset in offsets:
            modulus = 1 << (minimum_bits(basic) + offset)
            bits, generators = isometric_coordinates(basic.nodes, modulus)
            lattice = np.asarray(generators, dtype=np.int64).reshape(len(bits), len(basic.nodes))
            for coefficients in product(*(range(1 << b) for b in bits)):
                values = (np.array(basic.nodes) + np.asarray(coefficients, dtype=np.int64) @ lattice) % modulus
                expected.add(signature(basic, values))
    choices = isometric_window_orders(size, group, 4096, offsets, 50000)
    assert len(choices) == len(expected)
    assert {signature(basic, values) for basic, values, _ in choices} == expected


@pytest.mark.parametrize(
    "strategy", ("equality_equal", "polynomial_orders", "isometric_equalities", "isometric_window")
)
def test_pre4_renders_at_side_128(strategy):
    side = 128
    group = power_groups(side)[1]
    recipe = ComparisonRecipe(group, strategy, 0, 0)
    field = sample_field(recipe, side, "checkerboard_opposite", centered=True)
    assert field.values.indices.shape == (side, side)
    assert field.spec["comparison_sample"]["raw_partitions"] == 896
    assert np.array_equal(field.values.expand(), evaluate(field.spec).values)


def test_minimum_tail_window_does_not_need_a_catalogue():
    size = 512
    recipe = ComparisonRecipe(power_groups(size)[-1], "isometric_window", 0, 0, isometry_offsets=(0,), max_bases=1)
    field = sample_field(recipe, size, "checkerboard_opposite")
    assert field.distinct_values == size // 4
    assert field.spec["M"] == field.spec["K"]


def test_work_limits_never_return_partial_spaces():
    with pytest.raises(PeriodTargetError, match="No restricted subset"):
        sample_field(
            ComparisonRecipe(power_groups(64)[0], "equality_iid", 0, 0, max_bases=1), 64, "checkerboard_opposite"
        )
    with pytest.raises(PeriodTargetError, match="no partial union"):
        sample_field(
            ComparisonRecipe(power_groups(8)[0], "isometric_orders", 0, 0, max_isometry_tables=1),
            8,
            "checkerboard_opposite",
        )


def test_gallery_and_dynamic_groups():
    catalogue = sampler_comparison_catalogue(size=8, draws=2, strategies=("equality_equal",))
    assert catalogue.for_size is not None
    assert len(catalogue.for_size(64).dimensions["power_group"]) == 4
    view, specs = recipe_gallery(
        catalogue,
        field_sizes=(8,),
        selected_samplings=("checkerboard_opposite",),
        selected_m_selections=("catalogue",),
        grouped_dimensions=4,
        group_wrap_after=2,
        page_size=1,
        preview_pixels=32,
    )
    assert view.children[1].value and len(specs) == 2
    rows = {
        w.children[0].value: w
        for w in view.children[0].children
        if isinstance(w, widgets.HBox) and w.children and isinstance(w.children[0], widgets.Label)
    }
    combiner_boxes = {box.description: box for box in rows["Combiners (pooled)"].children[1:]}
    assert all(box.value for box in combiner_boxes.values())
    combiner_boxes["OR"].value = combiner_boxes["ABSDIFF"].value = False
    assert len(specs) == 2
    assert all(spec["comparison_sample"]["raw_partitions"] == 1 for spec in specs.values())

    size_boxes = {box.description: box for box in rows["Field size"].children[1:]}
    size_boxes["8"].value = False
    size_boxes["64"].value = True
    assert len(specs) == 2
    for spec in specs.values():
        assert spec["comparison_sample"]["combiners"] == ["xor", "add"]
        assert spec["comparison_sample"]["raw_partitions"] == 160


def test_isometric_high_precision_witness_has_global_isometric_polynomial():
    from math import prod
    from random import Random

    from ruglab._orders.core import nu
    from ruglab.sampler_comparison import draw_isometric_union

    group = power_groups(8)[1]
    recipe = ComparisonRecipe(group, "isometric_orders", 0, 3)
    entries, _ = base_pool(8, group, 4096)
    basic, values, modulus = draw_isometric_union(entries, 8, recipe, Random(3))
    nodes = basic.nodes
    # Interpolate the actual selected witness independently, including odd denominator inversion.
    coefficients = [0] * len(nodes)
    for i, node in enumerate(nodes):
        polynomial = [1]
        for other in nodes:
            if other == node:
                continue
            out = [0] * (len(polynomial) + 1)
            for j, a in enumerate(polynomial):
                out[j] -= other * a
                out[j + 1] += a
            polynomial = out
        denominator = prod(node - other for other in nodes if other != node)
        depth = int(nu(denominator))
        # Subtract the identity first; this correction is divisible by 2^(depth+2).
        target = int(values[i]) - node
        assert target % (1 << depth) == 0
        scale = (target >> depth) * pow(denominator >> depth, -1, modulus)
        coefficients = [(a + scale * b) % modulus for a, b in zip(coefficients, polynomial, strict=True)]
    coefficients[1] = (coefficients[1] + 1) % modulus
    assert coefficients[1] % 2 == 1
    assert sum(coefficients[2::2]) % 2 == 0
    assert sum(coefficients[3::2]) % 2 == 0
    assert [sum(a * pow(z, j, modulus) for j, a in enumerate(coefficients)) % modulus for z in nodes] == list(values)


@pytest.mark.parametrize("size", [8, 16, 32, 64, 128])
def test_isometric_tail_has_no_full_period_merged_partitions(size):
    from ruglab._orders.core import Basic, nu
    from ruglab.sampler_comparison import minimum_bits

    group = power_groups(size)[-1]
    assert len(isometric_equalities(size, group, 4096)) == 1
    assert isometric_order_extras(size, group, 4096, 50000) == ()

    r = size.bit_length() - 1
    for w in range(1, max(1, r - 4) + 4):
        for u in (1, 3, 5):
            while (1 << w) * u < r + w:
                u += 2
            for Q in ((), (3, -2, 1)):
                basic = Basic(size, (1 << w) * u, Q, "or")
                k_bits = basic.K.bit_length() - 1
                upper = max(int(nu(a - b)) for i, a in enumerate(basic.nodes) for b in basic.nodes[:i])
                # Every merging modulus <= K/2 collapses the top-bit half-period toggle.
                assert upper == k_bits - 1
                assert minimum_bits(basic) == k_bits


def test_comparison_recipe_validation_and_repeat_shapes():
    from ruglab.exploration import odd_odd_catalogue, symmetric_pre_catalogue

    group = power_groups(64)[0]
    for bad_offsets in ((), (-1,), (0, -2), (True,)):
        with pytest.raises(ValueError, match="isometry offsets"):
            ComparisonRecipe(group, "isometric_window", 0, 0, isometry_offsets=bad_offsets)
    with pytest.raises(ValueError, match="isometry precision offsets"):
        sampler_comparison_catalogue(isometry_offsets=(True,))

    # One-shot iterables must be materialized before validation so builders and for_size see them.
    gen_cat = sampler_comparison_catalogue(
        size=16,
        draws=1,
        strategies=(s for s in ("equality_iid", "isometric_window")),
        isometry_offsets=(v for v in (0, 1)),
    )
    assert gen_cat.dimensions["strategy"] == ("equality_iid", "isometric_window")
    assert gen_cat.build(power_groups(16)[0], "equality_iid", 0).isometry_offsets == (0, 1)
    assert gen_cat.for_size is not None
    resized = gen_cat.for_size(8)
    assert resized.build(power_groups(8)[0], "isometric_window", 0).isometry_offsets == (0, 1)

    odd_cat = odd_odd_catalogue(draws=1, strategies=(s for s in ("equality_iid",)))
    assert odd_cat.dimensions["strategy"] == ("equality_iid",)
    sym_cat = symmetric_pre_catalogue(
        draws=1,
        strategies=(s for s in ("equality_iid",)),
        extra_pre_bits=(b for b in (0, 2)),
    )
    assert sym_cat.dimensions["strategy"] == ("equality_iid",)
    assert sym_cat.dimensions["extra_pre_bits"] == (0, 2)

    cat = sampler_comparison_catalogue(size=64, draws=1)
    for strategy in ("equality_iid", "polynomial_orders"):
        recipe = cat.build(group, strategy, 0)
        assert sample_field(recipe, 64, "checkerboard_opposite").repeat_shape == "diamond"
        assert sample_field(recipe, 64, "doubled_checkerboard_opposite").repeat_shape == "square"
    tail_2 = power_groups(2)[0]
    assert (
        sample_field(ComparisonRecipe(tail_2, "equality_iid", 0, 0), 2, "checkerboard_opposite").repeat_shape
        == "constant"
    )

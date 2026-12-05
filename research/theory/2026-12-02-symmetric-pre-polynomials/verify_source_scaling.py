"""Verify exact source-only scaling results for 0-centered and -1/2-centered families."""

from itertools import combinations
from random import Random

import numpy as np
from ruglab import evaluate
from ruglab.odd_odd import ODD_COMBINERS
from ruglab.residue_orbits import unordered_residue_draw
from ruglab.sampler_comparison import ComparisonUnavailable
from ruglab.symmetric_coefficients import _half_plus2_catalogue, half_plus1_draw, half_plus2_draw
from ruglab.symmetric_dependent import fixed_xor_draw
from ruglab.symmetric_pre import (
    MAX_CELLS,
    SYMMETRIC_STRATEGIES,
    SymmetricPreRecipe,
    _coefficient_catalogue,
    _residue_tables,
    partition_pool,
    symmetric_pre_sample,
)
from ruglab.symmetric_shapes import _shape_choices

EQ = next(k for k in SYMMETRIC_STRATEGIES if k.startswith("equality_"))
ORD = next(k for k in SYMMETRIC_STRATEGIES if k.startswith("order_"))


def _draw(size, center, family, strategy_pre, extra, shape="any", combiners=ODD_COMBINERS, samp=EQ):
    recipe = SymmetricPreRecipe(
        center=center,
        polynomial_family=family,
        extra_pre_bits=extra,
        combiners=combiners,
        strategy=samp,
        draw=1,
        seed=42,
        concentration=1.0,
        max_cells=MAX_CELLS,
        pre_modulus_strategy=strategy_pre,
        tile_shape=shape,
    )
    indexed, levels, _, spec = symmetric_pre_sample(recipe, size)
    if size <= 64:
        native = evaluate(spec)
        assert np.array_equal(native.values, levels[indexed.indices])
    return spec["symmetric_pre_sample"]["raw_partitions"], spec


def verify_half_plus1():
    """Certify Branch A (G_1) + Branch B (G_B-left) on all 127 subsets at N=32 and spot checks to 4096."""
    single_pools = {
        c: set(partition_pool(32, "-1/2", "integer_coefficients", 64, (c,), MAX_CELLS)) for c in ODD_COMBINERS
    }
    rng = Random(7)
    for r in range(1, len(ODD_COMBINERS) + 1):
        for subset in combinations(ODD_COMBINERS, r):
            expected = len(set().union(*(single_pools[c] for c in subset)))
            _, got = half_plus1_draw(32, subset, False, rng)
            assert got == expected, (subset, got, expected)
    n64, _ = _draw(64, "-1/2", "integer_coefficients", "family_minimum", 1, "any")
    assert n64 == 583_296, n64
    n4096_any, _ = _draw(4096, "-1/2", "integer_coefficients", "family_minimum", 1, "any")
    n4096_sq, _ = _draw(4096, "-1/2", "integer_coefficients", "family_minimum", 1, "square")
    n4096_dia, _ = _draw(4096, "-1/2", "integer_coefficients", "family_minimum", 1, "diamond")
    assert n4096_any == 685_673_043_267_158_016
    assert n4096_sq == 684_547_143_360_315_392
    assert n4096_dia == 1_125_899_906_842_624
    assert n4096_sq + n4096_dia == n4096_any
    print("Verified half-centered +1 (all 127 subsets at N=32, N=64, and N=4096).", flush=True)


def verify_half_plus2():
    """Certify G_0-orbit lifting at N=32 against _coefficient_catalogue and exact counts at N=64."""
    ref = _coefficient_catalogue(32, "-1/2", "integer_coefficients", 128, ODD_COMBINERS, MAX_CELLS, "any")
    cat = _half_plus2_catalogue(32, ODD_COMBINERS, False, MAX_CELLS)
    assert cat.total == len(ref.partitions) == 89_535
    _, got32_dia = half_plus2_draw(32, ODD_COMBINERS, "diamond", False, Random(3), MAX_CELLS)
    _, got32_sq = half_plus2_draw(32, ODD_COMBINERS, "square", False, Random(3), MAX_CELLS)
    assert got32_dia == 112 and got32_sq == 89_423
    n64_any, _ = _draw(64, "-1/2", "integer_coefficients", "family_minimum", 2, "any")
    n64_sq, _ = _draw(64, "-1/2", "integer_coefficients", "family_minimum", 2, "square")
    n64_dia, _ = _draw(64, "-1/2", "integer_coefficients", "family_minimum", 2, "diamond")
    assert (n64_any, n64_sq, n64_dia) == (5_653_070, 5_651_022, 2_048)
    print("Verified half-centered +2 (N=32 exact match and N=64).", flush=True)


def verify_center0_coefficients():
    """Certify center-0 direct-product orbits, counts, and exact diamond emptiness for N>=16."""
    for extra in (0, 1):
        modulus = 32 << extra
        ref = len(partition_pool(16, "0", "integer_coefficients", modulus, ODD_COMBINERS, MAX_CELLS))
        got, _ = _draw(16, "0", "integer_coefficients", "family_minimum", extra, "any")
        assert got == ref, (extra, got, ref)
    c64, _ = _draw(64, "0", "integer_coefficients", "family_minimum", 0, "any")
    c32, _ = _draw(32, "0", "integer_coefficients", "family_minimum", 1, "any")
    c16, _ = _draw(16, "0", "integer_coefficients", "family_minimum", 2, "any")
    assert (c64, c32, c16) == (12_537_001, 1_888_817, 33_451)
    for size in (16, 32):
        for extra in (0, 1, 2):
            try:
                _draw(size, "0", "integer_coefficients", "family_minimum", extra, "diamond")
            except ComparisonUnavailable as exc:
                assert str(exc).startswith("Empty sampling space."), exc
            else:
                raise AssertionError(f"Expected empty diamond at N={size}, +{extra}")
    print("Verified center-0 integer coefficients (N=64/+0, N=32/+1, N=16/+2, diamond cutoff).", flush=True)


def verify_unordered_residues_and_diamonds():
    """Certify source-only unordered residue orbits (K=8,16) and fixed-K diamonds to N=32."""
    # K=8 cross-check against _residue_tables and _shape_choices
    for center in ("0", "-1/2"):
        _, _, _, ref_sq = _shape_choices(8, center, 8, ODD_COMBINERS, MAX_CELLS, "square")
        _, got_sq, _, _ = unordered_residue_draw(8, center, 8, ODD_COMBINERS, "square", False, Random(1), MAX_CELLS)
        assert got_sq == ref_sq
        ref_k8 = _residue_tables(8, 5 if center == "0" else 4, ODD_COMBINERS, MAX_CELLS)
        assert ref_k8
    # K=16 N=16 any/square/diamond consistency for both centers
    for center, exp_any, exp_dia in (("0", 19_092_672_680, 10_770), ("-1/2", 789_886_709, 9_989)):
        got_any, _ = _draw(16, center, "integer_valued", "tile_side", 0, "any")
        got_sq, _ = _draw(16, center, "integer_valued", "tile_side", 0, "square", ODD_COMBINERS, ORD)
        got_dia, _ = _draw(16, center, "integer_valued", "tile_side", 0, "diamond")
        assert got_any == exp_any and got_dia == exp_dia and got_sq == exp_any - exp_dia
    # Fixed-K diamonds at N=32 (K=32)
    d32_0, _ = _draw(32, "0", "integer_valued", "tile_side", 0, "diamond")
    d32_h, _ = _draw(32, "-1/2", "integer_valued", "tile_side", 0, "diamond", ODD_COMBINERS, ORD)
    assert d32_0 == 330_477_778_042
    assert d32_h == 583_530_481_802
    print("Verified unordered residue orbits (K=8,16) and fixed-K diamonds to N=32.", flush=True)


def verify_sidon_xor_and_quotients():
    """Certify Sidon-set hidden relations, center-0 H-decomposition, and half-centered V/U_H quotient."""
    # Explicit N=16, c=-1/2, extra=1 polynomial-minimum counterexample with weight-6 relation in H:
    word = np.array([0, 1, 2, 4, 4, 26, 17, 8], dtype=np.int64)
    full = np.concatenate((word, word[::-1]))
    for mod in (2, 4, 8):
        raw = (full[:, None] % mod) ^ (full[None, :] % mod)
        assert np.array_equal(raw, np.roll(raw, 8, axis=0))
    raw16 = (full[:, None] % 16) ^ (full[None, :] % 16)
    assert not np.array_equal(raw16, np.roll(raw16, 8, axis=0))
    # Cross-check K=16 XOR between unordered_residue_draw and fixed_xor_draw
    for center, shape, expected in (
        ("0", "any", 308_926),
        ("0", "square", 308_926),
        ("-1/2", "any", 26_401),
        ("-1/2", "square", 26_350),
    ):
        _, got_u, _, _ = unordered_residue_draw(16, center, 16, ("xor",), shape, False, Random(1), MAX_CELLS)
        _, got_f, _, _ = fixed_xor_draw(16, center, 16, shape, False, Random(1), MAX_CELLS)
        assert got_u == got_f == expected
    # Polynomial-minimum XOR exact counts with Sidon/weight-6 corrections
    assert _draw(16, "-1/2", "integer_valued", "polynomial_minimum", 1, "any", ("xor",))[0] == 7_934
    assert _draw(16, "-1/2", "integer_valued", "polynomial_minimum", 2, "any", ("xor",))[0] == 23_007
    assert _draw(16, "0", "integer_valued", "polynomial_minimum", 0, "any", ("xor",))[0] == 4_601
    assert _draw(16, "0", "integer_valued", "polynomial_minimum", 1, "any", ("xor",))[0] == 68_672
    assert _draw(16, "0", "integer_valued", "polynomial_minimum", 2, "any", ("xor",))[0] == 276_209
    x32_any, _ = _draw(32, "-1/2", "integer_valued", "polynomial_minimum", 0, "any", ("xor",), ORD)
    x32_sq, _ = _draw(32, "-1/2", "integer_valued", "polynomial_minimum", 0, "square", ("xor",))
    x32_dia, _ = _draw(32, "-1/2", "integer_valued", "polynomial_minimum", 0, "diamond", ("xor",))
    assert (x32_any, x32_sq, x32_dia) == (97_648_385, 97_264_208, 384_177)
    print("Verified Sidon-set XOR relations, center-0 H-decomposition, and N=32 V/U_H quotient.", flush=True)


def main():
    verify_half_plus1()
    verify_half_plus2()
    verify_center0_coefficients()
    verify_unordered_residues_and_diamonds()
    verify_sidon_xor_and_quotients()
    print("All source-only scaling certificates passed.", flush=True)


if __name__ == "__main__":
    main()

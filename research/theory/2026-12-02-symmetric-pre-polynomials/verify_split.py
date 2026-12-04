"""Independent exhaustions and large-domain checks for the split sampler."""

from itertools import product

import numpy as np
from ruglab import evaluate, periods
from ruglab.exploration import sample_field, symmetric_pre_catalogue
from ruglab.odd_odd import ODD_COMBINERS
from ruglab.operations import combine
from ruglab.symmetric_pre import MAX_CELLS, _active_combiners
from ruglab.symmetric_split import _coefficient_rectangles, _residue_rectangles
from verify import brute_integer_coefficients, canonical, exact_period, orbit_positions


def raw_rectangle(word_y, word_x, name):
    return combine(name, np.asarray(word_y, dtype=object)[:, None], np.asarray(word_x, dtype=object))


def visibility(raw, y, x):
    half = len(y) // 2
    return not np.array_equal(raw[y[:half]], raw[y[half:]]) and not np.array_equal(raw[:, x[:half]], raw[:, x[half:]])


def exhaustive(side, modulus, family, names):
    rows, cols = orbit_positions(side, "0"), orbit_positions(side, "-1/2")

    def words(positions, center):
        values = (
            brute_integer_coefficients(side, center, modulus)
            if family == "integer_coefficients"
            else product(range(modulus), repeat=max(positions) + 1)
        )
        return [word for word in values if exact_period(word, positions)]

    result = set()
    for a, b, name in product(words(rows, "0"), words(cols, "-1/2"), names):
        raw = raw_rectangle(a, b, name)
        if visibility(raw, rows, cols):
            result.add(canonical(raw.flat))
    return result


def coefficient_keys(side, modulus, names):
    names_active = _active_combiners(names)
    width = side // 2 + 1
    actual = set()
    for _, bucket in _coefficient_rectangles(side, modulus, names, MAX_CELLS):
        for code, *word in bucket.tolist():
            actual.add(canonical(raw_rectangle(word[:width], word[width:], names_active[code]).flat))
    return actual


def spatial_partitions(positions, count):
    deduplicated = {
        canonical(word)
        for word in product(range(count), repeat=max(positions) + 1)
        if len(set(word)) == count and exact_period(word, positions)
    }
    return tuple(sorted(deduplicated))


def residue_keys(side, modulus, names):
    y, x = orbit_positions(side, "0"), orbit_positions(side, "-1/2")
    names_active = _active_combiners(names)
    actual = set()
    for r, c, buckets in _residue_rectangles(
        modulus, min(modulus, max(y) + 1), min(modulus, max(x) + 1), names, MAX_CELLS
    ):
        rows, cols = spatial_partitions(y, r), spatial_partitions(x, c)
        for _, bucket in buckets:
            for code, *codes in bucket.tolist():
                table = raw_rectangle(codes[:r], codes[r:], names_active[code])
                for a, b in product(rows, cols):
                    actual.add(canonical(table[np.ix_(a, b)].flat))
    return actual


def verify_unions():
    for side, modulus, family, names in (
        (4, 2, "integer_valued", ODD_COMBINERS),
        (4, 4, "integer_valued", ODD_COMBINERS),
        (4, 8, "integer_valued", ODD_COMBINERS),
        (4, 8, "integer_valued", ("xor",)),
        (8, 4, "integer_valued", ODD_COMBINERS),
        (4, 8, "integer_coefficients", ODD_COMBINERS),
        (4, 16, "integer_coefficients", ("and", "or", "xor", "add", "absdiff")),
        (8, 16, "integer_coefficients", ODD_COMBINERS),
    ):
        expected = exhaustive(side, modulus, family, names)
        keys = coefficient_keys if family == "integer_coefficients" else residue_keys
        assert keys(side, modulus, names) == expected
        print(f"{family}, side {side}, K={modulus}, {len(names)} combiners: {len(expected):,} exact raw partitions")


def verify_sampler():
    catalogue = symmetric_pre_catalogue()
    for combiner, strategy in product(ODD_COMBINERS, ("equality_iid", "order_equal", "cell_mass")):
        recipe = catalogue.build("split", "integer_valued", 1, strategy, 0, (combiner,))
        field = sample_field(recipe, 64, "full", centered=True)
        result = evaluate(field.spec)
        assert periods(result, certified_torus=True) == (64, 64)
        assert np.array_equal(result.values, field.values.expand())
        assert canonical(result.values.flat) == canonical(result.stages["z0"].flat)
        x, y = result.stages["A"][0], result.stages["B"][:, 0]
        assert np.array_equal(x, x[::-1])
        assert np.array_equal(y, y[(-np.arange(64)) % 64])
    for extra, names in ((0, ODD_COMBINERS), (1, ODD_COMBINERS), (2, ("xor",))):
        recipe = catalogue.build("split", "integer_valued", extra, "equality_iid", 0, names)
        field = sample_field(recipe, 4096, "full", centered=True)
        indices = field.values.indices
        assert indices.shape == (4096, 4096)
        assert not np.array_equal(indices[:2048], indices[2048:])
        assert not np.array_equal(indices[:, :2048], indices[:, 2048:])
        print(f"Verified exact axis periods 4096 at K={2 << extra} with {len(names)} checked combiners.")


if __name__ == "__main__":
    verify_unions()
    verify_sampler()

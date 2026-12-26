"""Compare exact orbit histograms with ordered enumerations and exercise every gallery family."""

from collections import Counter
from itertools import product
from pathlib import Path

import numpy as np
from ruglab import evaluate, periods
from ruglab import coefficient_orbits
from ruglab.coefficient_orbits import _catalogue, affine_axis
from ruglab.exploration import PeriodTargetError, sample_field, symmetric_pre_catalogue
from ruglab.indexed import combined_pairs
from ruglab.odd_odd import ODD_COMBINERS
from ruglab.residue_orbits import _records
from ruglab.symmetric_pre import (
    MAX_CELLS,
    OPERAND_FUNCTION_STRATEGIES,
    SYMMETRIC_STRATEGIES,
    _canonical_tables,
    _residue_tables,
    minimum_pre_modulus,
    partition_pool,
)
from ruglab.symmetric_split import _residue_rectangles
from verify_split import coefficient_keys


def check_residues(modulus, split, max_rows, max_cols, names=ODD_COMBINERS):
    actual = Counter()
    for record in _records(split):
        r, c, g, weight, *witnesses = map(int, record)
        if r > max_rows or c > max_cols:
            continue
        mask = sum(
            1 << i
            for i, w in enumerate(witnesses)
            if ODD_COMBINERS[i] in names and w and max(w >> 8, w & 255) < 1 << modulus
        )
        if mask:
            actual[r, c, g, mask] += weight
    keys = {}
    for name in names:
        bit = 1 << ODD_COMBINERS.index(name)
        if split:
            shapes = _residue_rectangles(modulus, max_rows, max_cols, (name,), MAX_CELLS)
        else:
            shapes = [(k, k, entries) for k, entries in _residue_tables(modulus, max_rows, (name,), MAX_CELLS)]
        for r, c, buckets in shapes:
            for groups, entries in buckets:
                for start in range(0, len(entries), 512):
                    words = entries[start : start + 512, 1:].astype(np.int64)
                    if split:
                        raw = combined_pairs(words[:, :r, None], words[:, None, r:], name).reshape(-1, r * c)
                    else:
                        left, right = np.triu_indices(r)
                        raw = combined_pairs(words[:, left], words[:, right], name)
                    labels, _ = _canonical_tables(raw)
                    for row in labels.astype(np.uint8):
                        key = (r, c, groups, row.tobytes())
                        keys[key] = keys.get(key, 0) | bit
    expected = Counter((r, c, g, mask) for (r, c, g, _), mask in keys.items())
    assert expected == actual, (expected - actual, actual - expected)
    print(f"K={modulus}, split={split}, through {max_rows} by {max_cols}: {len(keys):,} labeled tables.", flush=True)


def check_coefficients(side, center, extra):
    modulus = minimum_pre_modulus(side, center, "integer_coefficients") << extra
    records = _catalogue(side, center, extra)[0]
    actual = Counter()
    for g, weight, *witnesses in records:
        mask = sum(1 << i for i, w in enumerate(witnesses) if w)
        actual[int(g), mask] += int(weight)
    seen = {}
    for i, name in enumerate(ODD_COMBINERS):
        if center == "split":
            entries = ((key, max(key) + 1) for key in coefficient_keys(side, modulus, (name,)))
        else:
            pool = partition_pool(side, center, "integer_coefficients", modulus, (name,), MAX_CELLS)
            entries = ((key, entry.groups) for key, entry in pool.items())
        for key, g in entries:
            seen[key] = (g, seen.get(key, (g, 0))[1] | (1 << i))
    assert Counter(seen.values()) == actual
    print(
        f"{center}, side {side}, K={modulus}: all {len(seen):,} partitions agree by group count and combiner membership.",
        flush=True,
    )


def check_gallery(archives=False):
    bounds = {"0": (64, 32, 16), "-1/2": (4096, 4096, 64), "split": (32, 4, None)}
    if not archives:
        bounds = {"0": (64, 32, 16), "-1/2": (4096, 4096, 64), "split": (8, 4, None)}
    catalogue = symmetric_pre_catalogue()
    for center, family, extra in product(bounds, ("integer_coefficients", "integer_valued"), range(3)):
        side = 4096 if family == "integer_valued" else bounds[center][extra]
        if not archives and family == "integer_valued" and center == "split" and extra == 2:
            side = 4
        if side is None:
            try:
                sample_field(catalogue.build(center, family, extra, "equality_equal", 0), 4, "full")
            except PeriodTargetError as error:
                assert str(error).startswith("Computational limit."), error
                print(f"{center} {family} +{extra}: exceeds work limit at side 4 as expected.", flush=True)
                continue
            raise AssertionError(f"Recheck upper bound for {center} {family} +{extra}")
        for exponent in range(1 if center == "0" else 2, side.bit_length() - 1):
            smaller = 1 << exponent
            field = sample_field(catalogue.build(center, family, extra, "equality_equal", 0), smaller, "full")
            assert field.values.indices.shape == (smaller, smaller)
        counts = set()
        for strategy in SYMMETRIC_STRATEGIES:
            recipe = catalogue.build(center, family, extra, strategy, 0)
            field = sample_field(recipe, side, "full", centered=True)
            tile = field.values.indices
            assert tile.shape == (side, side)
            assert not np.array_equal(tile[: side // 2], tile[side // 2 :])
            assert not np.array_equal(tile[:, : side // 2], tile[:, side // 2 :])
            assert len(np.unique(field.values.labels)) == field.distinct_values
            info = field.spec["symmetric_pre_sample"]
            if strategy in OPERAND_FUNCTION_STRATEGIES:
                assert "raw_partitions" not in info
            else:
                counts.add(info["raw_partitions"])
            # Replay the full tile on small sides, or an origin crop on large sides, through the native evaluator.
            if side <= 64:
                native = evaluate(field.spec)
                assert np.array_equal(field.values.expand(), native.values)
                axes = field.spec.get("pre_axes")
                if axes is not None:
                    torus = evaluate({**field.spec, "origin": [0, 0], "shape": [axes["y"][0][1], axes["x"][0][1]]})
                else:
                    torus = native
                assert periods(torus, certified_torus=True) == (side, side)
            else:
                crop = min(side // 2, 8)
                native = evaluate({**field.spec, "origin": [0, 0], "shape": [crop, crop]})
                selected = tile[side // 2 : side // 2 + crop, side // 2 : side // 2 + crop]
                assert np.array_equal(field.values.labels[selected], native.values)
        assert len(counts) == 1
        if side < 4096:
            try:
                sample_field(catalogue.build(center, family, extra, "equality_equal", 0), 2 * side, "full")
            except PeriodTargetError as error:
                assert str(error).startswith("Computational limit."), error
            else:
                raise AssertionError(f"Recheck upper bound for {center} {family} +{extra}")
        print(f"{center} {family} +{extra}: all {len(SYMMETRIC_STRATEGIES)} strategies at side {side}.", flush=True)


def check_archive_witnesses():
    def word(rank, basis, modulus):
        digits = []
        for bits in basis[:, 0]:
            rank, digit = divmod(rank, 2 ** int(bits))
            digits.append(digit)
        assert rank == 0
        return (digits @ basis[:, 1:].astype(np.int64)) % modulus

    def permutations(side, center):
        width = side // (4 if center == "0" else 2)
        return np.stack([affine_axis(side, center, a, b) for a in range(1, width, 2) for b in range(width)])

    directory = Path(coefficient_orbits.__file__).with_name("coefficient_data")
    for path in sorted(directory.glob("*.npz")):
        tag, size, offset = path.stem.split("_")
        center = {"zero": "0", "half": "-1/2", "split": "split"}[tag]
        side, extra = int(size), int(offset)
        split = center == "split"
        modulus = minimum_pre_modulus(side, center, "integer_coefficients") << extra
        entries, ybasis, xbasis = _catalogue(side, center, extra)
        y = permutations(side, "0" if split else center)
        x = permutations(side, "-1/2") if split else y
        # Inspect a witness per combiner in each archive, including rare single-combiner orbits.
        for code, name in enumerate(ODD_COMBINERS):
            indices = np.flatnonzero(entries[:, code + 2])
            record = entries[indices[len(indices) // 2]]
            rank = int(record[code + 2]) - 1
            if split:
                a, b = divmod(rank, 1 << int(xbasis[:, 0].sum()))
                left, right = word(a, ybasis, modulus), word(b, xbasis, modulus)
            else:
                left = right = word(rank, ybasis, modulus)
            if name == "or":
                left, right = modulus - 1 - left, modulus - 1 - right
            raw = combined_pairs(left[:, None], right[None, :], name)
            assert len(np.unique(raw)) == record[0]
            keys = set()
            for i, yp in enumerate(y):
                xp = x if split else x[i : i + 1]
                moved = raw[yp[:, None], xp[:, None, :]].reshape(len(xp), -1)
                labels, _ = _canonical_tables(moved)
                keys.update(row.tobytes() for row in labels.astype(np.uint16))
            assert len(keys) == record[1], (path.stem, name, len(keys), record[1])
        print(f"{path.stem}: verified full orbits of seven stored witnesses.", flush=True)


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser()
    parser.add_argument(
        "--archives", action="store_true", help="Verify the locally regenerated experimental catalogues."
    )
    archives = parser.parse_args().archives
    if archives:
        check_residues(4, False, 4, 4)
        check_residues(8, False, 8, 8)
        check_residues(4, True, 4, 4)
        check_residues(8, True, 3, 2)
        check_residues(8, True, 8, 8, ("xor",))
        check_coefficients(8, "split", 0)
        check_coefficients(32, "0", 0)
        check_coefficients(32, "-1/2", 1)
        check_archive_witnesses()
    check_gallery(archives)

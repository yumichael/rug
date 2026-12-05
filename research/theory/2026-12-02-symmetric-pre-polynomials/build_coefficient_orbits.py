"""Build an exact finite coefficient certificate for a side, center and extra precision."""

from argparse import ArgumentParser
from ctypes import CDLL, c_int
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
from numpy.ctypeslib import ndpointer
from ruglab.coefficient_orbits import affine_axis
from ruglab.indexed import combination_table
from ruglab.odd_odd import ODD_COMBINERS
from ruglab.symmetric_pre import _operand_batches, _reflection_indices, coefficient_space, minimum_pre_modulus


def axis(side, center, modulus):
    width = side // (4 if center == "0" else 2)
    permutations = np.stack([affine_axis(side, center, a, b) for a in range(1, width, 2) for b in range(width)])
    # On the moving coordinates, an affine permutation can send (0,1)
    # to any ordered pair of opposite parities of the triangular/square code.
    first = 1 if center == "0" else 0
    second = int(permutations[1, first])
    even = permutations[:width:2, first]
    odd = permutations[1:width:2, first]
    positions = _reflection_indices(side, center)
    left, right = positions[: side // 2], positions[side // 2 :]
    count, batches = _operand_batches(side, center, "integer_coefficients", modulus)
    words = []
    ranks = []
    start = 0
    dtype = np.min_scalar_type(modulus - 1)
    for batch in batches:
        e = batch[:, even].min(axis=1)
        o = batch[:, odd].min(axis=1)
        valid = (batch[:, first] == np.minimum(e, o)) & (batch[:, second] == np.maximum(e, o))
        valid &= np.any(batch[:, left] != batch[:, right], axis=1)
        for index, word in zip(np.flatnonzero(valid), batch[valid].astype(dtype), strict=True):
            ties = (word[permutations[:, first]] == word[first]) & (word[permutations[:, second]] == word[second])
            if np.count_nonzero(ties) == 1 or word.tobytes() == min(w.tobytes() for w in word[permutations[ties]]):
                words.append(word)
                ranks.append(start + int(index))
        start += len(batch)
    full = np.stack(words)
    bits, matrix = coefficient_space(side, center, modulus)
    generators = np.array(matrix, dtype=dtype)
    _, rep, inv = np.unique(generators.T, axis=0, return_index=True, return_inverse=True)
    # Identical generator columns are identical on every admissible word.
    projected = inv[permutations[:, rep]]
    assert np.array_equal(inv[permutations], projected[:, inv])
    shifted = np.empty(len(rep), dtype=np.int32)
    shifted[inv[left]] = inv[right]
    shifted[inv[right]] = inv[left]
    assert np.array_equal(shifted[inv[left]], inv[right])
    print(
        f"{center} axis: {count:,} modular words, {len(full):,} full-period representatives, {len(rep)} sites",
        flush=True,
    )
    # Store the independent digits and their axis values with the ranks.
    basis = np.column_stack((np.array(bits, dtype=dtype), generators))
    return (
        np.asarray(ranks, dtype=np.uint64),
        basis,
        full[:, rep],
        np.ascontiguousarray(projected, dtype=np.int32),
        shifted,
    )


def catalogue(side, center, offset, kernel):
    modulus = minimum_pre_modulus(side, center, "integer_coefficients") << offset
    shared = center != "split"
    yranks, ybasis, rows, yp, dy = axis(side, center if shared else "0", modulus)
    if shared:
        xranks, xbasis, cols, xp, dx = yranks, ybasis, rows, yp, dy
    else:
        xranks, xbasis, cols, xp, dx = axis(side, "-1/2", modulus)
    r, c = rows.shape[1], cols.shape[1]
    key_width = r * (r + 1) // 2 if shared else r * c
    assert key_width <= 65535
    total = len(rows) if shared else len(rows) * len(cols)
    assert total < 2**32 - 1
    results = {}
    domain = np.arange(modulus)
    for code, name in enumerate(ODD_COMBINERS):
        if name == "or":
            continue
        table = combination_table(domain, domain, name)
        for start in range(0, total, 512):
            ranks = np.arange(start, min(start + 512, total))
            iy, ix = (ranks, ranks) if shared else divmod(ranks, len(cols))
            raw = np.ascontiguousarray(table.indices[rows[iy, :, None], cols[ix, None, :]], dtype=np.int32)
            keys = np.empty((len(raw), key_width), dtype=np.uint16)
            metadata = np.empty((len(raw), 2), dtype=np.int32)
            kernel(
                raw, len(raw), r, c, len(table.labels), yp, len(yp), xp, len(xp), dy, dx, int(shared), keys, metadata
            )
            for j in np.flatnonzero(metadata[:, 0]):
                key = keys[j].tobytes()
                record = results.get(key)
                if record is None:
                    record = [int(metadata[j, 0]), int(metadata[j, 1]), *([0] * len(ODD_COMBINERS))]
                    results[key] = record
                if not record[2 + code]:
                    record[2 + code] = start + int(j) + 1
                    if name == "and":
                        record[3] = record[2 + code]  # Complement this witness for OR.
        print(f"{name}: {len(results):,} pooled orbits", flush=True)
    # Sorting by group count also makes subsequent bucket selection inexpensive.
    classes = np.asarray(sorted(results.values()), dtype=np.uint64)
    for column in classes.T[2:]:
        valid = column != 0
        indices = column[valid] - 1
        if shared:
            ranks = yranks[indices]
        else:
            yi, xi = divmod(indices, len(cols))
            xbits = int(xbasis[:, 0].sum())
            assert int(ybasis[:, 0].sum()) + xbits < 64
            ranks = (yranks[yi] << xbits) + xranks[xi]
        column[valid] = ranks + 1
    classes = classes.astype("<u4" if int(classes.max()) < 2**32 else "<u8")
    print(f"{sum(map(int, classes[:, 1])):,} spatial partitions", flush=True)
    return classes, ybasis, np.empty((0, 0), dtype=ybasis.dtype) if shared else xbasis


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("center", choices=("zero", "half", "split"))
    parser.add_argument("side", type=int)
    parser.add_argument("extra", type=int, choices=(0, 1, 2))
    args = parser.parse_args()
    if args.side < 8 or args.side & (args.side - 1):
        parser.error("Choose a dyadic side of at least eight for the affine catalogue.")
    center = {"zero": "0", "half": "-1/2", "split": "split"}[args.center]
    here = Path(__file__).resolve().parent
    started = perf_counter()
    with TemporaryDirectory() as temp:
        library = Path(temp) / "orbit.so"
        run(
            ["c++", "-O3", "-std=c++17", "-fPIC", "-shared", str(here / "canonical_tables.cpp"), "-o", str(library)],
            check=True,
        )
        kernel = CDLL(str(library)).orbit_keys
        ints = ndpointer(dtype=np.int32, flags="C_CONTIGUOUS")
        kernel.argtypes = [
            ints,
            c_int,
            c_int,
            c_int,
            c_int,
            ints,
            c_int,
            ints,
            c_int,
            ints,
            ints,
            c_int,
            ndpointer(dtype=np.uint16, flags="C_CONTIGUOUS"),
            ints,
        ]
        kernel.restype = None
        classes, rows, cols = catalogue(args.side, center, args.extra, kernel)
    target = here.parents[1] / "interactive/ruglab/coefficient_data"
    target.mkdir(exist_ok=True)
    filename = target / f"{args.center}_{args.side}_{args.extra}.npz"
    with TemporaryDirectory(dir=target) as temp:
        archive = Path(temp) / filename.name
        np.savez_compressed(archive, classes=classes, rows=rows, cols=cols)
        archive.replace(filename)
    print(f"{filename.name}: {filename.stat().st_size:,} bytes, {perf_counter() - started:.1f}s", flush=True)


if __name__ == "__main__":
    main()

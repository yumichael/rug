"""Regenerate the shared and split integer-valued table orbits with python-igraph 1.0.0."""

from itertools import combinations_with_replacement, product
from math import factorial
from pathlib import Path
from tempfile import TemporaryDirectory

import igraph
import numpy as np
from ruglab.indexed import combined_pairs
from ruglab.odd_odd import ODD_COMBINERS


def canonical_table(raw, shared):
    """Canonically order axis vertices of the equality incidence graph."""
    rows, cols = raw.shape
    pairs = combinations_with_replacement(range(rows), 2) if shared else product(range(rows), range(cols))
    groups = {}
    for i, j in pairs:
        groups.setdefault(int(raw[i, j]), []).append((i, j))
    colors = [0] * rows + ([] if shared else [1] * cols)
    edges = []
    for cells in groups.values():
        # Singleton labels are recovered as all cells outside the repeated blocks.
        if len(cells) < 2:
            continue
        label = len(colors)
        colors.append(2)
        for i, j in cells:
            cell = len(colors)
            colors.append(3)
            edges.extend(((cell, label), (cell, i)))
            if not shared or i != j:
                edges.append((cell, j if shared else rows + j))
    graph = igraph.Graph(len(colors), edges)
    perm = graph.canonical_permutation(color=colors)
    row_order = [i for i in perm if i < rows]
    col_order = row_order if shared else [j - rows for j in perm if rows <= j < rows + cols]
    ordered = raw[np.ix_(row_order, col_order)]
    labels = {}
    key = bytes(labels.setdefault(int(value), len(labels)) for value in ordered.flat)
    return key, len(groups), graph, colors


def build(shared):
    supports = {m: np.array([i for i in range(8) if m & (1 << i)]) for m in range(256) if m.bit_count() >= 2}
    domain = np.arange(8)
    found = {}
    for code, name in enumerate(ODD_COMBINERS):
        table = combined_pairs(domain[:, None], domain, name)
        pairs = ((m, m) for m in supports) if shared else product(supports, repeat=2)
        for a, b in pairs:
            r, c = a.bit_count(), b.bit_count()
            raw = table[np.ix_(supports[a], supports[b])]
            if not shared and name in ("and", "or"):
                if len(set(map(tuple, raw))) != r or len(set(map(tuple, raw.T))) != c:
                    continue
            key, groups, graph, colors = canonical_table(raw, shared)
            index = (r, c, key)
            if index not in found:
                stabilizer = graph.count_automorphisms(color=colors)
                assignments = factorial(r) * (1 if shared else factorial(c))
                assert assignments % stabilizer == 0
                found[index] = [r, c, groups, assignments // stabilizer, *([0] * len(ODD_COMBINERS))]
            record = found[index]
            last = record[4 + code]
            if not last or max(a, b) < max(last >> 8, last & 255):
                record[4 + code] = (a << 8) + b
        print("shared" if shared else "split", name, len(found), flush=True)
    return np.array([found[key] for key in sorted(found)], dtype="<u4")


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[2] / "interactive/ruglab/residue_orbits.npz"
    with TemporaryDirectory(dir=path.parent) as temp:
        archive = Path(temp) / path.name
        np.savez_compressed(archive, shared=build(True), split=build(False))
        archive.replace(path)

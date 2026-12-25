"""Seeded conditional order draws with the existing interpolation's value spacing.

The sampler and interpolation are from the November 12 checkerboard head/tail
research. Previewing its target table avoids eagerly expanding polynomial
coefficients, without changing any normalized output value.
"""

from copy import deepcopy
from dataclasses import dataclass
from functools import lru_cache
from random import Random

import numpy as np

from ._orders.core import Basic, interpolation_depth, nu
from ._orders.realize import pre_polynomial, realize
from ._orders.sampler import OrderSampler
from .indexed import IndexedValues, byte_lru

ORDER_COMBINERS = ("or", "xor", "add", "absdiff")


class OrderSampleUnavailable(ValueError):
    """The selected base does not belong to the requested family."""


def head_powers(size):
    """All even exponents that retain a varying even branch at this dyadic side."""
    if size < 2 or size & (size - 1):
        raise ValueError("Use a power-of-two side of at least 2")
    r = size.bit_length() - 1
    return tuple(q for q in range(2, 2 * r, 2) if q < r + int(nu(q)))


def tail_power(size):
    """First even exponent after which the even branch stays erased."""
    heads = head_powers(size)
    return heads[-1] + 2 if heads else 2


@dataclass(frozen=True)
class OrderClassRecipe:
    family: str
    seed: int
    draw: int
    pre_power: int = 2
    twist: tuple[int, ...] = ()
    combiner: str = "or"
    proposal: str = ""
    candidate_family: str = ""
    proposal_size: int = 0
    preview_example: int = 0


@lru_cache(maxsize=8)
def _basic(size, power, twist, combiner):
    return Basic(size, power, twist, combiner)


@lru_cache(maxsize=8)
def _model(sizes):
    start = 0
    groups = []
    for size in sizes:
        groups.append(tuple(range(start, start + size)))
        start += size
    return OrderSampler(groups)


def _map_structure(structure, nodes):
    def group(values):
        return tuple(nodes[i] for i in values)

    return [(group(a), group(b), [group(g) for g in p], [group(g) for g in q]) for a, b, p, q in structure]


def component_levels(count, anchor, structure):
    """Place antipodal components and intervening levels at dyadic precision."""
    need = sum(1 + max(len(p), len(q)) for _, _, p, q in structure)
    half = 1 << (need - 1).bit_length()
    labels = [0] * count
    position = 0
    for a, b, p, q in structure:
        for node in a:
            labels[node] = position
        for node in b:
            labels[node] = position + half
        for groups, start in ((p, position), (q, position + half)):
            for offset, group in enumerate(groups, 1):
                for node in group:
                    labels[node] = start + offset
        position += 1 + max(len(p), len(q))
    labels = [(v - labels[anchor]) % (2 * half) for v in labels]
    return labels, 2 * half


def _interpolated_targets(basic, structure):
    # These placements use the same common denominator scale as realize.py.
    labels, modulus = component_levels(len(basic.nodes), basic.anchor, structure)
    # Valuation of each Lagrange denominator is the sum of its factor depths.
    # This equals realize.py's depth without constructing the huge products.
    depth = interpolation_depth(basic.nodes)
    return np.array([v << depth for v in labels], dtype=object), modulus << depth


@byte_lru(8, 64 << 20, lambda result: result.nbytes)
def _indices(size, power, twist, combiner):
    basic = _basic(size, power, twist, combiner)
    indices = basic.indices.astype(np.min_scalar_type(len(basic.nodes) - 1))
    # Retain only the compact tile in this byte-limited cache.
    basic.__dict__.pop("indices", None)
    indices.flags.writeable = False
    return indices


def order_sample(recipe, size):
    if size < 2 or size > 4096 or size & (size - 1):
        raise OrderSampleUnavailable("Order sampling requires a power-of-two side from 2 to 4096.")
    if size == 2:
        raise OrderSampleUnavailable("The opposite checkerboard is constant at side 2 with this even-power family.")
    if size == 4 and recipe.family == "tail":
        raise OrderSampleUnavailable("The opposite-checkerboard tail is constant at side 4. Use a head pre-power.")
    if recipe.proposal and size != recipe.proposal_size:
        raise OrderSampleUnavailable(
            "Rebuild the family catalogue for the selected Field size to refresh its classifications."
        )
    if recipe.family not in ("head", "tail") or recipe.combiner not in ORDER_COMBINERS:
        raise ValueError("Choose head or tail and OR, XOR, ADD, or ABSDIFF")
    if recipe.draw < 0:
        raise ValueError("Draw index must be nonnegative")
    power = tail_power(size) if recipe.family == "tail" else recipe.pre_power
    twist = () if recipe.family == "tail" else recipe.twist
    if power < 2 or power % 2:
        raise ValueError("Pre-power must be positive and even")
    if recipe.family == "head" and power >= size.bit_length() - 1 + int(nu(power)):
        raise OrderSampleUnavailable(f"Pre-power {power} belongs to the tail at side {size}; choose a head power.")
    basic = _basic(size, power, twist, recipe.combiner)
    components = sorted(basic.components, key=lambda g: (len(g), g))
    nodes = tuple(node for group in components for node in group)
    model = _model(tuple(map(len, components)))
    inverse = {node: i for i, node in enumerate(nodes)}
    draw_seed = f"order-classes:{recipe.seed}:{recipe.draw}"
    _, structure = model.draw(Random(draw_seed), anchor=inverse[basic.anchor])
    structure = _map_structure(structure, nodes)
    outputs, modulus = _interpolated_targets(basic, structure)
    indices = _indices(size, power, twist, recipe.combiner)
    groups = np.unique(outputs)
    gaps = [int(b - a) for a, b in zip(groups, [*groups[1:], int(groups[0]) + modulus], strict=True)]
    cell_counts = np.bincount(indices.ravel(), minlength=len(outputs))
    offset = Random(f"{draw_seed}:color:{recipe.family}:{size}:{power}:{twist}:{recipe.combiner}").random()
    bins = [0] * 16
    for value, count in zip(outputs, cell_counts, strict=True):
        bins[int(((int(value) / modulus + offset) % 1) * 16)] += int(count)
    metadata = {
        "family": recipe.family,
        "seed": recipe.seed,
        "draw": recipe.draw,
        "draw_seed": draw_seed,
        "pre_power": power,
        "twist": list(twist),
        "structure": structure,
        "class_count_hex": hex(model.total),
        "class_count_bits": model.total.bit_length(),
        "groups": len(groups),
        "min_gap_ratio": min(gaps) * len(groups) / modulus,
        "max_gap_ratio": max(gaps) * len(groups) / modulus,
        "cell_bins": bins,
        "largest_bin_fraction": max(bins) / indices.size,
    }
    if recipe.proposal:
        metadata["family_proposal"] = {
            "proposal": recipe.proposal,
            "family": recipe.candidate_family,
            "side": recipe.proposal_size,
            "example": recipe.preview_example,
        }
    spec = {
        "n": size,
        "K": basic.K,
        "M": modulus,
        "sampling": "checkerboard_opposite",
        "checkerboard_axis": "vertical",
        "combine": recipe.combiner,
        "pre": [["pow", power], ["poly", pre_polynomial(twist)]],
        "post": [["lookup", {str(node): hex(int(value)) for node, value in zip(basic.nodes, outputs, strict=True)}]],
        "color": "cmr.emergency",
        "color_offset": offset,
        "order_sample": metadata,
    }
    return IndexedValues(np.array(basic.nodes, dtype=object), indices), outputs, spec


def realize_order_polynomial(spec):
    """Expand the existing interpolating polynomial when coefficients are needed."""
    result = deepcopy(spec)
    info = result["order_sample"]
    basic = _basic(result["n"], info["pre_power"], tuple(info["twist"]), result["combine"])
    coefficients, modulus, _ = realize(basic, info["structure"])
    if modulus != result["M"]:
        raise ValueError("Realize the sampled modulus before changing M")
    result["post"] = [["poly", coefficients]]
    return result

"""Build views of pre-power and post-polynomial patterns."""

from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from math import gcd
from random import Random
from sys import getsizeof

import numpy as np

from . import sampler_comparison
from ._preview_work import check_preview_cancelled
from .engine import Result
from .head_families import head_family_cases
from .indexed import IndexedValues, byte_lru, combination_table
from .odd_odd import ODD_COMBINERS, ODD_STRATEGIES, OddOddRecipe, odd_odd_sample
from .operations import operation
from .order_classes import ORDER_COMBINERS, OrderClassRecipe, OrderSampleUnavailable, head_powers, order_sample
from .post_polynomials import POST_STRATA, draw_post_polynomial, xor_valuation_tail
from .sampler_comparison import (
    MAX_BASES,
    MAX_ISOMETRY_TABLES,
    STRATEGIES,
    ComparisonRecipe,
    comparison_sample,
    power_groups,
)
from .sampling import CARTESIAN_PHASES, checkerboard_indices, doubled_full_view, resample_view
from .specs import SAMPLINGS
from .symmetric_pre import (
    CENTER_LABELS,
    CENTER_OPTIONS,
    FAMILIES,
    MAX_CELLS,
    PRE_MODULUS_STRATEGIES,
    SYMMETRIC_STRATEGIES,
    TILE_SHAPES,
    SymmetricPreRecipe,
    symmetric_pre_sample,
)

COMBINER_COLORS = {
    "and": "cmr.emergency",
    "or": "cmr.emergency",
    "xor": "cmr.emergency",
    "add": "cmr.emergency",
    "absdiff": "cmr.emergency",
    "mult": "cmr.emergency",
    "clmul": "cmr.emergency",
}
M_SELECTIONS = ("catalogue", "distinct_outputs", "minimum_period")
FIELD_SIZES = tuple(1 << exponent for exponent in range(1, 13))
_DENSE_CACHE_LIMIT = 1024
_BLOCK_ROWS = 128
PRE_POWER_STUDY_EXPONENTS = tuple(range(2, 65, 2))

# Q(t) in t + 2t(t - 1)Q(t), with coefficients in ascending order.
_STUDY_TWISTS = (
    (),
    (1,),
    (-3,),
    (0, 1),
    (1, 1),
    (3, -2, 1),
    (0, 0, 1),
    (1, -3, 3, -1),
    (5, 1, 0, 2),
    (0, 0, 0, 0, 1),
    (-1, 4, -2, 0, 0, 1),
    (1, -1, 1, -1, 1, -1, 1),
    (0, 0, 0, 0, 0, 0, 0, 1),
    (7, -5, 0, 3, 0, -2, 0, 1),
    (19, 0, 0, -7, 1),
    (0, -3, 5, 0, -1, 0, 2),
)
_STUDY_POSTS = (
    (0, 1),
    (0, 1, 1),
    (0, 0, 0, 1),
    (0, 1, 0, 3),
    (0, 0, 1, 1),
    (0, 3, 0, 0, 1),
    (0, 0, 1, 0, 0, 3),
    (0, 1, 0, 1, 0, 0, 0, 1),
    (0,) * 7 + (1,),
    (0,) * 14 + (1,),
)


@dataclass(frozen=True)
class PatternRecipe:
    combiner: str
    pre_power: int
    twist: int
    post_power: int


@dataclass(frozen=True)
class PrePowerStudyRecipe:
    pre_power: int
    twist_index: int
    post_index: int
    combiner: str = "or"


@dataclass(frozen=True)
class PostRecipe:
    combiner: str
    family: str
    valuation: int
    seed: int
    draw: int
    rotate_colors: bool = False

    def polynomial(self, size):
        return draw_post_polynomial(max(8, 2 * size), self.family, self.valuation, self.seed, self.draw)


@dataclass(frozen=True)
class XorValuationRecipe(PostRecipe):
    def polynomial(self, size):
        if size != 2:
            return super().polynomial(size)
        # On odd inputs {1, 3}, each power of valuation v has the same
        # half-modulus difference at the first precision that distinguishes them.
        power = 1 << self.valuation
        modulus = 4 if self.valuation == 0 else 8 << self.valuation
        return (-1,) + (0,) * (power - 1) + (1,), modulus


class CatalogueUnavailable(ValueError):
    """The catalogue has no construction for a requested domain."""


type Recipe = (
    PatternRecipe
    | PostRecipe
    | PrePowerStudyRecipe
    | OrderClassRecipe
    | ComparisonRecipe
    | OddOddRecipe
    | SymmetricPreRecipe
)


@dataclass(frozen=True)
class RecipeCatalogue[R: Recipe]:
    """Ordered recipe dimensions and a factory accepting their named values."""

    dimensions: dict[str, tuple]
    build: Callable[..., R]

    for_size: Callable[[int], RecipeCatalogue[R]] | None = None
    page_group: tuple[str, Callable] | None = None
    combiner_pool: tuple[str, ...] = ()
    default_parameters: dict[str, tuple] | None = None

    def recipes(self):
        return [
            self.build(**dict(zip(self.dimensions, values, strict=True)))
            for values in product(*self.dimensions.values())
        ]


def pre_power_study_catalogue():
    return RecipeCatalogue(
        {
            "combiner": tuple(COMBINER_COLORS),
            "twist_index": tuple(range(len(_STUDY_TWISTS))),
            "post_index": tuple(range(len(_STUDY_POSTS))),
            "pre_power": PRE_POWER_STUDY_EXPONENTS,
        },
        lambda pre_power, twist_index, post_index, combiner: PrePowerStudyRecipe(
            pre_power, twist_index, post_index, combiner
        ),
    )


def pre_power_study_recipes():
    """Return one ordered sweep of even exponents for each twist and post pair."""
    return pre_power_study_catalogue().recipes()


def post_polynomial_catalogue(draws=24, seed=0):
    def build(draw, stratum, combiner):
        family, valuation = stratum
        return PostRecipe(combiner, family, valuation, seed, draw)

    return RecipeCatalogue(
        {"draw": tuple(range(draws)), "stratum": POST_STRATA, "combiner": tuple(COMBINER_COLORS)},
        build,
    )


def xor_valuation_catalogue(*, size=128, draws=64, seed=0, valuations=None):
    """Same-valuation polynomial and monomial shift-class draws for identity-pre XOR."""
    if size not in FIELD_SIZES:
        raise CatalogueUnavailable("XOR valuation sampling requires a power-of-two side from 2 to 4096.")
    requested = None if valuations is None else tuple(valuations)
    valuations = tuple(range(xor_valuation_tail(2 * size) + 1)) if requested is None else requested
    if draws < 1 or not valuations or any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in valuations):
        raise ValueError("Choose positive draws and nonnegative integer valuations")
    valuations = tuple(sorted(set(valuations)))

    def build(valuation, draw, post_sampling="polynomial"):
        family = post_sampling
        if post_sampling == "polynomial":
            family = "odd sum" if valuation == 0 else "even sum"
        return XorValuationRecipe("xor", family, valuation, seed, draw, rotate_colors=True)

    return RecipeCatalogue(
        {"valuation": valuations, "post_sampling": ("polynomial", "monomial"), "draw": tuple(range(draws))},
        build,
        for_size=lambda side: xor_valuation_catalogue(size=side, draws=draws, seed=seed, valuations=requested),
        default_parameters={"post_sampling": ("polynomial",)},
    )


def sampler_comparison_catalogue(
    *,
    size=64,
    draws=16,
    seed=0,
    concentration=1.0,
    strategies=tuple(STRATEGIES),
    max_bases=MAX_BASES,
    isometry_offsets=(0, 1, 2),
    max_isometry_tables=MAX_ISOMETRY_TABLES,
):
    """Compare exact unions of selected combiners, with explicit feasibility limits."""
    strategies = () if strategies is None else tuple(strategies)
    isometry_offsets = () if isometry_offsets is None else tuple(isometry_offsets)
    if draws < 1 or not np.isfinite(concentration) or concentration <= 0 or max_bases < 1 or max_isometry_tables < 1:
        raise ValueError("Use positive draws, concentration, and work limits")
    if not strategies or set(strategies) - STRATEGIES.keys():
        raise ValueError("Choose known comparison strategies")
    if not isometry_offsets or any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in isometry_offsets):
        raise ValueError("Choose nonnegative integer isometry precision offsets")
    try:
        groups = power_groups(size)
    except sampler_comparison.ComparisonUnavailable as error:
        raise CatalogueUnavailable(str(error)) from error
    return RecipeCatalogue(
        {"power_group": groups, "strategy": strategies, "draw": tuple(range(draws))},
        lambda power_group, strategy, draw, combiners=ORDER_COMBINERS: ComparisonRecipe(
            power_group,
            strategy,
            draw,
            seed,
            concentration,
            max_bases,
            isometry_offsets,
            max_isometry_tables,
            combiners=combiners,
        ),
        for_size=lambda side: sampler_comparison_catalogue(
            size=side,
            draws=draws,
            seed=seed,
            concentration=concentration,
            strategies=strategies,
            max_bases=max_bases,
            isometry_offsets=isometry_offsets,
            max_isometry_tables=max_isometry_tables,
        ),
        combiner_pool=ORDER_COMBINERS,
    )


def post_polynomial_recipes(draws=24, seed=0):
    """Cycle through the strata on each pass through the catalogue."""
    return post_polynomial_catalogue(draws, seed).recipes()


def odd_odd_catalogue(*, draws=16, seed=0, concentration=1.0, strategies=tuple(ODD_STRATEGIES), max_cells=16_000_000):
    """Draw from the deduplicated union of the checked odd-odd combiners."""
    strategies = () if strategies is None else tuple(strategies)
    if draws < 1 or max_cells < 1 or not np.isfinite(concentration) or concentration <= 0:
        raise ValueError("Use positive draws, concentration, and a positive cell-work limit.")
    if not strategies or set(strategies) - ODD_STRATEGIES.keys():
        raise ValueError("Choose known odd-odd strategies.")

    def build(strategy, draw, combiners=ODD_COMBINERS):
        subset = set(combiners)
        if not subset or subset.difference(ODD_COMBINERS):
            raise ValueError("Choose a nonempty subset of the odd-odd combiners.")
        ordered = tuple(combiner for combiner in ODD_COMBINERS if combiner in subset)
        return OddOddRecipe(ordered, strategy, draw, seed, concentration, max_cells)

    return RecipeCatalogue({"strategy": strategies, "draw": tuple(range(draws))}, build, combiner_pool=ODD_COMBINERS)


def symmetric_pre_catalogue(
    *,
    draws=16,
    seed=0,
    concentration=1.0,
    strategies=tuple(SYMMETRIC_STRATEGIES),
    extra_pre_bits=(0, 1, 2),
    max_cells=MAX_CELLS,
):
    """Browse complete raw unions at selected dyadic pre-precisions."""
    strategies = () if strategies is None else tuple(strategies)
    extra_pre_bits = () if extra_pre_bits is None else tuple(extra_pre_bits)
    if draws < 1 or max_cells < 1 or not np.isfinite(concentration) or concentration <= 0:
        raise ValueError("Use positive draws, concentration, and a positive cell-work limit.")
    if not strategies or set(strategies) - SYMMETRIC_STRATEGIES.keys():
        raise ValueError("Choose known nonmerging strategies.")
    if not extra_pre_bits or any(
        isinstance(bits, bool) or not isinstance(bits, int) or not 0 <= bits < 32 for bits in extra_pre_bits
    ):
        raise ValueError("Choose pre-precision offsets from 0 to 31.")

    def build(
        center,
        polynomial_family,
        extra_pre_bits,
        strategy,
        draw,
        combiners=ODD_COMBINERS,
        *,
        pre_modulus_strategy="family_minimum",
        tile_shape="any",
    ):
        subset = set(combiners)
        if not subset or subset.difference(ODD_COMBINERS):
            raise ValueError("Choose a nonempty subset of the seven symmetric combiners.")
        ordered = tuple(combiner for combiner in ODD_COMBINERS if combiner in subset)
        if pre_modulus_strategy not in PRE_MODULUS_STRATEGIES or tile_shape not in TILE_SHAPES:
            raise ValueError("Choose a known pre-modulus strategy and fundamental tile shape.")
        return SymmetricPreRecipe(
            center,
            polynomial_family,
            extra_pre_bits,
            ordered,
            strategy,
            draw,
            seed,
            concentration,
            max_cells,
            pre_modulus_strategy,
            tile_shape,
        )

    return RecipeCatalogue(
        {
            "center": CENTER_OPTIONS,
            "polynomial_family": FAMILIES,
            "pre_modulus_strategy": tuple(PRE_MODULUS_STRATEGIES),
            "extra_pre_bits": tuple(sorted(set(extra_pre_bits))),
            "tile_shape": TILE_SHAPES,
            "strategy": strategies,
            "draw": tuple(range(draws)),
        },
        build,
        combiner_pool=ODD_COMBINERS,
        default_parameters={"pre_modulus_strategy": ("family_minimum",), "tile_shape": ("any",)},
    )


def order_class_catalogue(family="tail", *, seed=0, draws=64, size=64, twists=((), (1,), (3, -2, 1))):
    """Uniform whole-tail or conditional-head order draws, fastest by draw."""
    if family not in ("tail", "head") or draws < 1:
        raise ValueError("Choose head or tail and a positive number of draws")
    if size not in FIELD_SIZES:
        raise ValueError("Order galleries require power-of-two sides from 2 to 4096")
    if family == "tail":
        return RecipeCatalogue({"draw": tuple(range(draws))}, lambda draw: OrderClassRecipe("tail", seed, draw))
    return RecipeCatalogue(
        {
            "pre_power": head_powers(size),
            "twist": tuple(tuple(q) for q in twists),
            "combiner": ORDER_COMBINERS,
            "draw": tuple(range(draws)),
        },
        lambda pre_power, twist, combiner, draw: OrderClassRecipe("head", seed, draw, pre_power, twist, combiner),
    )


def head_family_catalogue(*, size=64, seed=0, draws=32, twists=((), (1,), (3, -2, 1)), proposals=None):
    """Compare alternative head partitions, balancing the configured bases."""
    if size not in FIELD_SIZES:
        raise CatalogueUnavailable("Head-family proposals require a power-of-two side from 2 to 4096.")
    if not head_powers(size):
        raise CatalogueUnavailable("There are no period-preserving head pre-powers at side 2.")
    if draws < 1:
        raise ValueError("Supply a positive number of examples per candidate family")
    kwargs = {} if proposals is None else {"proposals": tuple(proposals)}
    cases = head_family_cases(size, seed, twists, **kwargs)
    return RecipeCatalogue(
        {"family": cases, "draw": tuple(range(draws))},
        lambda family, draw: family.recipe(seed, draw),
        page_group=("family", lambda family: family.proposal.replace("_", " ").capitalize()),
        for_size=lambda side: head_family_catalogue(
            size=side, seed=seed, draws=draws, twists=twists, proposals=proposals
        ),
    )


def recipe_description(recipe, size):
    if isinstance(recipe, ComparisonRecipe):
        return f"{recipe.group} · {STRATEGIES[recipe.strategy]} · draw {recipe.draw + 1}"
    if isinstance(recipe, OddOddRecipe):
        return f"{ODD_STRATEGIES[recipe.strategy]} · draw {recipe.draw + 1}"
    if isinstance(recipe, SymmetricPreRecipe):
        family = recipe.polynomial_family.replace("_", " ")
        center = CENTER_LABELS.get(recipe.center, f"Center {recipe.center}")
        return (
            f"{center} · {family} · +{recipe.extra_pre_bits} pre bits · "
            f"{PRE_MODULUS_STRATEGIES[recipe.pre_modulus_strategy]} · {recipe.tile_shape.title()} · "
            f"{SYMMETRIC_STRATEGIES[recipe.strategy]} · draw {recipe.draw + 1}"
        )
    if isinstance(recipe, OrderClassRecipe):
        if recipe.proposal:
            return f"{recipe.candidate_family} · example {recipe.preview_example + 1}"
        return f"{recipe.family.title()} order · draw {recipe.draw + 1} · seed {recipe.seed}"
    if isinstance(recipe, PatternRecipe):
        return f"Pre {recipe.pre_power} · twist {recipe.twist} · post {recipe.post_power}"
    if isinstance(recipe, PrePowerStudyRecipe):
        return f"Pre {recipe.pre_power} · twist {recipe.twist_index} · post {recipe.post_index}"
    coefficients, modulus = recipe.polynomial(size)
    if recipe.family in ("odd power", "even power", "monomial"):
        return f"{recipe.family} · p={len(coefficients) - 1} · a={coefficients[-1]}"
    valuation = (
        recipe.valuation if isinstance(recipe, XorValuationRecipe) else (modulus // max(8, 2 * size)).bit_length() - 1
    )
    return f"{recipe.family} · v={valuation} · degree {len(coefficients) - 1}"


def exploration_catalogue():
    return RecipeCatalogue(
        {
            "twist": (0, 1, -3),
            "post_power": (3, 7, 14, 27),
            "pre_power": (2, 4, 6, 8, 10, 12, 14, 16),
            "combiner": tuple(COMBINER_COLORS),
        },
        PatternRecipe,
    )


def exploration_recipes():
    return exploration_catalogue().recipes()


def _repeat_shape(values):
    """Recognize square and diamond tiles on a known dyadic square torus."""
    half = values.shape[0] // 2
    upper_left, upper_right = values[:half, :half], values[:half, half:]
    lower_left, lower_right = values[half:, :half], values[half:, half:]
    if np.array_equal(values[:half], values[half:]) or np.array_equal(values[:, :half], values[:, half:]):
        return None
    if not (np.array_equal(upper_left, lower_right) and np.array_equal(upper_right, lower_left)):
        return "square"
    if half == 1:
        return "diamond"
    quarter = half // 2
    # A larger subgroup would contain an order-four shift whose double is
    # the half-diagonal. The other two candidates are inverses of these.
    if any(_matches_shift(values, quarter, dx) for dx in (quarter, 3 * quarter)):
        return None
    return "diamond"


def _matches_shift(values, dy, dx):
    height, width = values.shape
    rows = ((slice(dy, None), slice(None, height - dy)), (slice(None, dy), slice(height - dy, None)))
    cols = ((slice(dx, None), slice(None, width - dx)), (slice(None, dx), slice(width - dx, None)))
    return all(
        np.array_equal(values[y, x], values[other_y, other_x]) for (y, other_y), (x, other_x) in product(rows, cols)
    )


def _distinct_powers(inputs, power):
    """Return powered residues at the least modulus preserving inputs and zero."""
    if inputs[-1] == 0:
        return np.array([0], dtype=object), 1
    common = int(np.bitwise_or.reduce(inputs))
    shift = (common & -common).bit_length() - 1
    reduced = inputs >> shift if shift else inputs
    nonzero = reduced[1:] if reduced[0] == 0 else reduced
    max_depth = int(np.bitwise_count((nonzero & -nonzero) - 1).max())
    low = max_depth * power + 1
    # Bound the difference depth using the input width, the greatest input
    # valuation and the valuation of the power.
    high = int(reduced[-1]).bit_length() + (power - 1) * max_depth + (power & -power).bit_length()
    if high <= 64:
        # Unsigned wraparound computes exactly the low 64 bits of the power.
        residues = _power_uint64(reduced, power)
    else:
        modulus = 1 << high
        residues = np.asarray([pow(z, power, modulus) for z in reduced.tolist()], dtype=object)
    while low < high:
        check_preview_cancelled()
        middle = (low + high) // 2
        mask = (1 << middle) - 1
        masked = residues & mask
        if residues.dtype == np.uint64:
            distinct = np.unique(masked).size
        else:
            distinct = len(set(masked))
        if distinct == residues.size:
            high = middle
        else:
            low = middle + 1
    mask = (1 << low) - 1
    offset = shift * power
    dtype = np.uint64 if low + offset <= 64 else object
    residues = (residues & mask).astype(dtype, copy=False)
    return residues << offset, 1 << (low + offset)


def _power_uint64(values, power):
    base = values.astype(np.uint64)
    result = np.ones_like(base)
    while power:
        check_preview_cancelled()
        if power & 1:
            result *= base
        power >>= 1
        if power:
            base *= base
    return result


@dataclass(frozen=True)
class SampledField:
    values: IndexedValues
    spec: dict
    repeat_shape: str
    zero_fraction: float

    @property
    def distinct_values(self):
        return len(self.values.labels)

    @property
    def result(self):
        """Materialize exact cell values for analysis or export."""
        return Result(
            self.values.expand().astype(object, copy=False), self.spec["M"], self.spec, colors=self.spec["color"]
        )


class PeriodTargetError(ValueError):
    """The fixed recipe cannot attain the displayed axis periods."""


def _has_full_axis_periods(indices, outputs=None):
    """Exclude both half-periods on the catalogue's known dyadic torus."""
    if outputs is None:
        remap = None
    else:
        _, remap = np.unique(outputs, return_inverse=True)
    half = indices.shape[0] // 2
    for left, right in ((indices[:half], indices[half:]), (indices[:, :half], indices[:, half:])):
        for start in range(0, len(left), _BLOCK_ROWS):
            a, b = left[start : start + _BLOCK_ROWS], right[start : start + _BLOCK_ROWS]
            if not np.array_equal(a if remap is None else remap[a], b if remap is None else remap[b]):
                break
        else:
            return False
    return True


def _post_residues(inputs, post, modulus):
    """Evaluate a catalogue post-operation without constructing large powers."""
    name, arg = post[0]
    if name == "pow":
        stride, coefficients = arg, (0, 1)
    else:
        coefficients = arg
        stride = gcd(*(i for i, coefficient in enumerate(coefficients) if coefficient)) or 1
        coefficients = coefficients[::stride]
    mask = modulus - 1
    if modulus <= 1 << 64:
        values = (
            np.asarray(inputs & mask, dtype=np.uint64)
            if inputs.dtype == object
            else inputs.astype(np.uint64, copy=False) & np.uint64(mask)
        )
        if stride > 1:
            values = _power_uint64(values, stride) & mask
        outputs = np.zeros_like(values)
        for coefficient in reversed(coefficients):
            outputs = (outputs * values + (coefficient & mask)) & mask
        return outputs
    values = inputs.astype(object)
    if stride > 1:
        values = operation(values, "pow", stride, modulus=modulus)
    return operation(values, "poly", coefficients, modulus=modulus) % modulus


def _post_difference_bound(inputs, post):
    """Bound the bit length of every nonzero integer output difference."""
    name, arg = post[0]
    width = max(1, int(inputs[-1]).bit_length())
    if name == "pow":
        return width * arg + 2
    return width * (len(arg) - 1) + max(abs(c).bit_length() for c in arg) + len(arg).bit_length() + 2


def _minimum_period_values(base, outputs, spec):
    size = base.indices.shape[0]
    message = f"No M gives {size}x{size} axis periods at K={spec['K']}."
    if not _has_full_axis_periods(base.indices):
        raise PeriodTargetError(message)
    high = spec["M"].bit_length() - 1
    if not _has_full_axis_periods(base.indices, outputs):
        bound = _post_difference_bound(base.labels, spec["post"])
        while high < bound:
            high = min(bound, max(high + 1, 2 * high))
            outputs = _post_residues(base.labels, spec["post"], 1 << high)
            if _has_full_axis_periods(base.indices, outputs):
                break
        else:
            raise PeriodTargetError(message)
    low = 0
    # Reducing a polynomial result only adds periods. The upper residues
    # therefore suffice for every smaller candidate modulus.
    while high - low > 1:
        check_preview_cancelled()
        middle = (low + high) // 2
        if _has_full_axis_periods(base.indices, outputs & ((1 << middle) - 1)):
            high = middle
        else:
            low = middle
    modulus = 1 << high
    return outputs & (modulus - 1), modulus


def _minimum_group_values(outputs, modulus):
    """Reduce M while keeping the partition of actual catalogue outputs."""
    labels = np.unique(outputs)
    low, high = 0, modulus.bit_length() - 1
    while low < high:
        check_preview_cancelled()
        middle = (low + high) // 2
        if np.unique(labels & ((1 << middle) - 1)).size == labels.size:
            high = middle
        else:
            low = middle + 1
    modulus = 1 << low
    return outputs & (modulus - 1), modulus


def _finish_field(base, outputs, counts, spec, repeat, m_selection):
    if m_selection == "distinct_outputs":
        outputs, modulus = _minimum_group_values(outputs, spec["M"])
        spec = {**spec, "M": modulus}
    elif m_selection == "minimum_period":
        outputs, modulus = _minimum_period_values(base, outputs, spec)
        spec = {**spec, "M": modulus}
    zeros = int(counts[outputs == 0].sum())
    labels, inverse = np.unique(outputs, return_inverse=True)
    indices = base.indices
    if len(labels) == len(outputs):
        labels = outputs
    else:
        indices = inverse.astype(np.min_scalar_type(len(labels) - 1))[indices]
        repeat = "constant" if len(labels) == 1 else (_repeat_shape(indices) or "smaller tile")
    if spec["sampling"] == "odd_even":
        indices = indices.T
    return SampledField(IndexedValues(labels, indices), spec, repeat, zeros / indices.size)


@lru_cache(maxsize=64)
def _operand_table(q, twist, K, coordinates):
    mask = K - 1
    pre = [pow(i, q, K) for i in coordinates]
    if twist:
        if isinstance(twist, tuple):
            pre = operation(np.array(pre, dtype=object), "poly", twist, modulus=K)
        else:
            pre = [(t + 2 * twist * t * (t - 1)) & mask for t in pre]
    return np.unique(np.asarray(pre, dtype=np.int64), return_inverse=True)


@byte_lru(32, 48 << 20, lambda result: result[0].nbytes + result[1].nbytes + result[2].nbytes)
def _indexed_pairs(q, twist, K, combiner, x_coords, y_coords):
    x_values, x_index = _operand_table(q, twist, K, x_coords)
    y_values, y_index = _operand_table(q, twist, K, y_coords)
    return combination_table(y_values, x_values, combiner), x_index, y_index


@lru_cache(maxsize=4)
def _checker_positions(size, period, sampling):
    return _checker_block(size, period, sampling, 0, size)


def _checker_block(size, period, sampling, start, stop):
    x, y = checkerboard_indices(
        np.arange(size, dtype=np.int16)[None, :],
        np.arange(start, stop, dtype=np.int16)[:, None],
        sampling,
        axis="vertical",
    )
    return x % period, y % period


def _identity_xor(size, sampling):
    dtype = np.min_scalar_type(size - 1)
    if sampling.startswith("checkerboard"):
        period = 2 * size
        phase = int(sampling == "checkerboard_opposite")
        indices = np.empty((size, size), dtype=dtype)
        for start in range(0, size, _BLOCK_ROWS):
            check_preview_cancelled()
            stop = min(start + _BLOCK_ROWS, size)
            x, y = _checker_block(size, period, sampling, start, stop)
            indices[start:stop] = (x ^ y) >> 1
        return np.arange(phase, period, 2), indices
    axis = np.arange(size, dtype=dtype)
    indices = axis[:, None] ^ axis[None, :]
    if sampling in CARTESIAN_PHASES:
        x, y = CARTESIAN_PHASES[sampling]
        return np.arange(x ^ y, 2 * size, 2), indices
    return np.arange(size), indices


@byte_lru(32, 96 << 20, lambda result: result[0].nbytes + result[2].nbytes)
def _base_field(q, twist, K, combiner, size, sampling):
    if sampling == "doubled_checkerboard_opposite":
        full, _, _ = _base_field(q, twist, K, combiner, size, "full")
        labels = full.labels
        indices = resample_view(full.indices, sampling)
    elif q == 1 and combiner == "xor":
        labels, indices = _identity_xor(size, sampling)
    elif sampling.startswith("checkerboard"):
        # Same-parity XOR can have a combined period half the operand period.
        period = size * (2 if sampling == "checkerboard_same" and combiner == "xor" else 1)
        pairs, x_index, y_index = _indexed_pairs(q, twist, K, combiner, range(period), range(period))
        labels = pairs.labels
        if size <= _DENSE_CACHE_LIMIT:
            x, y = _checker_positions(size, period, sampling)
            indices = pairs.indices[y_index[y], x_index[x]]
        else:
            indices = np.empty((size, size), dtype=pairs.indices.dtype)
            for start in range(0, size, _BLOCK_ROWS):
                stop = min(start + _BLOCK_ROWS, size)
                x, y = _checker_block(size, period, sampling, start, stop)
                indices[start:stop] = pairs.indices[y_index[y], x_index[x]]
    else:
        phases = CARTESIAN_PHASES.get(sampling)
        x_coords, y_coords = (
            (range(size), range(size))
            if phases is None
            else (
                range(phases[0], 2 * size, 2),
                range(phases[1], 2 * size, 2),
            )
        )
        pairs, x_index, y_index = _indexed_pairs(q, twist, K, combiner, x_coords, y_coords)
        labels = pairs.labels
        indices = pairs.indices[y_index[:, None], x_index[None, :]]

    if size <= _DENSE_CACHE_LIMIT:
        counts = np.bincount(indices.ravel(), minlength=len(labels))
    else:
        counts = np.zeros(len(labels), dtype=np.intp)
        for start in range(0, size, _BLOCK_ROWS):
            check_preview_cancelled()
            block_counts = np.bincount(indices[start : start + _BLOCK_ROWS].ravel())
            counts[: block_counts.size] += block_counts
    present = counts != 0
    if not present.all():
        labels = labels[present]
        counts = counts[present]
        remap = (np.cumsum(present) - 1).astype(np.min_scalar_type(len(labels) - 1))
        if size <= _DENSE_CACHE_LIMIT:
            indices = remap[indices]
        else:
            compact = indices if indices.dtype == remap.dtype else np.empty(indices.shape, dtype=remap.dtype)
            for start in range(0, size, _BLOCK_ROWS):
                block = slice(start, start + _BLOCK_ROWS)
                compact[block] = remap[indices[block]]
            indices = compact
    repeat = "constant" if len(labels) == 1 else (_repeat_shape(indices) or "smaller tile")
    labels.flags.writeable = indices.flags.writeable = counts.flags.writeable = False
    return IndexedValues(labels, indices), repeat, counts


def _power_bytes(result):
    labels, modulus = result
    # Object arrays also own Python integers, each bounded by the modulus.
    return labels.nbytes + (labels.size * getsizeof(modulus) if labels.dtype == object else 0)


@byte_lru(16, 32 << 20, _power_bytes)
def _powered_labels(q, twist, K, combiner, size, sampling, power):
    base, _, _ = _base_field(q, twist, K, combiner, size, sampling)
    powers, modulus = _distinct_powers(base.labels, power)
    powers.flags.writeable = False
    return powers, modulus


def _sample_post_field(recipe, size, sampling, m_selection):
    coefficients, modulus = recipe.polynomial(size)
    combiner = recipe.combiner
    K = (
        2 * size
        if sampling in CARTESIAN_PHASES or (combiner == "xor" and sampling.startswith("checkerboard"))
        else size
    )
    label_sampling = "even_odd" if sampling == "odd_even" else sampling
    base, repeat, counts = _base_field(1, 0, K, combiner, size, label_sampling)
    post = [["poly", list(coefficients)]]
    outputs = _post_residues(base.labels, post, modulus)
    spec = {
        "n": size,
        "K": K,
        "M": modulus,
        "pre": [],
        "sampling": sampling,
        "combine": combiner,
        "post": post,
        "color": COMBINER_COLORS[combiner],
    }
    if recipe.rotate_colors:
        spec["color_offset"] = Random(
            f"xor-valuation-rotation:{recipe.seed}:{size}:{recipe.family}:{recipe.valuation}:{recipe.draw}"
        ).random()
    if sampling.startswith("checkerboard"):
        spec["checkerboard_axis"] = "vertical"
    return _finish_field(base, outputs, counts, spec, repeat, m_selection)


def _pre_modulus(q, size, sampling, combiner):
    K = size * (q & -q)
    if sampling == "even_even":
        # (2i)^q leaves q low zero bits, so i^q sees a modulus of K >> q.
        return K << q
    if sampling in CARTESIAN_PHASES or (sampling == "checkerboard_same" and combiner == "xor"):
        # Cartesian samples advance by two. In same-parity XOR a size-cell
        # shift toggles both odd operands' top bits, which cancel.
        return K << 1
    return K


def _study_twist(coefficients):
    if not coefficients:
        return ()
    twist = [0, 1, *([0] * len(coefficients))]
    for i, coefficient in enumerate(coefficients, 1):
        twist[i] -= 2 * coefficient
        twist[i + 1] += 2 * coefficient
    return tuple(twist)


def _distinct_polynomial(inputs, coefficients):
    # The catalogue uses nonnegative coefficients and no constant, so the
    # integer polynomial is strictly increasing on these nonnegative inputs.
    outputs = operation(inputs, "poly", coefficients)
    values = {*outputs, 0}
    low, high = 0, int(outputs[-1]).bit_length()
    while low < high:
        check_preview_cancelled()
        middle = (low + high) // 2
        mask = (1 << middle) - 1
        if len({value & mask for value in values}) == len(values):
            high = middle
        else:
            low = middle + 1
    modulus = 1 << low
    return outputs % modulus, modulus


def _sample_pre_power_study(recipe, size, sampling, m_selection):
    q = recipe.pre_power
    K = _pre_modulus(q, size, sampling, recipe.combiner)
    twist = _study_twist(_STUDY_TWISTS[recipe.twist_index])
    post = _STUDY_POSTS[recipe.post_index]
    label_sampling = "even_odd" if sampling == "odd_even" else sampling
    table_K, table_twist = K, twist
    shift = 0
    if sampling == "even_even":
        # Factor 2**q out of each operand before building machine-integer
        # tables. Products carry both factors; the other combiners carry one.
        shift = 2 * q if recipe.combiner in ("mult", "clmul") else q
        table_K = K >> q
        table_twist = (0, *((a << (q * i)) % table_K for i, a in enumerate(twist[1:]))) if twist else ()
        label_sampling = "full"
    base, repeat, counts = _base_field(q, table_twist, table_K, recipe.combiner, size, label_sampling)
    base = IndexedValues(base.labels.astype(object) << shift, base.indices)
    labels, modulus = _distinct_polynomial(base.labels, post)
    spec = {
        "n": size,
        "K": K,
        "M": modulus,
        "pre": [["pow", q], ["poly", list(twist)]] if twist else [["pow", q]],
        "sampling": sampling,
        "combine": recipe.combiner,
        "post": [["poly", list(post)]],
        "color": COMBINER_COLORS[recipe.combiner],
    }
    if sampling.startswith("checkerboard"):
        spec["checkerboard_axis"] = "vertical"
    return _finish_field(base, labels, counts, spec, repeat, m_selection)


def _opposite_layout(base, outputs, spec, size, sampling):
    """Apply either opposite-checkerboard layout to the same sampled scalar map."""
    if sampling == "doubled_checkerboard_opposite":
        doubled = _base_field(spec["pre"][0][1], tuple(spec["pre"][1][1]), spec["K"], spec["combine"], size, sampling)[
            0
        ]
        outputs = outputs[np.searchsorted(base.labels, doubled.labels)]
        base = doubled
        spec = {**spec, "sampling": sampling}
    return base, outputs, spec


def _sample_field(
    recipe: Recipe,
    size: int,
    sampling: str,
    *,
    minimum_post_modulus=False,
    m_selection=None,
) -> SampledField:
    """Build a field with catalogue, distinct-output, or minimum-period M.

    Distinct-output mode preserves the catalogue output partition, including
    zero only when present. Minimum-period mode keeps K fixed and raises
    PeriodTargetError when the displayed axis periods cannot be attained.
    minimum_post_modulus=True selects minimum-period mode.
    """
    if size not in FIELD_SIZES:
        raise ValueError("Choose a power-of-two field size from 2 to 4096 cells")
    if sampling not in SAMPLINGS:
        raise ValueError("Unknown sampling: " + sampling)
    if m_selection is None:
        m_selection = "minimum_period" if minimum_post_modulus else "catalogue"
    if m_selection not in M_SELECTIONS:
        raise ValueError("Unknown M-selection: " + str(m_selection))
    if minimum_post_modulus and m_selection != "minimum_period":
        raise ValueError("minimum_post_modulus=True conflicts with the selected M policy")
    if isinstance(recipe, SymmetricPreRecipe):
        if sampling != "full" or m_selection != "catalogue":
            raise PeriodTargetError("Unsupported configuration. Choose Catalogue and full Cartesian sampling.")
        try:
            base, outputs, counts, spec = symmetric_pre_sample(recipe, size)
        except sampler_comparison.ComparisonUnavailable as error:
            raise PeriodTargetError(str(error)) from error
        # Every symmetric strategy assigns a distinct level to each raw group.
        repeat = "constant" if len(outputs) == 1 else (_repeat_shape(base.indices) or "smaller tile")
        zero_fraction = int(counts[outputs == 0].sum()) / base.indices.size
        return SampledField(IndexedValues(outputs, base.indices), spec, repeat, zero_fraction)
    if isinstance(recipe, OddOddRecipe):
        if sampling != "odd_odd" or m_selection != "catalogue":
            raise PeriodTargetError("Choose Catalogue and odd-odd sampling for these spatial classes.")
        try:
            values, spec, zero_fraction = odd_odd_sample(recipe, size)
        except sampler_comparison.ComparisonUnavailable as error:
            raise PeriodTargetError(str(error)) from error
        repeat = "constant" if len(values.labels) == 1 else (_repeat_shape(values.indices) or "smaller tile")
        return SampledField(values, spec, repeat, zero_fraction)
    if isinstance(recipe, ComparisonRecipe):
        if sampling not in ("checkerboard_opposite", "doubled_checkerboard_opposite") or m_selection != "catalogue":
            raise PeriodTargetError(
                "Sampler comparison fixes its output scale; choose Catalogue and checkerboard opposite or doubled checkerboard opposite."
            )
        try:
            base, outputs, counts, spec = comparison_sample(recipe, size, sampling)
        except sampler_comparison.ComparisonUnavailable as error:
            raise PeriodTargetError(str(error)) from error
        repeat = "constant" if size == 2 else (_repeat_shape(base.indices) or "smaller tile")
        return _finish_field(base, outputs, counts, spec, repeat, m_selection)
    if isinstance(recipe, OrderClassRecipe):
        if sampling not in ("checkerboard_opposite", "doubled_checkerboard_opposite"):
            raise PeriodTargetError(
                "These order classes require checkerboard opposite or doubled checkerboard opposite."
            )
        try:
            base, outputs, spec = order_sample(recipe, size)
        except OrderSampleUnavailable as error:
            raise PeriodTargetError(str(error)) from error
        base, outputs, spec = _opposite_layout(base, outputs, spec, size, sampling)
        counts = np.bincount(base.indices.ravel(), minlength=len(base.labels))
        repeat = _repeat_shape(base.indices) or "smaller tile"
        return _finish_field(base, outputs, counts, spec, repeat, m_selection)
    if isinstance(recipe, PostRecipe):
        return _sample_post_field(recipe, size, sampling, m_selection)
    if isinstance(recipe, PrePowerStudyRecipe):
        return _sample_pre_power_study(recipe, size, sampling, m_selection)
    q = recipe.pre_power
    if q < 2 or q % 2 or recipe.post_power < 1:
        raise ValueError("Use a positive even pre-power and a positive post-power")
    pre = [["pow", q]]
    if recipe.twist:
        # f(t) = t + 2c*t*(t-1) preserves the pre-power's periods.
        pre.append(["poly", [0, 1 - 2 * recipe.twist, 2 * recipe.twist]])
    K = _pre_modulus(q, size, sampling, recipe.combiner)
    if K > 1 << 32:
        raise ValueError("Pre-modulus too large for the catalogue's integer tables")
    spec = {
        "n": size,
        "K": K,
        "M": 1,
        "pre": pre,
        "sampling": sampling,
        "combine": recipe.combiner,
        "color": COMBINER_COLORS[recipe.combiner],
    }
    if sampling.startswith("checkerboard"):
        spec["checkerboard_axis"] = "vertical"
    # The mixed samplings are transposes because the catalogue combiners are symmetric.
    label_sampling = "even_odd" if sampling == "odd_even" else sampling
    base, repeat, counts = _base_field(q, recipe.twist, K, recipe.combiner, size, label_sampling)
    powers, modulus = _powered_labels(q, recipe.twist, K, recipe.combiner, size, label_sampling, recipe.post_power)
    spec.update(M=modulus, post=[["pow", recipe.post_power]])
    return _finish_field(base, powers, counts, spec, repeat, m_selection)


def sample_field(
    recipe: Recipe,
    size: int,
    sampling: str,
    *,
    minimum_post_modulus=False,
    m_selection=None,
    centered=False,
) -> SampledField:
    """Build a catalogue field, optionally centering the original coordinates.

    centered=True offsets the displayed axes around -size/2 before sampling.
    The original origin, or the nearest selected coordinates, lies at the
    middle cell. Doubled full uses the full-grid modulus and rotates and
    doubles its cells into a crop of the same size.
    """
    base_sampling = "full" if sampling == "doubled_full" else sampling
    field = _sample_field(
        recipe, size, base_sampling, minimum_post_modulus=minimum_post_modulus, m_selection=m_selection
    )
    if not centered and sampling == base_sampling:
        return field
    indices = field.values.indices
    spec = dict(field.spec)
    repeat = field.repeat_shape
    if centered:
        half = size // 2
        row_offset = 1 if sampling == "checkerboard_opposite" else 0
        indices = np.roll(indices, (half - row_offset, half), axis=(0, 1))
        spec["origin"] = [-half, -half + row_offset]
    if sampling == "doubled_full":
        indices = doubled_full_view(indices, spec.get("origin", (0, 0)))
        spec["sampling"] = sampling
        labels = field.values.labels
        counts = np.zeros(len(labels), dtype=np.int64)
        for start in range(0, size, _BLOCK_ROWS):
            check_preview_cancelled()
            counts += np.bincount(indices[start : start + _BLOCK_ROWS].ravel(), minlength=len(labels))
        active = counts != 0
        if not np.all(active):
            remap = np.maximum(np.cumsum(active) - 1, 0).astype(np.min_scalar_type(active.sum() - 1))
            indices = remap[indices]
        zero_fraction = int(counts[labels == 0].sum()) / indices.size
        return SampledField(IndexedValues(labels[active], indices), spec, "crop", zero_fraction)
    return SampledField(IndexedValues(field.values.labels, indices), spec, repeat, field.zero_fraction)

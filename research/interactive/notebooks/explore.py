# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.19.6
#   kernelspec:
#     display_name: Rug research
#     language: python
#     name: rug-research
# ---

# %%
from ruglab.studio import *

# %% [markdown]
# ## Explore repeating fields
#
# Run the initial import cell once. Every code cell below defines its own settings and can then run independently.
#
# Each plot comes from one combination of the selected parameter values. The dimension order runs from slowest to fastest. Choose a dimension and click **Slower** or **Faster** to move it. Use **More parameter filters** to choose recipe values such as pre-powers or twists.
#
# **Group fastest** keeps the selected values of the fastest dimensions together when paging. It defaults to 0, so each plot counts individually. Plots fill across rows, or down columns with **Transpose grid** on.
#
# Gallery fields offset both displayed axes by half the side length, centering the original coordinates. Full sampling uses $[-C/2,C/2)^2$ for a full side length $C$. Cartesian sampling preserves its original even/odd phases around the origin; the checkerboard views keep their vertical diagonal orientation. The central cell samples $(0,0)$ where it is included, or a nearest selected coordinate otherwise. The returned specification records the offset in `origin`, so evaluation and export match the centered plot. Additional sampling selects from this centered field.
#
# The checkerboard views run vertically along the operand grid's $x=y$ diagonal. Left-right reflection exchanges the two operands. Centering translates the existing periodic tile without changing the sampling orientation. Checkerboard opposite advances one row to center its reflection axis and put the original coordinate $(1,0)$ at the middle cell, matching doubled checkerboard opposite. Gallery colors apply the colormap directly to the final residue divided by $M$, with no rank remapping or anchoring.
#
# **Doubled full** rotates the full grid by 45°, doubles each cell into a horizontal pair, and crops the result to the selected square size. Its draw and moduli come from **Full**. **Doubled checkerboard opposite** instead duplicates the opposite-parity values one cell left before choosing the post-modulus. Both options are available in **Sampling** and **Additional sampling**.
#
# **Additional sampling** resamples cells from the finished field, using its top-left cell as the parity origin and keeping the original cell colors. **Full** keeps every cell. **Checkerboard same** and **checkerboard opposite** use the inscribed diamond and show it as a square with half the original side length. **Doubled checkerboard opposite** keeps the full size: it keeps opposite-parity cells and copies their values one cell left onto same-parity cells, wrapping at the right edge. The moduli, repeat, zero share, and value count describe the original field. Additional sampling is the fastest dimension by default.
#
# The pager remembers the first plot of the last page you navigated to. Filters, dimension order, and layout changes keep that plot as the anchor. When a filter removes the anchor value, the pager substitutes a remaining value in that dimension while preserving the other parameter values. A temporarily empty selection retains the anchor, so either order of checking and unchecking works. The page containing that anchor is shown.
#
# Changing a gallery option cancels the current preview and starts preparing the new selection. Click **Cancel preview** to stop preparation and keep the last completed preview and its specifications.
#
# The compact status bar below the paging controls and immediately above the preview keeps the same height during updates. Hover to read any clipped details. Amber **Preparing preview…** shows that Python is calculating or encoding the preview. Green **Preview prepared** shows the update number and **Python** preparation time. The timer measures Python preparation rather than frontend delivery and display. **Preview unchanged** confirms that Python produced the same picture. Empty selections, oversized pages, failures, and interruptions show their own status.
#
# Use the wrap control to set how many entries fit per row or column. Set it to 0 for a single block.
#
# By default, each panel uses a pre-modulus chosen for its sampling and a post-modulus computed from its own combined values. The post-modulus is the smallest power of two that keeps distinct values separate and preserves every nonzero value. Titles report both moduli, the zero share, and the repeat. A diamond has half the area of the displayed square. A smaller tile can occur when one operand branch repeats sooner, or when the combiner erases variation. Constant fields are shown too.
#
# **M-selection** is a parameter dimension immediately before **Sampling**. **Catalogue** keeps the original modulus rule. **Distinct outputs** chooses the smallest power-of-two modulus preserving the distinct output groups in the catalogue field; zero needs its own group only when it is already an output. A lone output uses $M=1$. **Minimum period** chooses the smallest power-of-two modulus giving the field size as both least axis periods, with the pre-modulus and operations fixed; it may merge groups, and unattainable periods show an unavailable panel. Select several policies to compare them. Additional sampling keeps the chosen modulus and colors. Set `selected_m_selections=("catalogue", "distinct_outputs", "minimum_period")` to start with all three selected.
#
# `PREVIEW_PIXELS` sets the thumbnail width in pixels. The field size control sets the actual grid used for the calculations and export, with power-of-two side lengths from 2 to 4096.
#
# The catalogue varies the combiner, even pre-power, post-power, and twist coefficient $c$. The pre-polynomial uses $t=x^q$ and evaluates $t+2c t(t-1)$. See the [November research report](../../theory/2026-11-03-combiners-and-order-classes/2026-11-04-combiners-and-order-classes.md#3-a-shared-pre-modulus-for-useful-even-pre-polynomial-families).
#

# %%
PLOTS_PER_PAGE = 32
PREVIEW_PIXELS = 512
DEFAULT_FIELD_SIZES = (128,)
DEFAULT_COMBINERS = ("or",)
DEFAULT_SAMPLINGS = ("full", "checkerboard_same", "checkerboard_opposite", "odd_odd")
DEFAULT_TRANSPOSE = True

gallery_view, displayed_specs = recipe_gallery(
    exploration_catalogue(),
    field_sizes=DEFAULT_FIELD_SIZES,
    selected_combiners=DEFAULT_COMBINERS,
    selected_samplings=DEFAULT_SAMPLINGS,
    transposed=DEFAULT_TRANSPOSE,
    page_size=PLOTS_PER_PAGE,
    # preview_pixels=PREVIEW_PIXELS,
    wrap_after=len(DEFAULT_SAMPLINGS),
    selected_m_selections=("minimum_period",),
)
display(gallery_view)

# %% [markdown]
# For a closer look, retrieve the base specification using its recipe number, field size, M-selection, sampling, and additional sampling, such as `displayed_specs[1, 8, "minimum_period", "even_odd", "checkerboard_same"]`. Recipe numbers stay fixed when you reorder dimensions. Use `export(evaluate(spec), "../output/field.png", mode="values", additional_sampling="checkerboard_same")` to export that view at one pixel per cell.
#

# %% [markdown]
# ## Explore XOR post-polynomials
#
# The operands pass straight to the combiner with a pre-modulus. Each round visits odd and even power-plus-multiplier families, sums of powers with a shared exponent valuation, even-only polynomials, and unrestricted polynomials. The headings identify the family and show either the exponent and multiplier or the precision parameter and polynomial degree. The three broader families use several precisions, and the even sums include a representative of the stabilized high-valuation space.
#
# The draw is uniform within each sampled family and precision on the odd XOR inputs. Each round gives those strata equal space in the gallery. Single powers and stabilized even sums cycle through their finite classes before repeating. Other families draw with replacement. Overlaps can occur across strata and under other samplings. The opposite-parity checkerboard is the reference for the full-period test at sizes of four cells and up. Other samplings and combiners show what the same polynomial does to their inputs.
#
# See the [polynomial period and sampling theory](../../theory/2026-11-02-xor-polynomial-period/2026-11-02-xor-polynomial-period.md) and the [order-class analysis](../../theory/2026-11-03-combiners-and-order-classes/2026-11-04-combiners-and-order-classes.md#6-no-pre-operation-xor-when-order-and-shift-classes-coincide). The gallery colors each final residue $v$ directly at colormap position $v/M$. The research proves uniform order draws for the same-valuation families at a fixed precision. The unrestricted and even-only draws cover numerical shift classes and may repeat an ordering. Use `post_specs[number, size, m_selection, sampling, additional_sampling]["post"]` to inspect the exact polynomial in ascending coefficient order.
#
# **Minimum period** is applied after drawing the polynomial, using the selected sampling's periods. The stratum label still describes the original draw precision; the panel reports the evaluated $M$. Different draws can become identical after minimizing, so the resulting minimum-modulus patterns need not be sampled uniformly.
#
# %%
POST_DRAWS_PER_STRATUM = 24
POST_SEED = 0

post_gallery_view, post_specs = recipe_gallery(
    post_polynomial_catalogue(draws=POST_DRAWS_PER_STRATUM, seed=POST_SEED),
    selected_combiners=("xor",),
    field_sizes=(1024,),
    selected_samplings=("checkerboard_opposite",),
    transposed=False,
    page_size=15,
    initial_page=24,
    preview_pixels=512,
    wrap_after=5,
)
display(post_gallery_view)

# %% [markdown]
# ## An even post-power at two precisions
#
# Both panels use no-pre-operation XOR, the gallery's vertical opposite checkerboard, and the same post-square $H(z)=z^2$. For side length $N=128$, the pre-modulus is $K=2N=256$. The minimum post-modulus retaining least axis periods $(128,128)$ is $M=2K=512$. At that precision, $H(K-z)=H(z)$ on all odd inputs, giving the pseudo-square motifs. One extra bit, $M=1024$, breaks that equality while retaining the same periods. The panels use the gallery's direct $v/M$ coloring.
#

# %%
XOR_SQUARE_SIDE = 128
xor_square_base = {
    "n": XOR_SQUARE_SIDE,
    "K": 2 * XOR_SQUARE_SIDE,
    "pre": [],
    "combine": "xor",
    "sampling": "checkerboard_opposite",
    "checkerboard_axis": "vertical",
    "post": [["pow", 2]],
    "color": "cmr.emergency",
}
xor_square_minimum = 2 * xor_square_base["K"]
xor_square_inputs = np.arange(1, xor_square_base["K"], 2, dtype=object)
xor_square_examples = {}
extra_bits = 1
for label, modulus in (
    ("Minimum M · pseudo-square", xor_square_minimum),
    (f"{extra_bits} extra bit · symmetry fails", 2**extra_bits * xor_square_minimum),
):
    result = evaluate({**xor_square_base, "M": modulus})
    axis_periods = periods(result, certified_torus=True)
    post_values = steps(xor_square_inputs, xor_square_base["post"], modulus=modulus)
    complement_symmetric = np.array_equal(post_values, post_values[::-1])
    assert axis_periods == (XOR_SQUARE_SIDE, XOR_SQUARE_SIDE)
    assert complement_symmetric == (modulus == xor_square_minimum)
    print(f"M={modulus}: least axis periods={axis_periods}; complement symmetry={complement_symmetric}")
    print(f"  H(1)={post_values[0]}, H(K-1)={post_values[-1]}")
    xor_square_examples[label] = result

assert periods(evaluate({**xor_square_base, "M": xor_square_minimum // 2}), certified_torus=True) == (
    XOR_SQUARE_SIDE // 2,
    XOR_SQUARE_SIDE // 2,
)
grid(xor_square_examples, cols=2, width=12, mode="values")
plt.show()

# %% [markdown]
# ## Compare XOR post-polynomial valuations
#
# Each page samples one fixed exponent valuation $v$. Valuation zero uses odd powers, and positive valuations use even powers. Under **More parameter filters**, use **Post sampling** to choose **polynomial** for sums $H(z)=b+\sum_{u\text{ odd}}a_u z^{2^v u}$ or **monomial** for a single power with an odd multiplier. At side $N\ge4$, each method samples uniformly over its own full-period shift classes, anchored by subtracting $H(1)$, at the research precision $M=(2N)2^v$. **Catalogue** preserves that precision. Switching M-selection applies a further transformation and need not preserve the sampler's distribution.
#
# At side 2, both methods have one nonconstant anchored class on the odd XOR inputs 1 and 3. It uses $M=4$ for odd powers and $M=8\cdot2^v$ for even powers. Checkerboard opposite displays horizontal stripes, and doubled checkerboard opposite is constant. Choose **even odd** or **odd even** for a pattern with period 2 on both axes.
#
# Edit the draw count, seed, and initial side below. Back and Next move through valuations in increasing order, beginning with zero. Field size changes rebuild the valuation choices from zero through the shared tail, $v_{\mathrm{tail}}=\max(1,\log_2(2N)-4)$. The final valuation represents all higher valuations as a family, rather than matching the same seed draw across valuations. Single-generator structure begins earlier, at $\max(1,\log_2(2N)-5)$; it does not identify that earlier family with the shared tail. General sums draw with replacement. Monomial and stabilized polynomial draws use seeded cycles and repeat after visiting every class. Checkerboard opposite is the period reference; doubled checkerboard opposite is also available. This cell runs independently after the initial import cell.
#
# Each draw has a seeded random color offset $\delta$. A residue $r$ uses colormap position $(r/M+\delta)\bmod1$. Layouts of the same draw share the offset, and `color_offset` in the saved spec carries it into value-color exports.
#
# %%
XOR_VALUATION_DRAWS = 64
XOR_VALUATION_SEED = 0
XOR_VALUATION_SIDE = 128

xor_valuation_view, xor_valuation_specs = recipe_gallery(
    xor_valuation_catalogue(size=XOR_VALUATION_SIDE, draws=XOR_VALUATION_DRAWS, seed=XOR_VALUATION_SEED),
    field_sizes=(XOR_VALUATION_SIDE,),
    selected_samplings=("checkerboard_opposite",),
    selected_m_selections=("catalogue",),
    grouped_dimensions=4,
    page_size=1,
    group_wrap_after=16,
    # preview_pixels=512,
)
display(xor_valuation_view)


# %% [markdown]
# ## Compare pre-powers across combiners
#
# With the default dimension order, each page runs through the even pre-powers 2 through 64 in the same positions. Read across the first row, then continue on the next row. The defaults show one field size and one sampling in four rows of eight. Keep **Plots per page** at 32 to keep each sweep together.
#
# Use **Combiner** to compare OR, AND, XOR, addition, absolute difference, multiplication, and carryless multiplication. OR is selected initially. By default, pages change the post-polynomial first, then the twist, then the combiner. The headings give their catalogue indices. Twist 0 and post 0 give the pre-power alone. The scan crosses 16 twists, through degree nine in the powered input, with 10 post-polynomials, including mixed degrees. With **Catalogue** selected, the post-modulus preserves the combined value groups, so the post-polynomials can change their color order. Inspect the exact operations in `pre_power_specs[number, size, m_selection, sampling, additional_sampling]`.
#
# %%
pre_power_gallery_view, pre_power_specs = recipe_gallery(
    pre_power_study_catalogue(),
    selected_combiners=("or",),
    field_sizes=(128,),
    selected_samplings=("checkerboard_opposite",),
    transposed=False,
    page_size=32,
    wrap_after=8,
    # preview_pixels=512,
)
display(pre_power_gallery_view)


# %%
# Saved view from Compare pre-powers across combiners.
from ipywidgets import Accordion, Dropdown

saved_pre_power_view, saved_pre_power_specs = recipe_gallery(
    pre_power_study_catalogue(),
    field_sizes=(64,),
    selected_combiners=("or", "xor", "add", "absdiff"),
    selected_m_selections=("catalogue",),
    selected_samplings=("checkerboard_opposite",),
    selected_additional_samplings=("full",),
    selected_parameters={
        "twist_index": tuple(range(16)),
        "post_index": tuple(range(10)),
        "pre_power": (2, 4, 6, 8),
    },
    dimension_order=(
        "size",
        "twist_index",
        "post_index",
        "m_selection",
        "sampling",
        "additional_sampling",
        "pre_power",
        "combiner",
    ),
    grouped_dimensions=1,
    transposed=True,
    page_size=16,
    initial_page=1,
    wrap_after=16,
    # preview_pixels=512,
)
for row in saved_pre_power_view.children[0].children:
    if isinstance(row, Accordion):
        row.selected_index = 0
    for control in getattr(row, "children", ()):
        if isinstance(control, Dropdown) and control.description == "Dimension":
            control.value = 0  # Combiner is dimension zero in this catalogue.
display(saved_pre_power_view)


# %% [markdown]
# ## Sample the complete tail order space
#
# Set `TAIL_ORDER_SEED` to reproduce these draws. Each draw is uniform over the complete tail space of spatial order classes at the selected side length, shared by OR, XOR, ADD, ABSDIFF, all tail pre-powers, and all allowed twists. One representative pre-power is chosen from the domain size. Draws are independent with replacement; a finite set of seeds is not a uniform enumeration of all classes. This is an order-class sampler, not a uniform sampler of numerical shift classes.
#
# The displayed values are exactly the targets of the existing [interpolation procedure](../../theory/2026-11-12-2-checkerboard-head-tail/realize.py), including its chosen modulus and circular phase. Each draw has a reproducible random float offset $\delta$ and uses $(v/M+\delta)\bmod1$ for coloring. Paired sampling views of the same draw share the offset. There is no rank remapping or spacing optimization; the offset is saved in `color_offset` and is honored by `mode="values"` exports. Coefficients are left unexpanded for fast previews; the saved post-operation is an exact lookup table on the attained raw values. `evaluate(spec)` and `export(evaluate(spec), path, mode="values")` work directly. Use `realize_order_polynomial(spec)` when you want the actual integer coefficients of that same interpolant. Its modulus is minimum-period for that polynomial, not globally smallest among every interpolant realizing the order.
#
# Captions report the minimum and maximum circular gap between distinct outputs, divided by ideal equal spacing. A gap ratio of 1 means equal spacing. The heaviest of 16 equal-width color-circle bins measures pixel-weighted concentration; perfect balance would be 6.25%. Gap ratios are invariant under color rotation. Bin occupancy describes the displayed values after rotation, not ranks. Captions show the color offset instead of a zero percentage; the numerical polynomial outputs are unchanged. Additional sampling keeps the base colors; its caption statistics still describe the whole base field.
#
# Exact count construction can be expensive at the largest sides, especially for head bases; the tables are cached and reused across draws. Both checkerboard-opposite and doubled checkerboard-opposite are supported. They use the same sampled scalar polynomial and interpolation modulus, with their respective coordinate maps. At side 4, pre-power 2 has full-period head orders, and the tail is constant. At side 2, this even-power family is constant in both layouts. Other samplings show an unavailable panel. The initial M-selection is Minimum period, the precision returned by the interpolation; no search for better spacing is added.
#

# %%
TAIL_ORDER_SEED = 0
TAIL_ORDER_SIDE = 64
TAIL_ORDER_DRAWS = 64
TAIL_ORDER_PAGE_SIZE = 16
TAIL_ORDER_PREVIEW_PIXELS = 512

tail_order_view, tail_order_specs = recipe_gallery(
    order_class_catalogue("tail", seed=TAIL_ORDER_SEED, draws=TAIL_ORDER_DRAWS, size=TAIL_ORDER_SIDE),
    field_sizes=(TAIL_ORDER_SIDE,),
    selected_samplings=("checkerboard_opposite",),
    selected_m_selections=("minimum_period",),
    page_size=TAIL_ORDER_PAGE_SIZE,
    # preview_pixels=TAIL_ORDER_PREVIEW_PIXELS,
    initial_page=1,
    grouped_dimensions=4,
    wrap_after=0,
    group_wrap_after=16,
)
display(tail_order_view)

# %% [markdown]
# ## Sample conditional head orders
#
# Each draw is uniform conditional on the selected pre-power, twist, and combiner. This is not a uniform draw from their union: bases overlap and have different class counts. The tail gallery above has the stronger whole-family guarantee because every tail base shares the same spatial order space. The head catalogue initially includes every even pre-power below the tail at `HEAD_ORDER_SIDE`, the three explicit twist polynomials in `HEAD_ORDER_TWISTS`, and OR, XOR, ADD, ABSDIFF. These are arithmetic bases to compare, not a claim that the head has been divided into visually coherent styles.
#
# A twist tuple supplies the coefficients of $Q(t)$ in ascending degree in $f(t)=t+2t(t-1)Q(t)$. Edit `HEAD_ORDER_TWISTS` to try any finite integer polynomial. Draw changes fastest, so a page compares repeated draws at one fixed base. Changing Field size preserves the chosen pre-power; a base that moves into the tail shows an unavailable panel. Changing `HEAD_ORDER_SIDE` and rerunning this cell refreshes the head pre-power choices for that size. This cell has its own seed and settings and can run directly after the initial import cell.
#

# %%
HEAD_ORDER_SEED = 0
HEAD_ORDER_SIDE = 64
HEAD_ORDER_DRAWS = 64
HEAD_ORDER_PAGE_SIZE = 1
HEAD_ORDER_PREVIEW_PIXELS = 512
HEAD_ORDER_TWISTS = ((), (1,), (3, -2, 1))

head_order_view, head_order_specs = recipe_gallery(
    order_class_catalogue(
        "head", seed=HEAD_ORDER_SEED, draws=HEAD_ORDER_DRAWS, size=HEAD_ORDER_SIDE, twists=HEAD_ORDER_TWISTS
    ),
    field_sizes=(HEAD_ORDER_SIDE,),
    selected_combiners=("or", "xor", "add", "absdiff"),
    selected_samplings=("checkerboard_opposite",),
    selected_m_selections=("minimum_period",),
    page_size=HEAD_ORDER_PAGE_SIZE,
    # preview_pixels=HEAD_ORDER_PREVIEW_PIXELS,
    initial_page=1,
    grouped_dimensions=4,
    wrap_after=0,
    group_wrap_after=16,
)
display(head_order_view)


# %% [markdown]
# ## Compare candidate head-family groupings
#
# This gallery tests competing groupings, rather than proposing one final classification. Each grouping classifies every allowed head base. The induced pattern families can overlap because different bases can produce the same order class. The [definitions, coverage argument, and bounded investigation](../../theory/2026-11-14-1-head-family-proposals/report.md) explain the scope and the initial visual assessment. The first proposal crosses OR versus the other combiners with exact relative bit depth, extending the visually salient pre-power groups two, four, and six/eight; **Half-period graph** is a deliberately contrasting proposal that groups some visibly different textures together.
#
# Choose candidates in **Family**, or restrict `FAMILY_PROPOSALS` below to one or more of `"or_depth"`, `"bit_depth"`, `"even_branch"`, `"half_period_graph"`, `"carry_behavior"`, and `"or_twist_mask"`. Each row contains examples from one candidate family. Bases are visited in seeded order before repeating with another conditional order draw. When the same base and draw occur under different proposals, the sampled polynomial and random color offset match exactly. Examples illustrate the configured twist set; they are not uniform samples of the union of a family. The family definitions themselves allow any finite integer twist polynomial.
#
# Set `FAMILY_SIDE` for the initial domain, or switch **Field size** in the gallery to rebuild domain-dependent families automatically. Empty candidates for the selected domains and twist examples are omitted. When several sizes are selected, a panel marks candidates absent at one size. At side 512, for example, pre-power six moves into One-layer multilevel while pre-power eight remains Interior-bit binary. That is why the alternatives include a domain-adaptive branch proposal alongside the shared bit-depth proposal. This cell is independently runnable after the initial import cell.
#

# %%
FAMILY_SIDE = 64
FAMILY_SEED = 1
FAMILY_EXAMPLES = 24
FAMILY_TWISTS = ((), (1,), (3, -2, 1))
FAMILY_PROPOSALS = ("or_depth", "bit_depth", "even_branch", "half_period_graph", "carry_behavior", "or_twist_mask")

head_family_view, head_family_specs = recipe_gallery(
    head_family_catalogue(
        size=FAMILY_SIDE,
        seed=FAMILY_SEED,
        draws=FAMILY_EXAMPLES,
        twists=FAMILY_TWISTS,
        proposals=FAMILY_PROPOSALS,
    ),
    field_sizes=(FAMILY_SIDE,),
    selected_samplings=("checkerboard_opposite",),
    selected_m_selections=("minimum_period",),
    page_size=3,
    grouped_dimensions=4,
    # preview_pixels=512,
)
display(head_family_view)


# %% [markdown]
# ## Compare checkerboard samplers
#
# Check any subset of OR, XOR, ADD, and ABSDIFF under **Combiners (pooled)**. All four start checked. The class strategies draw from deduplicated spatial classes across the checked combiners and all admissible twists for the selected power group. The power groups rebuild with Field size. At side 64 they are Pre 2, Pre 4, Pre 6 & 8, and Tail.
#
# **Uniform pre-functions** draws a power and a checked combiner uniformly, then draws a shared pre-function uniformly for that power. Tail uses its canonical raw partition. The four level variants share the same raw draw and differ in how they place colors.
#
# At side 4, all strategies support the Pre 2 group. Its even operand supplies the period. At side 2, the gallery shows the constant tail tile as a special case, with least period 1 along both axes.
#
# No full-period merged isometric tail partitions exist for $N\ge8$, so the complete isometric tail strategies reduce to the canonical nonmerging tail class space. The separate precision-window strategy uses the canonical tail pre-power and its full twist set. The [comparison report](../../theory/2026-11-15-sampler-comparison/report.md) defines the class spaces, weighting, and work limits.
#
# Strategy names distinguish raw equality classes from nonmerging circular orders and the minimum-modulus polynomial order union, which permits mergers. The isometric equality union spans every post-modulus; the isometric order union combines all nonmerging orders with an exact finite enumeration of coarser ones. The separate window strategy restricts post-precision to offsets above the first period-preserving bit. Enumeration exceeding the work limits shows an unavailable panel, never a smaller implicit sample space. Random color rotations are independent and reproducible. Synthetic levels are finite-precision lookup colors; the general-polynomial strategy retains the existing interpolation spacing. Use Catalogue M-selection to preserve each strategy's scale. Both checkerboard opposite and doubled checkerboard opposite use the same sampled scalar values and color rotation; select either or both in Sampling.
#
# All strategies support side 128 across the power groups with all four combiners checked. The work limits for larger sizes depend on the power group and strategy.
#
# TODO Add more color-order variety to strategy 8, `isometric_equalities`. The isometric equality sampler currently uses the identity polynomial as its representative for each attainable equality partition. This is mathematically valid: all 2-adic isometries produce the same equality partition at a fixed modulus. However, it means this gallery does not explore how other isometric polynomials reorder the colors within those equality groups. For visual exploration, I would consider sampling an isometric post-polynomial after selecting the equality class. That would retain uniform equality-class sampling while giving the gallery more variety.
#
# %%
COMPARISON_SIDE = 64
COMPARISON_SEED = 0
COMPARISON_DRAWS = 64
COMPARISON_CONCENTRATION = 1.0
COMPARISON_MAX_BASES = 131_072
COMPARISON_ISOMETRY_OFFSETS = (0, 1, 2)
COMPARISON_MAX_ISOMETRY_TABLES = 1_000_000
COMPARISON_STRATEGIES = (
    "polynomial_orders",
    "equality_iid",
    "order_iid",
    "equality_equal",
    "order_equal",
    "equality_dirichlet",
    "order_dirichlet",
    "isometric_equalities",
    "isometric_orders",
    "cell_mass",
    "isometric_window",
    "polynomial_all_orders",
    "polynomial_equalities",
    "pre_function_iid",
    "pre_function_equal",
    "pre_function_dirichlet",
    "pre_function_cell_mass",
)

comparison_view, comparison_specs = recipe_gallery(
    sampler_comparison_catalogue(
        size=COMPARISON_SIDE,
        seed=COMPARISON_SEED,
        draws=COMPARISON_DRAWS,
        concentration=COMPARISON_CONCENTRATION,
        strategies=COMPARISON_STRATEGIES,
        max_bases=COMPARISON_MAX_BASES,
        isometry_offsets=COMPARISON_ISOMETRY_OFFSETS,
        max_isometry_tables=COMPARISON_MAX_ISOMETRY_TABLES,
    ),
    field_sizes=(COMPARISON_SIDE,),
    selected_parameters={"strategy": ("equality_iid",)},
    selected_samplings=("checkerboard_opposite",),
    selected_m_selections=("catalogue",),
    page_size=1,
    grouped_dimensions=4,
    group_wrap_after=16,
    # preview_pixels=512,
)
display(comparison_view)


# %% [markdown]
# ## Sample odd-odd equality and order classes
#
# Check any subset of AND, OR, XOR, ADD, ABSDIFF, MULT, and CLMUL under **Combiners (pooled)**. The class strategies use one deduplicated class space across the checked combiners, even pre-powers, and shared twists. All seven start checked. Draws are with replacement.
#
# **Uniform pre-functions** first draws a checked combiner uniformly, then draws uniformly from its finite pre-function space. Product combiners include the additional precision row. All four level variants share the same raw draw.
#
# The smallest full-period tile has side 4. At side 2, the operand reflection exchanges the two coordinate residues. The gallery shows the resulting constant tile as a special case.
#
# **Strategy** chooses the class distribution and color spacing. The raw equality modes give each distinct partition equal weight. The nonmerging order modes weight a partition with $k$ groups by $(k-1)!$, then choose a uniform circular order. IID levels, equal spacing, Dirichlet gaps, and cell-mass spacing use the same rules as the checkerboard comparison. The optional polynomial modes allow mergers that preserve both axis periods. With MULT or CLMUL checked, the all-precision modes can produce any symmetric merger on the unordered pairs, including highly irregular patterns. Minimum M uses the existing antipodal-component spacing. Isometric equalities use the identity polynomial at the selected modulus. **Residue partitions / uniform circular orders** gives those same partitions factorial weights and assigns freely permuted levels.
#
# Odd-odd samples the original coordinates $(2x+1,2y+1)$ with $(1,1)$ at the center. The gallery uses `cmr.emergency` and an independent uniform color rotation. Choose **Catalogue** to keep the sampled levels. The [odd-odd report](../../theory/2026-11-21-odd-odd-samplers/report.md) gives the exact supports, proofs, and work limits. Saved specifications evaluate and export with the chosen colors.
#
# %%
ODD_ODD_SIDE = 64
ODD_ODD_SEED = 0
ODD_ODD_DRAWS = 64
ODD_ODD_CONCENTRATION = 1.0
ODD_ODD_MAX_CELLS = 16_000_000

odd_odd_view, odd_odd_specs = recipe_gallery(
    odd_odd_catalogue(
        seed=ODD_ODD_SEED,
        draws=ODD_ODD_DRAWS,
        concentration=ODD_ODD_CONCENTRATION,
        max_cells=ODD_ODD_MAX_CELLS,
    ),
    field_sizes=(ODD_ODD_SIDE,),
    selected_parameters={"strategy": ("equality_iid",)},
    selected_samplings=("odd_odd",),
    selected_m_selections=("catalogue",),
    page_size=1,
    grouped_dimensions=4,
    group_wrap_after=16,
)
display(odd_odd_view)


# %% [markdown]
# ## Sample symmetric pre-polynomial equality classes
#
# Choose **0** or $-1/2$ for a shared pre-polynomial, or **Split (vertical 0, horizontal -1/2)** for independent polynomials with those axis centers. Both polynomial families allow arbitrary degree and coefficients. The class strategies draw from the deduplicated union over the selected **Combiners (pooled)** and the eligible polynomial descriptions and moduli.
#
# **Uniform operand functions** uses either fixed pre-modulus strategy. It draws uniformly among symmetric operand functions with least period $N$, using modular polynomial coordinates for integer coefficients and reflection-orbit values for integer-valued polynomials. It draws a checked combiner uniformly and conditions the proposal on the resulting axis periods and requested tile shape. All four level variants share the same raw draw. Low acceptance can reach the proposal limit.
#
# At side 2, center **0** can attain both axis periods. The shared $-1/2$ center exchanges the two coordinate residues. With **Any** tile shape, the gallery shows the resulting constant tile as a special case.
#
# **Pre-modulus strategy** sets the base modulus to the family minimum, the requested side $N$, or the first modulus where the chosen polynomial attains both least axis periods $N$. The polynomial-dependent strategy finds that base jointly for a split pair and its combiner. **Extra pre bits** multiplies the base by a power of two. Set the offsets shown in this control with `SYMMETRIC_PRE_EXTRA_BITS`. All three strategies require exact axis periods at the resulting modulus. **Fundamental tile shape** filters the full raw pattern. Diamonds also repeat under the diagonal half-shift.
#
# Use **Full** and **Catalogue** to keep the sampled tile and colors. **Doubled full** shows a rotated, doubled square crop of the same draw. Uniform raw equality strategies give each partition equal weight, and nonmerging order strategies give a partition with $k$ groups weight $(k-1)!$. IID levels, equal spacing, Dirichlet gaps and cell-mass spacing assign distinct colors to all raw groups. The display centers original coordinate $(0,0)$ and uses `cmr.emergency` with an independent rotation. Saved specifications reproduce the sampled polynomial residues, raw groups and colors.
#
# The [comparison research](../../theory/2026-12-02-symmetric-pre-polynomials/precision-and-shape.md) describes the exact sampler scopes. Unavailable panels distinguish a proved empty space, an unsupported configuration, and a computational limit.
#
# %%
SYMMETRIC_PRE_SIDE = 64
SYMMETRIC_PRE_SEED = 0
SYMMETRIC_PRE_DRAWS = 64
SYMMETRIC_PRE_CONCENTRATION = 1.0
SYMMETRIC_PRE_EXTRA_BITS = (0, 1, 2)

symmetric_pre_view, symmetric_pre_specs = recipe_gallery(
    symmetric_pre_catalogue(
        seed=SYMMETRIC_PRE_SEED,
        draws=SYMMETRIC_PRE_DRAWS,
        concentration=SYMMETRIC_PRE_CONCENTRATION,
        extra_pre_bits=SYMMETRIC_PRE_EXTRA_BITS,
    ),
    field_sizes=(SYMMETRIC_PRE_SIDE,),
    selected_samplings=("full",),
    selected_m_selections=("catalogue",),
    selected_parameters={
        "center": ("-1/2",),
        "extra_pre_bits": (0,),
        "strategy": ("equality_iid",),
    },
    page_size=1,
    grouped_dimensions=4,
    group_wrap_after=16,
)
display(symmetric_pre_view)

import json
import os
import sys
from asyncio import Event as AsyncEvent
from asyncio import get_running_loop, run, wait_for
from importlib import util
from io import BytesIO
from itertools import permutations
from pathlib import Path
from random import Random
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch

import ipywidgets as widgets
import jupytext
import pytest
from IPython.core.formatters import DisplayFormatter
from IPython.display import HTML
from IPython.display import Image as NotebookImage
from IPython.extensions.autoreload import AutoreloadMagics
from jupyter_client.kernelspec import KernelSpecManager
from jupyter_client.manager import KernelManager
from nbclient import NotebookClient
from nbformat.v4 import new_code_cell
from PIL import Image
from ruglab import (
    exploration,
    odd_odd,
    pager,
    residue_orbits,
    sampler_comparison,
    studio,
    symmetric_dependent,
    symmetric_split,
)
from ruglab._preview_work import PreviewCancelled, check_preview_cancelled
from ruglab.exploration import PatternRecipe, RecipeCatalogue, sample_field
from ruglab.indexed import combination_table
from ruglab.pager import recipe_gallery
from ruglab.plotting import colorize
from ruglab.symmetric_pre import MAX_CELLS

NOTEBOOKS = Path("notebooks")


def test_gallery_preview_uses_direct_value_colors():
    catalogue = RecipeCatalogue({}, lambda: PatternRecipe("or", 2, 1, 3))
    view, specs = recipe_gallery(
        catalogue, field_sizes=(16,), selected_samplings=("full",), page_size=1, preview_pixels=16
    )
    spec = next(iter(specs.values()))
    expected = studio.np.rint(colorize(studio.evaluate(spec), mode="values") * 255).astype(studio.np.uint8)
    with Image.open(BytesIO(view.children[1].value)) as image:
        field = image.crop((8, image.height - 24, 24, image.height - 8))
        assert studio.np.array_equal(studio.np.asarray(field), expected)


def _filter_rows(gallery):
    return gallery.children[0].children


def test_gallery_displays_native_png_and_updates_it_when_paging_or_filtering():
    catalogue = RecipeCatalogue({"pre_power": (2, 4)}, lambda pre_power: PatternRecipe("or", pre_power, 0, 1))
    gallery, _ = recipe_gallery(
        catalogue, field_sizes=(8,), selected_samplings=("full",), page_size=1, preview_pixels=64
    )
    controls, preview = gallery.children
    assert isinstance(controls.children[0], widgets.HBox)
    more = next(control for control in controls.children if isinstance(control, widgets.Accordion))
    assert not more.children[0].children
    updates = []
    handle = SimpleNamespace(update=updates.append)
    controls_handle = SimpleNamespace(update=lambda value: None)
    with patch(
        "ruglab.pager.display", side_effect=[controls_handle, SimpleNamespace(update=lambda value: None), handle]
    ) as publish:
        assert DisplayFormatter().format(gallery) == ({}, {})
        assert isinstance(publish.call_args_list[0].args[0], HTML)
        assert more.children[0].children
        native = publish.call_args_list[2].args[0]
        assert isinstance(native, NotebookImage)
        assert native.data == bytes(preview.value)
        assert publish.call_args_list[2].kwargs == {"display_id": True}
    assert "value" not in preview.get_state()
    with patch.object(preview.comm, "send") as widget_send:
        controls.children[-2].children[2].value = 2
        widget_send.assert_not_called()
    assert len(updates) == 1
    assert isinstance(updates[-1], NotebookImage)
    assert updates[-1].data == bytes(preview.value) != native.data
    sizes = _filter_rows(gallery)[0].children[1:]
    selected = next(box for box in sizes if box.value)
    selected.value = False
    assert isinstance(updates[-1], HTML) and updates[-1].data == ""
    selected.value = True
    assert isinstance(updates[-1], NotebookImage)
    assert updates[-1].data == bytes(preview.value)


def test_gallery_replaces_and_cancels_live_preview_requests(monkeypatch):
    async def scenario():
        loop = get_running_loop()
        monkeypatch.setattr(pager, "_kernel_io_loop", lambda: SimpleNamespace(asyncio_loop=loop))
        powers = (2, 4, 8, 16)
        catalogue = RecipeCatalogue({"pre_power": powers}, lambda pre_power: PatternRecipe("or", pre_power, 0, 1))
        started = {power: AsyncEvent() for power in (2, 8)}
        stopped = {power: AsyncEvent() for power in started}
        release = {power: Event() for power in started}

        def sample(recipe, *args, **kwargs):
            power = recipe.pre_power
            if power in started:
                loop.call_soon_threadsafe(started[power].set)
                if not release[power].wait(5):
                    raise TimeoutError("Test did not release render")
                try:
                    check_preview_cancelled()
                except PreviewCancelled:
                    loop.call_soon_threadsafe(stopped[power].set)
                    raise
            return sample_field(recipe, *args, **kwargs)

        monkeypatch.setattr(pager, "sample_field", sample)
        gallery, specs = recipe_gallery(
            catalogue, field_sizes=(8,), selected_samplings=("full",), page_size=1, preview_pixels=64
        )
        controls, preview = gallery.children
        status = controls.children[-1]
        paging = controls.children[-2]
        page = paging.children[2]
        cancel = next(control for control in paging.children if control.description == "Cancel preview")
        image_updated = AsyncEvent()
        preview.observe(lambda change: image_updated.set(), names="value")
        try:
            await wait_for(started[2].wait(), 2)
            assert not cancel.disabled
            page.value = 2
            await wait_for(image_updated.wait(), 2)
            assert set(specs) == {(2, 8, "catalogue", "full", "full")}
            assert cancel.disabled
            previous = bytes(preview.value)
            release[2].set()
            await wait_for(stopped[2].wait(), 2)
            assert bytes(preview.value) == previous

            page.value = 3
            await wait_for(started[8].wait(), 2)
            cancel.click()
            assert cancel.disabled and "Preview canceled" in status.value
            release[8].set()
            await wait_for(stopped[8].wait(), 2)
            assert bytes(preview.value) == previous
            assert set(specs) == {(2, 8, "catalogue", "full", "full")}

            image_updated.clear()
            page.value = 4
            await wait_for(image_updated.wait(), 2)
            assert set(specs) == {(4, 8, "catalogue", "full", "full")}
            assert cancel.disabled and "Preview prepared" in status.value
        finally:
            for gate in release.values():
                gate.set()

    run(scenario())


def test_gallery_loads_preview_then_visible_controls_then_hidden_filters_automatically():
    catalogue = RecipeCatalogue({"pre_power": (2, 4)}, lambda pre_power: PatternRecipe("or", pre_power, 0, 1))
    gallery, specs = recipe_gallery(
        catalogue, field_sizes=(8,), selected_samplings=("full",), page_size=1, preview_pixels=64
    )
    controls, preview = gallery.children
    more = next(control for control in controls.children if isinstance(control, widgets.Accordion))
    queued, visible, statuses = [], [], []
    gallery._track_frontend = True
    handles = [
        SimpleNamespace(update=visible.append),
        SimpleNamespace(update=statuses.append),
        SimpleNamespace(update=lambda value: None),
    ]
    with (
        patch("ruglab.pager._schedule_stage", side_effect=queued.append),
        patch("ruglab.pager.display", side_effect=handles) as publish,
    ):
        DisplayFormatter().format(gallery)
        assert isinstance(publish.call_args_list[2].args[0], NotebookImage)
        loading = publish.call_args_list[1].args[0].data
        assert "Loading controls…" in loading and "<progress " in loading
        assert "height:30px" in loading
        assert not visible and not more.children[0].children
        assert len(queued) == 1
        queued.pop(0)()
        assert visible == [gallery._visible_controls]
        assert gallery._visible_controls.children == controls.children[:-1]
        assert "Loading controls…" in gallery._loading_html()
        gallery._visible_controls._view_count = 1
        assert "Loading parameter filters…" in statuses[-1].data
        assert not more.children[0].children and len(queued) == 1
        # Visible controls are usable while hidden filters are still pending.
        controls.children[-2].children[2].value = 2
        before_specs, before_preview = dict(specs), bytes(preview.value)
        queued.pop(0)()
        assert not queued and more.selected_index is None
        assert more.get_title(0) == "More parameter filters"
        assert "Loading parameter filters…" in statuses[-1].data
        more.children[0]._view_count = 1
        assert statuses[-1].data == controls.children[-1].value
        assert "<progress " not in statuses[-1].data
        powers = more.children[0].children[0].children[1:]
        assert all(box.value for box in powers)
        assert specs == before_specs and bytes(preview.value) == before_preview
        powers[0].value = False
        assert specs == before_specs
        assert controls.children[-2].children[2].value == 1


@pytest.mark.parametrize("source", ["explore.py", "reference.py"])
def test_text_notebook_roundtrip(source):
    book = jupytext.read(NOTEBOOKS / source)
    text = jupytext.writes(book, fmt="py:percent")
    again = jupytext.reads(text, fmt="py:percent")
    assert [c.source for c in book.cells] == [c.source for c in again.cells]


@pytest.mark.parametrize(
    "cell_source",
    [
        cell.source
        for cell in jupytext.read(Path(__file__).resolve().parents[1] / "notebooks/explore.py").cells
        if cell.cell_type == "code"
    ][1:],
    ids=lambda source: source.splitlines()[0],
)
def test_explore_cells_run_independently_after_setup(cell_source, monkeypatch):
    book = jupytext.read(NOTEBOOKS / "explore.py")
    monkeypatch.setattr(
        studio,
        "recipe_gallery",
        lambda *args, **kwargs: (SimpleNamespace(children=(SimpleNamespace(children=()),)), {}),
    )
    monkeypatch.setattr(studio, "display", lambda *args, **kwargs: None)
    monkeypatch.setattr(studio.plt, "show", lambda: studio.plt.close("all"))
    namespace = {}
    exec(book.cells[0].source, namespace)
    exec(cell_source, namespace)


def test_gallery_reorders_dimensions_and_keeps_the_navigated_plot():
    catalogue = RecipeCatalogue(
        {"twist": (0, 1), "pre_power": (2, 4)},
        lambda twist, pre_power: PatternRecipe("or", pre_power, twist, 3),
    )
    gallery, specs = recipe_gallery(
        catalogue, field_sizes=(2,), selected_samplings=("full", "odd_odd"), preview_pixels=128
    )
    controls, preview = gallery.children
    dimension, slower, faster, grouped, _ = controls.children[-3].children
    _, _, page, density, transpose, wrap, _, _, status = controls.children[-2].children
    assert "8 plots" in status.value
    assert grouped.value == 0
    assert dimension.options[0][0] == "Field size"
    assert controls.children[-3].children[-1].value.startswith("Slow → fast: Field size →")
    assert dimension.options[-1][0] == "Additional sampling"
    assert density.description == "Plots per page"
    assert density.max >= 256
    assert wrap.description == "Plots per row"
    with Image.open(BytesIO(preview.value)) as image:
        assert image.width > 2 * 128
    transpose.value = True
    assert wrap.description == "Plots per column"
    assert list(specs) == [(1, 2, "catalogue", "full", "full"), (1, 2, "catalogue", "odd_odd", "full")]
    with Image.open(BytesIO(preview.value)) as image:
        assert image.height > image.width
    transpose.value = False
    page.value = 2
    original = list(specs)
    assert original == [(2, 2, "catalogue", "full", "full"), (2, 2, "catalogue", "odd_odd", "full")]

    dimension.value = dict(dimension.options)["Sampling"]
    slower.click()
    slower.click()
    assert page.value == 1
    assert list(specs) == [(1, 2, "catalogue", "full", "full"), (2, 2, "catalogue", "full", "full")]

    faster.click()
    faster.click()
    assert page.value == 2
    assert list(specs) == original
    grouped.value = 2
    assert page.value == 1
    assert list(specs) == [(n, 2, "catalogue", sampling, "full") for n in (1, 2) for sampling in ("full", "odd_odd")]


@pytest.mark.parametrize("new_combiner", ["and", "xor"])
@pytest.mark.parametrize("select_first", [False, True])
@pytest.mark.parametrize("grouped", [0, 2])
def test_switching_filter_value_preserves_other_parameters(new_combiner, select_first, grouped):
    catalogue = RecipeCatalogue(
        {"combiner": ("and", "or", "xor"), "pre_power": (2, 4, 6)},
        lambda combiner, pre_power: PatternRecipe(combiner, pre_power, 0, 3),
    )
    gallery, specs = recipe_gallery(
        catalogue,
        field_sizes=(8,),
        selected_combiners=("or",),
        selected_samplings=("full", "odd_odd"),
        page_size=1,
        grouped_dimensions=grouped,
        preview_pixels=32,
    )
    controls = gallery.children[0]
    page = controls.children[-2].children[2]
    page.value = 2

    def parameters():
        return [(spec["pre"], *key[1:]) for key, spec in specs.items()]

    before = parameters()
    row = next(
        row for row in _filter_rows(gallery) if isinstance(row, widgets.HBox) and row.children[0].value == "Combiner"
    )
    choices = {box.description.lower(): box for box in row.children[1:]}
    if select_first:
        choices[new_combiner].value = True
        choices["or"].value = False
    else:
        choices["or"].value = False
        assert not specs
        choices[new_combiner].value = True
    assert parameters() == before
    assert {spec["combine"] for spec in specs.values()} == {new_combiner}

    # Repeat in the reverse direction, including another empty selection.
    choices[new_combiner].value = False
    assert not specs
    choices["or"].value = True
    assert parameters() == before


def test_gallery_reuses_the_computed_field_for_additional_sampling():
    catalogue = RecipeCatalogue({}, lambda: PatternRecipe("or", 2, 0, 3))
    with patch("ruglab.pager.sample_field", wraps=sample_field) as calculate:
        gallery, specs = recipe_gallery(
            catalogue, field_sizes=(8,), selected_samplings=("checkerboard_same",), preview_pixels=128, page_size=4
        )
        controls, preview = gallery.children
        additional = next(
            row
            for row in _filter_rows(gallery)
            if isinstance(row, widgets.HBox) and row.children[0].value == "Additional sampling"
        )
        next(box for box in additional.children[1:] if box.description == "checkerboard opposite").value = True
        names = [box.description for box in additional.children[1:]]
        assert names[names.index("checkerboard opposite") - 1] == "doubled checkerboard opposite"
        assert names[names.index("full") + 1] == "doubled full"
        next(box for box in additional.children[1:] if box.description == "doubled checkerboard opposite").value = True
        next(box for box in additional.children[1:] if box.description == "doubled full").value = True
        dimension, _, faster, _, _ = controls.children[-3].children
        dimension.value = dict(dimension.options)["Additional sampling"]
        assert faster.disabled
        assert calculate.call_count == 1
        assert list(specs) == [
            (1, 8, "catalogue", "checkerboard_same", phase)
            for phase in ("full", "doubled_full", "doubled_checkerboard_opposite", "checkerboard_opposite")
        ]
        assert (
            specs[1, 8, "catalogue", "checkerboard_same", "full"]
            == specs[1, 8, "catalogue", "checkerboard_same", "checkerboard_opposite"]
        )
        assert (
            specs[1, 8, "catalogue", "checkerboard_same", "full"]
            == specs[1, 8, "catalogue", "checkerboard_same", "doubled_checkerboard_opposite"]
        )
        with Image.open(BytesIO(preview.value)) as image:
            assert image.width > 2 * 128


@pytest.mark.parametrize("mode", ["doubled_full", "doubled_checkerboard_opposite"])
def test_gallery_main_doubled_sampling(mode):
    catalogue = RecipeCatalogue({}, lambda: PatternRecipe("or", 2, 0, 3))
    gallery, specs = recipe_gallery(catalogue, field_sizes=(8,), selected_samplings=(mode,), preview_pixels=64)
    sampling = next(
        row for row in _filter_rows(gallery) if isinstance(row, widgets.HBox) and row.children[0].value == "Sampling"
    )
    names = [box.description for box in sampling.children[1:]]
    assert names[names.index("full") + 1] == "doubled full"
    assert names[names.index("checkerboard opposite") - 1] == "doubled checkerboard opposite"
    assert list(specs) == [(1, 8, "catalogue", mode, "full")]
    assert specs[1, 8, "catalogue", mode, "full"]["sampling"] == mode


def test_pre_power_gallery_selects_other_combiners():
    catalogue = exploration.pre_power_study_catalogue()
    gallery, specs = recipe_gallery(
        catalogue,
        field_sizes=(8,),
        selected_combiners=("clmul",),
        selected_samplings=("even_even",),
        page_size=1,
        preview_pixels=64,
    )
    combiners = next(
        row for row in _filter_rows(gallery) if isinstance(row, widgets.HBox) and row.children[0].value == "Combiner"
    )
    assert len(combiners.children[1:]) == 7
    assert len(specs) == 1
    assert next(iter(specs.values()))["combine"] == "clmul"
    assert "Preview prepared" in gallery.children[0].children[-1].value
    dimension = gallery.children[0].children[-3].children[0]
    assert dimension.options[0][0] == "Field size"


def test_odd_odd_gallery_redraws_one_deduplicated_combiner_pool():
    view, specs = recipe_gallery(
        exploration.odd_odd_catalogue(draws=1, strategies=("equality_iid",)),
        field_sizes=(16,),
        selected_combiners=("mult", "clmul"),
        selected_samplings=("odd_odd",),
        page_size=1,
        preview_pixels=32,
    )
    row = next(
        w for w in _filter_rows(view) if isinstance(w, widgets.HBox) and w.children[0].value == "Combiners (pooled)"
    )
    boxes = {box.description: box for box in row.children[1:]}
    initial = specs.copy()
    assert len(initial) == 1
    info = next(iter(specs.values()))["odd_odd_sample"]
    assert info["combiners"] == ["mult", "clmul"]
    assert info["source_partitions"] == 1

    boxes["MULT"].value = False
    spec = next(iter(specs.values()))
    assert spec["combine"] == "clmul"
    assert spec["odd_odd_sample"]["combiners"] == ["clmul"]
    boxes["CLMUL"].value = False
    assert not specs
    assert "Select at least one combiner." in view.children[0].children[-1].value
    boxes["MULT"].value = True
    boxes["CLMUL"].value = True
    assert specs == initial


def test_odd_odd_sampler_raises_current_exception_after_reload(monkeypatch):
    catalogue = exploration.odd_odd_catalogue(draws=1, strategies=("equality_iid",))

    class ReloadedComparisonUnavailable(ValueError):
        pass

    monkeypatch.setattr(sampler_comparison, "ComparisonUnavailable", ReloadedComparisonUnavailable)
    # The sampler must raise the current exception even if its module was loaded earlier.
    with pytest.raises(ReloadedComparisonUnavailable, match="dyadic side"):
        odd_odd.odd_odd_sample(catalogue.recipes()[0], 1)


@pytest.mark.parametrize(
    ("catalogue", "sampling", "parameters"),
    [
        (
            exploration.sampler_comparison_catalogue(size=8, draws=1, strategies=("equality_iid",)),
            "checkerboard_opposite",
            {},
        ),
        (exploration.odd_odd_catalogue(draws=1, strategies=("equality_iid",)), "odd_odd", {}),
        (
            exploration.symmetric_pre_catalogue(draws=1, strategies=("equality_iid",)),
            "full",
            {"center": ("-1/2",), "polynomial_family": ("integer_coefficients",), "extra_pre_bits": (0,)},
        ),
    ],
)
def test_gallery_displays_notice_with_constant_side_two_preview(catalogue, sampling, parameters):
    view, specs = recipe_gallery(
        catalogue, field_sizes=(8,), selected_samplings=(sampling,), selected_parameters=parameters, preview_pixels=32
    )
    controls, preview = view.children
    row = next(w for w in _filter_rows(view) if isinstance(w, widgets.HBox) and w.children[0].value == "Field size")
    sizes = {box.description: box for box in row.children[1:]}
    status = controls.children[-1]

    sizes["8"].value = False
    sizes["2"].value = True
    assert specs and all(spec["n"] == 2 for spec in specs.values())
    assert studio.periods(studio.evaluate(next(iter(specs.values()))), certified_torus=True) == (1, 1)
    assert bytes(preview.value).startswith(b"\x89PNG")
    assert "2&times;2 special case" in status.value
    sizes["8"].value = True
    sizes["2"].value = False
    assert specs and all(spec["n"] == 8 for spec in specs.values())
    assert "2&times;2 special case" not in status.value


def test_symmetric_pre_gallery_filters_and_recovers_from_unavailable_precision():
    view, specs = recipe_gallery(
        exploration.symmetric_pre_catalogue(draws=1, strategies=("equality_equal",), max_cells=1_000),
        field_sizes=(8,),
        selected_combiners=("xor", "absdiff"),
        selected_samplings=("full",),
        selected_parameters={"center": ("-1/2",), "polynomial_family": ("integer_valued",), "extra_pre_bits": (0,)},
        preview_pixels=32,
    )
    controls, preview = view.children

    def boxes(rows, label):
        row = next(row for row in rows if isinstance(row, widgets.HBox) and row.children[0].value == label)
        return {box.description: box for box in row.children[1:]}

    initial = next(iter(specs.values()))
    assert initial["symmetric_pre_sample"]["raw_partitions"] == 6
    combiners = boxes(controls.children, "Combiners (pooled)")
    combiners["XOR"].value = False
    spec = next(iter(specs.values()))
    assert spec["combine"] == "absdiff"
    assert spec["symmetric_pre_sample"]["raw_partitions"] == 6
    assert studio.periods(studio.evaluate(spec), certified_torus=True) == (8, 8)

    with patch("ruglab.pager.display"):
        DisplayFormatter().format(view)
    hidden = next(control for control in controls.children if isinstance(control, widgets.Accordion)).children[0]
    precision = boxes(hidden.children, "Extra pre bits")
    precision["0"].value = False
    precision["2"].value = True
    assert not specs
    assert bytes(preview.value).startswith(b"\x89PNG")
    assert "1 unavailable" in controls.children[-2].children[-1].value
    precision["2"].value = False
    precision["0"].value = True
    assert next(iter(specs.values())) == spec

    pre_modulus = boxes(hidden.children, "Pre-modulus strategy")
    tile_shape = boxes(hidden.children, "Fundamental tile shape")
    tile_shape["Any"].value = False
    tile_shape["Diamond"].value = True
    diamond = next(iter(specs.values()))
    assert diamond["symmetric_pre_sample"]["raw_partitions"] == 2
    pre_modulus["Fixed at family minimum"].value = False
    pre_modulus["Polynomial-dependent"].value = True
    drawn = next(iter(specs.values()))
    assert drawn["symmetric_pre_sample"]["pre_modulus_strategy"] == "polynomial_minimum"
    assert drawn["symmetric_pre_sample"]["tile_shape"] == "diamond"


def test_symmetric_pre_fixed_at_side_checks_the_final_modulus():
    catalogue = exploration.symmetric_pre_catalogue()
    args = ("0", "integer_coefficients")
    kwargs = {"pre_modulus_strategy": "tile_side"}
    with pytest.raises(exploration.PeriodTargetError, match="Empty sampling space"):
        sample_field(catalogue.build(*args, 0, "equality_equal", 0, **kwargs), 8, "full")
    field = sample_field(catalogue.build(*args, 1, "equality_equal", 0, **kwargs), 8, "full")
    corresponding = sample_field(catalogue.build(*args, 0, "equality_equal", 0), 8, "full")
    assert field.spec["symmetric_pre_sample"]["base_K"] == 8
    assert field.spec["K"] == corresponding.spec["K"] == 16
    assert studio.np.array_equal(field.values.expand(), corresponding.values.expand())


def test_symmetric_pre_distinguishes_unavailable_sampling_spaces():
    catalogue = exploration.symmetric_pre_catalogue()
    args = ("split", "integer_valued", 0, "equality_equal", 0)
    dependent = {"pre_modulus_strategy": "polynomial_minimum"}
    for recipe, message in (
        (catalogue.build(*args, ("xor",), tile_shape="diamond"), "Empty sampling space"),
        (catalogue.build(*args, tile_shape="diamond", **dependent), "Computational limit"),
        (catalogue.build(*args, **dependent), "Unsupported configuration"),
    ):
        with pytest.raises(exploration.PeriodTargetError, match=message):
            sample_field(recipe, 32, "full")


@pytest.mark.parametrize("family", ["integer_coefficients", "integer_valued"])
def test_symmetric_pre_pooled_dependent_diamond_replays_at_side_32(family):
    from ruglab.operations import combine

    recipe = exploration.symmetric_pre_catalogue().build(
        "-1/2", family, 2, "order_equal", 0, pre_modulus_strategy="polynomial_minimum", tile_shape="diamond"
    )
    field = sample_field(recipe, 32, "full", centered=True)
    result = studio.evaluate(json.loads(json.dumps(field.spec)))
    info = field.spec["symmetric_pre_sample"]
    base = info["base_K"]
    args = result.stages["A"], result.stages["B"]
    first = combine(field.spec["combine"], *(axis % base for axis in args))
    previous = combine(field.spec["combine"], *(axis % (base // 2) for axis in args))

    def retains_axes(raw):
        return all(not studio.np.array_equal(raw, studio.np.roll(raw, 16, axis=axis)) for axis in (0, 1))

    assert field.repeat_shape == "diamond"
    assert field.spec["K"] == 4 * base
    assert info["raw_partitions"] == 1_060_538_293
    assert retains_axes(first)
    assert not retains_axes(previous)
    assert studio.periods(result, certified_torus=True) == (32, 32)
    assert studio.np.array_equal(result.values, field.values.expand())


@pytest.mark.parametrize("center", ["0", "-1/2"])
def test_symmetric_pre_multilevel_draws_keep_full_large_tiles(center):
    recipe = exploration.symmetric_pre_catalogue(draws=1).build(center, "integer_valued", 2, "order_equal", 0)
    field = sample_field(recipe, 128, "full", centered=True)
    raw = studio.evaluate(field.spec)
    assert field.spec["K"] == 8
    assert studio.np.array_equal(raw.values, field.values.expand())
    assert studio.periods(raw, certified_torus=True) == (128, 128)
    assert len(studio.np.unique(raw.stages["z0"])) == field.distinct_values


def test_half_centered_pooled_orbits_and_packed_spec_replay():
    catalogue = exploration.symmetric_pre_catalogue(max_cells=1)
    for combiners, expected in [(("xor",), 8192), (odd_odd.ODD_COMBINERS, 1_581_056)]:
        recipe = catalogue.build("-1/2", "integer_coefficients", 0, "equality_equal", 0, combiners)
        field = sample_field(recipe, 128, "full")
        assert field.spec["symmetric_pre_sample"]["raw_partitions"] == expected
    recipe = catalogue.build("-1/2", "integer_coefficients", 0, "order_iid", 0, ("mult",))
    field = sample_field(recipe, 256, "full", centered=True)
    spec = json.loads(json.dumps(field.spec))
    assert spec["post"][0][0] == "lookup_packed"
    native = studio.evaluate(spec)
    assert studio.np.array_equal(native.values, field.values.expand())
    assert studio.periods(native, certified_torus=True) == (256, 256)
    assert len(studio.np.unique(native.stages["z0"])) == field.distinct_values
    crop = studio.evaluate({**spec, "shape": [7, 13]})
    assert studio.np.array_equal(crop.values, native.values[:7, :13])


@pytest.mark.parametrize(
    ("center", "family", "side", "extra", "expected"),
    [
        ("0", "integer_coefficients", 8, 0, 226),
        ("-1/2", "integer_coefficients", 8, 2, 96),
        ("split", "integer_coefficients", 8, 0, 6_479),
        ("0", "integer_valued", 8, 2, 8_023),
        ("-1/2", "integer_valued", 8, 2, 601),
        ("split", "integer_valued", 4, 2, 177),
    ],
)
def test_symmetric_orbit_unions_replay(center, family, side, extra, expected):
    recipe = exploration.symmetric_pre_catalogue().build(center, family, extra, "order_equal", 3)
    field = sample_field(recipe, side, "full", centered=True)
    assert field.spec["symmetric_pre_sample"]["raw_partitions"] == expected
    native = studio.evaluate(field.spec)
    assert studio.periods(native, certified_torus=True) == (side, side)
    assert studio.np.array_equal(native.values, field.values.expand())


@pytest.mark.parametrize(
    ("center", "family", "strategy_pre", "side", "extra", "shape", "combiners", "expected"),
    [
        ("-1/2", "integer_coefficients", "family_minimum", 64, 1, "any", None, 583_296),
        ("-1/2", "integer_coefficients", "family_minimum", 32, 2, "square", None, 89_423),
        ("-1/2", "integer_coefficients", "family_minimum", 32, 2, "diamond", None, 112),
        ("0", "integer_coefficients", "family_minimum", 32, 0, "any", None, 175_704),
        ("0", "integer_coefficients", "family_minimum", 16, 2, "any", None, 33_451),
        ("0", "integer_valued", "tile_side", 16, 0, "diamond", None, 10_770),
        ("-1/2", "integer_valued", "tile_side", 16, 0, "diamond", None, 9_989),
        ("0", "integer_valued", "tile_side", 16, 0, "square", ("xor",), 308_926),
        ("-1/2", "integer_valued", "tile_side", 16, 0, "square", ("xor",), 26_350),
        ("0", "integer_valued", "polynomial_minimum", 16, 0, "any", ("xor",), 4_601),
        ("0", "integer_valued", "polynomial_minimum", 16, 1, "any", ("xor",), 68_672),
        ("-1/2", "integer_valued", "polynomial_minimum", 32, 0, "square", ("xor",), 97_264_208),
    ],
)
def test_symmetric_source_scaling_counts_and_replay(
    center, family, strategy_pre, side, extra, shape, combiners, expected
):
    catalogue = exploration.symmetric_pre_catalogue(draws=1)
    kwargs = {"pre_modulus_strategy": strategy_pre, "tile_shape": shape}
    if combiners is None:
        recipe = catalogue.build(center, family, extra, "order_equal", 0, **kwargs)
    else:
        recipe = catalogue.build(center, family, extra, "order_equal", 0, combiners, **kwargs)
    field = sample_field(recipe, side, "full", centered=True)
    assert field.spec["symmetric_pre_sample"]["raw_partitions"] == expected
    native = studio.evaluate(field.spec)
    assert studio.periods(native, certified_torus=True) == (side, side)
    assert studio.np.array_equal(native.values, field.values.expand())


def test_symmetric_source_scaling_large_and_empty_bounds():
    catalogue = exploration.symmetric_pre_catalogue(draws=1)
    half_plus1 = catalogue.build("-1/2", "integer_coefficients", 1, "equality_equal", 0)
    field = sample_field(half_plus1, 4096, "full", centered=True)
    assert field.spec["symmetric_pre_sample"]["raw_partitions"] == 685_673_043_267_158_016
    crop = studio.evaluate({**field.spec, "origin": [0, 0], "shape": [8, 8]})
    tile = field.values.indices
    assert studio.np.array_equal(field.values.labels[tile[2048:2056, 2048:2056]], crop.values)

    # Center-0 integer-coefficient diamonds are mathematically empty for N >= 16 at +0/+1/+2.
    empty_dia = catalogue.build("0", "integer_coefficients", 2, "equality_equal", 0, tile_shape="diamond")
    with pytest.raises(exploration.PeriodTargetError, match=r"^Empty sampling space"):
        sample_field(empty_dia, 16, "full")

    # Source-only unordered residue orbits support K=16 up to N=16 (tile_side) and N=4096 (family_minimum +3).
    tile16 = catalogue.build("-1/2", "integer_valued", 0, "equality_equal", 0, pre_modulus_strategy="tile_side")
    f16 = sample_field(tile16, 16, "full", centered=True)
    assert f16.spec["symmetric_pre_sample"]["raw_partitions"] == 789_886_709
    sq16 = catalogue.build(
        "-1/2", "integer_valued", 0, "order_equal", 0, pre_modulus_strategy="tile_side", tile_shape="square"
    )
    fsq16 = sample_field(sq16, 16, "full", centered=True)
    assert fsq16.spec["symmetric_pre_sample"]["raw_partitions"] == 789_876_720
    assert studio.np.array_equal(studio.evaluate(fsq16.spec).values, fsq16.values.expand())


@pytest.mark.parametrize(
    ("size", "family", "extra_bits", "modulus"),
    [(8, "integer_coefficients", 0, 16), (128, "integer_valued", 1, 4)],
)
def test_split_symmetric_pre_keeps_independent_axis_centers(size, family, extra_bits, modulus):
    recipe = exploration.symmetric_pre_catalogue(draws=1).build("split", family, extra_bits, "order_equal", 0)
    field = sample_field(recipe, size, "full", centered=True)
    native = studio.evaluate(field.spec)
    x = native.stages["A"]
    y = native.stages["B"]
    assert field.spec["K"] == modulus
    assert field.spec["symmetric_pre_sample"]["axis_centers"] == {"x": "-1/2", "y": "0"}
    assert studio.np.array_equal(x, x[:, ::-1])
    assert studio.np.array_equal(y, y[(-studio.np.arange(size)) % size])
    assert studio.np.array_equal(native.values, field.values.expand())
    assert studio.periods(native, certified_torus=True) == (size, size)
    assert len(studio.np.unique(native.stages["z0"])) == field.distinct_values

    doubled = sample_field(recipe, size, "doubled_full", centered=True)
    assert studio.np.array_equal(doubled.values.expand(), studio.evaluate(doubled.spec).values)
    assert doubled.spec["pre_axes"] == field.spec["pre_axes"]


def test_unordered_residue_square_rejects_only_true_diamonds():
    ops = studio.np.arange(16, dtype=studio.np.int64)
    add_table = combination_table(ops, ops, "add").indices.tolist()
    xor_table = combination_table(ops, ops, "xor").indices.tolist()
    mult_table = combination_table(ops, ops, "mult").indices.tolist()
    absdiff_table = combination_table(ops, ops, "absdiff").indices.tolist()

    # Label-permuting half-shifts are squares, not diamonds.
    assert not residue_orbits._is_diamond_word(add_table, (0, 1, 2), (2, 1, 0))
    assert not residue_orbits._is_diamond_word(xor_table, (1, 2, 0, 8, 4), (4, 3, 2, 1, 0))
    assert not any(residue_orbits._is_diamond_word(mult_table, word, (2, 1, 0)) for word in permutations((1, 2, 3)))
    assert residue_orbits._is_diamond_word(absdiff_table, (0, 1, 2), (2, 1, 0))

    # Collision-free MULT/ABSDIFF square draws terminate and yield genuine squares.
    for seed in range(20):
        name, _, y, x = residue_orbits.unordered_residue_draw(
            4, "0", 16, ("mult", "absdiff"), "square", True, Random(seed), MAX_CELLS
        )
        raw = combination_table(y, x, name).indices
        assert not studio.np.array_equal(raw, studio.np.roll(raw, (2, 2), axis=(0, 1)))


def test_split_global_rectangles_enforce_reflected_target_period():
    assert sum(len(bucket) for _, bucket in symmetric_split._global_rectangles(4, 16, ("and",), MAX_CELLS, "any")) == 93
    assert sum(len(bucket) for _, bucket in symmetric_split._global_rectangles(4, 16, ("xor",), MAX_CELLS, "any")) == 8

    catalogue = exploration.symmetric_pre_catalogue(draws=20)
    for draw in range(20):
        recipe = catalogue.build("split", "integer_coefficients", 1, "equality_equal", draw, ("and", "or", "xor"))
        field = sample_field(recipe, 4, "full", centered=True)
        native = studio.evaluate(field.spec)
        assert studio.np.array_equal(native.values, field.values.expand())
        axes = field.spec["pre_axes"]
        torus = studio.evaluate({**field.spec, "origin": [0, 0], "shape": [axes["y"][0][1], axes["x"][0][1]]})
        assert studio.periods(torus, certified_torus=True) == (4, 4)


def test_side2_center0_xor_diamond_at_high_fixed_modulus():
    catalogue = exploration.symmetric_pre_catalogue(draws=1)
    for combiners in (("xor",), ("xor", "absdiff")):
        assert symmetric_dependent.fixed_diamond_group_counts(2, "0", 16, combiners, MAX_CELLS) == {2: 1}
        for shape in ("any", "diamond"):
            recipe = catalogue.build("0", "integer_valued", 3, "equality_equal", 0, combiners, tile_shape=shape)
            field = sample_field(recipe, 2, "full", centered=True)
            assert field.spec["symmetric_pre_sample"]["raw_partitions"] == 1
            assert field.repeat_shape == "diamond"
            native = studio.evaluate(field.spec)
            assert studio.periods(native, certified_torus=True) == (2, 2)
            assert studio.np.array_equal(native.values, field.values.expand())
        sq = catalogue.build("0", "integer_valued", 3, "equality_equal", 0, combiners, tile_shape="square")
        with pytest.raises(exploration.PeriodTargetError, match=r"^Empty sampling space"):
            sample_field(sq, 2, "full")


def _m_choices(gallery):
    row = next(
        row for row in _filter_rows(gallery) if isinstance(row, widgets.HBox) and row.children[0].value == "M-selection"
    )
    return {box.description: box for box in row.children[1:]}


def test_gallery_m_selection_compares_policies_and_preserves_additional_sampling():
    catalogue = RecipeCatalogue({}, lambda: PatternRecipe("or", 2, 0, 3))
    gallery, specs = recipe_gallery(
        catalogue,
        field_sizes=(8,),
        selected_samplings=("full",),
        selected_additional_samplings=("full", "checkerboard_same"),
        page_size=6,
        preview_pixels=64,
        selected_m_selections=("catalogue", "distinct_outputs", "minimum_period"),
    )
    assert len(specs) == 6
    assert all(spec["origin"] == [-4, -4] for spec in specs.values())
    assert {key[2] for key in specs} == {"catalogue", "distinct_outputs", "minimum_period"}
    assert {spec["M"] for key, spec in specs.items() if key[2] == "catalogue"} == {128}
    assert {spec["M"] for key, spec in specs.items() if key[2] == "minimum_period"} == {16}
    controls = gallery.children[0]
    dimension = controls.children[-3].children[0]
    labels = [name for name, _ in dimension.options]
    assert labels[labels.index("Sampling") - 1] == "M-selection"
    for policy in ("Catalogue", "Distinct outputs"):
        _m_choices(gallery)[policy].value = False
    assert len(specs) == 2
    assert {key[2] for key in specs} == {"minimum_period"}


def test_gallery_marks_unattainable_minimum_modulus_panels():
    catalogue = RecipeCatalogue({}, lambda: PatternRecipe("and", 16, 0, 7))
    gallery, specs = recipe_gallery(
        catalogue,
        field_sizes=(16,),
        selected_samplings=("even_odd",),
        minimum_post_modulus=True,
        preview_pixels=64,
    )
    controls, preview = gallery.children
    assert not specs
    assert "1 unavailable" in controls.children[-2].children[-1].value
    assert bytes(preview.value).startswith(b"\x89PNG")
    minimum = _m_choices(gallery)["Minimum period"]
    minimum.value = False
    _m_choices(gallery)["Catalogue"].value = True
    assert len(specs) == 1


def test_gallery_reports_busy_through_calculation_and_rendering_even_when_preview_is_unchanged():
    catalogue = RecipeCatalogue({}, lambda: PatternRecipe("or", 2, 0, 1))
    gallery, specs = recipe_gallery(
        catalogue, field_sizes=(8,), selected_samplings=("checkerboard_opposite",), preview_pixels=64
    )
    controls, preview = gallery.children
    activity = controls.children[-1]
    minimum = _m_choices(gallery)["Minimum period"]
    original_preview = bytes(preview.value)
    original_specs = dict(specs)
    assert "✓ Preview prepared · Update #1" in activity.value
    transitions = []
    activity.observe(lambda change: transitions.append(change["new"]), names="value")

    def check_busy(function):
        def checked(*args, **kwargs):
            assert "Preparing preview… · Update #2" in activity.value
            assert "<progress " in activity.value
            assert bytes(preview.value) == original_preview
            return function(*args, **kwargs)

        return checked

    with (
        patch("ruglab.pager.sample_field", side_effect=check_busy(sample_field)) as calculate,
        patch("ruglab.pager.preview_grid", side_effect=check_busy(pager.preview_grid)) as render,
    ):
        minimum.value = True
        assert calculate.call_count == render.call_count == 1
    assert len(specs) == 2
    assert bytes(preview.value) != original_preview
    assert "✓ Preview prepared · Update #2" in activity.value
    assert "Preview updated." in activity.value
    assert " s</span>" in activity.value
    assert activity.layout.height == activity.layout.min_height == activity.layout.max_height == "30px"
    assert len(transitions) == 2
    assert "<progress " in transitions[0]
    assert "<progress " not in transitions[1]

    # A cached page still acknowledges that the control change was processed.
    with patch("ruglab.pager.sample_field") as calculate, patch("ruglab.pager.preview_grid") as render:
        minimum.value = False
        calculate.assert_not_called()
        render.assert_not_called()
    assert "✓ Preview prepared · Update #3" in activity.value
    assert specs == original_specs
    assert bytes(preview.value) == original_preview
    controls.children[-2].children[3].value = 3
    assert "Preview unchanged." in activity.value
    assert len(transitions) == 6


def test_gallery_status_for_empty_and_oversized_pages():
    catalogue = RecipeCatalogue({}, lambda: PatternRecipe("or", 2, 0, 1))
    gallery, specs = recipe_gallery(catalogue, field_sizes=(8,), selected_samplings=("full",), preview_pixels=64)
    controls, preview = gallery.children
    activity = controls.children[-1]
    sizes = next(
        row for row in _filter_rows(gallery) if isinstance(row, widgets.HBox) and row.children[0].value == "Field size"
    )
    selected_size = next(box for box in sizes.children[1:] if box.value)
    selected_size.value = False
    assert "Choose a selection · Update #2" in activity.value
    assert "<progress " not in activity.value
    assert not specs and not preview.value
    assert preview.layout.display == "none"
    selected_size.value = True
    assert "✓ Preview prepared · Update #3" in activity.value
    assert specs and preview.value

    catalogue = RecipeCatalogue(
        {"pre_power": (2, 4, "catalogue", 6, 8)}, lambda pre_power: PatternRecipe("or", pre_power, 0, 1)
    )
    gallery, specs = recipe_gallery(
        catalogue, field_sizes=(8,), selected_samplings=("full",), page_size=4, preview_pixels=4096
    )
    assert "Page too large" in gallery.children[0].children[-1].value
    assert "<progress " not in gallery.children[0].children[-1].value
    assert not specs and not gallery.children[1].value


@pytest.mark.parametrize("failure", [RuntimeError("<bad>"), KeyboardInterrupt()])
def test_gallery_status_for_failed_or_interrupted_updates_and_recovery(failure):
    catalogue = RecipeCatalogue({}, lambda: PatternRecipe("or", 2, 0, 1))
    gallery, _ = recipe_gallery(catalogue, field_sizes=(8,), selected_samplings=("full",), preview_pixels=64)
    controls, preview = gallery.children
    activity = controls.children[-1]
    minimum = _m_choices(gallery)["Minimum period"]
    original_preview = bytes(preview.value)
    with patch("ruglab.pager.sample_field", side_effect=failure), pytest.raises(type(failure)):
        minimum.value = True
    assert ("Update interrupted" if isinstance(failure, KeyboardInterrupt) else "Update failed") in activity.value
    assert "<progress " not in activity.value
    assert "✓ Preview prepared" not in activity.value
    assert bytes(preview.value) == original_preview
    if isinstance(failure, RuntimeError):
        assert "RuntimeError: &lt;bad&gt;" in activity.value
    minimum.value = False
    assert "✓ Preview prepared · Update #3" in activity.value


def test_notebook_autoreload_resolves_new_helper_exception(tmp_path, monkeypatch):
    magics = AutoreloadMagics()
    shell = SimpleNamespace(
        extension_manager=SimpleNamespace(load_extension=lambda name: None),
        run_line_magic=lambda name, line: magics.magics['line'][name](line) if name == 'autoreload' else None,
    )
    spec = util.spec_from_file_location('ruglab._studio_reload_test', studio.__file__)
    assert spec is not None and spec.loader is not None
    setup = util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, setup)
    with patch('IPython.get_ipython', return_value=shell):
        spec.loader.exec_module(setup)
    assert magics._reloader.enabled
    assert magics._reloader.check_all
    assert not magics._reloader.deduper_reloader.enabled

    name = '_rug_reload_probe'
    path = tmp_path / f'{name}.py'
    old_source = 'def existing():\n    return 1\n'
    path.write_text(old_source)
    monkeypatch.syspath_prepend(str(tmp_path))
    probe_spec = util.spec_from_file_location(name, path)
    assert probe_spec is not None and probe_spec.loader is not None
    module = util.module_from_spec(probe_spec)
    monkeypatch.setitem(sys.modules, name, module)
    probe_spec.loader.exec_module(module)
    existing = module.existing
    modified = path.stat().st_mtime
    reloader = magics._reloader
    reloader.check_all = False
    reloader.mark_module_reloadable(name)
    reloader.modules_mtimes[name] = modified
    reloader.deduper_reloader.source_by_modname[name] = old_source
    path.write_text(
        'class PeriodTargetError(ValueError):\n'
        '    pass\n\n'
        'def new_helper():\n'
        '    raise PeriodTargetError("unattainable")\n\n'
        'def existing():\n'
        '    return new_helper()\n'
    )
    os.utime(path, (modified + 2, modified + 2))
    reloader.check()
    assert module.new_helper.__globals__ is module.__dict__
    with pytest.raises(module.PeriodTargetError, match='unattainable'):
        existing()


def test_gallery_catches_reloaded_period_exception(monkeypatch):
    class ReloadedPeriodTargetError(ValueError):
        pass

    monkeypatch.setattr(exploration, 'PeriodTargetError', ReloadedPeriodTargetError)
    catalogue = RecipeCatalogue({}, lambda: PatternRecipe('and', 16, 0, 7))
    gallery, specs = recipe_gallery(
        catalogue,
        field_sizes=(16,),
        selected_samplings=('even_odd',),
        minimum_post_modulus=True,
        preview_pixels=64,
    )
    assert not specs
    assert '1 unavailable' in gallery.children[0].children[-2].children[-1].value


@pytest.mark.integration
def test_fresh_kernel(tmp_path):
    kernels = tmp_path / 'kernels'
    location = kernels / 'rug-test'
    location.mkdir(parents=True)
    (location / 'kernel.json').write_text(
        json.dumps(
            {
                'argv': [sys.executable, '-m', 'ipykernel_launcher', '-f', '{connection_file}'],
                'display_name': 'Rug test',
                'language': 'python',
            }
        )
    )
    manager = KernelManager(kernel_name='rug-test', kernel_spec_manager=KernelSpecManager(kernel_dirs=[str(kernels)]))
    book = jupytext.read(NOTEBOOKS / 'reference.py')
    pager = next(cell for cell in book.cells if 'back_button = widgets.Button' in cell.source)
    navigate = new_code_cell(
        """
assert page_control.value == 0
first_page = bytes(page_preview.value)
assert first_page.startswith(b"\\x89PNG")
assert page_preview.layout.width == "1200px"
width_control.value = 640
assert page_preview.layout.width == "640px"
assert page_control.value == 0
assert bytes(page_preview.value) == first_page
next_button.click()
assert page_control.value == 1
assert page_preview.layout.width == "640px"
assert bytes(page_preview.value) != first_page
back_button.click()
assert page_control.value == 0
assert bytes(page_preview.value) == first_page
"""
    )
    book.cells.append(navigate)
    client = NotebookClient(
        book,
        timeout=120,
        km=manager,
        kernel_name='rug-test',
        resources={'metadata': {'path': str(NOTEBOOKS.resolve())}},
    )
    try:
        client.execute()
    finally:
        if client.kc is not None:
            client.kc.stop_channels()
        if manager.has_kernel:
            manager.shutdown_kernel(now=True)

    assert len(pager.outputs) == 1
    assert 'application/vnd.jupyter.widget-view+json' in pager.outputs[0].data
    assert not navigate.outputs

    # A trailing Figure expression would also render via IPython's display hook.
    images = [
        output for cell in book.cells for output in cell.get('outputs', ()) if 'image/png' in output.get('data', {})
    ]
    assert images
    assert all(output.output_type == 'display_data' for output in images)


def test_xor_valuation_gallery_pages_one_class_at_a_time():
    catalogue = exploration.xor_valuation_catalogue(draws=3, seed=2, valuations=(2, 0, 1))
    assert catalogue.dimensions["valuation"] == (0, 1, 2)
    with patch.object(pager, "preview_grid", wraps=pager.preview_grid) as render:
        view, specs = recipe_gallery(
            catalogue,
            field_sizes=(16,),
            selected_samplings=("checkerboard_opposite",),
            selected_m_selections=("catalogue",),
            grouped_dimensions=4,
            page_size=1,
            group_wrap_after=2,
            preview_pixels=32,
        )
    assert [len(panels) for _, panels in render.call_args.args[0]] == [2, 1]
    assert all("offset " in panel.caption for _, panels in render.call_args.args[0] for panel in panels)
    page = view.children[0].children[-2].children[2]
    assert page.max == 3
    for valuation in range(3):
        page.value = valuation + 1
        assert len(specs) == 3
        expected = [
            sample_field(
                catalogue.build(valuation=valuation, draw=draw), 16, "checkerboard_opposite", centered=True
            ).spec
            for draw in range(3)
        ]
        assert list(specs.values()) == expected

    with patch.object(pager, "display"):
        DisplayFormatter().format(view)
    more = next(control for control in view.children[0].children if isinstance(control, widgets.Accordion))
    assert more.get_title(0) == "More parameter filters"
    row = next(row for row in more.children[0].children if row.children[0].value == "Post sampling")
    polynomial, monomial = row.children[1:]
    assert (polynomial.description, polynomial.value) == ("polynomial", True)
    assert (monomial.description, monomial.value) == ("monomial", False)

    monomial.value = True
    assert page.max == 6
    for valuation in range(3):
        page.value = 2 * valuation + 2
        expected = [
            sample_field(
                catalogue.build(valuation=valuation, draw=draw, post_sampling="monomial"),
                16,
                "checkerboard_opposite",
                centered=True,
            ).spec
            for draw in range(3)
        ]
        assert list(specs.values()) == expected

    last_page = list(specs.values())
    polynomial.value = False
    assert page.max == 3
    assert list(specs.values()) == last_page


def test_group_wrap_control_reflows_without_changing_the_page_or_recipes():
    view, specs = recipe_gallery(
        exploration.xor_valuation_catalogue(draws=5, valuations=(0, 1)),
        field_sizes=(16,),
        selected_samplings=("checkerboard_opposite",),
        grouped_dimensions=4,
        group_wrap_after=2,
        page_size=1,
        preview_pixels=32,
    )
    controls, preview = view.children
    page = controls.children[-2].children[2]
    wrap = next(w for w in controls.children[-2].children if getattr(w, "description", "") == "Plots per group row")
    assert wrap.value == 2 and not wrap.disabled
    before = dict(specs)
    original_png = bytes(preview.value)
    with patch.object(pager, "preview_grid", wraps=pager.preview_grid) as render:
        wrap.value = 3
        assert [len(panels) for _, panels in render.call_args.args[0]] == [3, 2]
        assert page.value == 1 and specs == before
        wrap.value = 0
        assert [len(panels) for _, panels in render.call_args.args[0]] == [5]
        wrap.value = 2
        assert bytes(preview.value) == original_png
    transpose = controls.children[-2].children[4]
    transpose.value = True
    assert wrap.description == "Plots per group column"
    assert specs == before


def test_xor_valuation_choices_rebuild_with_field_size_through_tail():
    view, specs = recipe_gallery(
        exploration.xor_valuation_catalogue(size=128, draws=1),
        field_sizes=(128,),
        selected_samplings=("checkerboard_opposite",),
        grouped_dimensions=4,
        page_size=1,
        preview_pixels=32,
    )
    controls = view.children[0]
    size_row = next(w for w in controls.children if isinstance(w, widgets.HBox) and w.children[0].value == "Field size")
    valuation_row = next(
        w
        for w in controls.children
        if isinstance(w, widgets.HBox) and getattr(w.children[0], "value", None) == "Valuation"
    )
    page = controls.children[-2].children[2]

    def choose_size(size):
        next(w for w in size_row.children[1:] if w.description == str(size)).value = True

    def remove_size(size):
        next(w for w in size_row.children[1:] if w.description == str(size)).value = False

    assert page.max == 5
    assert [w.description for w in valuation_row.children[1:]] == [str(v) for v in range(5)]
    page.value = 5
    assert {s["M"] for s in specs.values()} == {256 << 4}
    remove_size(128)
    choose_size(64)
    assert page.max == 4
    page.value = 4
    assert {s["M"] for s in specs.values()} == {128 << 3}
    remove_size(64)
    choose_size(2)
    assert page.max == 2
    assert [w.description for w in valuation_row.children[1:]] == ["0", "1"]
    page.value = 2
    assert {s["M"] for s in specs.values()} == {16}
    assert {s["n"] for s in specs.values()} == {2}
    remove_size(2)
    choose_size(512)
    assert page.max == 7
    remove_size(512)
    choose_size(128)
    assert page.max == 5

"""Shared controls and pager for Cartesian recipe galleries."""

from asyncio import Task
from bisect import bisect_left
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import dataclass
from functools import lru_cache, partial
from html import escape
from itertools import product
from math import prod
from sys import getsizeof
from threading import Event
from time import perf_counter

import ipywidgets as widgets
from IPython import get_ipython
from IPython.display import HTML, DisplayHandle, display
from IPython.display import Image as NotebookImage
from ipywidgets.widgets.trait_types import CByteMemoryView
from ipywidgets.widgets.widget_bool import CheckboxStyle
from PIL import Image

from . import exploration
from ._preview_work import PreviewCancelled, check_preview_cancelled, run_preview_work
from .exploration import FIELD_SIZES, M_SELECTIONS, RecipeCatalogue, recipe_description, sample_field
from .indexed import byte_lru
from .plotting import indexed_value_palette
from .previews import PreviewPanel, palette_preview, preview_grid
from .sampling import resample_view
from .specs import ADDITIONAL_SAMPLINGS, SAMPLINGS


def _kernel_io_loop():
    return getattr(getattr(get_ipython(), "kernel", None), "io_loop", None)


def _schedule_stage(callback):
    loop = _kernel_io_loop()
    if loop is None:
        callback()
    else:
        loop.add_callback(callback)


class _NativePreviewImage(widgets.Image):
    """Keep PNG data in Python; _GalleryView publishes the native output.

    Syncing this unused widget image would transmit each PNG a second time.
    """

    value = CByteMemoryView().tag(sync=False)


class _GalleryView(widgets.VBox):
    """Display the preview independently of the widget frontend's startup."""

    def __init__(self, controls, preview, load_hidden):
        super().__init__([controls, preview], layout=widgets.Layout(width="100%"))
        self._preview_displays: list[DisplayHandle] = []
        self._load_hidden = load_hidden
        self._hidden_loaded = False
        self._visible_controls = widgets.VBox(controls.children[:-1], layout=controls.layout, _view_count=0)
        self._hidden_view = None
        self._status_displays: list[DisplayHandle] = []
        self._status = controls.children[-1]
        self._track_frontend = getattr(get_ipython(), "kernel", None) is not None
        self._visible_controls.observe(self._update_loading, names="_view_count")
        self._status.observe(self._update_loading, names="value")
        preview.observe(self._update_preview, names="value")

    def _native_preview(self):
        data = bytes(self.children[1].value)
        return NotebookImage(data=data) if data else HTML("")

    def _loading_html(self):
        visible_ready = (self._visible_controls._view_count or 0) > 0
        hidden_ready = self._hidden_loaded and (self._hidden_view is None or (self._hidden_view._view_count or 0) > 0)
        if not self._track_frontend or (visible_ready and hidden_ready):
            return self._status.value
        label = "Loading parameter filters…" if visible_ready else "Loading controls…"
        return (
            '<div role="status" aria-live="polite" style="box-sizing:border-box;height:30px;'
            'display:flex;align-items:center;gap:10px;overflow:hidden;white-space:nowrap;'
            'background:#fff3cd;color:#a66a00;border-left:4px solid #a66a00;'
            'border-radius:4px;padding:4px 8px;font-size:13px">'
            f'<strong>⏳ {label}</strong><progress aria-label="{label}" '
            'style="width:80px;height:8px;margin:0"></progress></div>'
        )

    def _update_loading(self, change=None):
        for handle in self._status_displays:
            handle.update(HTML(self._loading_html()))

    def _ipython_display_(self):  # noqa: PLW3201 - IPython rich-display protocol.
        controls_slot = display(HTML(""), display_id=True)
        status_slot = display(HTML(self._loading_html()), display_id=True)
        if status_slot is not None:
            self._status_displays.append(status_slot)
        handle = display(self._native_preview(), display_id=True)
        if handle is not None:
            self._preview_displays.append(handle)

        def load_hidden():
            if not self._hidden_loaded:
                self._hidden_view = self._load_hidden()
                self._hidden_loaded = True
                if self._hidden_view is not None:
                    self._hidden_view.observe(self._update_loading, names="_view_count")
                self._update_loading()

        def show_controls():
            if controls_slot is None:
                display(self._visible_controls)
            else:
                controls_slot.update(self._visible_controls)
            _schedule_stage(load_hidden)

        _schedule_stage(show_controls)

    def _update_preview(self, change):
        for handle in self._preview_displays:
            handle.update(self._native_preview())


def _product_position(options, index):
    """Decode an index in product order, with the last dimension fastest."""
    position = []
    for choices in reversed(options):
        index, digit = divmod(index, len(choices))
        position.append(choices[digit])
    return tuple(reversed(position))


def _product_rank(options, position):
    """Find the position of a key, or where it would be inserted."""
    rank = 0
    for axis, (choices, value) in enumerate(zip(options, position, strict=True)):
        digit = bisect_left(choices, value)
        rank = rank * len(choices) + digit
        if digit == len(choices) or choices[digit] != value:
            return rank * prod(map(len, options[axis + 1 :]))
    return rank


def _option_label(name, value):
    if name == "strategy":
        for labels in (exploration.ODD_STRATEGIES, exploration.STRATEGIES, exploration.SYMMETRIC_STRATEGIES):
            if value in labels:
                return labels[value]
        return str(value)
    if name == "center":
        return exploration.CENTER_LABELS.get(value, str(value))
    if name == "pre_modulus_strategy":
        return exploration.PRE_MODULUS_STRATEGIES[value]
    if name == "tile_shape":
        return str(value).capitalize()
    if name == "m_selection":
        return {"catalogue": "Catalogue", "distinct_outputs": "Distinct outputs", "minimum_period": "Minimum period"}[
            value
        ]
    if name == "combiner":
        return value.upper()
    if name == "stratum":
        family, valuation = value
        return f"{family} (v={valuation})"
    return str(value).replace("_", " ")


@dataclass(eq=False, frozen=True)
class _RecipeDimensions:
    """Keep recipe positions tied to the catalogue used to plan the render."""

    values: tuple


def _prepared_field_bytes(result):
    field, palette = result
    labels = field.values.labels
    integers = labels.size * getsizeof(field.spec["M"]) if labels.dtype == object else 0
    return field.values.nbytes + integers + palette.nbytes


def recipe_gallery(
    catalogue: RecipeCatalogue,
    *,
    field_sizes=(128,),
    selected_combiners=None,
    selected_samplings=None,
    selected_additional_samplings=("full",),
    transposed=False,
    page_size=2,
    initial_page=1,
    preview_pixels=384,
    wrap_after=0,
    grouped_dimensions=0,
    group_wrap_after=0,
    minimum_post_modulus=False,
    selected_m_selections=None,
    selected_parameters=None,
    dimension_order=None,
):
    """Browse a recipe catalogue with field size and two sampling dimensions."""
    view_dimensions = {
        "size": FIELD_SIZES,
        "m_selection": M_SELECTIONS,
        "sampling": SAMPLINGS,
        "additional_sampling": ADDITIONAL_SAMPLINGS,
    }
    if view_dimensions.keys() & catalogue.dimensions.keys():
        raise ValueError("Size and sampling dimensions are supplied by the gallery")
    dimensions = {**catalogue.dimensions, **view_dimensions}
    recipe_dimensions = _RecipeDimensions(tuple(catalogue.dimensions.values()))
    names = tuple(dimensions)
    axis_labels = tuple(
        {
            "size": "Field size",
            "m_selection": "M-selection",
            "pre_modulus_strategy": "Pre-modulus strategy",
            "tile_shape": "Fundamental tile shape",
        }.get(name, name.replace("_", " ").capitalize())
        for name in names
    )
    axis_indices = tuple(range(len(names)))
    size_axis = names.index("size")
    if dimension_order is not None:
        if len(dimension_order) != len(names) or set(dimension_order) != set(names):
            raise ValueError("Dimension order must name every gallery dimension exactly once")
        order = [names.index(name) for name in dimension_order]
    else:
        order = [size_axis, *(i for i in axis_indices if i != size_axis)]
    options = tuple(tuple(range(len(values))) for values in dimensions.values())
    displayed_specs = {}
    # Static presentation models are shared; each checkbox keeps its own value.
    checkbox_layout = widgets.Layout(width="auto")
    checkbox_style = CheckboxStyle()
    filter_label_layout = widgets.Layout(width="140px")
    row_layout = widgets.Layout(flex_flow="row wrap")
    combiner_boxes = tuple(
        widgets.Checkbox(
            value=selected_combiners is None or name in selected_combiners,
            description=_option_label("combiner", name),
            indent=False,
            layout=checkbox_layout,
            style=checkbox_style,
        )
        for name in catalogue.combiner_pool
    )
    page_anchor = None
    update_number = 0
    loop = getattr(_kernel_io_loop(), "asyncio_loop", None)
    # Let the replacement start while a canceled render exits its current operation.
    executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="rug-preview") if loop is not None else None
    pending: tuple[Event, Task] | None = None
    activity_status = widgets.HTML(
        layout=widgets.Layout(
            width="100%", height="30px", min_height="30px", max_height="30px", margin="0", overflow="hidden"
        )
    )

    def set_activity(state, detail, elapsed=None):
        constant_preview = any(
            spec.get("n") == 2
            and (
                "comparison_sample" in spec
                or "odd_odd_sample" in spec
                or spec.get("symmetric_pre_sample", {}).get("center") == "-1/2"
            )
            for spec in displayed_specs.values()
        )
        height = None if constant_preview else "30px"
        activity_status.layout.height = activity_status.layout.min_height = activity_status.layout.max_height = height
        notice = (
            '<div role="note" style="padding:4px 8px;font-size:13px">'
            '<strong>2&times;2 special case.</strong> The constant preview has least period 1 on each axis.</div>'
            if constant_preview
            else ""
        )
        colors = {
            "busy": ("#fff3cd", "#a66a00", "⏳ Preparing preview…"),
            "ready": ("#e8f5e9", "#176b35", "✓ Preview prepared"),
            "waiting": ("#eef2f6", "#475569", "Choose a selection"),
            "warning": ("#fff3cd", "#a66a00", "Page too large"),
            "error": ("#fee2e2", "#a61b1b", "Update failed"),
            "cancelled": ("#eef2f6", "#475569", "Preview canceled"),
            "interrupted": ("#fff3cd", "#a66a00", "Update interrupted"),
        }
        background, accent, label = colors[state]
        heading = f"{label} · Update #{update_number}"
        if elapsed is not None:
            heading += f" · Python: {elapsed:.2f} s"
        progress = (
            '<progress aria-label="Gallery update in progress" '
            'style="width:80px;height:8px;flex:0 0 80px;margin:0"></progress>'
            if state == "busy"
            else ""
        )
        activity_status.value = notice + (
            '<div role="status" aria-live="polite" '
            f'title="{escape(heading + ": " + detail, quote=True)}" '
            f'style="background:{background};color:{accent};border-left:4px solid {accent};'
            'display:flex;align-items:center;gap:10px;box-sizing:border-box;height:30px;'
            'padding:4px 8px;border-radius:4px;font-size:13px;white-space:nowrap;overflow:hidden">'
            f'<span style="font-weight:700;flex-shrink:0">{escape(heading)}</span>'
            f'{progress}<span style="overflow:hidden;text-overflow:ellipsis">{escape(detail)}</span></div>'
        )

    selections = {
        "size": field_sizes,
        "combiner": selected_combiners,
        "m_selection": selected_m_selections
        if selected_m_selections is not None
        else (("minimum_period",) if minimum_post_modulus else ("catalogue",)),
        "sampling": selected_samplings,
        "additional_sampling": selected_additional_samplings,
    }
    selections.update(catalogue.default_parameters or {})
    if selected_parameters is not None:
        if set(selected_parameters) - catalogue.dimensions.keys():
            raise ValueError("Selected parameters must name catalogue dimensions")
        selections.update(selected_parameters)
    initial_choices = tuple(
        tuple(i for i, value in enumerate(values) if selections.get(name) is None or value in selections[name])
        for name, values in dimensions.items()
    )
    boxes = {}
    filter_positions = {}

    density_control = widgets.BoundedIntText(
        min=1,
        max=max(256, page_size),
        value=page_size,
        style={"description_width": "initial"},
        layout=widgets.Layout(width="170px"),
    )
    page_by_control = widgets.Dropdown(
        description="Page by",
        options=("Rows", "Family groups"),
        value="Rows",
        layout=widgets.Layout(width="235px"),
    )
    page_by_control.layout.display = "" if catalogue.page_group else "none"
    transpose_control = widgets.Checkbox(
        value=transposed,
        description="Transpose grid",
        tooltip="Fill down columns when ungrouped, or turn each group into a column.",
        indent=False,
        style=checkbox_style,
        layout=widgets.Layout(width="135px"),
    )
    wrap_control = widgets.BoundedIntText(
        min=0,
        max=max(16, page_size, wrap_after),
        value=wrap_after,
        tooltip="Set to 0 to leave the page unwrapped.",
        style={"description_width": "initial"},
        layout=widgets.Layout(width="155px"),
    )
    group_wrap_control = widgets.BoundedIntText(
        min=0,
        max=max(256, group_wrap_after),
        value=group_wrap_after,
        description="Plots per group row",
        tooltip="Wrap plots within each group. Set to 0 to leave groups unwrapped.",
        style={"description_width": "initial"},
        layout=widgets.Layout(width="235px"),
    )
    page_control = widgets.BoundedIntText(
        min=1, max=max(1, prod(map(len, options))), value=initial_page, description="Page"
    )
    back_button = widgets.Button(description="Back", layout=widgets.Layout(width="auto"))
    next_button = widgets.Button(description="Next", layout=widgets.Layout(width="auto"))
    cancel_button = widgets.Button(description="Cancel preview", disabled=True, layout=widgets.Layout(width="auto"))
    page_status = widgets.HTML()
    page_preview = _NativePreviewImage(format="png", layout=widgets.Layout(max_width="100%", align_self="flex-start"))

    dimension_control = widgets.Dropdown(
        description="Dimension",
        options=[(axis_labels[i], i) for i in order],
        layout=widgets.Layout(width="220px"),
    )
    slower_button = widgets.Button(description="Slower", layout=widgets.Layout(width="auto"))
    faster_button = widgets.Button(description="Faster", layout=widgets.Layout(width="auto"))
    order_label = widgets.Label()
    grouped_control = widgets.BoundedIntText(
        description="Group fastest",
        min=0,
        max=len(names),
        value=grouped_dimensions,
        tooltip="Keep the rightmost dimensions together in one entry. Set to 0 to paginate individual plots.",
        style={"description_width": "initial"},
        layout=widgets.Layout(width="145px"),
    )

    @lru_cache(maxsize=128)
    def catalogue_at(size):
        try:
            return (catalogue.for_size(size) if catalogue.for_size else catalogue), None
        except exploration.CatalogueUnavailable as error:
            return None, str(error)

    @lru_cache(maxsize=128)
    def recipe_at(position, size, combiners, recipe_dimensions):
        parameters = {
            name: values[index]
            for name, values, index in zip(catalogue.dimensions, recipe_dimensions.values, position, strict=True)
        }
        current, _ = catalogue_at(size)
        if current is None:
            return None
        if catalogue.for_size is not None:
            for name, value in parameters.items():
                matches = [v for v in current.dimensions[name] if str(v) == str(value)]
                if not matches:
                    return None
                parameters[name] = matches[0]
        if combiners:
            parameters["combiners"] = combiners
        return current.build(**parameters)

    @byte_lru(84, 128 << 20, _prepared_field_bytes)
    def prepared_field(recipe, size, sampling, m_selection):
        field = sample_field(recipe, size, sampling, m_selection=m_selection, centered=True)
        check_preview_cancelled()
        return field, indexed_value_palette(
            field.values, field.spec["color"], field.spec["M"], offset=field.spec.get("color_offset", 0)
        )

    @lru_cache(maxsize=84)
    def recipe_panel(recipe, size, sampling, additional_sampling, m_selection):
        try:
            field, palette = prepared_field(recipe, size, sampling, m_selection)
        except exploration.PeriodTargetError as error:
            detail = str(error).replace(" at K=", "\nat K=")
            caption = f"{sampling.replace('_', ' ')} · unavailable\n{detail}"
            return PreviewPanel(Image.new("RGB", (preview_pixels, preview_pixels), "#f4f4f4"), caption), None
        check_preview_cancelled()
        indices = resample_view(field.values.indices, additional_sampling)
        spec = field.spec
        k, m = (spec[key].bit_length() - 1 for key in ("K", "M"))
        name = sampling.replace("_", " ")
        statistics = (
            f"{field.distinct_values:,} values · offset {spec['color_offset']:.3f}"
            if "color_offset" in spec
            else f"{field.zero_fraction:.1%} zero · {field.distinct_values:,} values"
        )
        modulus_label = f"2^{m}" if spec["M"] & (spec["M"] - 1) == 0 else str(spec["M"])
        caption = f"{name} · {field.repeat_shape}\n{statistics}\nK=2^{k} · M={modulus_label}"
        if "comparison_sample" in spec:
            info = spec["comparison_sample"]
            if "raw_partitions" in info:
                caption += f"\n{info['raw_partitions']} raw partitions · union multiplicity {info['multiplicity']}"
            caption += f"\ngaps {info['min_gap_ratio']:.2g}-{info['max_gap_ratio']:.2g}x equal · max bin {info['largest_bin_fraction']:.0%}"
            caption += f"\n{spec['combine'].upper()} · Pre {info['pre_power']} · Q={tuple(info['twist'])}"
        if "odd_odd_sample" in spec:
            info = spec["odd_odd_sample"]
            count_label = f"{info['source_partitions']:,} source partitions · " if "source_partitions" in info else ""
            caption += f"\n{count_label}source {spec['combine'].upper()}"
            caption += f"\ngaps {info['min_gap_ratio']:.2g}-{info['max_gap_ratio']:.2g}x equal · max bin {info['largest_bin_fraction']:.0%}"
        if "symmetric_pre_sample" in spec:
            info = spec["symmetric_pre_sample"]
            if info["base_K"] != spec["K"]:
                caption += f" · base K=2^{info['base_K'].bit_length() - 1}"
            count_label = ""
            if "raw_partitions" in info:
                count = str(info["raw_partitions"])
                formatted = (
                    f"{info['raw_partitions']:,}" if len(count) <= 12 else f"≈{count[0]}.{count[1:3]}e{len(count) - 1}"
                )
                count_label = f"{formatted} raw partitions · "
            caption += f"\n{count_label}source {spec['combine'].upper()}"
            caption += f"\ngaps {info['min_gap_ratio']:.2g}-{info['max_gap_ratio']:.2g}x equal · max bin {info['largest_bin_fraction']:.0%}"
        if "order_sample" in spec:
            info = spec["order_sample"]
            if "family_proposal" in info:
                caption += "\n" + info["family_proposal"]["proposal"].replace("_", " ")
            caption += (
                f"\nPre {info['pre_power']} · Q={tuple(info['twist'])}"
                f"\ngaps {info['min_gap_ratio']:.2g}-{info['max_gap_ratio']:.2g}x equal"
                f"\nheaviest of 16 bins: {info['largest_bin_fraction']:.0%}"
            )
        if additional_sampling != "full":
            height, width = indices.shape
            additional_name = additional_sampling.replace("_", " ")
            caption += f"\n↳ {additional_name} · {width}x{height}"
        return PreviewPanel(palette_preview(indices, palette, preview_pixels), caption), spec

    def render_page(entries, transpose, wrap, group_wrap, combiners, recipe_dimensions):
        recipe_options = tuple(range(len(values)) for values in recipe_dimensions.values)
        rows = []
        specs = {}
        for cases in entries:
            headings = []
            panels = []
            for case in cases:
                check_preview_cancelled()
                recipe_position = case[: len(recipe_options)]
                number = _product_rank(recipe_options, recipe_position) + 1
                size_index, m_index, sampling_index, additional_index = case[len(recipe_options) :]
                m_selection = M_SELECTIONS[m_index]
                size = FIELD_SIZES[size_index]
                recipe = recipe_at(recipe_position, size, combiners, recipe_dimensions)
                if recipe is None:
                    headings.append(
                        (
                            f"{size}x{size}",
                            " · ".join(
                                str(values[index])
                                for values, index in zip(recipe_dimensions.values, recipe_position, strict=True)
                            ),
                        )
                    )
                    panels.append(
                        PreviewPanel(
                            Image.new("RGB", (preview_pixels, preview_pixels), "#f4f4f4"),
                            catalogue_at(size)[1] or "No configured bases in this family at this size.",
                        )
                    )
                    continue
                sampling = SAMPLINGS[sampling_index]
                additional_sampling = ADDITIONAL_SAMPLINGS[additional_index]
                if isinstance(
                    recipe, (exploration.ComparisonRecipe, exploration.OddOddRecipe, exploration.SymmetricPreRecipe)
                ):
                    heading = f"#{number} · {size}x{size}"
                else:
                    heading = f"#{number} {recipe.combiner.upper()} · {size}x{size}"
                description = recipe_description(recipe, size) + " · M: " + _option_label("m_selection", m_selection)
                panel, spec = recipe_panel(recipe, size, sampling, additional_sampling, m_selection)
                if spec is not None:
                    specs[number, size, m_selection, sampling, additional_sampling] = spec
                headings.append((heading, description))
                panels.append(panel)
            if not panels:
                continue
            if all(heading == headings[0] for heading in headings):
                heading = " · ".join(headings[0])
            else:
                heading = ""
                panels = [
                    PreviewPanel(panel.image, "\n".join((*title, panel.caption)))
                    for title, panel in zip(headings, panels, strict=True)
                ]
            step = group_wrap or len(panels)
            for start in range(0, len(panels), step):
                rows.append((heading if start == 0 else "", panels[start : start + step]))
        return preview_grid(rows, preview_pixels, transpose=transpose, wrap_after=wrap), specs

    cached_page = lru_cache(maxsize=8)(render_page)

    rebuilt_sizes = None

    def sizes_to_rebuild():
        if catalogue.for_size is None:
            return ()
        sizes = tuple(FIELD_SIZES[i] for i, box in enumerate(boxes[size_axis]) if box.value)
        return sizes if sizes != rebuilt_sizes else ()

    def load_catalogues(sizes):
        catalogues = []
        for size in sizes:
            check_preview_cancelled()
            current, _ = catalogue_at(size)
            if current is not None:
                catalogues.append(current)
        return catalogues

    def rebuild_catalogue(sizes, catalogues):
        nonlocal rebuilt_sizes, initial_choices, page_anchor, recipe_dimensions
        rebuilt_sizes = sizes
        if not catalogues:
            return
        for axis, name in enumerate(catalogue.dimensions):
            values = tuple({str(v): v for c in catalogues for v in c.dimensions[name]}.values())
            if tuple(map(str, values)) == tuple(map(str, dimensions[name])):
                dimensions[name] = values
                continue
            old_values = dimensions[name]
            chosen = (
                {str(old_values[i]) for i, box in enumerate(boxes[axis]) if box.value}
                if axis in boxes
                else {str(old_values[i]) for i in initial_choices[axis]}
            )
            all_selected = len(chosen) == len(old_values)
            anchor_label = str(old_values[page_anchor[axis]]) if page_anchor is not None else None
            dimensions[name] = values
            choices = tuple(i for i, v in enumerate(values) if all_selected or str(v) in chosen)
            if not choices and chosen:
                choices = tuple(range(len(values)))
            initial_choices = tuple(choices if i == axis else v for i, v in enumerate(initial_choices))
            if axis in boxes:
                row = filter_rows[axis]
                for box in boxes[axis]:
                    box.unobserve(redraw, names="value")
                    filter_positions.pop(box, None)
                replacement = choice_row(axis)
                row.children = replacement.children
                filter_rows[axis] = row
            if page_anchor is not None:
                index = next((i for i, v in enumerate(values) if str(v) == anchor_label), choices[0] if choices else 0)
                page_anchor = tuple(index if i == axis else v for i, v in enumerate(page_anchor))
        recipe_dimensions = _RecipeDimensions(tuple(dimensions[name] for name in catalogue.dimensions))

    def plan_page(change):
        nonlocal page_anchor

        page_size = density_control.value
        transpose = transpose_control.value
        grouped = grouped_control.value
        group_axis = names.index(catalogue.page_group[0]) if catalogue.page_group else None
        group_pages = page_by_control.value == "Family groups" and group_axis is not None
        if group_pages:
            assert group_axis is not None
            # Keep family categories as separate rows inside each proposal page.
            grouped = len(order) - order.index(group_axis) - 1
        if grouped:
            density_control.description = "Columns per page" if transpose else "Rows per page"
            wrap_control.description = "Wrap columns at" if transpose else "Wrap rows at"
        else:
            density_control.description = "Plots per page"
            wrap_control.description = "Plots per column" if transpose else "Plots per row"
        group_wrap_control.disabled = not grouped
        group_wrap_control.description = "Plots per group column" if transpose else "Plots per group row"
        if group_pages:
            density_control.description = "Groups per page"
        selected = tuple(
            tuple(i for i, box in enumerate(boxes[axis]) if box.value) if axis in boxes else initial_choices[axis]
            for axis in axis_indices
        )
        combiners = tuple(name for name, box in zip(catalogue.combiner_pool, combiner_boxes, strict=True) if box.value)
        empty_pool = bool(combiner_boxes) and not combiners
        if change and page_anchor is not None:
            position = filter_positions.get(change["owner"])
            if position is not None:
                axis, _ = position
                choices = selected[axis]
                if choices and page_anchor[axis] not in choices:
                    # Change only this dimension, retaining the other anchor
                    # coordinates even across a temporarily empty selection.
                    replacement = choices[min(bisect_left(choices, page_anchor[axis]), len(choices) - 1)]
                    page_anchor = tuple(replacement if i == axis else value for i, value in enumerate(page_anchor))
        split = len(order) - grouped
        entry_options = tuple(selected[i] for i in order[:split])
        panel_options = tuple(selected[i] for i in order[split:])
        panels_per_entry = prod(map(len, panel_options))
        entry_count = prod(map(len, entry_options)) if panels_per_entry and not empty_pool else 0
        units = None
        if group_pages:
            assert catalogue.page_group is not None
            buckets = {}
            for index in range(entry_count):
                position = _product_position(entry_options, index)
                key = tuple(
                    catalogue.page_group[1](dimensions[names[axis]][value]) if axis == group_axis else value
                    for axis, value in zip(order[:split], position, strict=True)
                )
                buckets.setdefault(key, []).append(index)
            units = tuple(buckets.values())
        unit_count = len(units) if units is not None else entry_count
        page_count = max(1, (unit_count + page_size - 1) // page_size)
        to_canonical = tuple(order.index(i) for i in axis_indices)

        if entry_count and (page_anchor is None or (change and change["owner"] is page_control)):
            first = (min(page_control.value, page_count) - 1) * page_size
            entry_index = units[first][0] if units is not None else first
            position = _product_position(entry_options, entry_index) + _product_position(panel_options, 0)
            page_anchor = tuple(position[i] for i in to_canonical)
        page = 1
        if entry_count and page_anchor is not None:
            anchor = tuple(page_anchor[i] for i in order[:split])
            rank = min(_product_rank(entry_options, anchor), entry_count - 1)
            unit = next(i for i, indices in enumerate(units) if rank in indices) if units is not None else rank
            page = unit // page_size + 1

        # A layout or filter update must not replace the last navigated case.
        page_control.unobserve(redraw, names="value")
        try:
            with page_control.hold_sync():
                page_control.max = page_count
                page_control.value = page
        finally:
            page_control.observe(redraw, names="value")
        back_button.disabled = page == 1
        next_button.disabled = page == page_count
        first = (page - 1) * page_size
        stop = min(first + page_size, unit_count)
        page_indices = (
            tuple(index for indices in units[first:stop] for index in indices)
            if units is not None
            else tuple(range(first, stop))
        )
        page_status.value = (
            f"Page {page} of {page_count} · {entry_count:,} entries · {entry_count * panels_per_entry:,} plots"
        )
        if units is not None:
            page_status.value += f" · {unit_count} family groups"
        page_panels = len(page_indices) * panels_per_entry
        estimated_pixels = page_panels * (preview_pixels + 8) * (preview_pixels + 130)
        if not entry_count or estimated_pixels > 64 << 20:
            displayed_specs.clear()
            if empty_pool:
                message = "Select at least one combiner."
            elif not entry_count:
                message = "Select at least one value for each dimension."
            else:
                message = "This page is too large. Reduce the page size, group fewer dimensions, or filter some values."
            page_status.value += f" · {message}"
            page_preview.layout.display = "none"
            page_preview.value = b""
            set_activity("waiting" if not entry_count else "warning", message)
            return None

        panel_positions = tuple(product(*panel_options))
        page_entries = []
        for index in page_indices:
            entry = _product_position(entry_options, index)
            positions = (entry + panel for panel in panel_positions)
            page_entries.append(tuple(tuple(position[i] for i in to_canonical) for position in positions))
        # Cache complete small pages for instant revisits. Larger pages reuse panels.
        render = cached_page if page_panels <= 21 else render_page
        # The renderer puts entries in columns to fill a flat page across rows.
        entries_as_columns = transpose if grouped else not transpose
        return page_panels, partial(
            prepare_page,
            render,
            tuple(page_entries),
            entries_as_columns,
            wrap_control.value,
            group_wrap_control.value if grouped else 0,
            combiners,
            recipe_dimensions,
        )

    def prepare_page(render, *args):
        png, specs = render(*args)
        check_preview_cancelled()
        return png, deepcopy(specs)

    def publish_page(png, specs, page_panels, started):
        unchanged = page_preview.layout.display != "none" and page_preview.value == png
        if len(specs) < page_panels:
            page_status.value += f" · {page_panels - len(specs)} unavailable"
        displayed_specs.clear()
        displayed_specs.update(specs)
        page_preview.value = png
        page_preview.layout.display = ""
        set_activity("ready", "Preview unchanged." if unchanged else "Preview updated.", perf_counter() - started)

    def stop_preview(button=None):
        nonlocal pending
        if pending is not None:
            event, task = pending
            pending = None
            event.set()
            task.cancel()
            cancel_button.disabled = True
            if button is not None:
                set_activity("cancelled", "The last completed preview is kept.")

    async def refresh(event, started, sizes, change, plan):
        nonlocal pending
        assert loop is not None and executor is not None
        try:
            if sizes:
                catalogues = await loop.run_in_executor(executor, run_preview_work, event, load_catalogues, sizes)
                rebuild_catalogue(sizes, catalogues)
                plan = plan_page(change)
            if plan is not None:
                panel_count, prepare = plan
                png, specs = await loop.run_in_executor(executor, run_preview_work, event, prepare)
                publish_page(png, specs, panel_count, started)
        except PreviewCancelled:
            pass
        except Exception as error:  # noqa: BLE001 - Report background failures in the gallery.
            set_activity("error", f"{type(error).__name__}: {error}", perf_counter() - started)
        finally:
            if pending is not None and pending[0] is event:
                pending = None
                cancel_button.disabled = True

    def redraw(change=None):
        nonlocal pending, update_number
        stop_preview()
        update_number += 1
        started = perf_counter()
        set_activity("busy", "The previous preview may remain visible below until this update finishes.")
        try:
            sizes = sizes_to_rebuild()
            if loop is not None and sizes:
                plan = None
            else:
                if sizes:
                    rebuild_catalogue(sizes, load_catalogues(sizes))
                plan = plan_page(change)
            if loop is not None:
                if sizes or plan is not None:
                    event = Event()
                    pending = event, loop.create_task(refresh(event, started, sizes, change, plan))
                    cancel_button.disabled = False
            elif plan is not None:
                panel_count, prepare = plan
                png, specs = prepare()
                publish_page(png, specs, panel_count, started)
        except KeyboardInterrupt:
            set_activity("interrupted", "The requested update did not finish.", perf_counter() - started)
            raise
        except Exception as error:
            set_activity("error", f"{type(error).__name__}: {error}", perf_counter() - started)
            raise

    def update_order_controls(change=None):
        selected_axis = dimension_control.value
        if not isinstance(selected_axis, int):
            return
        index = order.index(selected_axis)
        slower_button.disabled = index == 0
        faster_button.disabled = index == len(order) - 1
        split = len(order) - grouped_control.value
        labels = [axis_labels[i] for i in order]
        parts = [" → ".join(labels[:split]), " → ".join(labels[split:])]
        order_label.value = "Slow → fast: " + " | ".join(part for part in parts if part)
        if grouped_control.value:
            order_label.value += " (right of | kept together per entry)"

    def move_dimension(step):
        selected_axis = dimension_control.value
        if not isinstance(selected_axis, int):
            return
        index = order.index(selected_axis)
        target = index + step
        if 0 <= target < len(order):
            order[index], order[target] = order[target], order[index]
            update_order_controls()
            redraw()

    def change_grouping(change):
        update_order_controls()
        redraw()

    filter_rows = {}

    def choice_row(axis):
        boxes[axis] = tuple(
            widgets.Checkbox(
                value=i in initial_choices[axis],
                description=_option_label(names[axis], value),
                indent=False,
                layout=checkbox_layout,
                style=checkbox_style,
            )
            for i, value in enumerate(dimensions[names[axis]])
        )
        for index, box in enumerate(boxes[axis]):
            filter_positions[box] = (axis, index)
            box.observe(redraw, names="value")
        row = widgets.HBox(
            [widgets.Label(axis_labels[axis], layout=filter_label_layout), *boxes[axis]],
            layout=row_layout,
        )
        filter_rows[axis] = row
        return row

    quick_names = (
        "size",
        "family",
        "power_group",
        "strategy",
        "valuation",
        "combiner",
        "m_selection",
        "sampling",
        "additional_sampling",
    )
    quick_filters: list[widgets.HBox | widgets.Accordion] = [
        choice_row(names.index(name)) for name in quick_names if name in names
    ]
    if combiner_boxes:
        for box in combiner_boxes:
            box.observe(redraw, names="value")
        quick_filters.insert(
            1,
            widgets.HBox(
                [widgets.Label("Combiners (pooled)", layout=filter_label_layout), *combiner_boxes], layout=row_layout
            ),
        )
    other_axes = [i for i, name in enumerate(names) if name not in quick_names]
    hidden_filters = widgets.VBox()
    more_filters = None
    if other_axes:
        more_filters = widgets.Accordion(
            children=[hidden_filters], titles=["More parameter filters · loading…"], selected_index=None
        )
        quick_filters.append(more_filters)

    def load_hidden():
        if more_filters is None:
            return None
        body = widgets.VBox([choice_row(i) for i in other_axes], _view_count=0)
        more_filters.children = (body,)
        more_filters.set_title(0, "More parameter filters")
        return body

    def change_page_unit(change):
        nonlocal page_anchor
        page_anchor = None
        grouped_control.disabled = page_by_control.value == "Family groups"
        density_control.unobserve(redraw, names="value")
        try:
            density_control.value = 1
        finally:
            density_control.observe(redraw, names="value")
        redraw()

    page_by_control.observe(change_page_unit, names="value")
    cancel_button.on_click(stop_preview)
    back_button.on_click(lambda button: setattr(page_control, "value", page_control.value - 1))
    next_button.on_click(lambda button: setattr(page_control, "value", page_control.value + 1))
    slower_button.on_click(lambda button: move_dimension(-1))
    faster_button.on_click(lambda button: move_dimension(1))
    dimension_control.observe(update_order_controls, names="value")
    grouped_control.observe(change_grouping, names="value")
    for control in (
        density_control,
        page_control,
        transpose_control,
        wrap_control,
        group_wrap_control,
    ):
        control.observe(redraw, names="value")
    controls = widgets.VBox(
        [
            *quick_filters,
            widgets.HBox(
                [dimension_control, slower_button, faster_button, grouped_control, order_label]
                + ([page_by_control] if catalogue.page_group else []),
                layout=row_layout,
            ),
            widgets.HBox(
                [
                    back_button,
                    next_button,
                    page_control,
                    density_control,
                    transpose_control,
                    wrap_control,
                    group_wrap_control,
                    cancel_button,
                    page_status,
                ],
                layout=row_layout,
            ),
            activity_status,
        ]
    )
    update_order_controls()
    gallery_view = _GalleryView(controls, page_preview, load_hidden)
    redraw()
    return gallery_view, displayed_specs

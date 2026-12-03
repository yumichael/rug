"""Convenience imports and display setup for interactive research notebooks."""

from copy import deepcopy
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import ipywidgets as widgets
import json5
import matplotlib.pyplot as plt
import numpy as np
from IPython import get_ipython
from IPython.display import display

from . import (
    Result,
    Sweep,
    clear_cache,
    dsl,
    duplicates,
    evaluate,
    export,
    gallery,
    grid,
    paired,
    periods,
    sampling_gallery,
    signature,
    stages,
    summary,
    symmetries,
)
from .exploration import (
    FIELD_SIZES,
    M_SELECTIONS,
    RecipeCatalogue,
    exploration_catalogue,
    exploration_recipes,
    head_family_catalogue,
    odd_odd_catalogue,
    order_class_catalogue,
    post_polynomial_catalogue,
    post_polynomial_recipes,
    pre_power_study_catalogue,
    pre_power_study_recipes,
    sample_field,
    sampler_comparison_catalogue,
    symmetric_pre_catalogue,
    xor_valuation_catalogue,
)
from .operations import steps
from .order_classes import realize_order_polynomial
from .pager import recipe_gallery
from .plotting import colorize
from .previews import PreviewPanel, indexed_preview, preview_grid
from .research import family_pre_modulus, minimum_post_modulus, uniform_xor
from .specs import ADDITIONAL_SAMPLINGS, SAMPLINGS

__all__ = [
    "ADDITIONAL_SAMPLINGS",
    "FIELD_SIZES",
    "M_SELECTIONS",
    "SAMPLINGS",
    "BytesIO",
    "Path",
    "PreviewPanel",
    "RecipeCatalogue",
    "Result",
    "Sweep",
    "clear_cache",
    "colorize",
    "deepcopy",
    "display",
    "dsl",
    "duplicates",
    "evaluate",
    "exploration_catalogue",
    "exploration_recipes",
    "export",
    "family_pre_modulus",
    "gallery",
    "grid",
    "head_family_catalogue",
    "indexed_preview",
    "load_presets",
    "lru_cache",
    "minimum_post_modulus",
    "np",
    "odd_odd_catalogue",
    "order_class_catalogue",
    "paired",
    "periods",
    "plt",
    "post_polynomial_catalogue",
    "post_polynomial_recipes",
    "pre_power_study_catalogue",
    "pre_power_study_recipes",
    "preview_grid",
    "realize_order_polynomial",
    "recipe_gallery",
    "sample_field",
    "sampler_comparison_catalogue",
    "sampling_gallery",
    "signature",
    "stages",
    "steps",
    "summary",
    "symmetric_pre_catalogue",
    "symmetries",
    "uniform_xor",
    "widgets",
    "xor_valuation_catalogue",
]


def load_presets():
    """Read a fresh copy of the shared example presets."""
    path = Path(__file__).resolve().parents[1] / "presets" / "examples.jsonc"
    return json5.loads(path.read_text(encoding="utf-8"))


_shell = get_ipython()
if _shell is not None:
    _shell.extension_manager.load_extension("autoreload")
    # Newly added helpers must share the live module namespace.
    _shell.run_line_magic("autoreload", "2 --full")
    _shell.run_line_magic("matplotlib", "inline")

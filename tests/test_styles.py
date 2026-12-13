"""Structural and legibility tests for the bundled style sheets.

These lock in the invariants the styles are built on:

* every sheet declares the same parameters in the same order;
* every sheet is accepted by matplotlib without warnings;
* ``komorebi_mpl.text_box()`` draws a text box like the legend;
* nothing is drawn in a colour that vanishes into its own background,
  including shapes given no colour (``axvspan``, ``add_patch``).
"""

import glob
import os
import warnings

import matplotlib
import pytest

matplotlib.use("Agg")

import matplotlib as mpl  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

import komorebi_mpl  # noqa: E402

STYLES_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "src",
    "komorebi_mpl",
    "styles",
)
SHEETS = sorted(glob.glob(os.path.join(STYLES_DIR, "*.mplstyle")))
STYLE_NAMES = [os.path.basename(p)[: -len(".mplstyle")] for p in SHEETS]

# The style all others are compared against; any sheet may play this role,
# since they are required to be identical in structure.
REFERENCE = "komorebi"

# Minimum perceived-luminance separation for something to count as visible.
MIN_CONTRAST = 0.10


def _declared_keys(path):
    """RcParam names in a sheet, in file order, comments stripped."""
    keys = []
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.split("#")[0].strip()
            if line and ":" in line:
                keys.append(line.split(":")[0].strip())
    return keys


def _luminance(color):
    r, g, b = mpl.colors.to_rgb(color)
    return 0.299 * r + 0.587 * g + 0.114 * b


def _contrast(a, b):
    return abs(_luminance(a) - _luminance(b))


def _reset():
    """Matplotlib's defaults, and the layout engine detached again."""
    komorebi_mpl.apply("default")
    plt.close("all")


@pytest.fixture(params=STYLE_NAMES)
def style(request):
    """Apply one style, then restore matplotlib's defaults afterwards."""
    komorebi_mpl.apply(request.param)
    yield request.param
    _reset()


def test_sheets_exist():
    assert SHEETS, f"no style sheets found in {STYLES_DIR}"
    assert REFERENCE in STYLE_NAMES


def test_every_sheet_is_registered():
    for name in STYLE_NAMES:
        assert name in plt.style.available, f"{name} not registered on import"


@pytest.mark.parametrize("name", STYLE_NAMES)
def test_same_keys_in_same_order(name):
    """The whole point of the template: no sheet may drift from the others."""
    reference = _declared_keys(os.path.join(STYLES_DIR, f"{REFERENCE}.mplstyle"))
    keys = _declared_keys(os.path.join(STYLES_DIR, f"{name}.mplstyle"))

    missing = set(reference) - set(keys)
    extra = set(keys) - set(reference)
    assert not missing, f"{name} is missing {sorted(missing)}"
    assert not extra, f"{name} declares extra {sorted(extra)}"
    assert keys == reference, f"{name} declares the same keys in a different order"


@pytest.mark.parametrize("name", STYLE_NAMES)
def test_no_duplicate_keys(name):
    keys = _declared_keys(os.path.join(STYLES_DIR, f"{name}.mplstyle"))
    duplicates = {k for k in keys if keys.count(k) > 1}
    assert not duplicates, f"{name} declares {sorted(duplicates)} more than once"


@pytest.mark.parametrize("name", STYLE_NAMES)
def test_applies_without_warnings(name):
    """A bad key or value makes matplotlib warn rather than raise."""
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        komorebi_mpl.apply(name)
    _reset()


def test_text_box_matches_legend(style):
    """bbox=text_box() draws a text box exactly like the legend frame."""
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1], label="a")
    legend = ax.legend()
    text = ax.text(0.5, 0.5, "x", bbox=komorebi_mpl.text_box())
    fig.canvas.draw()

    box, frame = text.get_bbox_patch(), legend.get_frame()
    to_hex = mpl.colors.to_hex
    for get in ("get_facecolor", "get_edgecolor"):
        assert to_hex(getattr(box, get)(), keep_alpha=True) == to_hex(
            getattr(frame, get)(), keep_alpha=True
        ), f"{style}: text box {get} differs from the legend's"


def test_text_box_accepts_overrides():
    box = komorebi_mpl.text_box("square,pad=0.2", facecolor="red")
    assert box["boxstyle"] == "square,pad=0.2"
    assert box["facecolor"] == "red"


def test_text_is_readable_on_a_text_box(style):
    assert (
        _contrast(mpl.rcParams["text.color"], mpl.rcParams["legend.facecolor"])
        > MIN_CONTRAST
    ), f"{style}: text.color is illegible on legend.facecolor"


def test_uncoloured_patches_are_visible(style):
    """Shapes given no colour (axvspan, add_patch) must stay visible.

    The sheets once set patch.facecolor to the legend colour, which made these
    shapes invisible (white on white in sci_print).
    """
    fig, ax = plt.subplots()
    span = ax.axvspan(0.2, 0.4)
    rect = ax.add_patch(mpl.patches.Rectangle((0.5, 0.5), 0.2, 0.2))
    background = ax.get_facecolor()
    for patch in (span, rect):
        assert _contrast(patch.get_facecolor(), background) > MIN_CONTRAST, style


def test_annotation_arrows_are_visible(style):
    fig, ax = plt.subplots()
    note = ax.annotate("x", (0.5, 0.5), (0.1, 0.1), arrowprops=dict(arrowstyle="->"))
    fig.canvas.draw()
    arrow = note.arrow_patch.get_edgecolor()
    assert _contrast(arrow, ax.get_facecolor()) > MIN_CONTRAST, style


def test_boxplot_artists_are_visible(style):
    """Matplotlib defaults these to literal black, invisible on dark styles."""
    background = mpl.rcParams["axes.facecolor"]
    for key in (
        "boxplot.boxprops.color",
        "boxplot.whiskerprops.color",
        "boxplot.capprops.color",
        "boxplot.flierprops.color",
        "boxplot.flierprops.markeredgecolor",
    ):
        assert (
            _contrast(mpl.rcParams[key], background) > MIN_CONTRAST
        ), f"{style}: {key} disappears into axes.facecolor"


def test_style_path_round_trip(style):
    path = komorebi_mpl.style_path(style)
    assert os.path.isfile(path)
    assert os.path.basename(path) == f"{style}.mplstyle"


def test_style_path_rejects_unknown_names():
    with pytest.raises(FileNotFoundError):
        komorebi_mpl.style_path("no_such_style")


def test_use_locks_out_package_defaults():
    """An explicit user choice must survive a package applying its default."""
    komorebi_mpl.unlock()
    try:
        komorebi_mpl.use("night_wave")
        komorebi_mpl.apply_default("sci_pub")
        assert mpl.colors.to_hex(mpl.rcParams["axes.facecolor"]) == "#221d2f"
    finally:
        komorebi_mpl.unlock()
        _reset()


def test_apply_default_works_when_unlocked():
    komorebi_mpl.unlock()
    try:
        komorebi_mpl.apply_default("night_wave")
        assert mpl.colors.to_hex(mpl.rcParams["axes.facecolor"]) == "#221d2f"
    finally:
        komorebi_mpl.unlock()
        _reset()


def test_apply_default_can_leave_the_layout_engine_off():
    from komorebi_mpl.layout import KomorebiLayout

    komorebi_mpl.unlock()
    try:
        komorebi_mpl.apply_default("dapkel", layout=False)
        assert plt.figure().get_layout_engine() is None
        komorebi_mpl.apply_default("dapkel")
        assert isinstance(plt.figure().get_layout_engine(), KomorebiLayout)
    finally:
        komorebi_mpl.unlock()
        _reset()


def test_reset_replaces_and_no_reset_layers():
    """reset=True starts from matplotlib's defaults; reset=False keeps the rest.

    axes.xmargin is not declared by any sheet, so only the reset touches it.
    """
    try:
        mpl.rcParams["axes.xmargin"] = 0.3
        komorebi_mpl.apply("sci_pub", reset=False)
        assert mpl.rcParams["axes.xmargin"] == 0.3
        komorebi_mpl.apply("sci_pub")
        assert mpl.rcParams["axes.xmargin"] == mpl.rcParamsDefault["axes.xmargin"]
    finally:
        _reset()


def test_styles_survive_reload_library():
    """plt.style.reload_library() drops injected styles; apply() re-adds them."""
    try:
        plt.style.reload_library()
        komorebi_mpl.apply("sci_pure")
        assert "sci_pure" in plt.style.available
        assert mpl.colors.to_hex(mpl.rcParams["legend.facecolor"]) == "#e1e1e1"
    finally:
        _reset()


def test_documented_frame_margins():
    """The README quotes these margins; every sheet must keep them."""
    for name in STYLE_NAMES:
        params = komorebi_mpl._stylesheets[name]
        margins = [params[f"figure.subplot.{k}"] for k in ("left", "right", "bottom", "top")]
        assert margins == [0.176, 0.963, 0.205, 0.972], name


def test_sci_print_series_differ_beyond_lines():
    """Scatter/bar/hist take only the colour: the first four must differ.

    For lines, linestyle alone and marker alone must each be unique.
    """
    cycle = komorebi_mpl._stylesheets["sci_print"]["axes.prop_cycle"].by_key()
    assert len({mpl.colors.to_hex(c) for c in cycle["color"][:4]}) == 4
    linestyles = [str(ls) for ls in cycle["linestyle"]]
    assert len(set(linestyles)) == len(linestyles)
    assert len(set(cycle["marker"])) == len(cycle["marker"])
    try:
        komorebi_mpl.apply("sci_print")
        fig, ax = plt.subplots()
        faces = {
            mpl.colors.to_hex(ax.scatter([0], [k]).get_facecolor()[0]) for k in range(4)
        }
        assert len(faces) == 4
    finally:
        _reset()

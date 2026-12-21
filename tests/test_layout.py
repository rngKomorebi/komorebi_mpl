"""Tests for the komorebi layout engine.

The promise under test: with ``kmpl.use(style)``, plain ``plt.figure()`` ...
``plt.savefig()`` gives the same plot frame in every style, colorbars and twin
axes end where a plain frame ends, and x10^n moves into the axis label.
"""

import io
import warnings

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pytest  # noqa: E402
from matplotlib.colors import LogNorm  # noqa: E402
from matplotlib.ticker import EngFormatter  # noqa: E402

import komorebi_mpl as kmpl  # noqa: E402
from komorebi_mpl import layout as klayout  # noqa: E402
from komorebi_mpl.layout import KomorebiLayout  # noqa: E402

# The README promises ~8 pt between the corner tick labels; measured 8.6 pt
MIN_CORNER_GAP_PT = 7.5

STYLES = sorted(s for s in plt.style.available if s in kmpl._stylesheets)


@pytest.fixture(autouse=True)
def _restore():
    yield
    kmpl.use("default")
    kmpl.unlock()


def _draw(fig):
    fig.canvas.draw()
    return fig.canvas.get_renderer()


def _frame_in(ax):
    """Frame position in canvas inches: x0, y0, x1, y1."""
    fig = ax.figure
    w, h = fig.get_size_inches()
    p = ax.get_position()
    return np.array([p.x0 * w, p.y0 * h, p.x1 * w, p.y1 * h])


def _plain_frame(style):
    kmpl.use(style)
    plt.figure()
    plt.plot([0, 1], [0, 1])
    plt.xlabel("x (-)")
    plt.ylabel("y (-)")
    fig = plt.gcf()
    _draw(fig)
    return _frame_in(fig.axes[0])


def test_use_attaches_engine():
    kmpl.use("sci_pub")
    assert isinstance(plt.figure().get_layout_engine(), KomorebiLayout)


def test_layout_false_and_default_detach():
    kmpl.use("sci_pub", layout=False)
    assert plt.figure().get_layout_engine() is None
    kmpl.use("default")
    assert plt.figure().get_layout_engine() is None


def test_explicit_layout_wins():
    kmpl.use("sci_pub")
    fig = plt.figure(layout="constrained")
    assert not isinstance(fig.get_layout_engine(), KomorebiLayout)


@pytest.mark.parametrize(
    "kwargs", [{"layout": "none"}, {"constrained_layout": False}, {"tight_layout": False}]
)
def test_explicit_no_layout_wins(kwargs):
    kmpl.use("sci_pub")
    assert not isinstance(plt.figure(**kwargs).get_layout_engine(), KomorebiLayout)


def test_use_closes_open_figures():
    fig = plt.figure()
    kmpl.use("sci_pub")
    assert not plt.fignum_exists(fig.number)


def test_plain_frame_identical_in_every_style():
    frames = {s: _plain_frame(s) for s in STYLES}
    reference = frames[STYLES[0]]
    for style, frame in frames.items():
        np.testing.assert_allclose(frame, reference, atol=1e-6, err_msg=style)


def _ink(fig, text, color):
    """Pixel coordinates of one text's ink, with every other text hidden."""
    for t in fig.findobj(matplotlib.text.Text):
        t.set_alpha(0)
    text.set_alpha(1)
    text.set_color(color)
    fig.canvas.draw()
    rgb = np.asarray(fig.canvas.buffer_rgba())[..., :3].astype(int)
    target = np.array(matplotlib.colors.to_rgb(color)) * 255
    ys, xs = np.nonzero(np.abs(rgb - target).sum(-1) < 200)
    return np.c_[xs, ys].astype(np.float32)


def _corner_gap_pt(style, xlim, ylim, xscale="linear", xticks=None):
    """Closest distance (pt) between the ink of the first x and y tick labels."""
    kmpl.use(style)
    fig, ax = plt.subplots(dpi=100)
    ax.set_xscale(xscale)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    if xticks is not None:
        ax.set_xticks(xticks)
    ax.set_xlabel("x (-)")
    ax.set_ylabel("y (-)")
    fig.set_facecolor("white")
    ax.set_facecolor("white")
    ax.grid(False)
    for spine in ax.spines.values():
        spine.set_visible(False)
    # hide the ticks without changing their length: outward ticks are part
    # of the label distance
    ax.tick_params(which="both", color="white")
    _draw(fig)
    x0 = next(
        t
        for t in ax.xaxis.get_ticklabels()
        if t.get_text() and t.get_position()[0] >= xlim[0]
    )
    y0 = next(
        t
        for t in ax.yaxis.get_ticklabels()
        if t.get_text() and t.get_position()[1] >= ylim[0]
    )
    a, b = _ink(fig, x0, "red"), _ink(fig, y0, "blue")
    closest = min(
        np.sqrt(((chunk[:, None, :] - b[None, :, :]) ** 2).sum(-1)).min()
        for chunk in np.array_split(a, max(1, len(a) // 500))
    )
    return closest * 72 / fig.dpi


@pytest.mark.parametrize("style", STYLES)
def test_corner_tick_labels_do_not_touch(style):
    """The lowest y label (0.0) clears the first x label (15.5) by a few pt.

    Text boxes include empty space above and below the digits, so the check
    measures the ink. 15.5 is the tightest case: its "1" sits under "0.0".
    """
    gap = _corner_gap_pt(style, (15.5, 45.5), (0, 3), xticks=np.arange(15.5, 46, 5))
    assert gap > MIN_CORNER_GAP_PT


def test_corner_clears_a_log_x_axis():
    gap = _corner_gap_pt("sci_pub", (1, 1e4), (0, 3), xscale="log")
    assert gap > MIN_CORNER_GAP_PT


@pytest.mark.parametrize("style", STYLES)
def test_colorbar_group_ends_at_plain_frame(style):
    plain = _plain_frame(style)
    kmpl.use(style)
    rng = np.random.default_rng(0)
    plt.figure()
    plt.hist2d(rng.normal(size=5000), rng.normal(size=5000), bins=30, norm=LogNorm())
    plt.xlabel("x (-)")
    plt.ylabel("y (-)")
    plt.colorbar(label="Counts (-)")
    fig = plt.gcf()
    r = _draw(fig)
    main, cax = fig.axes
    frame = _frame_in(main)
    np.testing.assert_allclose(frame[[0, 1, 3]], plain[[0, 1, 3]], atol=1e-6)
    group_x1 = cax.get_tightbbox(r).x1 / fig.dpi
    assert group_x1 == pytest.approx(plain[2], abs=0.01)
    # colorbar spans the full frame height
    c = _frame_in(cax)
    assert c[1] == pytest.approx(frame[1]) and c[3] == pytest.approx(frame[3])
    # and sits 0.21 label-heights right of the frame (the designed gap, written
    # out rather than read from the module so a changed constant fails here)
    em_in = main.yaxis.label.get_size() / 72
    assert c[0] - frame[2] == pytest.approx(0.21 * em_in, abs=1e-3)


def test_twin_group_ends_at_plain_frame():
    plain = _plain_frame("sci_pub")
    kmpl.use("sci_pub")
    plt.figure()
    plt.plot([0, 1], [0, 2])
    plt.ylabel("Left (kHz)")
    ax2 = plt.twinx()
    ax2.plot([0, 1], [0, 500])
    ax2.set_ylabel("Right (kHz)")
    fig = plt.gcf()
    r = _draw(fig)
    assert ax2.get_tightbbox(r).x1 / fig.dpi == pytest.approx(plain[2], abs=0.01)
    np.testing.assert_allclose(_frame_in(fig.axes[0])[[0, 1, 3]], plain[[0, 1, 3]])


def test_twiny_group_ends_at_plain_frame_top():
    plain = _plain_frame("sci_pub")
    kmpl.use("sci_pub")
    plt.figure()
    plt.plot([0, 1], [0, 2])
    plt.xlabel("Bottom (s)")
    plt.ylabel("y (-)")
    ax2 = plt.twiny()
    ax2.set_xlabel("Top (Hz)")
    fig = plt.gcf()
    r = _draw(fig)
    assert ax2.get_tightbbox(r).y1 / fig.dpi == pytest.approx(plain[3], abs=0.01)
    np.testing.assert_allclose(_frame_in(fig.axes[0])[[0, 1, 2]], plain[[0, 1, 2]])


def test_horizontal_colorbar_gets_constrained_layout():
    """Only right-hand colorbars are placed by the fixed frame."""
    kmpl.use("sci_pub")
    plt.figure()
    plt.imshow(np.arange(12.0).reshape(3, 4))
    plt.xlabel("x (-)")
    plt.colorbar(orientation="horizontal", label="z (-)")
    fig = plt.gcf()
    r = _draw(fig)
    main, cax = fig.axes
    assert cax.get_tightbbox(r).y1 <= main.get_tightbbox(r).y0 + 1  # below, apart
    assert cax.get_tightbbox(r).y0 >= 0


def test_hand_placed_inset_keeps_the_fixed_frame():
    plain = _plain_frame("sci_pub")
    kmpl.use("sci_pub")
    fig = plt.figure()
    ax = fig.add_subplot()
    ax.plot([0, 1], [0, 1])
    ax.set_xlabel("x (-)")
    ax.set_ylabel("y (-)")
    inset = fig.add_axes([0.3, 0.6, 0.2, 0.2])
    _draw(fig)
    np.testing.assert_allclose(_frame_in(ax), plain, atol=1e-6)
    assert inset.get_position().bounds == pytest.approx((0.3, 0.6, 0.2, 0.2))


def test_one_axes_on_a_taller_grid_is_not_a_single_plot():
    kmpl.use("sci_pub")
    fig = plt.figure()
    fig.add_subplot(2, 1, 1)
    assert klayout._single_plot(fig) is None


def test_too_small_canvas_warns_and_keeps_a_frame():
    kmpl.use("sci_pub")
    fig, ax = plt.subplots(figsize=(4, 3))
    ax.imshow(np.arange(12.0).reshape(3, 4))
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    fig.colorbar(ax.images[0], label="I (a.u.)")
    with pytest.warns(UserWarning, match="too small"):
        _draw(fig)
    _, _, w, h = ax.get_position().bounds
    assert w > 0 and h > 0


def test_tight_layout_is_skipped_not_a_crash():
    """Plain matplotlib raises on tight_layout() once a colorbar exists."""
    kmpl.use("sci_pub")
    fig, ax = plt.subplots()
    fig.colorbar(ax.imshow(np.arange(4.0).reshape(2, 2)))
    with pytest.warns(UserWarning, match="tight_layout"):
        fig.tight_layout()
    assert isinstance(fig.get_layout_engine(), KomorebiLayout)
    kmpl.use("sci_pub", layout=False)
    fig, ax = plt.subplots()
    with warnings.catch_warnings():
        # by message: some pyparsing deprecations subclass UserWarning too
        warnings.filterwarnings("error", message=".*(komorebi|layout has changed)")
        fig.tight_layout()  # untouched outside the engine


@pytest.mark.parametrize(
    ("label", "data", "expected"),
    [
        ("Counts (-)", [0, 2500], "Counts ($\\times 10^{3}$)"),
        (r"$\Delta$t (ps)", [-6500, -4500], r"$\Delta$t ($\times 10^{3}$ ps)"),
        ("Probability (-)", [1e-5, 4e-4], "Probability ($\\times 10^{-4}$)"),
        ("Signal", [0, 2e4], "Signal ($\\times 10^{4}$)"),
        ("Rate (kHz)", [0, 100], "Rate (kHz)"),
    ],
)
def test_order_moves_into_label(label, data, expected):
    kmpl.use("sci_pub")
    plt.figure()
    plt.plot([0, 1], data)
    plt.ylabel(label)
    ax = plt.gca()
    _draw(ax.figure)
    assert ax.yaxis.label.get_text() == expected
    offset = ax.yaxis.get_offset_text()
    assert not (offset.get_visible() and offset.get_text())


def test_eng_formatter_keeps_its_prefix_alone():
    """EngFormatter ticks already read "2 kHz": no x10^3 in the label too."""
    kmpl.use("sci_pub")
    plt.figure()
    plt.plot([0, 1], [0, 10000])
    plt.ylabel("Frequency")
    ax = plt.gca()
    ax.yaxis.set_major_formatter(EngFormatter(unit="Hz"))
    _draw(ax.figure)
    assert ax.yaxis.label.get_text() == "Frequency"
    assert any("kHz" in t.get_text() for t in ax.yaxis.get_ticklabels())


def test_offset_stays_visible_and_label_untouched():
    """An additive offset cannot become a factor: leave matplotlib's display."""
    kmpl.use("sci_pub")
    plt.figure()
    plt.plot([0, 1, 2], 1e9 + np.array([1e3, 2e3, 3e3]))
    plt.ylabel("E (eV)")
    ax = plt.gca()
    ax.ticklabel_format(axis="y", useOffset=True)
    _draw(ax.figure)
    assert ax.yaxis.label.get_text() == "E (eV)"
    offset = ax.yaxis.get_offset_text()
    assert offset.get_visible() and "10^{9}" in offset.get_text()


def test_hidden_offset_text_comes_back():
    kmpl.use("sci_pub")
    plt.figure()
    (line,) = plt.plot([0, 1], [0, 2500])
    plt.ylabel("Counts (-)")
    ax = plt.gca()
    _draw(ax.figure)
    assert not ax.yaxis.get_offset_text().get_visible()
    line.set_ydata([0, 2])
    ax.relim()
    ax.autoscale_view()
    _draw(ax.figure)
    assert ax.yaxis.get_offset_text().get_visible()


def test_label_rewrite_is_idempotent_and_follows_data():
    kmpl.use("sci_pub")
    plt.figure()
    (line,) = plt.plot([0, 1], [0, 2500])
    plt.ylabel("Counts (-)")
    ax = plt.gca()
    for _ in range(3):
        _draw(ax.figure)
    assert ax.yaxis.label.get_text() == "Counts ($\\times 10^{3}$)"
    line.set_ydata([0, 50])
    ax.relim()
    ax.autoscale_view()
    _draw(ax.figure)
    assert ax.yaxis.label.get_text() == "Counts (-)"
    ax.set_ylabel("Events (-)")  # a new label from the user is respected
    line.set_ydata([0, 5000])
    ax.relim()
    ax.autoscale_view()
    _draw(ax.figure)
    assert ax.yaxis.label.get_text() == "Events ($\\times 10^{3}$)"


def test_grid_of_subplots_gets_constrained_layout():
    """Grids are placed by constrained layout: labels on canvas, no overlap."""
    kmpl.use("sci_pub")
    fig, (ax1, ax2) = plt.subplots(1, 2)
    for ax in (ax1, ax2):
        ax.plot([0, 1], [0, 2500])
        ax.set_xlabel("x (-)")
        ax.set_ylabel("Counts (-)")
    r = _draw(fig)
    assert ax1.yaxis.label.get_text() == "Counts ($\\times 10^{3}$)"
    boxes = [ax.get_tightbbox(r) for ax in (ax1, ax2)]
    assert min(b.x0 for b in boxes) >= 0
    assert max(b.x1 for b in boxes) <= fig.bbox.width
    assert boxes[0].x1 <= boxes[1].x0  # panels do not overlap


def test_grid_keeps_constrained_layout_after_an_rc_change():
    """Changing rcParams later must not look like hand-set margins."""

    def grid_positions(change_rc):
        kmpl.use("sci_pub")
        fig, axes = plt.subplots(1, 2)
        for ax in axes:
            ax.plot([0, 1], [0, 1])
        if change_rc:
            plt.rcParams["figure.subplot.left"] = 0.3
        _draw(fig)
        return [a.get_position().bounds for a in axes]

    np.testing.assert_allclose(grid_positions(True), grid_positions(False))


def test_grid_with_user_margins_is_left_alone():
    kmpl.use("sci_pub")
    fig, axes = plt.subplots(2, 2)
    fig.subplots_adjust(left=0.2, wspace=0.5)
    before = [a.get_position().bounds for a in axes.flat]
    _draw(fig)
    assert [a.get_position().bounds for a in axes.flat] == before


def test_savefig_keeps_canvas_size():
    kmpl.use("sci_pub")
    plt.figure()
    plt.plot([0, 1], [0, 1])
    plt.colorbar(plt.cm.ScalarMappable(), ax=plt.gca(), label="z (-)")
    buf = io.BytesIO()
    plt.savefig(buf, format="png", dpi=50)
    buf.seek(0)
    w, h = plt.imread(buf).shape[1::-1]
    assert (w, h) == (800, 500)


def test_title_and_suptitle_stay_clear():
    """A title pushes the frame down instead of leaving the canvas."""
    kmpl.use("sci_pub")
    plt.figure()
    plt.plot([0, 1], [0, 1])
    plt.title("Axes title")
    plt.suptitle("Figure title")
    fig = plt.gcf()
    r = _draw(fig)
    title_top = fig.axes[0].get_tightbbox(r).y1
    suptitle_bottom = fig._suptitle.get_window_extent(r).y0
    assert title_top < suptitle_bottom
    assert fig._suptitle.get_window_extent(r).y1 <= fig.bbox.height


@pytest.mark.parametrize("style", STYLES)
def test_title_ink_is_not_clipped(style):
    """A title's glyphs keep a margin from the top edge, not just its box.

    The text box comes from font metrics; with no margin the box ended flush
    with the canvas and the antialiased tops of the tallest glyphs were cut.
    """
    kmpl.use(style)
    fig, ax = plt.subplots(dpi=100)
    ax.plot([0, 1], [0, 1])
    title = ax.set_title("Title — bdfhklt")
    ink = _ink(fig, title, "#ff00ff")
    assert len(ink), style
    assert ink[:, 1].min() >= 2, f"{style}: title ink reaches the top edge"


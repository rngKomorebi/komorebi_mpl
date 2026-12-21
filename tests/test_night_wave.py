"""Tests for the night_wave glow and gradient helpers.

The helpers decorate artists that are already on the axes. They must keep
the colours they decorate, leave the property cycle and later autoscaling
alone, and survive the data real plots contain (NaN, empty, reversed x).
"""

import warnings

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pytest  # noqa: E402
from matplotlib.colors import to_hex  # noqa: E402
from matplotlib.image import AxesImage  # noqa: E402

import komorebi_mpl as kmpl  # noqa: E402
from komorebi_mpl.functions import night_wave_func as nwf  # noqa: E402


@pytest.fixture(autouse=True)
def _night_wave():
    kmpl.use("night_wave", effects=False)  # the helpers by hand, not the automatic effects
    yield
    kmpl.use("default")
    kmpl.unlock()


def _cycle(i):
    return to_hex(plt.rcParams["axes.prop_cycle"].by_key()["color"][i])


def _images(ax):
    return [a for a in ax.get_children() if isinstance(a, AxesImage)]


def test_scatter_glow_keeps_the_dot_colour_and_the_cycle():
    fig, ax = plt.subplots()
    dots = ax.scatter([1, 2, 3], [1, 2, 3])
    n_before = len(ax.collections)
    nwf.make_scatter_glow(ax)
    glow = ax.collections[n_before:]
    assert len(glow) == 20
    original = to_hex(dots.get_facecolor()[0])
    assert {to_hex(g.get_facecolor()[0]) for g in glow} == {original}
    assert to_hex(ax.scatter([0], [0]).get_facecolor()[0]) == _cycle(1)


def test_scatter_glow_follows_cmap_norm_and_marker():
    fig, ax = plt.subplots()
    dots = ax.scatter(
        [1, 2], [1, 2], c=[3, 7], cmap="coolwarm", vmin=0, vmax=10, marker="s"
    )
    nwf.make_scatter_glow(ax, n_glow_lines=3)
    glow = ax.collections[-1]
    fig.canvas.draw()
    np.testing.assert_allclose(glow.get_facecolor()[:, :3], dots.get_facecolor()[:, :3])
    np.testing.assert_allclose(
        glow.get_paths()[0].vertices, dots.get_paths()[0].vertices
    )


def test_scatter_glow_picks_the_scatter_not_another_collection():
    fig, ax = plt.subplots()
    dots = ax.scatter([1, 2], [1, 2])
    ax.fill_between([0, 1], [0, 1])  # a later, non-scatter collection
    nwf.make_scatter_glow(ax, n_glow_lines=2)
    assert to_hex(ax.collections[-1].get_facecolor()[0]) == to_hex(
        dots.get_facecolor()[0]
    )
    with pytest.raises(ValueError, match="no scatter"):
        nwf.make_scatter_glow(plt.subplots()[1])


def test_lines_glow_keeps_the_cycle_and_does_not_glow_twice():
    fig, ax = plt.subplots()
    ax.plot([0, 1])
    ax.plot([1, 0])
    nwf.make_lines_glow(ax)
    assert len(ax.get_lines()) == 2 + 2 * 20
    nwf.make_lines_glow(ax)
    assert len(ax.get_lines()) == 2 + 4 * 20
    (third,) = ax.plot([0.5, 0.5])
    assert to_hex(third.get_color()) == _cycle(2)


def test_lines_glow_on_axvline_keeps_the_limits():
    fig, ax = plt.subplots()
    ax.plot([0, 1], [1000, 2000])
    ax.axvline(0.5)
    ylim = ax.get_ylim()
    nwf.make_lines_glow(ax)
    assert ax.get_ylim() == pytest.approx(ylim)


def test_gradient_fill_survives_nan_empty_and_caps():
    fig, ax = plt.subplots()
    ax.plot([0, 1, 2, 3], [0, np.nan, 2, 1])
    ax.plot([], [], label="legend proxy")
    ax.errorbar([0, 1], [1, 2], yerr=0.3)
    with warnings.catch_warnings():
        # matplotlib's warnings (limits, NaN) and numpy's (divide by zero);
        # unrelated library deprecations stay warnings
        warnings.simplefilter("error", UserWarning)
        warnings.simplefilter("error", RuntimeWarning)
        nwf.add_gradient_fill(ax)
        nwf.add_gradient_fill(ax, gradient_start="min")  # replaces, not stacks
    # one fill for the NaN line, one for the errorbar's data line; none for
    # the empty line or the cap markers
    assert len(_images(ax)) == 2


def test_gradient_fill_on_a_flat_line():
    fig, ax = plt.subplots()
    ax.plot([0, 1], [2, 2])
    with warnings.catch_warnings():
        # matplotlib's warnings (limits, NaN) and numpy's (divide by zero);
        # unrelated library deprecations stay warnings
        warnings.simplefilter("error", UserWarning)
        warnings.simplefilter("error", RuntimeWarning)
        nwf.add_gradient_fill(ax, gradient_start="min")


def test_gradient_fill_reversed_x_fills_like_sorted_x():
    def render(x, y):
        fig, ax = plt.subplots(figsize=(4, 2.5), dpi=40, layout="none")
        ax.plot(x, y)
        ax.set_xlim(-0.5, 10.5)
        ax.set_ylim(-1.5, 1.5)
        nwf.add_gradient_fill(ax)
        fig.canvas.draw()
        return np.asarray(fig.canvas.buffer_rgba()).astype(int)

    x = np.linspace(0, 10, 50)
    forward, backward = render(x, np.sin(x)), render(x[::-1], np.sin(x)[::-1])
    assert np.abs(forward - backward).sum(-1).astype(bool).mean() < 0.01


def test_gradient_fill_accepts_ints_and_lists():
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1])
    nwf.add_gradient_fill(ax, alpha_gradientglow=1)
    nwf.add_gradient_fill(ax, alpha_gradientglow=[0, 1])
    with pytest.raises(ValueError):
        nwf.add_gradient_fill(ax, alpha_gradientglow="high")


def test_helpers_leave_autoscale_on():
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1])
    nwf.add_gradient_fill(ax)
    ax.plot([0, 10], [0, 10])
    assert ax.get_xlim()[1] >= 10

    fig, ax = plt.subplots()
    nwf.add_bar_gradient(ax.bar([0, 1], [1, 2]), ax=ax)
    ax.plot([0, 10], [0, 10])
    assert ax.get_xlim()[1] >= 10
    assert ax.get_ylim()[0] == pytest.approx(0)  # bars still sit on the axis


def test_bar_gradient_ignores_image_origin():
    """The tip is opaque and the base transparent, whatever image.origin says."""
    plt.rcParams["image.origin"] = "lower"
    fig, ax = plt.subplots()
    nwf.add_bar_gradient(ax.bar([0], [1]), ax=ax)
    (im,) = _images(ax)
    rgba = im.to_rgba(im.get_array())
    assert im.origin == "upper"  # so row 0 is drawn at the top: the bar's tip
    assert rgba[0, 0, 3] > rgba[-1, 0, 3]


def test_hist_gradient_takes_several_datasets_and_rejects_steps():
    fig, ax = plt.subplots()
    _, _, containers = ax.hist([np.arange(10), np.arange(5)], bins=3)
    nwf.add_hist_gradient(containers, ax=ax)
    assert len(_images(ax)) == 6
    _, _, steps = ax.hist(np.arange(10), histtype="step")
    with pytest.raises(TypeError, match="step"):
        nwf.add_hist_gradient(steps, ax=ax)


def test_fancy_plot_applies_to_every_axes():
    def two_panels(show_fig=True):
        fig, axes = plt.subplots(1, 2)
        for ax in axes:
            ax.plot([0, 1], [0, 1])
        return fig

    fig = nwf.fancy_plot(two_panels)
    for ax in fig.axes:
        assert len(ax.get_lines()) == 1 + 20
        assert len(_images(ax)) == 1

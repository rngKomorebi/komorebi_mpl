"""Tests for the automatic glow and gradient of the neon styles.

night_wave, cyberpunk and neon_glow decorate every figure just before it is drawn. The
decoration must happen once, keep the axis limits autoscaling gives, leave
hand-made effects alone, and stay off for the other styles unless asked for.
"""

import inspect

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pytest  # noqa: E402
from matplotlib.image import AxesImage  # noqa: E402

import komorebi_mpl as kmpl  # noqa: E402
from komorebi_mpl.functions import night_wave_func as nwf  # noqa: E402


@pytest.fixture(autouse=True)
def _reset():
    yield
    kmpl.use("default")
    kmpl.unlock()


def _images(ax):
    return [a for a in ax.get_children() if isinstance(a, AxesImage)]


# boxplot(orientation=) arrived in matplotlib 3.10, which deprecates vert=;
# the declared floor, 3.9, only has vert=
_HAS_ORIENTATION = "orientation" in inspect.signature(plt.Axes.boxplot).parameters


def _boxplot_orientation(orientation):
    if _HAS_ORIENTATION:
        return {"orientation": orientation}
    return {"vert": orientation == "vertical"}


def _figure(style, **kwargs):
    kmpl.use(style, **kwargs)
    fig, ax = plt.subplots()
    x = np.linspace(0, 6, 50)
    ax.plot(x, np.sin(x))
    return fig, ax


@pytest.mark.parametrize("style", ["night_wave", "cyberpunk", "neon_glow"])
def test_neon_styles_glow_and_fill_on_draw(style):
    fig, ax = _figure(style)
    assert len(ax.get_lines()) == 1  # nothing happens before the draw
    fig.canvas.draw()
    assert len(ax.get_lines()) == 1 + 20
    assert len(_images(ax)) == 1


@pytest.mark.parametrize("style", ["sci_pub", "komorebi", "midnight"])
def test_other_styles_stay_plain(style):
    fig, ax = _figure(style)
    fig.canvas.draw()
    assert len(ax.get_lines()) == 1
    assert not _images(ax)


def test_effects_can_be_switched_off_and_on():
    fig, ax = _figure("night_wave", effects=False)
    fig.canvas.draw()
    assert len(ax.get_lines()) == 1
    fig, ax = _figure("sci_pub", effects=True)
    fig.canvas.draw()
    assert len(ax.get_lines()) == 21


def test_drawing_again_adds_nothing_and_keeps_the_limits():
    limits = {}
    for effects in (False, True):
        kmpl.use("night_wave", effects=effects)
        fig, ax = plt.subplots()
        ax.plot([0, 1, 3], [2, 5, 1])
        ax.bar([1, 2], [1, 3])
        fig.canvas.draw()
        n = len(ax.get_children())
        fig.canvas.draw()
        assert len(ax.get_children()) == n
        limits[effects] = [*ax.get_xlim(), *ax.get_ylim()]
    assert limits[True] == pytest.approx(limits[False])


def test_hand_made_effects_are_not_doubled():
    fig, ax = _figure("night_wave")
    nwf.add_glow_and_grad_fill(ax)
    n_lines, n_images = len(ax.get_lines()), len(_images(ax))
    fig.canvas.draw()
    assert len(_images(ax)) == n_images
    assert len(ax.get_lines()) == n_lines


def test_marker_only_and_short_lines_get_no_fill():
    fig, ax = _figure("night_wave")
    ax.lines[0].remove()
    ax.plot([0, 1, 2], [1, 2, 1], "o")  # markers only
    ax.plot([0, 1], [0, 1])  # two points
    fig.canvas.draw()
    assert not _images(ax)
    assert len(ax.get_lines()) == 2 + 20  # only the two-point line glows


def test_bars_and_scatter_are_decorated():
    kmpl.use("cyberpunk")
    fig, (ax1, ax2) = plt.subplots(1, 2)
    ax1.bar([1, 2, 3], [3, 1, 2])
    ax2.scatter([0, 1, 2], [1, 0, 1])
    fig.canvas.draw()
    assert len(_images(ax1)) == 3
    assert not ax1.patches
    assert len(ax2.collections) == 1 + 20


def test_savefig_decorates(tmp_path):
    fig, ax = _figure("night_wave")
    fig.savefig(tmp_path / "out.png")
    assert len(ax.get_lines()) == 21


@pytest.mark.parametrize("orientation", ["vertical", "horizontal"])
def test_boxplot_boxes_get_a_gradient_and_keep_the_outline(orientation):
    rng = np.random.default_rng(0)
    data = [rng.normal(k, 1, 100) for k in range(3)]
    limits = {}
    for effects in (False, True):
        kmpl.use("night_wave", effects=effects)
        fig, ax = plt.subplots()
        out = ax.boxplot(
            data, patch_artist=True, **_boxplot_orientation(orientation)
        )
        fig.canvas.draw()
        limits[effects] = [*ax.get_xlim(), *ax.get_ylim()]
    assert len(_images(ax)) == 3
    assert all(box.get_facecolor()[3] == 0 for box in out["boxes"])
    assert all(box.get_edgecolor()[3] > 0 for box in out["boxes"])
    assert limits[True] == pytest.approx(limits[False])


def test_line_boxes_are_left_alone():
    kmpl.use("night_wave")
    fig, ax = plt.subplots()
    ax.boxplot([[1, 2, 3, 4, 5]])  # no patch_artist: the box is a line
    fig.canvas.draw()
    assert not _images(ax)

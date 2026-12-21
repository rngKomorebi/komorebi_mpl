"""Glow and gradient effects for line, scatter, bar, histogram and box plots.

Each helper redraws artists already present on an axes, so call them after
plotting and before saving. Built for the ``night_wave`` style, but they work
on any of the bundled sheets. None of them advances the property cycle, so the
next series you plot keeps its colour, and none of them freezes the axis
limits for later plots.
"""

from numbers import Real

import matplotlib as mpl
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import PathCollection
from matplotlib.lines import Line2D
from matplotlib.markers import MarkerStyle
from matplotlib.patches import Rectangle
from matplotlib.path import Path

# Attribute names that mark the artists these helpers add, so a second call
# neither glows the glow nor stacks a second gradient
_GLOW = "is_glow_line"
_SCATTER_GLOW = "_kmpl_scatter_glow"
_GRADIENT = "_kmpl_gradient"
# Set on a line or scatter that has been given a glow
_GLOWED = "_kmpl_glowed"


def _identity(x):
    """Return ``x`` unchanged - the no-op stand-in for ``np.log``."""
    return x


def _is_glow(artist):
    return getattr(artist, _GLOW, False) or getattr(artist, _SCATTER_GLOW, False)


def _unfreeze(ax, images, autoscale):
    """Let later plots autoscale again after imshow overlays were added.

    ``imshow`` grows the data limits to its extent and pins them with sticky
    edges. The overlays only decorate existing artists, so they give up the
    sticky edges, and autoscaling goes back to what it was before.
    """
    for im in images:
        im.sticky_edges.x[:] = []
        im.sticky_edges.y[:] = []
    ax.set_autoscalex_on(autoscale[0])
    ax.set_autoscaley_on(autoscale[1])


def make_lines_glow(
    ax: plt.Axes | None = None,
    n_glow_lines: int = 20,
    diff_linewidth: float = 1.05,
    alpha_line: float = 0.3,
    lines: Line2D | list[Line2D] = None,
) -> None:
    """
    Add a glow effect to lines in a Matplotlib axes.

    Each line is redrawn multiple times with increasing linewidth and
    low alpha to create a glowing appearance around the line. The glow
    layers copy the line's colour and style, so the property cycle is not
    advanced; calling this twice does not glow the glow.

    Parameters
    ----------
    ax : matplotlib.axes.Axes, optional
        The axes containing the lines to enhance. Defaults to the
        current axes.
    n_glow_lines : int, optional
        Number of additional line layers to draw for the glow effect.
        Default is 20.
    diff_linewidth : float, optional
        Increment added to the linewidth for each successive glow layer.
        Default is 1.05.
    alpha_line : float, optional
        Overall transparency of the glow effect. Divided among the glow
        layers. Default is 0.3.
    lines : matplotlib.lines.Line2D or list of Line2D, optional
        Specific line(s) to apply the glow effect to. Defaults to all
        lines in the axes that are not glow layers themselves.
    """
    if ax is None:
        ax = plt.gca()

    if lines is None:
        lines = [line for line in ax.get_lines() if not _is_glow(line)]
    lines = [lines] if isinstance(lines, Line2D) else list(lines)

    alpha_value = alpha_line / n_glow_lines

    for line in lines:
        # the original data, so unit conversion (dates) runs as for the line
        xdata, ydata = line.get_data(orig=True)
        linewidth = line.get_linewidth()
        for n in range(1, n_glow_lines + 1):
            # A bare Line2D added with add_line takes nothing from the
            # property cycle (ax.plot would), and update_from copies colour,
            # style, drawstyle and the transform, so axvline glows stay put
            glow_line = Line2D(xdata, ydata)
            glow_line.update_from(line)
            glow_line.set_label("_nolegend_")
            glow_line.set_alpha(alpha_value)
            glow_line.set_linewidth(linewidth + (diff_linewidth * n))
            setattr(glow_line, _GLOW, True)
            ax.add_line(glow_line)
        setattr(line, _GLOWED, True)


def _alpha_bounds(alpha_gradientglow):
    """Normalise ``alpha_gradientglow`` to a ``(start, end)`` pair of floats."""
    if isinstance(alpha_gradientglow, Real):
        return 0.0, float(alpha_gradientglow)
    try:
        a, b = alpha_gradientglow
        if isinstance(a, Real) and isinstance(b, Real):
            return float(a), float(b)
    except (TypeError, ValueError):
        pass
    raise ValueError(
        "alpha_gradientglow must be a number or a pair of numbers "
        f"but is {alpha_gradientglow!r}"
    )


def add_gradient_fill(
    ax: plt.Axes | None = None,
    alpha_gradientglow: float | tuple[float, float] = 0.45,
    gradient_start: str = "bottom",
    N_sampling_points: int = 50,
    lines: Line2D | list[Line2D] | None = None,
) -> None:
    """
    Add a gradient fill under or around each line in a plot.

    Glow layers, marker-only lines (e.g. error-bar caps), lines not drawn in
    data coordinates (``axvline``) and lines with fewer than two finite
    points are skipped. Calling it again replaces a line's earlier fill.

    Parameters
    ----------
    ax : matplotlib.axes.Axes, optional
        The Matplotlib axes to draw on. Defaults to the current axes.
    alpha_gradientglow : float or tuple of float
        If a single number, the gradient goes from 0 to this value.
        If a pair (float, float), the gradient goes from
        alpha_gradientglow[0] to alpha_gradientglow[1].
    gradient_start : {'bottom', 'top', 'min', 'max', 'zero'}, optional
        Sets the reference point for the gradient:
            - 'bottom' (default): gradient starts at the bottom of the axes
            - 'top': gradient starts at the top of the axes
            - 'min': gradient starts at the minimum of each curve (fills
            below the curve)
            - 'max': gradient starts at the maximum of each curve (fills
            above the curve)
            - 'zero': gradient fills both above and below the curve
    N_sampling_points : int, optional
        Number of points used to sample the gradient. Higher values
        improve visual quality at the cost of performance.
    lines : matplotlib.lines.Line2D or list of Line2D, optional
        Specific line(s) to fill under. Defaults to every line on the axes.
    """
    choices = ["min", "max", "top", "bottom", "zero"]
    if gradient_start not in choices:
        raise ValueError(f"key must be one of {choices}")
    a, b = _alpha_bounds(alpha_gradientglow)
    if not ax:
        ax = plt.gca()

    # because ax.imshow changes axis limits, save current xy-limits to
    # restore them later:
    xlims, ylims = ax.get_xlim(), ax.get_ylim()
    autoscale = ax.get_autoscalex_on(), ax.get_autoscaley_on()
    images = []

    if lines is None:
        lines = ax.get_lines()
    lines = [lines] if isinstance(lines, Line2D) else list(lines)

    for line in lines:
        # don't add gradient fill for glow effect lines, marker-only lines
        # (error-bar caps) or lines outside data coordinates (axvline)
        if (
            _is_glow(line)
            or line.get_linestyle() in ("None", "none", "", " ")
            or line.get_transform() != ax.transData
        ):
            continue

        x, y = line.get_data(orig=False)
        x = np.ma.filled(np.ma.asarray(x, dtype=float), np.nan)
        y = np.ma.filled(np.ma.asarray(y, dtype=float), np.nan)
        finite = np.isfinite(x) & np.isfinite(y)
        if finite.sum() < 2:
            continue

        old = getattr(line, _GRADIENT, None)
        if old is not None and old.axes is not None:
            old.remove()

        fill_color = line.get_color()
        zorder = line.get_zorder()
        alpha = line.get_alpha()
        alpha = 1.0 if alpha is None else alpha
        rgb = mcolors.to_rgb(fill_color)
        z = np.empty((N_sampling_points, 1, 4), dtype=float)
        z[:, :, :3] = rgb

        # find the visual extend of the gradient
        xf, yf = x[finite], y[finite]
        xmin, xmax = xf.min(), xf.max()
        ymin, ymax = yf.min(), yf.max()
        Ay = {
            "min": ymin,
            "max": ymax,
            "top": ylims[1],
            "bottom": ylims[0],
            "zero": 0,
        }[gradient_start]
        extent = [xmin, xmax, min(ymin, Ay), max(ymax, Ay)]
        if extent[0] == extent[1] or extent[2] == extent[3]:
            continue  # nothing to fill (e.g. a flat line with 'min' or 'max')

        # alpha will be linearly interpolated on scaler(y)
        # {"linear","symlog","logit",...} are currentlty treated the same
        if ax.get_yscale() == "log":
            if gradient_start == "zero":
                raise ValueError("key cannot be 'zero' on log plots")
            scaler = np.log
        else:
            scaler = _identity

        ya, yb = extent[2], extent[3]
        ys = np.linspace(ya, yb, N_sampling_points)

        # 'zero' ramps outward from y=0 and never divides by the span, so the
        # moment is computed only on the branches that actually need it.
        if gradient_start == "zero":
            abs_ys = np.abs(ys)
            peak = np.max(abs_ys)
            k = abs_ys / peak if peak else np.zeros_like(ys)
        else:
            span = scaler(yb) - scaler(ya)
            # a flat line has no span: no ramp, and no division by zero
            moment = (scaler(ys) - scaler(ya)) / span if span else np.zeros_like(ys)
            k = moment if gradient_start in ("min", "bottom") else 1 - moment

        alphas = k * b + (1 - k) * a
        z[:, :, -1] = alphas[:, None]

        im = ax.imshow(
            z,
            aspect="auto",
            extent=extent,
            alpha=alpha,
            interpolation="bilinear",
            origin="lower",
            zorder=zorder,
        )
        images.append(im)
        setattr(line, _GRADIENT, im)

        # Clip to the area between the curve and Ay. The path keeps the
        # line's drawstyle (steps) when every point is finite; gaps are
        # bridged otherwise. It closes from the curve's LAST point down to Ay
        # and back under its FIRST point, so the polygon does not cross
        # itself whichever way x runs.
        if finite.all():
            path = line.get_path()
        else:
            path = Path(np.column_stack([xf, yf]))
        x_first, x_last = xf[0], xf[-1]
        extras = Path([[x_last, Ay], [x_first, Ay]])
        path = Path.make_compound_path(path, extras)
        # make_compound_path starts every sub-path with MOVETO; the closing
        # leg must continue the curve instead
        path.codes[-2] = Path.LINETO
        im.set_clip_path(path, line.get_transform())

    ax.set(xlim=xlims, ylim=ylims)
    _unfreeze(ax, images, autoscale)


def add_glow_and_grad_fill(
    ax: plt.Axes | None = None,
):
    """Add glow and gradient to line plots.

    Parameters
    ----------
    ax : Optional[plt.Axes], optional
        The Matplotlib axes to draw on. Defaults to the current axes.
        Default is None.
    """
    make_lines_glow(ax)
    add_gradient_fill(ax)


def make_scatter_glow(
    ax: plt.Axes | None = None,
    n_glow_lines: int = 20,
    diff_dotwidth: float = 1.2,
    alpha: float = 0.45,
    scatter: PathCollection | None = None,
) -> None:
    """
    Add a glow effect to dots in a scatter plot.

    The scatter is redrawn multiple times with increasing point sizes to
    create a glowing appearance around the dots. The glow uses the dots' own
    colours (or their colormap and norm, for ``c=`` values) and marker, and
    does not advance the property cycle.

    Parameters
    ----------
    ax : matplotlib.axes.Axes, optional
        The Matplotlib axes containing the scatter plot. Defaults to the
        current axes.
    n_glow_lines : int, optional
        Number of additional scatter layers to draw for the glow effect.
        Default is 20.
    diff_dotwidth : float, optional
        Multiplicative factor by which each successive layer increases
        in size. Default is 1.2.
    alpha : float, optional
        Overall transparency of the glow effect. Default is 0.45. The
        alpha is divided among the glow layers.
    scatter : matplotlib.collections.PathCollection, optional
        The scatter to glow, as returned by ``ax.scatter``. Defaults to the
        most recent scatter on the axes.

    Raises
    ------
    ValueError
        If the axes holds no scatter plot.
    """
    if ax is None:
        ax = plt.gca()

    if scatter is None:
        candidates = [
            c
            for c in ax.collections
            if isinstance(c, PathCollection) and not _is_glow(c)
        ]
        if not candidates:
            raise ValueError("make_scatter_glow: the axes holds no scatter plot")
        scatter = candidates[-1]

    offsets = np.ma.filled(np.ma.asarray(scatter.get_offsets(), dtype=float), np.nan)
    x, y = offsets[:, 0], offsets[:, 1]
    dot_size = scatter.get_sizes()
    paths = scatter.get_paths()
    marker = MarkerStyle(paths[0]) if paths else None

    values = scatter.get_array()
    if values is not None:
        colour = {"c": values, "cmap": scatter.get_cmap(), "norm": scatter.norm}
    else:
        # hollow markers (facecolors="none") have only edge colours
        faces = scatter.get_facecolors()
        colour = {"c": faces if len(faces) else scatter.get_edgecolors()}

    layer_alpha = alpha / n_glow_lines

    for i in range(1, n_glow_lines + 1):
        glow = ax.scatter(
            x,
            y,
            s=dot_size * (diff_dotwidth**i),
            marker=marker,
            alpha=layer_alpha,
            zorder=scatter.get_zorder(),
            label="_nolegend_",
            **colour,
        )
        setattr(glow, _SCATTER_GLOW, True)
    setattr(scatter, _GLOWED, True)


def _bar_gradient(ax, patches, horizontal):
    """Replace each bar patch by an image fading from transparent to its colour."""
    X = [[0, 1], [0, 1]] if horizontal else [[1, 1], [0, 0]]

    autoscale = ax.get_autoscalex_on(), ax.get_autoscaley_on()
    # freeze axis limits before calling imshow
    ax.axis()
    ax.autoscale(False)

    for bar in list(patches):
        # get properties of existing bar
        x, y = bar.get_xy()
        width, height = bar.get_width(), bar.get_height()
        zorder = bar.zorder
        color = bar.get_facecolor()

        cmap = mcolors.LinearSegmentedColormap.from_list(
            "gradient_cmap", [(color[0], color[1], color[2], 0), color]
        )

        im = ax.imshow(
            X,  # pseudo-image
            extent=[x, x + width, y, y + height],
            cmap=cmap,
            zorder=zorder,
            interpolation="bicubic",
            aspect="auto",  # to prevent mpl from auto-scaling axes equally
            # X is laid out top row first; don't let image.origin flip it
            origin="upper",
        )
        # keep the bar's sticky edges (bars sit on the axis without margin)
        im.sticky_edges.x[:] = bar.sticky_edges.x
        im.sticky_edges.y[:] = bar.sticky_edges.y
        bar.remove()

    ax.set_autoscalex_on(autoscale[0])
    ax.set_autoscaley_on(autoscale[1])


def add_bar_gradient(
    bars: mpl.container.BarContainer,
    ax: plt.Axes | None = None,
    horizontal: bool = False,
) -> None:
    """
    Replace each bar in a bar plot with a rectangle filled with gradient.

    The gradient smoothly transitions from fully transparent to the
    bar's original color, creating a glowing or fading effect.

    Parameters
    ----------
    bars : matplotlib.container.BarContainer
        The bars to apply the gradient to, typically returned by
        `ax.bar()` or `ax.barh()`.
    ax : matplotlib.axes.Axes, optional
        The Matplotlib axes containing the bars. Defaults to the current
        axes.
    horizontal : bool, optional
        If True, the gradient is applied horizontally. Otherwise, it is
        applied vertically. Default is False.
    """
    if not ax:
        ax = plt.gca()
    _bar_gradient(ax, bars, horizontal)


def add_hist_gradient(
    hist_container: mpl.container.BarContainer | list,
    ax: plt.Axes | None = None,
    horizontal: bool = False,
) -> None:
    """
    Replace each histogram bar with a rectangle filled with a gradient.

    The gradient transitions smoothly from fully transparent to the
    bar's original color, enhancing the visual appeal of the histogram.
    Works with the output of `plt.hist`.

    Parameters
    ----------
    hist_container : matplotlib.container.BarContainer or list of them
        The third value returned by ``plt.hist(...)``: one container for a
        single dataset, a list of containers for several.
    ax : matplotlib.axes.Axes, optional
        The Matplotlib axes to draw on. Defaults to the current axes.
    horizontal : bool, optional
        If True, the gradient is applied horizontally instead of
        vertically. Default is False.

    Raises
    ------
    TypeError
        For ``histtype='step'`` / ``'stepfilled'`` output, which has no bars.
    """
    if ax is None:
        ax = plt.gca()

    containers = (
        [hist_container]
        if isinstance(hist_container, mpl.container.BarContainer)
        else list(hist_container)
    )
    for container in containers:
        patches = getattr(container, "patches", None)
        if patches is None or not all(isinstance(p, Rectangle) for p in patches):
            raise TypeError(
                "add_hist_gradient needs bars: use histtype='bar' or "
                "'barstacked', not 'step' or 'stepfilled'"
            )
        _bar_gradient(ax, patches, horizontal)


def add_box_gradient(
    boxes: list | None = None,
    ax: plt.Axes | None = None,
    horizontal: bool = False,
) -> None:
    """
    Fill box-plot boxes with a gradient, as the bars of :func:`add_bar_gradient`.

    Each box fades from transparent at its low end to its fill colour at its
    high end. The box outline stays; only its fill is replaced. Works on the
    boxes of ``ax.boxplot(..., patch_artist=True)``: without ``patch_artist``
    the boxes are lines and have no fill.

    Parameters
    ----------
    boxes : list of matplotlib.patches.PathPatch
        The ``"boxes"`` entry of the dict ``ax.boxplot`` returns.
    ax : matplotlib.axes.Axes, optional
        The Matplotlib axes holding the boxes. Defaults to the current axes.
    horizontal : bool, optional
        If True (boxes drawn with ``orientation="horizontal"``), the gradient
        runs left to right instead of bottom to top. Default is False.
    """
    if ax is None:
        ax = plt.gca()
    X = [[0, 1], [0, 1]] if horizontal else [[1, 1], [0, 0]]
    autoscale = ax.get_autoscalex_on(), ax.get_autoscaley_on()
    xlims, ylims = ax.get_xlim(), ax.get_ylim()

    for box in boxes:
        if not hasattr(box, "get_path") or getattr(box, _GRADIENT, None) is not None:
            continue  # a Line2D box (no patch_artist), or done already
        color = mcolors.to_rgba(box.get_facecolor())
        if color[3] == 0:
            continue  # an unfilled box
        trans = box.get_patch_transform() + box.get_transform() - ax.transData
        bounds = box.get_path().get_extents(trans)
        cmap = mcolors.LinearSegmentedColormap.from_list(
            "gradient_cmap", [(*color[:3], 0), color]
        )
        im = ax.imshow(
            X,
            extent=[bounds.x0, bounds.x1, bounds.y0, bounds.y1],
            cmap=cmap,
            zorder=box.get_zorder() - 0.01,
            interpolation="bicubic",
            aspect="auto",
            origin="upper",
        )
        im.set_clip_path(box)
        # boxes have no sticky edges: keep the autoscale margins around them
        im.sticky_edges.x[:] = []
        im.sticky_edges.y[:] = []
        box.set_facecolor("none")
        setattr(box, _GRADIENT, im)

    ax.set(xlim=xlims, ylim=ylims)
    ax.set_autoscalex_on(autoscale[0])
    ax.set_autoscaley_on(autoscale[1])


def fancy_plot(func, *args, **kwargs):
    """
    Call a plotting function, then add glow and gradient to its lines.

    This function:
        - Applies the ``night_wave`` style with :func:`komorebi_mpl.apply`
          (the style stays active afterwards).
        - Calls the given plotting function with its arguments, plus
          ``show_fig=False``.
        - Adds glow to lines and gradient fills under curves, on every axes
          of the returned figure.

    Parameters
    ----------
    func : callable
        The plotting function to call. It must accept a ``show_fig`` keyword
        argument and return a Matplotlib figure.
    *args : tuple
        Positional arguments passed to the plotting function.
    **kwargs : dict
        Keyword arguments passed to the plotting function.

    Returns
    -------
    matplotlib.figure.Figure
        The figure returned by the plotting function, with glow and
        gradient effects applied.
    """
    import komorebi_mpl

    komorebi_mpl.apply("night_wave")

    fig = func(*args, show_fig=False, **kwargs)  # call original function
    for ax in fig.get_axes():
        # Run the functions for adding glow and gradient
        make_lines_glow(ax)
        add_gradient_fill(ax)

    return fig

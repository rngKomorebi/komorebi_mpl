"""Glow and gradient applied automatically, for the neon styles.

``night_wave``, ``cyberpunk`` and ``neon_glow`` are built around the effects in
:mod:`komorebi_mpl.functions.night_wave_func`. With :func:`komorebi_mpl.use`
(or :func:`komorebi_mpl.apply`) on one of them, every figure created from then
on decorates itself just before it is drawn or saved:

- lines glow, and lines of three or more points get a gradient fill below;
- scatter dots glow (up to ``_MAX_SCATTER_POINTS`` dots per scatter);
- bars, histogram bars and box-plot boxes (``patch_artist=True``) fade from
  transparent to their colour.

Each artist is decorated once, so drawing again (resizing a window, saving
after showing) adds nothing. Artists already decorated by hand with the
helpers are left alone. The axis limits stay what autoscaling gives without
the effects. Pass ``effects=False`` to :func:`komorebi_mpl.use` for plain
figures in these styles, or ``effects=True`` for the effects in any style.
"""

import functools

import matplotlib.axes as maxes
import matplotlib.figure as mfigure
import numpy as np
from matplotlib.collections import PathCollection
from matplotlib.container import BarContainer
from matplotlib.patches import Rectangle

from .functions import night_wave_func as _nwf

# Styles that get the effects unless effects=False is passed
STYLES = frozenset({"night_wave", "cyberpunk", "neon_glow"})

# Scatter glow draws every dot 20 more times; above this it gets slow
_MAX_SCATTER_POINTS = 5000

# Marks an artist this module has already decorated (or chose to skip)
_DONE = "_kmpl_auto_effects"
# Set on each box ax.boxplot draws: True for horizontal boxes, else False
_BOX = "_kmpl_box_horizontal"
# Set on the lines of a box plot (outlines, whiskers, caps): glow, no fill
_NO_FILL = "_kmpl_no_fill"

_active = False
_original_init = None
_original_draw = None
_original_bxp = None


def _is_done(artist):
    return getattr(artist, _DONE, False)


def _mark(artist):
    setattr(artist, _DONE, True)


def _has_line(line):
    return line.get_linestyle() not in ("None", "none", "", " ")


def _n_finite(line):
    x, y = line.get_data(orig=False)
    try:
        x = np.ma.filled(np.ma.asarray(x, dtype=float), np.nan)
        y = np.ma.filled(np.ma.asarray(y, dtype=float), np.nan)
    except (TypeError, ValueError):  # dates or categories not yet converted
        return 0
    return int(np.sum(np.isfinite(x) & np.isfinite(y)))


def _decorate(ax):
    """Add glow and gradients to the artists of one axes not yet decorated."""
    if hasattr(ax, "_colorbar"):
        return
    # The gradients are images, and images widen the data limits; keep the
    # limits that autoscaling would give without the effects
    data_lim = ax.dataLim.frozen()
    rectilinear = ax.name == "rectilinear"

    lines = [
        line
        for line in ax.get_lines()
        if not _is_done(line) and not _nwf._is_glow(line) and line.get_visible()
    ]
    for line in lines:
        _mark(line)
    lines = [line for line in lines if _has_line(line)]
    glow = [line for line in lines if not getattr(line, _nwf._GLOWED, False)]
    if glow:
        _nwf.make_lines_glow(ax, lines=glow)
    if rectilinear:
        fill = [
            line
            for line in lines
            if getattr(line, _nwf._GRADIENT, None) is None
            and not getattr(line, _NO_FILL, False)
            and _n_finite(line) >= 3
        ]
        if fill:
            _nwf.add_gradient_fill(ax, lines=fill)

    for coll in list(ax.collections):
        if (
            isinstance(coll, PathCollection)
            and not _is_done(coll)
            and not _nwf._is_glow(coll)
            and not getattr(coll, _nwf._GLOWED, False)
        ):
            _mark(coll)
            n = len(coll.get_offsets())
            if coll.get_visible() and 0 < n <= _MAX_SCATTER_POINTS:
                _nwf.make_scatter_glow(ax, scatter=coll)

    if rectilinear:
        for container in ax.containers:
            if not isinstance(container, BarContainer) or _is_done(container):
                continue
            _mark(container)
            bars = [
                p for p in container.patches
                if isinstance(p, Rectangle) and p.axes is ax and p.get_visible()
            ]
            if bars:
                horizontal = getattr(container, "orientation", None) == "horizontal"
                _nwf._bar_gradient(ax, bars, horizontal)

        boxes = [p for p in ax.patches if hasattr(p, _BOX) and not _is_done(p)]
        for box in boxes:
            _mark(box)
        for horizontal in (False, True):
            group = [b for b in boxes if getattr(b, _BOX) == horizontal and b.get_visible()]
            if group:
                _nwf.add_box_gradient(group, ax, horizontal=horizontal)

    ax.dataLim.set(data_lim)


def _patched_init(self, *args, **kwargs):
    _original_init(self, *args, **kwargs)
    self._kmpl_effects = _active


def _patched_bxp(self, *args, **kwargs):
    result = _original_bxp(self, *args, **kwargs)
    horizontal = (
        kwargs.get("orientation") == "horizontal" or kwargs.get("vert") is False
    )
    for box in result.get("boxes", []):
        setattr(box, _BOX, horizontal)
    for artists in result.values():
        for artist in artists:
            setattr(artist, _NO_FILL, True)
    return result


def _install():
    global _original_init, _original_draw, _original_bxp
    if _original_init is not None:
        return
    # boxplot leaves no container behind; mark its boxes as it draws them
    _original_bxp = maxes.Axes.bxp
    maxes.Axes.bxp = functools.wraps(_original_bxp)(_patched_bxp)
    _original_init = mfigure.Figure.__init__
    mfigure.Figure.__init__ = _patched_init
    _original_draw = mfigure.Figure.draw

    @functools.wraps(_original_draw)
    def _patched_draw(self, renderer):
        if getattr(self, "_kmpl_effects", False):
            for ax in self.axes:
                _decorate(ax)
        return _original_draw(self, renderer)

    mfigure.Figure.draw = _patched_draw


def _enable(on=True):
    """Decorate (or stop decorating) figures created from now on."""
    global _active
    _active = bool(on)
    if _active:
        _install()

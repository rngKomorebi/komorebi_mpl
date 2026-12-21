"""The komorebi layout engine: aligned figures from a plain ``savefig``.

The style sheets fix the plot frame of every figure with
``figure.subplot.*``. Two things cannot be written as rcParams, and this
engine does them each time a figure is drawn (on screen or in ``savefig``):

* **x10^n into the axis label.** A ScalarFormatter that scales its ticks puts
  "x10^3" at the end of the axis, where it collides with neighbouring panels.
  The engine hides it and writes the factor into the label instead:
  ``"Counts (-)"`` -> ``"Counts (×10^3)"``, ``"Δt (ps)"`` -> ``"Δt (×10^3 ps)"``.
  The multiplication sign says what to do with the tick values: a tick at 2.5
  under "Counts (×10^3)" means 2500 counts. Only a plain ``ScalarFormatter``
  is rewritten, and only when it has no additive offset: an ``EngFormatter``
  already writes its prefix ("kHz") into the ticks, and an offset ("+10^9")
  cannot be expressed as a factor, so both keep matplotlib's own display.
  After a draw, ``ax.get_ylabel()`` returns the rewritten text.
* **Colorbars and twin axes inside the same outer box.** The plot frame
  shrinks so that the outermost label of a right-hand colorbar or ``twinx``
  axis ends where a plain frame ends (and a ``twiny`` label where its top
  ends). A figure with a colorbar then lines up with a plain one.

Finally, anything that would still stick out of the canvas pushes the frame
in, so no text is ever cut off. A canvas too small for the style's font size
(the frame would shrink to nothing) gets a warning and constrained layout.

This fixed frame is for figures with one plot (plus its colorbars and twins)
on a 1x1 grid. Grids of subplots, and single plots with a horizontal or
left-hand colorbar, are handed to matplotlib's constrained layout instead,
which keeps every label on the canvas (unless ``fig.subplots_adjust`` was
called: then the figure keeps those margins). Hand-placed axes
(``fig.add_axes``, e.g. an inset) are never moved and do not count as a
second plot. The label rewrite applies to every figure.

``fig.tight_layout()`` would move the fixed frame, so on a figure with this
engine it is skipped with a warning. Pass ``layout="tight"`` when creating
the figure, or ``kmpl.use(name, layout=False)``, to use tight layout.

:func:`komorebi_mpl.use` attaches the engine to every new figure. To use it
by hand: ``fig.set_layout_engine(KomorebiLayout())``.
"""

import re
import warnings

import matplotlib.figure as mfigure
from matplotlib import rcParams
from matplotlib.font_manager import FontProperties
from matplotlib.layout_engine import ConstrainedLayoutEngine, LayoutEngine
from matplotlib.ticker import EngFormatter, ScalarFormatter

__all__ = ["KomorebiLayout"]

# Colorbar geometry in units of the axis-label font size (em)
_CBAR_PAD_EM = 0.21  # frame -> colorbar
_CBAR_WIDTH_EM = 0.5
# Closest any text may come to the canvas edge, in inches. Not 0: text boxes
# come from font metrics, not ink, so a title placed flush with the edge loses
# the antialiased top of its tallest glyphs. 0.05 in (5 px at 100 dpi) stays
# under the 7 px the x label leaves at the bottom of a plain frame, so plain
# figures keep the fixed frame.
_EDGE_IN = 0.05
# Below this frame width or height (figure fraction) the canvas is too small
# for the style's font size and the engine falls back to constrained layout
_MIN_FRAME = 0.05
_MARGINS = ("left", "right", "bottom", "top", "wspace", "hspace")

_UNIT_RE = re.compile(r"\(([^()]*)\)\s*$")


def _with_factor(label, order):
    """Write x10^order into a "Name (unit)" label."""
    factor = rf"$\times 10^{{{order}}}$"
    unit = _UNIT_RE.search(label)
    if unit is None:
        return f"{label} ({factor})"
    inside = unit.group(1).strip()
    if inside in ("-", ""):
        return f"{label[: unit.start()]}({factor})"
    return f"{label[: unit.start()]}({factor} {inside})"


def _order_into_label(axis):
    """Move a ScalarFormatter's x10^n from the axis end into its label.

    Idempotent: the original label is remembered, so redrawing never stacks
    the factor twice, and a label the user changes afterwards is respected.
    """
    current = axis.label.get_text()
    if getattr(axis, "_kmpl_written", None) == current:
        original = axis._kmpl_original
    else:
        original = current

    order = 0
    formatter = axis.get_major_formatter()
    if (
        original
        and isinstance(formatter, ScalarFormatter)
        # EngFormatter subclasses ScalarFormatter from matplotlib 3.10 on, but
        # its ticks already carry the prefix ("2 kHz"): a factor would scale twice
        and not isinstance(formatter, EngFormatter)
    ):
        formatter.set_locs(axis.get_majorticklocs())  # sets orderOfMagnitude
        # An additive offset ("+10^9") cannot move into the label as a factor;
        # leave the whole offset text where matplotlib puts it
        if not formatter.offset:
            order = formatter.orderOfMagnitude

    offset_text = axis.get_offset_text()
    if order:
        written = _with_factor(original, order)
        axis.set_label_text(written)
        axis._kmpl_original, axis._kmpl_written = original, written
        if offset_text.get_visible():
            offset_text.set_visible(False)
            axis._kmpl_hid_offset = True
    else:
        if current != original:
            axis.set_label_text(original)
        axis._kmpl_original = axis._kmpl_written = None
        if getattr(axis, "_kmpl_hid_offset", False):
            offset_text.set_visible(True)
            axis._kmpl_hid_offset = False


def _is_colorbar(ax):
    return hasattr(ax, "_colorbar")


def _twins(ax):
    return [a for a in ax._twinned_axes.get_siblings(ax) if a is not ax]


def _single_plot(fig):
    """Return the one main Axes of a single-plot figure, or None.

    Colorbar axes, hand-placed axes (``fig.add_axes``, e.g. an inset) and the
    later members of a twin group don't count. The main Axes must sit on a
    1x1 grid.
    """
    mains = []
    for ax in fig.axes:
        if _is_colorbar(ax) or ax.get_subplotspec() is None:
            continue
        siblings = ax._twinned_axes.get_siblings(ax)
        first = min(siblings, key=fig.axes.index)
        if first is ax:
            mains.append(ax)
    if len(mains) != 1:
        return None
    main = mains[0]
    spec = main.get_subplotspec()
    if spec is None or spec.get_gridspec().get_geometry() != (1, 1):
        return None
    return main


class KomorebiLayout(LayoutEngine):
    """Layout engine for fixed-frame, aligned single-plot figures.

    See the module docstring for what it does. ``fig.subplots_adjust`` still
    works and redefines the outer box.
    """

    _adjust_compatible = True
    # Colorbars made with fig.colorbar / plt.colorbar get their own add_axes
    # Axes (not a gridspec slot), which this engine then places
    _colorbar_gridspec = False

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Placement for figures the fixed frame does not cover (grids, ...)
        self._fallback = ConstrainedLayoutEngine()
        # The margins a figure gets without fig.subplots_adjust, as they are
        # now: comparing against the live rcParams instead would mistake a
        # later style change for hand-set margins
        self._default_margins = {k: rcParams[f"figure.subplot.{k}"] for k in _MARGINS}

    def _place_otherwise(self, fig):
        """Constrained layout, unless the user set margins by hand."""
        sp = fig.subplotpars
        user_margins = any(getattr(sp, k) != v for k, v in self._default_margins.items())
        if not user_margins:
            self._fallback.execute(fig)

    def execute(self, fig):
        """Rewrite the axis labels, then place frame, colorbars and twins."""
        for ax in fig.axes:
            _order_into_label(ax.xaxis)
            _order_into_label(ax.yaxis)

        main = _single_plot(fig)
        if main is None:
            self._place_otherwise(fig)
            return
        cbars = [ax for ax in fig.axes if _is_colorbar(ax)]
        if any(
            cb._colorbar.orientation != "vertical"
            or cb.yaxis.get_label_position() != "right"
            for cb in cbars
        ):
            self._place_otherwise(fig)  # only right-hand colorbars are placed
            return
        twins = _twins(main)
        right_twins = [t for t in twins if t.yaxis.get_label_position() == "right"]
        top_twins = [t for t in twins if t.xaxis.get_label_position() == "top"]

        renderer = fig._get_renderer()
        W, H = fig.bbox.width, fig.bbox.height
        em = FontProperties(size=main.yaxis.label.get_size()).get_size_in_points()
        em *= fig.dpi / 72 / W  # in figure-width fractions
        pad, width = _CBAR_PAD_EM * em, _CBAR_WIDTH_EM * em
        sp = fig.subplotpars
        left, bottom, right, top = sp.left, sp.bottom, sp.right, sp.top

        def place(frame_right, frame_top, right_deco=0.0, cbar_decos=()):
            main.set_position([left, bottom, frame_right - left, frame_top - bottom])
            x = frame_right + right_deco
            for cb, deco in zip(cbars, cbar_decos or [0.0] * len(cbars), strict=True):
                # plt.colorbar fixes a 20:1 box aspect, which would stop the
                # colorbar from spanning the frame height
                if hasattr(cb, "_colorbar_info"):
                    cb._colorbar_info["aspect"] = None
                cb.set_box_aspect(None)
                cb.set_position([x + pad, bottom, width, frame_top - bottom])
                x += pad + width + deco

        # 1) Plain frame; measure how far twin/colorbar labels reach past it
        place(right, top)
        frame = main.get_window_extent(renderer)
        right_deco = max(
            [(t.get_tightbbox(renderer).x1 - frame.x1) / W for t in right_twins],
            default=0.0,
        )
        top_deco = max(
            [(t.get_tightbbox(renderer).y1 - frame.y1) / H for t in top_twins],
            default=0.0,
        )
        cbar_decos = [
            (cb.get_tightbbox(renderer).x1 - cb.get_window_extent(renderer).x1) / W
            for cb in cbars
        ]
        # 2) Shrink the frame so that the whole group ends where a plain one does
        frame_right = right
        if right_twins or cbars:
            frame_right -= right_deco + sum(pad + width + d for d in cbar_decos)
        frame_top = top - top_deco
        place(frame_right, frame_top, right_deco, cbar_decos)

        # 3) Safety net: never let text leave the canvas (or run into a
        # figure suptitle)
        boxes = [ax.get_tightbbox(renderer) for ax in [main, *twins, *cbars]]
        edge_x, edge_y = _EDGE_IN * fig.dpi / W, _EDGE_IN * fig.dpi / H
        ceiling = 1 - edge_y
        if fig.get_suptitle():
            title = fig._suptitle.get_window_extent(renderer)
            ceiling = min(ceiling, title.y0 / H - 0.3 * em * W / H)
        over_left = edge_x - min(b.x0 for b in boxes) / W
        over_bottom = edge_y - min(b.y0 for b in boxes) / H
        over_right = max(b.x1 for b in boxes) / W - (1 - edge_x)
        over_top = max(b.y1 for b in boxes) / H - ceiling
        if max(over_left, over_bottom, over_right, over_top) > 0:
            left += max(over_left, 0)
            bottom += max(over_bottom, 0)
            frame_right -= max(over_right, 0)
            frame_top -= max(over_top, 0)
            place(frame_right, frame_top, right_deco, cbar_decos)

        # 4) A canvas too small for the font size leaves no frame at all
        if min(frame_right - left, frame_top - bottom) < _MIN_FRAME:
            w_in, h_in = fig.get_size_inches()
            warnings.warn(
                f"komorebi_mpl: a {w_in:g}x{h_in:g} in figure is too small for "
                "this style's font size, so the fixed frame does not fit; "
                "using constrained layout. The styles are sized for 16x10 in.",
                stacklevel=2,
            )
            # Start from the sheet's own margins, so the frame keeps a size
            # even where constrained layout gives up (it then leaves the
            # axes where they are)
            left, bottom = sp.left, sp.bottom
            place(sp.right - len(cbars) * (pad + width), sp.top)
            self._fallback.execute(fig)


# ── Attaching the engine to every new figure ────────────────────────────────
_enabled = False
_original_init = None
_original_tight_layout = None
# Any of these passed to Figure() is an explicit layout choice, even when it
# is "none" or False
_LAYOUT_KWARGS = ("layout", "constrained_layout", "tight_layout")


def _patched_init(self, *args, **kwargs):
    _original_init(self, *args, **kwargs)
    # An explicit layout choice is the user's: leave it
    explicit = any(kwargs.get(k) is not None for k in _LAYOUT_KWARGS)
    if _enabled and not explicit and self.get_layout_engine() is None:
        self.set_layout_engine(KomorebiLayout())


def _patched_tight_layout(self, *args, **kwargs):
    # matplotlib refuses to swap this engine for tight layout once a colorbar
    # exists (RuntimeError), and otherwise tight layout moves the fixed frame.
    # Either way the fixed frame is what the user asked for with use()
    if isinstance(self.get_layout_engine(), KomorebiLayout):
        warnings.warn(
            "komorebi_mpl: tight_layout() is skipped on figures with the "
            "komorebi layout engine, which already keeps every label on the "
            "canvas. Use plt.figure(layout='tight') or "
            "kmpl.use(name, layout=False) for tight layout.",
            stacklevel=2,
        )
        return None
    return _original_tight_layout(self, *args, **kwargs)


def _enable(on=True):
    """Attach (or stop attaching) the engine to figures created from now on."""
    global _enabled, _original_init, _original_tight_layout
    _enabled = on
    if on and _original_init is None:
        _original_init = mfigure.Figure.__init__
        mfigure.Figure.__init__ = _patched_init
        _original_tight_layout = mfigure.Figure.tight_layout
        mfigure.Figure.tight_layout = _patched_tight_layout


# The inline backend's print_figure_kwargs before use() changed them; _UNSET
# while they are untouched
_UNSET = object()
_saved_inline_kwargs = _UNSET


def _inline_config():
    """Return the IPython inline backend's config, or None outside it."""
    try:
        import matplotlib
        from IPython import get_ipython
        from matplotlib_inline.config import InlineBackend
    except ImportError:
        return None
    shell = get_ipython()
    if shell is None or "inline" not in matplotlib.get_backend():
        return None
    return InlineBackend.instance(parent=shell)


def _uncrop_inline_preview():
    """Stop the IPython inline backend from cropping the preview.

    VS Code / Jupyter display figures with ``bbox_inches="tight"`` by default,
    so the preview would not match the saved file. The previous setting is
    kept for :func:`_restore_inline_preview`.
    """
    global _saved_inline_kwargs
    try:
        cfg = _inline_config()
        if cfg is None:
            return
        if _saved_inline_kwargs is _UNSET:
            _saved_inline_kwargs = dict(cfg.print_figure_kwargs)
        cfg.print_figure_kwargs = {**cfg.print_figure_kwargs, "bbox_inches": None}
    except Exception:  # noqa: BLE001, S110 - a preview nicety must never break use()
        pass


def _restore_inline_preview():
    """Undo :func:`_uncrop_inline_preview`, if it changed anything."""
    global _saved_inline_kwargs
    if _saved_inline_kwargs is _UNSET:
        return
    try:
        cfg = _inline_config()
        if cfg is not None:
            cfg.print_figure_kwargs = _saved_inline_kwargs
    except Exception:  # noqa: BLE001, S110 - a preview nicety must never break use()
        pass
    _saved_inline_kwargs = _UNSET

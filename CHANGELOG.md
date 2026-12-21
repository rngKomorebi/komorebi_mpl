# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.3.0]

**This release changes how existing styles render.** Text is smaller in every
style (`30` / `28` pt, was `40.4` pt). For the previous print size, switch to
the matching `_sub` style (`sci_pub` → `sci_pub_sub`, and so on); the other
styles have no `_sub` twin yet.

### Added

- **Submission-ready styles.** `sci_pub_sub`, `sci_pure_sub`, `sci_print_sub`
  and `minimal_sub` are copies of their namesakes with every text slot at
  `40.4` pt, sized for a paper figure printed at half text width.
- Five dark styles. After the GUI themes, so exported figures match the live
  view: `cyberpunk`, `midnight` and `high_contrast` (daplis-rtp) and
  `deep_space` (dapkel-rtp). New: `sci_dark`, a colorblind-safe dark twin of
  `sci_pub`. Departures from the GUI themes: `cyberpunk` sits on a purple-black,
  leads with salmon and moves the hot pink to the end, `midnight` sits on a darker navy with a
  rose-red lead, `high_contrast` runs brighter (amber yellow, cyan, magenta,
  blue, orange, white) and takes blue where the GUI has chartreuse, which merged
  with its yellow for deuteranopes, and `deep_space` sits on a deep
  green-teal with a cycle tuned to it (cyan, amber, coral, lavender, lime,
  near-white).
- **`neon_glow` style.** Rosé Pine Moon colours (pink, teal, gold, peach,
  cyan, lavender) on violet-navy `#232136`, with an open frame (bottom and
  left spines, outward ticks, no minor ticks). Glow and gradient fills are on
  by default, as in `night_wave` and `cyberpunk`.

### Fixed

- **Titles were clipped at the top.** The layout engine let text touch the
  canvas edge, and since text boxes come from font metrics rather than ink,
  an axes title lost the antialiased tops of its tallest glyphs in every
  style. Text now keeps 0.05 in from the edge; plain figures keep the same
  fixed frame, since their labels already sit further in.

### Changed

- **Every style is sized for daily use.** Text is `30` pt and tick labels and
  legend `28` pt (were `40.4` pt everywhere), for screen, notes and slides.
  The fixed frame is unchanged. For the print size, use a `_sub` style.
- **`night_wave`, `cyberpunk` and `neon_glow` glow by default.** Figures in these styles
  get glowing lines with gradient fills, glowing scatter dots, and gradient
  bars and box-plot boxes when they are drawn or saved, without calling the helpers. The axis
  limits are those without the effects, and each artist is decorated once.
  `use(..., effects=False)` turns it off, `effects=True` on for any style
  (also on `apply` and `apply_default`). `add_gradient_fill` takes `lines=`; new helper
  `add_box_gradient` for box plots.
- **`night_wave` background is less pink.** The ground is `#181826` instead
  of `#221D2F`, and the legend frame follows (`#28273D`, edge `#545372`). The
  colour cycle is unchanged.
- **`komorebi` is green.** It now reads as sunlight through leaves rather than
  earth: forest green leads, then sunlight gold, leaf green, sky blue, dusk
  violet and bark, on a pale leaf-green ground `#F7F9EE` (was parchment
  `#FAF8F0`), with forest-green ink, grid and frame. The new cycle stays apart
  for deuteranopes and protanopes, which the old gold and leaf green did not.
- **`dapkel` ticks point outward**, as in `daplis`, so they never sit on the
  data. The tick labels stay 22 pt from the frame.
- **README gallery in three groups.** Light, dark and submission-ready
  styles each get a comparison grid (`docs/gallery/all_styles_light.png`,
  `all_styles_dark.png`, `all_styles_sub.png`, replacing `all_styles.png`),
  stacked at the top of the README with links to every style's card; the
  styles table and cards follow the same order. Every gallery image opens at
  full size when clicked. The six dark styles that had no card now have one.
- `examples/plot_examples.py` turns the automatic `night_wave` effects off, so
  its plain figures stay plain next to the hand-decorated ones.
- `examples/style_showcase.py --gallery` keeps every grid row the same size,
  so tiles match across the three grids and the title no longer overlaps
  the first row.
- **Images regenerated**: the README gallery, `examples/figures/` and the
  saving example's output.

## [0.2.3] - 2026-12-13

**This release changes how un-coloured shapes and `sci_print` render.**

### Fixed

- **Wrong numbers on axes with `EngFormatter` or an offset.** The layout
  engine wrote `×10³` into the label of an `EngFormatter` axis whose ticks
  already read `2 kHz` (values read 1000× too high), and with
  `useOffset=True` it hid the `+10⁹` offset while writing only `×10³`. It now
  rewrites only a plain `ScalarFormatter` with no offset and leaves the rest
  to matplotlib.
- **Invisible shapes.** `patch.facecolor` equalled the legend colour, so an
  `axvspan`, `axhspan` or `add_patch` shape without a colour vanished (white on
  white in `sci_print`). Un-coloured patches now take the first cycle colour,
  as in stock matplotlib, and `patch.edgecolor` (edges, `annotate` arrows) is
  the text colour.
- **`sci_print` series were identical** for scatter, bar, hist and fill: the
  cycle was all black, and only lines take linestyle and marker. The first
  four colours are now black / mid / dark / light grey, and the six linestyles
  no longer repeat (`-` and `--` appeared twice).
- **`fig.tight_layout()` raised `RuntimeError`** on a figure with a colorbar.
  On a figure with the komorebi engine it is now skipped with a warning.
- **An inset made with `fig.add_axes` moved the frame**, sending the figure to
  constrained layout. Hand-placed axes no longer count as a second plot.
- **Small canvases gave negative axes sizes** (e.g. 4×3 in with a colorbar).
  The engine now warns and falls back to constrained layout.
- `plt.figure(constrained_layout=False)` / `tight_layout=False` now count as
  an explicit layout choice, like `layout="none"`.
- Grids kept their margins instead of getting constrained layout when
  rcParams changed after the figure was created.
- `plt.style.reload_library()` dropped the bundled styles; `apply()` / `use()`
  register them again.
- `use(name, layout=False)` and `use("default")` restore the inline-preview
  cropping that `use()` switched off.
- **night_wave helpers.**
  - `make_scatter_glow` glowed in every cycle colour instead of the dot's
    own, shifted the next series' colour, ignored `cmap` / `norm` / marker,
    and crashed after a `fill_between`.
  - `make_lines_glow` shifted the colour cycle, glowed its own glow when
    called twice, and stretched the limits around `axvline`.
  - `add_gradient_fill` crashed on NaN, masked or empty lines, drew a
    self-crossing fill for decreasing x, filled under error-bar caps, and
    stacked a second fill when called twice.
  - All three gradient helpers switched autoscaling off for good, clipping
    later plots.
  - The bar and hist gradients flipped under `image.origin: lower`;
    `add_hist_gradient` failed on several datasets.
- Two version pins in this file pointed at `0.1.1`, which was never published
  to PyPI.

### Added

- `komorebi_mpl.text_box()`: a `bbox` dict that draws a text box like the
  legend frame (`ax.text(..., bbox=kmpl.text_box())`). Text boxes no longer
  take their colours from `patch.*`.
- `apply_default(name, layout=False)` sets a package default without
  attaching the layout engine to every figure.
- `komorebi_mpl.styles` is a real package, so
  `plt.style.use("komorebi_mpl.styles.sci_pure")` works without registration.
- Tests for every fix above, for the night_wave helpers, and for behaviour
  that a run of deliberately broken copies of the code showed the suite did
  not catch (twiny, horizontal colorbars, `reset`, the colorbar gap, the
  documented margins). The corner tick-label gap must now stay above 7.5 pt
  (was 4 pt). CI also runs on the matplotlib 3.9.0 floor.

### Changed

- Colour-vision claims in `daplis` and `minimal` corrected: in simulation
  some cycle pairs merge for colour-blind viewers. The sheets now say which.
- Release workflow:
  - The tag reaches shell scripts only through an environment variable.
  - Jobs default to read-only permissions, and checkouts don't keep the
    token.
  - The PyPI upload actions are pinned to commit SHAs.
  - Only canonical PEP 440 tags pass the version gate.
  - A re-run skips files already on PyPI.
  - Text written in the release body on the web UI is kept, with the notes
    added below it.
- `ruff` is pinned to `0.16.x`; pre-commit runs ruff instead of isort.
- The sdist no longer ships `docs/` and `examples/` (about 6 MB of images).
- `pytest` finds the package in `src/` without an install.
- **Images regenerated**: the README gallery (box plots in every style, and
  the `sci_print` series) and the two night_wave examples the helper fixes
  change (`night_wave_hist+grad.png`, `night_wave_scatter.png`). The other
  example images and the saving example's output came out identical.

## [0.2.2] - 2026-12-12

### Changed

- **The axis-label factor reads `×10^n`.** The layout engine now writes
  `"Counts (×10³)"` and `"Δt (×10³ ps)"` (was `"Counts (10³)"`), so the label
  says to multiply the tick values rather than looking like a unit. The
  threshold is unchanged: `10^n` notation still starts at 10³ / 10⁻³.
- Saving-example images with a factor in their labels regenerated.

## [0.2.1] - 2026-12-12

### Fixed

- **Tick labels no longer collide at the bottom-left corner.** The tick-label
  pad was matplotlib's `3.5` pt, sized for 10 pt text. At `40.4` pt the lowest
  y label and the first x label overlapped (`0.0` over `15`), most in the
  inward-tick styles. Tick labels now sit 22 pt from the frame in every style:
  `xtick.major.pad` / `ytick.major.pad` is `22` for inward ticks, `12` in
  `daplis` and `14` in `minimal` (tick length + pad = 22). The corner labels
  then keep at least ~8 pt between them, log axes included. Tick directions
  are unchanged. Every sheet now has 74 parameters.

### Changed

- **Margins grow to fit the pad.** `figure.subplot.left/bottom` are
  `0.176 / 0.205` (were `0.160 / 0.179`), so the axis labels and room for
  ~4-character tick labels are kept. The frame is about 2% narrower and 3%
  shorter, so figures saved with 0.2.0 no longer align frame to frame with
  new ones.
- `axes.labelpad` is `37` in every style. `daplis` (was `27`) and `minimal`
  (was `29`) no longer subtract their tick length, because the 22 pt label
  distance now includes it.
- **Images regenerated**: the README gallery, `examples/figures/` and the
  saving example's output.

## [0.2.0] - 2026-12-11

**This release changes how existing styles render.** Text size, font and
margins change in every style. Pin `0.1.0` if you need the previous look
(0.1.1 was never published).

### Changed

- **Text sized for print.** Every text slot is `40.4` pt (was `30` / `28`) and
  DejaVu Sans is now the first font. A 16×10 figure at half text width then
  prints with the x-height of 10 pt Computer Modern, 1 pt below an 11 pt body.
- **One fixed layout in every style.** All 12 sheets share
  `figure.subplot.left/right/bottom/top: 0.160 / 0.963 / 0.179 / 0.972` (were
  `0.125 / 0.93 / 0.11 / 0.94`), so figures align frame to frame
  side by side. The margins are trimmed to the text they must hold, which cuts
  the white space between panels placed in one row.
- **Wider label gap.** `axes.labelpad` is `37` (8 pt + 2 mm in print); the two
  outward-tick styles (`daplis`, `minimal`) subtract their tick length so the
  axis label lands in the same place.
- **Quieter grids.** `night_wave` and `sci_faded` turn the grid off;
  `dapkel`, `sci_print`, `sci_pub` and `sci_pure` draw it in grey (`#808080`)
  at `grid.alpha: 0.1`.
- **Examples save with a plain `savefig`.** `examples/saving/how_to_save.py`
  is rewritten around the layout engine (no `subplots_adjust`), and
  `style_showcase.py` / `plot_examples.py` drop `bbox_inches="tight"`,
  `tight_layout()` and `plt.style.use` in favour of the engine.
- **Images regenerated** with the new look: the README gallery
  (`docs/gallery/`), the `examples/figures/` images, and the saving example's
  output, now in `examples/saving/saved_figures/` where the script writes it.

### Added

- **Komorebi layout engine** (`komorebi_mpl.layout.KomorebiLayout`), attached
  to every new figure by `use()` and `apply()` (`layout=False` turns it off).
  On each draw it writes a ScalarFormatter's 10^n into the axis label instead
  of an offset text, fits right-hand colorbars and `twinx` / `twiny` axes inside
  the fixed outer box so their figures align with plain ones, and keeps all
  text on the canvas (clear of a `suptitle`, too). Grids of subplots get
  matplotlib's constrained layout from the same engine. Plain `plt.figure()`
  ... `plt.savefig()` code needs no layout calls.
- `use()` switches the IPython inline preview to the uncropped canvas, so the
  VS Code / Jupyter preview matches the saved file.
- `savefig.bbox: standard`: files are never cropped, so all have the same size.
- `axes.formatter.limits: -3, 3`, `axes.formatter.useoffset: False` and
  `axes.formatter.use_mathtext: True`: `10^n` notation from 10³ on, no offsets.

### Removed

- **Python 3.9 support.** `requires-python` is now `>=3.10`. Python 3.9 reached
  end of life in October 2025, and GitHub's Ubuntu runners no longer provide
  it. Pin `0.1.0` on Python 3.9.

## [0.1.1]

*Never published to PyPI; these changes first shipped in 0.2.0.*

**This release changes how existing styles render.** Axis labels, tick labels
and legends are larger in every style. Pin `0.1.0` if you need the previous
look.

### Changed

- **Larger text in every style**, so figures stay legible when a 16×10 figure
  is shrunk to a column or half-column width in a paper. `axes.labelsize` now
  equals the `font.size: 30` base (was `26`), tick labels are `28` (were `22`)
  and `legend.fontsize` is `28` (was `20`). `font.size`, `axes.titlesize` and
  `figure.titlesize` are unchanged. All 12 sheets still share one typography
  scale.

## [0.1.0] - 2026-08-02

Every style sheet rebuilt onto one shared parameter template, two new styles,
and a set of fixes for places where matplotlib's hardcoded colours were leaking
through and breaking the darker styles. Releases are now cut from a GitHub
release and published to PyPI automatically.

**This release changes how existing styles render.** Tick labels, titles and
legends are smaller, and several box and border colours moved. Pin `0.0.5` if
you need the previous look.

### Added

- `dapkel` style — green-to-blue house style of the
  [dapkel](https://github.com/rngKomorebi/dapkel) Kelpie analysis package.
- `daplis` style — colorblind-accessible house style of the
  [daplis](https://github.com/rngKomorebi/daplis) LinoSPAD2 analysis package,
  moved here from that repository so there is one source of truth.
- `style_path(name)`, returning the on-disk path of a bundled sheet. Lets a
  package expose its own style location without shipping a copy of the file.
- A **Box plots** section in every sheet
  (`boxplot.boxprops.color`, `.whiskerprops.color`, `.capprops.color`,
  `.flierprops.color`, `.flierprops.markeredgecolor`). Matplotlib defaults these
  to literal `black`, which is invisible on `night_wave` and `blueprint`.
- Test suite (`tests/test_styles.py`) asserting the template invariants: every
  sheet declares the same parameters in the same order, applies without
  warnings, keeps text boxes and legends in agreement, and draws nothing that
  vanishes into its own background. Run on Linux and Windows across 3.9 – 3.13
  in CI.
- `docs/gallery/` with a comparison grid across all styles and a four-plot card
  per style, rebuilt by `python examples/style_showcase.py --gallery`.
- `CHANGELOG.md`, `[project.urls]`, keywords and trove classifiers.
- **Automated PyPI publishing.** Publishing a GitHub release runs
  `.github/workflows/publish.yml`, which refuses the tag unless this file has a
  matching section, runs the tests, builds, checks the built version against
  the tag, uploads via trusted publishing (OIDC — no API token in the repo),
  and fills the release body from these notes.
- `tools/changelog.py` and `tools/release.py`. The first extracts one release's
  notes and is what the publish gate calls; the second promotes an
  `[Unreleased]` section to a numbered, dated one so the notes exist *before*
  the tag does. `tests/test_changelog.py` and `tests/test_release_tool.py`
  make both checkable locally instead of only at release time.
- `komorebi_mpl.__version__`, read from the installed distribution metadata.
  Nothing in the repository records a version any more, so this is the only way
  to read one back.
- `tests/test_api_surface.py`, guarding the shape of the package: `__all__`
  stays in step with what is defined, the documented entry points stay
  callable, and every subpackage keeps the `__init__.py` that decides whether
  it ships at all.

### Changed

- **All 12 sheets now declare the same 66 parameters in the same section
  order** — Fonts, Figure, Axes, Ticks, Grid, Legend, Lines & markers, Box
  plots, Text boxes, Colors — so any two styles differ only in their values.
  Previously the sheets ranged from 12 to 55 parameters with no common order.
- **One typography scale everywhere**: `font.size: 30` as the base with every
  other slot deliberately smaller (`axes.titlesize: 28`, `axes.labelsize: 26`,
  tick labels `22`, `legend.fontsize: 20`). Previously most styles left tick
  labels at the 30 pt base and used `axes.titlesize: 32`.
- **Text boxes mirror the legend** in every style: `patch.facecolor` and
  `patch.edgecolor` now equal `legend.facecolor` and `legend.edgecolor`.
- `daplis` ticks point outward; every other style keeps inward ticks.
- `night_wave` text-box and legend borders are `#5E5278` instead of black and
  the figure background respectively.
- `sci_print` legends and text boxes are white with a black border, for minimum
  ink in greyscale print.
- Minimum matplotlib raised to 3.9 and `requirements.txt` switched from exact
  pins to matching ranges. Minimum Python is now 3.9, following matplotlib.
- `examples/style_showcase.py` rewritten: one folder per style under
  `examples/figures/showcase/<style>/`, the same 14 filenames in each so styles
  can be diffed by opening the same name twice, a contact sheet per style, and
  fixed-seed data so every style plots identical numbers.
- **The version comes from the git tag**, via `setuptools_scm`. Cutting a
  release is creating the tag; no file needs editing. Only well-formed `v0.1.0`
  tags are matched, so the stray `v.0.0.3` in this repository's history no
  longer aborts a build.
- CI installs the package with a new `dev` extra (`pytest`, `ruff`, `build`,
  `twine`), lints with `ruff`, and covers Linux and Windows on 3.9 – 3.13 —
  every version the classifiers claim, rather than the previous three on Linux
  only.
- `night_wave_func` cleaned up to pass that lint: builtin generics in place of
  `typing.List` / `typing.Tuple`, and the alpha ramp in `add_gradient_fill`
  computed directly instead of through two lambdas. No change in output — the
  ramp is now evaluated only on the branches that use it, so
  `gradient_start="zero"` still never divides by the span.

### Fixed

- **`dapkel` and `daplis` text boxes were illegible.** Neither sheet set
  `patch.facecolor`, so matplotlib fell back to `C0` — the first colour of the
  cycle — putting dark text on a dark blue or rebeccapurple box.
- **Invisible legend frames** in `sci_faded` and `sci_pure`, where
  `legend.edgecolor` equalled `legend.facecolor`.
- `axes.edgecolor` was undeclared in `sci_faded` and `sci_pure`, leaving them on
  the matplotlib default while every other style tinted its spines.
- Trailing comma in `font.sans-serif` producing an empty font-family entry.
- Inconsistent value syntax: bare `ffffff` without `#`, unquoted hex, and
  numeric greys mixed with hex.
- Stale comments describing colours the styles no longer used — `sci_faded` and
  `sci_pure` documented "very light grey" text over black and a "bluish dark
  grey" background over parchment.
- **`komorebi_mpl.functions` was about to vanish from the wheel.** The
  directory had no `__init__.py`, so it survived only as an implicit namespace
  package — importable from a source checkout and missing once installed. It is
  a real package now, and a test fails if either subpackage loses its
  `__init__.py` again.
- **`pip install .` failed outright** with "`project.license` must be string":
  `license-files` was paired with the superseded `license = { text = "MIT" }`
  table form. Now an SPDX expression, as PEP 639 requires.
- `add_gradient_fill` rejected any `float` subclass — `numpy` scalars included —
  for `alpha_gradientglow`, because it compared `type(x) == float` instead of
  using `isinstance`. It also accepted a tuple of the wrong length and only
  failed later, on the unpack; the length is checked up front now, where the
  error message can name the problem.

### Known matplotlib limitations

Documented in the README, since no style sheet can reach them:

- `ax.bar(..., yerr=...)` hardcodes `ecolor='k'` with no rcParam behind it.
- `matplotlib.offsetbox.AnchoredText` hardcodes a white face and black edge and
  ignores `patch.*` entirely.

## [0.0.5] - 2026-03-27

### Added

- `blueprint`, `earth`, `minimal`, `sci_print`, `sci_pub` and `solarized` styles.

## [0.0.4] - 2026-03-27

### Fixed

- Version metadata.

## [0.0.3] - 2026-03-27

### Fixed

- Packaging: style sheets are now included in the distribution.

## [0.0.2] - 2026-03-27

### Changed

- Project renamed to `komorebi_mpl` and prepared for PyPI.

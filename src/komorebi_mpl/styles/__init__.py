"""The bundled matplotlib style sheets (``*.mplstyle``).

Importing :mod:`komorebi_mpl` registers them by name. This file makes the
folder a real package, so the sheets ship in the wheel as its package data,
and so matplotlib's dotted package-style names also work without registration:
``plt.style.use("komorebi_mpl.styles.sci_pure")``.
"""

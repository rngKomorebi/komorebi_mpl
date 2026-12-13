"""Saving figures that line up: plain matplotlib, nothing else.

After kmpl.use(...), every figure is 16x10 in with the same plot frame, so
saved files can be placed side by side in a paper and their axes align. No
subplots_adjust, no tight_layout, no bbox_inches: a colorbar or a twin axis
takes its room from inside the frame, and x10^n goes into the axis label.
"""

import os

import numpy as np
from matplotlib import pyplot as plt

import komorebi_mpl as kmpl

kmpl.use("sci_pub")

# Next to this script, wherever it is run from. Run line by line (VS Code
# Interactive, Jupyter) there is no __file__: then the working directory.
try:
    here = os.path.dirname(os.path.abspath(__file__))
except NameError:
    here = os.getcwd()
out_dir = os.path.join(here, "saved_figures")
os.makedirs(out_dir, exist_ok=True)

rng = np.random.default_rng(0)


# Line plot
x = np.linspace(0, 50, 26)

plt.figure()
plt.plot(x, 1.8 * x + rng.normal(0, 2, x.size), "o", label="Singles")
plt.plot(x, 0.04 * x**2 + rng.normal(0, 2, x.size), "s", label="Coincidences")
plt.xlabel("Pump power (mW)")
plt.ylabel("Count rate (kHz)")
plt.legend(loc="upper left")
plt.savefig(os.path.join(out_dir, "lineplot.png"))


# 2D histogram with a colorbar: the frame shrinks so the colorbar label ends
# where the line plot's frame ends
plt.figure()
plt.hist2d(rng.normal(128, 25, 100000), rng.normal(128, 15, 100000), bins=64)
plt.xlabel("Pixel x (-)")
plt.ylabel("Pixel y (-)")
plt.colorbar(label="Counts (-)")
plt.savefig(os.path.join(out_dir, "hist2d_colorbar.png"))


# Twin y axes: same rule as the colorbar. Counts above 1000 get "(×10^3)" in
# the label instead of a x10^3 at the top of the axis
pixel = np.arange(256)

plt.figure()
plt.plot(pixel, 14 * np.exp(-((pixel - 51) ** 2) / 4), label="Ne")
plt.xlabel("Pixel (-)")
plt.ylabel("Ne, photon rate (kHz)")
ax2 = plt.twinx()
ax2.plot(pixel, 5000 * np.exp(-((pixel - 90) ** 2) / 4000), color="C1", label="LED")
ax2.set_ylabel("LED, counts (-)")
plt.savefig(os.path.join(out_dir, "twin_axes.png"))


# Line plot with insets: insets live inside the frame and change nothing.
# Their tick labels are smaller and fewer, or they would not fit
fig, ax = plt.subplots()
ax.plot(rng.random(10), rng.random(10) * 0.5, "o")
for x0, color in [(0.1, "C1"), (0.43, "C2"), (0.76, "C3")]:
    inset = ax.inset_axes([x0, 0.6, 0.2, 0.33])
    inset.plot(rng.random(5), rng.random(5), "--", color=color)
    inset.set(xlim=(0, 1), ylim=(0, 1), xticks=[0, 1], yticks=[0, 1])
    inset.tick_params(labelsize="small")
ax.set_xlabel("Position (mm)")
ax.set_ylabel("Signal (a.u.)")
plt.savefig(os.path.join(out_dir, "line_inserts.png"))


# Grids of subplots: the engine hands them to matplotlib's constrained layout,
# which keeps every label on the canvas. They do not share the fixed frame
fig, (ax1, ax2) = plt.subplots(1, 2)
ax1.plot(x, np.sqrt(x))
ax1.set_xlabel("Pump power (mW)")
ax1.set_ylabel("Rate (kHz)")
ax2.plot(x, x**2)
ax2.set_xlabel("Pump power (mW)")
ax2.set_ylabel("Rate (kHz)")
plt.savefig(os.path.join(out_dir, "two_panels.png"))

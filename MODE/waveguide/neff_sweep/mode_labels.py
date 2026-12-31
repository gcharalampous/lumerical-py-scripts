#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ----------------------------------------------------------------------------
# @author: Georgios Gcharalampous (gcharalampous)
# version ='1.0'
# ---------------------------------------------------------------------------
"""
No user-inputs are required.

Shared helpers for the neff sweeps: read the FDE modes at each sweep point and
give them physical names (TE1, TE2, ..., TM1, ...).

The FDE solver numbers its modes ("mode1", "mode2", ...) by neff at each sweep
point. When two neff curves cross, the solver numbers swap, so a curve plotted
per solver number jumps between two physical modes. Naming the modes at each
point by polarization and neff order gives one smooth curve per physical mode.

Naming rules at each sweep point:
    1. Modes with neff <= max(clad_index, box_index) + 1e-3 are not guided and
       get no name.
    2. A mode is TE if its "TE polarization fraction" is > 0.5, otherwise TM.
    3. Within each polarization, modes are numbered by descending neff.

The names are reliable only for a strip waveguide. In a rib (slab_thickness > 0)
TE and TM really mix, and slab modes sit above the cladding index.
"""

import matplotlib.pyplot as plt
import numpy as np

from MODE.waveguide.user_inputs.user_materials import box_index, clad_index, slab_index
from MODE.waveguide.user_inputs.user_simulation_parameters import slab_thickness, wavelength

# Margin above the cladding index below which a mode is not counted as guided
GUIDED_MARGIN = 1e-3

# A mode with a TE fraction inside this range is counted as mixed (TE/TM hybrid)
MIXED_RANGE = (0.2, 0.8)

# Matplotlib figure numbers. The variations scripts draw on figure 2.
NEFF_FIGURE = 1
TE_FRACTION_FIGURE = 3

# Font sizes (points) and figure size (pixels) of all the neff sweep figures
FONT_SIZE = 14
TICK_FONT_SIZE = 13
LEGEND_FONT_SIZE = 12
FIGURE_SIZE_PX = (800, 400)


def apply_plot_style():
    """Set the font sizes of all the neff sweep figures (FONT_SIZE and friends)."""
    plt.rcParams.update(
        {
            "font.size": FONT_SIZE,
            "axes.titlesize": FONT_SIZE,
            "axes.labelsize": FONT_SIZE,
            "xtick.labelsize": TICK_FONT_SIZE,
            "ytick.labelsize": TICK_FONT_SIZE,
            "legend.fontsize": LEGEND_FONT_SIZE,
        }
    )


def figure_size(dpi):
    """FIGURE_SIZE_PX in inches, for matplotlib's figsize."""
    return (FIGURE_SIZE_PX[0] / dpi, FIGURE_SIZE_PX[1] / dpi)


def sweep_values(start, stop, step):
    """Return the sweep values from start to stop, both included."""
    num_points = int(round((stop - start) / step)) + 1
    return np.linspace(start, stop, num_points)


def guided_cutoff():
    """Return the neff a mode must exceed to be counted as guided."""
    return max(clad_index, box_index) + GUIDED_MARGIN


def slab_te_neff():
    """Return neff of the fundamental TE mode of the slab alone (no core).

    In a rib, modes below this value are slab modes, or can leak sideways into the slab.
    """
    k0 = 2 * np.pi / wavelength
    low, high = max(box_index, clad_index) + 1e-9, slab_index - 1e-9
    for _ in range(100):
        n = (low + high) / 2
        kappa = k0 * np.sqrt(slab_index**2 - n**2)
        phase = sum(
            np.arctan(k0 * np.sqrt(n**2 - side**2) / kappa) for side in (box_index, clad_index)
        )
        # The phase condition kappa * thickness = phase is crossed once, from above
        if kappa * slab_thickness > phase:
            low = n
        else:
            high = n
    return low


def warn_if_slab():
    """Print a warning when the mode names are not reliable (rib waveguide)."""
    if slab_thickness > 0:
        print(
            "WARNING: slab_thickness = {:.3f} um > 0. In a rib waveguide TE and TM can "
            "really mix, and slab modes sit above the cladding index, so the TE/TM mode "
            "names are not reliable. Check the TE fraction panel.".format(slab_thickness * 1e6)
        )


def read_modes(mode, num_modes, n_found=None):
    """Read neff and TE fraction of the solver modes at one sweep point.

    Returns two arrays of length num_modes. Entries for modes the solver did not
    return are NaN.

    n_found is the value returned by mode.findmodes(), if known.
    """
    neff = np.full(num_modes, np.nan, dtype=complex)
    te_frac = np.full(num_modes, np.nan)

    try:
        n_available = int(n_found) if n_found is not None else num_modes
    except (TypeError, ValueError):
        n_available = num_modes
    n_available = min(n_available, num_modes)

    for m in range(1, n_available + 1):
        name = "FDE::data::mode" + str(m)
        try:
            neff[m - 1] = complex(np.ravel(mode.getdata(name, "neff"))[0])
            te_frac[m - 1] = float(np.ravel(mode.getdata(name, "TE polarization fraction"))[0])
        except Exception:
            # The solver found fewer modes than requested
            neff[m - 1] = np.nan
            te_frac[m - 1] = np.nan
            break

    if n_available < num_modes or np.isnan(te_frac).any():
        print(
            "Note: findmodes() returned {} of {} requested modes.".format(
                int(np.sum(~np.isnan(te_frac))), num_modes
            )
        )

    return neff, te_frac


def label_modes(neff_array, te_frac_array, cutoff=None):
    """Name the solver modes at each sweep point.

    neff_array, te_frac_array: shape (num_points, num_modes), NaN where missing.

    Returns a list (one per sweep point) of lists (one per solver mode) holding
    the name ("TE1", "TM2", ...) or None for a mode that is missing or not guided.
    """
    if cutoff is None:
        cutoff = guided_cutoff()

    neff_array = np.atleast_2d(neff_array)
    te_frac_array = np.atleast_2d(te_frac_array)
    labels = []

    for neff_row, te_row in zip(neff_array, te_frac_array):
        row_labels = [None] * len(neff_row)
        candidates = {"TE": [], "TM": []}
        for m, (n, te) in enumerate(zip(neff_row, te_row)):
            if np.isnan(te) or np.isnan(np.real(n)) or np.real(n) <= cutoff:
                continue
            pol = "TE" if te > 0.5 else "TM"
            candidates[pol].append(m)
        for pol, modes in candidates.items():
            modes.sort(key=lambda m: -np.real(neff_row[m]))
            for order, m in enumerate(modes, start=1):
                row_labels[m] = pol + str(order)
        labels.append(row_labels)

    return labels


def _name_key(name):
    # TE1, TM1, TE2, TM2, ...
    return (int(name[2:]), name[:2])


def named_curves(neff_array, labels):
    """Return {name: neff vs sweep value}, NaN where that mode is not guided."""
    neff_array = np.atleast_2d(neff_array)
    names = sorted({n for row in labels for n in row if n is not None}, key=_name_key)
    curves = {}
    for name in names:
        curve = np.full(neff_array.shape[0], np.nan, dtype=complex)
        for i, row in enumerate(labels):
            if name in row:
                curve[i] = neff_array[i, row.index(name)]
        curves[name] = curve
    return curves


def named_gradient(curve, x):
    """d(curve)/dx, computed separately on each stretch of consecutive guided points.

    Points that are not guided stay NaN, and a stretch of one point gives NaN.
    """
    curve = np.asarray(curve)
    grad = np.full(curve.shape, np.nan, dtype=curve.dtype)
    valid = ~np.isnan(curve)
    i = 0
    while i < len(curve):
        if not valid[i]:
            i += 1
            continue
        j = i
        while j < len(curve) and valid[j]:
            j += 1
        if j - i >= 2:
            grad[i:j] = np.gradient(curve[i:j], x[i:j])
        i = j
    return grad


def find_crossings(x, neff_array, te_frac_array, labels):
    """Find where a TE mode and a TM mode change order in neff.

    For each TE/TM pair of named curves, a crossing is where TE - TM changes sign
    between two neighboring sweep points where both modes are named (one point in
    between may be missing); its position is interpolated linearly.

    Each crossing is classified from the TE fraction of the two modes at the two
    points around it:
        "crossing": both modes stay pure (TE fraction outside MIXED_RANGE). The
            solver modes swap suddenly: the modes do not couple, no conversion.
        "anticrossing": a mode is mixed (TE fraction inside MIXED_RANGE). The
            modes couple and repel: a slow taper converts one into the other.
            "gap" is the smallest neff difference between the two modes at the
            sampled points near it, an upper bound on the true minimum gap.

    A coarse sweep can step over a narrow anticrossing and make it look like a
    crossing. Refine the sweep around a crossing to be sure.

    Returns a list of dicts sorted by position, with keys
    "te", "tm", "x", "kind", "gap", "te_frac" (TE fraction of the TE and TM modes
    at the point before and the point after).
    """
    x = np.asarray(x, dtype=float)
    neff_array = np.atleast_2d(neff_array)
    te_frac_array = np.atleast_2d(te_frac_array)
    curves = {k: np.real(v) for k, v in named_curves(neff_array, labels).items()}
    te_names = [n for n in curves if n.startswith("TE")]
    tm_names = [n for n in curves if n.startswith("TM")]

    def frac(i, name):
        return te_frac_array[i, labels[i].index(name)]

    crossings = []
    for te in te_names:
        for tm in tm_names:
            diff = curves[te] - curves[tm]
            # Points where both modes are named. Inside an anticrossing both hybrids
            # can fall on the same side of 0.5 at one point, which leaves one name
            # missing there, so one missing point between two valid ones is allowed.
            valid = np.where(~np.isnan(diff))[0]
            for i, j in zip(valid[:-1], valid[1:]):
                d0, d1 = diff[i], diff[j]
                if j - i > 2 or np.sign(d0) == np.sign(d1):
                    continue
                x_cross = x[i] + (x[j] - x[i]) * d0 / (d0 - d1)

                fracs = (frac(i, te), frac(i, tm), frac(j, te), frac(j, tm))
                mixed = j > i + 1 or any(MIXED_RANGE[0] < f < MIXED_RANGE[1] for f in fracs)

                window = np.abs(diff[max(i - 1, 0) : j + 2])
                gap = float(np.nanmin(window)) if mixed else np.nan

                crossings.append(
                    {
                        "te": te,
                        "tm": tm,
                        "x": x_cross,
                        "kind": "anticrossing" if mixed else "crossing",
                        "gap": gap,
                        "te_frac": fracs,
                    }
                )

    crossings.sort(key=lambda c: c["x"])
    return crossings


def print_crossings(crossings, quantity, unit="um"):
    """Print the crossings found by find_crossings."""
    if not crossings:
        print("No TE/TM crossings found in the {} sweep.".format(quantity))
        return
    print("TE/TM crossings in the {} sweep:".format(quantity))
    for c in crossings:
        te0, tm0, te1, tm1 = c["te_frac"]
        where = "  {} / {} at {} = {:.3f} {}".format(c["te"], c["tm"], quantity, c["x"], unit)
        fracs = "TE frac {}: {:.2f} -> {:.2f}, {}: {:.2f} -> {:.2f}".format(
            c["te"], te0, te1, c["tm"], tm0, tm1
        )
        line = "{:<34}{:<14}{}".format(where, c["kind"], fracs)
        if c["kind"] == "anticrossing":
            line += "  (gap <= {:.4f})".format(c["gap"])
        print(line)
    print(
        "  crossing: the modes swap suddenly and do not couple (no conversion).\n"
        "  anticrossing: the modes are mixed and repel; a slow taper converts one into the other.\n"
        "  A coarse step can hide a narrow anticrossing: refine the sweep around it to be sure."
    )


def mode_colors(names):
    """One fixed color and line style per mode name."""
    cmap = plt.get_cmap("tab10")
    styles = {}
    for k, name in enumerate(sorted(names, key=_name_key)):
        styles[name] = {
            "color": cmap(k % 10),
            "linestyle": "-" if name.startswith("TE") else "--",
        }
    return styles


def _mark_crossings(ax, crossings):
    # Gray dotted line for a crossing, red dashed line for an anticrossing
    for c in crossings or []:
        if c["kind"] == "anticrossing":
            ax.axvline(c["x"], color="red", linestyle="--", linewidth=0.8)
        else:
            ax.axvline(c["x"], color="gray", linestyle=":", linewidth=0.8)


def plot_named_neff(x_um, neff_array, labels, xlabel, title, figsize, dpi, crossings=None):
    """Plot neff per named mode (TE1, TE2, ..., TM1, ...) in figure NEFF_FIGURE.

    Crossings from find_crossings (in the same units as x_um) are marked with
    vertical lines: gray dotted for a crossing, red dashed for an anticrossing.

    Returns the figure.
    """
    curves = named_curves(neff_array, labels)
    styles = mode_colors(curves.keys())

    fig = plt.figure(NEFF_FIGURE, figsize=figsize, dpi=dpi)
    fig.clf()
    ax = fig.gca()

    _mark_crossings(ax, crossings)
    for name, curve in curves.items():
        ax.plot(x_um, np.real(curve), marker="o", markersize=3, label=name, **styles[name])
    ax.axhline(clad_index, color="gray", linestyle=":", label="cladding")
    if slab_thickness > 0:
        ax.axhline(slab_te_neff(), color="gray", linestyle="--", label="slab alone")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("neff")
    ax.set_title(title)
    ax.grid(True, which="both")
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0))

    fig.tight_layout()
    return fig


def plot_te_fraction(x_um, te_frac_array, labels, xlabel, title, figsize, dpi, crossings=None):
    """Plot the TE fraction per solver mode number in figure TE_FRACTION_FIGURE.

    A point is shown only where that solver mode is guided. A sudden swap between
    two solver modes is a crossing; a gradual change through 0.5 is real mixing.

    Returns the figure.
    """
    te_frac_array = np.array(np.atleast_2d(te_frac_array), dtype=float)
    guided = np.array([[name is not None for name in row] for row in labels])
    te_frac_array[~guided] = np.nan

    fig = plt.figure(TE_FRACTION_FIGURE, figsize=figsize, dpi=dpi)
    fig.clf()
    ax = fig.gca()

    _mark_crossings(ax, crossings)
    for m in range(te_frac_array.shape[1]):
        ax.plot(x_um, te_frac_array[:, m], "-o", markersize=3, label="M-" + str(m + 1))
    ax.axhline(0.5, color="gray", linestyle=":")
    ax.set_ylim(-0.05, 1.05)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("TE fraction")
    ax.set_title(title + "\nSudden swap = crossing, gradual change through 0.5 = real mixing")
    ax.grid(True, which="both")
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0))

    fig.tight_layout()
    return fig

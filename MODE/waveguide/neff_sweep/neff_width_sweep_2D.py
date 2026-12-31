#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ----------------------------------------------------------------------------
# @author: Georgios Gcharalampous (gcharalampous)
# version ='1.0'
# ---------------------------------------------------------------------------
"""
No user-inputs are required.

The scripts sweeps the width of the waveguide and calculates the effective
index for the number of modes you defined.

The solver numbers its modes by neff at each width, so the numbers swap where
two neff curves cross. The modes are therefore named at each width (TE1, TE2,
..., TM1, ...) and plotted per name. A second figure shows the TE fraction of
each solver mode: a sudden swap is a crossing, a gradual change through 0.5 is
real TE/TM mixing.

The TE/TM crossings are printed and marked on the figure: gray dotted lines for
crossings (no coupling), red dashed lines for anticrossings (the modes couple and
a slow taper converts one into the other).

With disk_enable = True the outer (right) edge of the core stays at x = 0 and the
core grows to the left, over the slab. Each width is first solved straight to find
the guided modes. If bend_waveguide = True, each of them is then solved again in
the bend, with the boundaries of the user file. The modes are followed by neff, not
by polarization, because TE and TM mix at an anticrossing. The bend loss is plotted
in a third figure.

For a disk, the neff figure shows continuous curves colored by TE fraction, because the
mode names swap at an anticrossing although the curves do not cross. The smallest gap
between the two mixing modes is printed.

The file names hold the radius (with a bend) and the width range, so that sweeps do not
overwrite each other, e.g. 'neff_width_sweep_R5um_0.30-1.10um.csv'. A rib also has its
slab thickness in the name, e.g. 'neff_width_sweep_slab90nm_...'. Two sweeps with the
same radius and range, but another step, still do.
"""

# ----------------------------------------------------------------------------
# Imports from user files
# ---------------------------------------------------------------------------
# Import necessary modules
import csv
from itertools import combinations

import lumapi
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

from MODE.waveguide.fde_region import add_fde_region
from MODE.waveguide.neff_sweep.mode_labels import (
    NEFF_FIGURE,
    apply_plot_style,
    figure_size,
    find_crossings,
    guided_cutoff,
    label_modes,
    mode_colors,
    named_curves,
    plot_named_neff,
    plot_te_fraction,
    print_crossings,
    read_modes,
    slab_te_neff,
    sweep_values,
    warn_if_slab,
)

# Import user-defined input parameters
from MODE.waveguide.user_inputs.user_sweep_parameters import *
from MODE.waveguide.waveguide_render import *
from project_layout import setup

spec, out, templates = setup("mode.waveguide", __file__)

# Font sizes of the figures (set in mode_labels.py)
apply_plot_style()

# ------------------------- No inputs are required ---------------------------

# Sweep values, stop included
wg_width_array = sweep_values(wg_width_start, wg_width_stop, wg_width_step)

# Bent modes of a disk
MIN_CORE_FRACTION = 0.2  # A mode with less |E|^2 in the core is a cladding mode
MAX_NEFF_SHIFT = 0.05  # A mode further than this from its guess is another mode
LOSS_FIGURE = 4  # Matplotlib figure number, not used by mode_labels.py


def set_disk_width(mode, width):
    """Set the core width, keeping the outer edge of the core at x = 0."""
    for name in ("waveguide", "mesh"):
        mode.setnamed(name, "x span", width)
        mode.setnamed(name, "x", -width / 2)


def core_fraction(mode, name, width):
    """Return the fraction of |E|^2 inside the core (x = -width to 0)."""
    x = np.ravel(mode.getdata(name, "x"))
    y = np.ravel(mode.getdata(name, "y"))
    weight = np.real(np.squeeze(mode.getelectric(name)))
    weight = weight * np.gradient(x)[:, None] * np.gradient(y)[None, :]
    in_core = ((x >= -width) & (x <= 0))[:, None] & ((y >= 0) & (y <= wg_thickness))[None, :]
    return weight[in_core].sum() / weight.sum()


def match_modes(found, guesses):
    """Match the bent modes to the guesses. Return {guess number: mode}.

    Both lists are in descending neff and keep their order. As many modes as possible
    are matched, then the total neff difference is minimized.
    """
    for count in range(min(len(found), len(guesses)), 0, -1):
        options = []
        for modes in combinations(found, count):
            for numbers in combinations(range(len(guesses)), count):
                shifts = [abs(m[0].real - guesses[g]) for m, g in zip(modes, numbers)]
                if max(shifts) < MAX_NEFF_SHIFT:
                    options.append((sum(shifts), numbers, modes))
        if options:
            _, numbers, modes = min(options, key=lambda option: option[0])
            return dict(zip(numbers, modes))
    return {}


def solve_disk_modes(mode, width, offsets=None):
    """Find the guided modes of a disk (one-sided slab) at one width.

    Searching the bend from the maximum index finds cladding modes at the outer
    boundary, or nothing with a thick PML. So the straight waveguide is solved first,
    and the neff of each guided mode there gives the index guess for the bend.

    The guess assumes that the mode sits at the core center. In a wide core it moves to
    the outer edge instead, so the guess gets worse with the width. offsets (length
    num_modes, zeros at the first width) corrects it: it holds bent neff - guess of each
    mode at the previous width, and is updated here.

    Returns neff, TE fraction and loss in dB/m (length num_modes, in descending neff,
    NaN where no mode is found).
    """
    neff = np.full(num_modes, np.nan, dtype=complex)
    te_frac = np.full(num_modes, np.nan)
    loss = np.full(num_modes, np.nan)

    # Straight waveguide. Metal boundaries: guided modes do not reach them.
    mode.switchtolayout()
    set_disk_width(mode, width)
    mode.setnamed("FDE", "bent waveguide", False)
    for boundary in ("x max bc", "y max bc", "y min bc"):
        mode.setnamed("FDE", boundary, "Metal")
    mode.setnamed("FDE", "number of trial modes", num_modes)
    mode.setnamed("FDE", "use max index", True)
    mode.run()
    straight_neff, straight_te = read_modes(mode, num_modes, mode.findmodes())
    guided = np.real(straight_neff) > guided_cutoff()

    if not bend_waveguide:
        neff[guided], te_frac[guided], loss[guided] = straight_neff[guided], straight_te[guided], 0
        return neff, te_frac, loss

    # neff in the bend refers to x = 0, but the mode sits near the core center
    straight = np.sort(np.real(straight_neff[guided]))[::-1]
    centered = straight * (1 - width / 2 / bend_radius)
    if offsets is None:
        offsets = np.zeros(num_modes)
    guesses = centered + offsets[: len(centered)]

    found = []
    for guess in guesses:
        mode.switchtolayout()
        mode.setnamed("FDE", "bent waveguide", True)
        mode.setnamed("FDE", "bend radius", bend_radius)
        mode.setnamed("FDE", "x max bc", fde_xmax_boundary)
        mode.setnamed("FDE", "y max bc", fde_ymax_boundary)
        mode.setnamed("FDE", "y min bc", fde_ymin_boundary)
        if "PML" in (fde_xmax_boundary, fde_ymax_boundary, fde_ymin_boundary):
            mode.setnamed("FDE", "pml layers", fde_pml_layers)
        mode.setnamed("FDE", "number of trial modes", 4)
        mode.setnamed("FDE", "use max index", False)
        mode.setnamed("FDE", "n", guess)
        mode.run()

        for k in range(1, int(mode.findmodes()) + 1):
            name = "FDE::data::mode" + str(k)
            n = complex(np.ravel(mode.getdata(name, "neff"))[0])
            # Two searches can return the same mode
            if any(abs(n.real - m[0].real) < 1e-6 for m in found):
                continue
            if core_fraction(mode, name, width) > MIN_CORE_FRACTION:
                te = float(np.ravel(mode.getdata(name, "TE polarization fraction"))[0])
                found.append((n, te, float(np.real(np.ravel(mode.getdata(name, "loss"))[0]))))

    found.sort(key=lambda m: -m[0].real)
    matched = match_modes(found, guesses)
    for g, guess in enumerate(guesses):
        label = "  width {:.3f} um, straight neff {:.4f}: ".format(width * 1e6, straight[g])
        if g not in matched:
            print(label + "not found in the bend")
            continue
        neff[g], te_frac[g], loss[g] = matched[g]
        offsets[g] = neff[g].real - centered[g]
        print(
            label
            + "bent neff {:.4f}, TE fraction {:.2f}, loss {:.3g} dB/m = {:.3g} dB per 90 deg".format(
                neff[g].real, te_frac[g], loss[g], loss[g] * np.pi / 2 * bend_radius
            )
        )

    return neff, te_frac, loss


def save_sweep(file_name, widths, neff, te_frac, loss, labels):
    """Save every mode that was found, one row per mode."""
    with open(file_name, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["width_um", "name", "neff", "te_fraction", "loss_dB_m", "loss_dB_90deg"])
        for i, width in enumerate(widths):
            for m in np.where(~np.isnan(te_frac[i]))[0]:
                row = ["{:.6g}".format(width * 1e6), labels[i][m], neff[i, m].real, te_frac[i, m]]
                writer.writerow(row + [loss[i, m], loss[i, m] * np.pi / 2 * bend_radius])


def find_anticrossings(widths, neff, te_frac):
    """Find where two neighboring modes exchange their polarization, and their gap.

    The modes are in descending neff at each width, so each column is one continuous
    curve. Returns a list of dicts with keys "upper" (column of the upper mode), "x"
    (width in um of the smallest sampled gap), "gap", "index" and "at_edge" (True when
    the smallest gap is at the end of the sweep, so the real one can be outside).
    """
    found = []
    for m in range(neff.shape[1] - 1):
        both = np.where(~np.isnan(te_frac[:, m]) & ~np.isnan(te_frac[:, m + 1]))[0]
        difference = te_frac[both, m] - te_frac[both, m + 1]
        if len(both) < 2 or difference.min() >= 0 or difference.max() <= 0:
            continue
        gaps = np.real(neff[both, m] - neff[both, m + 1])
        k = int(np.argmin(gaps))
        found.append(
            {
                "upper": m,
                "x": widths[both[k]] * 1e6,
                "gap": gaps[k],
                "index": both[k],
                "at_edge": k in (0, len(both) - 1),
            }
        )
    return found


def print_anticrossings(anticrossings, te_frac):
    """Print the anticrossings found by find_anticrossings."""
    if not anticrossings:
        print("No anticrossing found in the width sweep.")
    for a in anticrossings:
        i, m = a["index"], a["upper"]
        print(
            "Anticrossing of modes {} and {}: smallest gap {:.4f} at width {:.3f} um "
            "(TE fraction {:.2f} / {:.2f})".format(
                m + 1, m + 2, a["gap"], a["x"], te_frac[i, m], te_frac[i, m + 1]
            )
        )
        if a["at_edge"]:
            print("  The smallest gap is at the end of the sweep: extend the width range.")


def plot_disk_neff(widths, neff, te_frac, title, anticrossings):
    """Plot neff as continuous curves colored by TE fraction. Returns the figure.

    With an anticrossing, a second panel shows only its two modes.
    """
    x, neff = widths * 1e6, np.real(neff)
    te_colors = LinearSegmentedColormap.from_list("te", ["#f47230", "#b0b0b0", "#257de0"])
    panels = [range(neff.shape[1])] + [(a["upper"], a["upper"] + 1) for a in anticrossings[:1]]

    width, height = figure_size(my_dpi)
    fig, axes = plt.subplots(
        1,
        len(panels),
        num=NEFF_FIGURE,
        clear=True,
        squeeze=False,
        figsize=(width * (1 + 0.6 * (len(panels) - 1)), height),
        dpi=my_dpi,
        constrained_layout=True,
    )
    for ax, modes in zip(axes[0], panels):
        for m in modes:
            ax.plot(x, neff[:, m], color="0.6", linewidth=1.5, zorder=1)
            points = ax.scatter(
                x, neff[:, m], c=te_frac[:, m], cmap=te_colors, vmin=0, vmax=1, s=36, zorder=2
            )
            last = np.where(~np.isnan(neff[:, m]))[0]
            if len(last):
                ax.annotate(
                    "mode " + str(m + 1),
                    (x[last[-1]], neff[last[-1], m]),
                    # The lowest curve has its name below, to keep it off the others
                    xytext=(-4, -7 if m == modes[-1] and len(modes) > 1 else 7),
                    textcoords="offset points",
                    ha="right",
                    va="top" if m == modes[-1] and len(modes) > 1 else "bottom",
                )
        ax.set_xlabel("width (um)")
        ax.grid(True, color="0.9")
        ax.set_axisbelow(True)
        ax.margins(y=0.12)
    axes[0, 0].axhline(clad_index, color="gray", linestyle=":", zorder=0)
    axes[0, 0].annotate(
        "cladding", (0.02, clad_index), xycoords=("axes fraction", "data"), va="bottom"
    )
    axes[0, 0].set_ylabel("neff")
    axes[0, 0].set_title(title)

    if anticrossings:
        a = anticrossings[0]
        ends = [neff[a["index"], a["upper"] + k] for k in (0, 1)]
        ax = axes[0, 1]
        ax.annotate("", (a["x"], ends[0]), (a["x"], ends[1]), arrowprops=dict(arrowstyle="<->"))
        ax.set_title("anticrossing at {:.3f} um, gap {:.4f}".format(a["x"], a["gap"]))
    fig.colorbar(points, ax=axes[0].tolist(), label="TE fraction")
    return fig


def plot_loss(widths, loss, labels, title, anticrossings):
    """Plot the bend loss per named mode. Returns the figure."""
    curves = named_curves(loss, labels)
    styles = mode_colors(curves.keys())
    fig = plt.figure(LOSS_FIGURE, figsize=figure_size(my_dpi), dpi=my_dpi)
    fig.clf()
    ax = fig.gca()
    for a in anticrossings:
        ax.axvline(a["x"], color="red", linestyle="--", linewidth=0.8)
    for name, curve in curves.items():
        ax.semilogy(
            widths * 1e6, np.real(curve), marker="o", markersize=3, label=name, **styles[name]
        )
    ax.set_xlabel("width (um)")
    ax.set_ylabel("bend loss (dB/m)")
    ax.set_title(title)
    ax.grid(True, which="both")
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0))
    fig.tight_layout()
    return fig


def width_text(width):
    """Width in um for the file names, with 2 decimals, or 3 when they are needed."""
    text = "{:.3f}".format(width * 1e6)
    return text[:-1] if text.endswith("0") else text


def report_sweep(widths, neff, te_frac, loss):
    """Name the modes, find where TE and TM mix, and save the table and the figures.

    Returns the mode names per width (see widthSweep).
    """
    bent = disk_enable and bend_waveguide
    # solve_disk_modes already drops the unguided modes. In a bend neff refers to x = 0,
    # so a core mode can have a neff below the cladding index.
    if disk_enable:
        cutoff = 0
    elif slab_thickness > 0:
        # Rib: the modes below the neff of the slab alone are not guided by the core
        cutoff = slab_te_neff()
    else:
        cutoff = guided_cutoff()
    labels = label_modes(neff, te_frac, cutoff=cutoff)

    title = "thickness " + str(np.round(wg_thickness * 1e6, 2)) + " um"
    prefix = "neff_width_sweep"
    if slab_thickness > 0 and not disk_enable:
        title += ", slab {:g} nm".format(slab_thickness * 1e9)
        prefix += "_slab{:g}nm".format(slab_thickness * 1e9)
    if bent:
        title += ", R = {:g} um".format(bend_radius * 1e6)
        prefix += "_R{:g}um".format(bend_radius * 1e6)
    suffix = "_{}-{}um".format(width_text(widths[0]), width_text(widths[-1]))
    save_sweep(str(out["root"] / (prefix + suffix + ".csv")), widths, neff, te_frac, loss, labels)

    style = dict(xlabel="width (um)", title=title, figsize=figure_size(my_dpi), dpi=my_dpi)
    figures = {}
    if disk_enable:
        anticrossings = find_anticrossings(widths, neff, te_frac)
        print_anticrossings(anticrossings, te_frac)
        marks = [{"x": a["x"], "kind": "anticrossing"} for a in anticrossings]
        figures[""] = plot_disk_neff(widths, neff, te_frac, title, anticrossings)
        if bent:
            figures["_loss"] = plot_loss(widths, loss, labels, title, anticrossings)
    else:
        # Find where TE and TM modes cross, and whether they couple (anticrossing)
        marks = find_crossings(widths * 1e6, neff, te_frac, labels)
        print_crossings(marks, "width")
        figures[""] = plot_named_neff(widths * 1e6, neff, labels, crossings=marks, **style)
    figures["_te_fraction"] = plot_te_fraction(
        widths * 1e6, te_frac, labels, crossings=marks, **style
    )

    # Save the figure files as .png
    for kind, fig in figures.items():
        file_name = prefix + kind + suffix + ".png"
        fig.savefig(str(out["figure_groups"]["Neff Sweep"] / file_name), dpi=my_dpi)
    print("Saved as " + prefix + suffix)
    return labels


def widthSweep(mode):
    """Sweep the waveguide width and name the modes at each width.

    Returns
        neff_array: (num_widths, num_modes) complex neff per solver mode, NaN if missing
        wg_width_array: the widths (m)
        polariz_frac: (num_widths, num_modes) TE polarization fraction per solver mode
        polariz_mode: per width, the name of each solver mode ("TE1", "TM1", ...) or
            None when it is missing or not guided
    """
    warn_if_slab()

    h, w = len(wg_width_array), num_modes
    neff = np.full((h, w), np.nan, dtype=complex)
    polariz_frac = np.full((h, w), np.nan)
    loss = np.full((h, w), np.nan)
    offsets = np.zeros(num_modes)

    for wd in range(0, len(wg_width_array)):
        if disk_enable:
            neff[wd], polariz_frac[wd], loss[wd] = solve_disk_modes(
                mode, wg_width_array[wd], offsets
            )
        else:
            mode.switchtolayout()
            mode.setnamed("waveguide", "x span", wg_width_array[wd])
            mode.setnamed("mesh", "x span", wg_width_array[wd])

            # Run the simulation, create a mesh, and compute the modes
            mode.run()
            n_found = mode.findmodes()

            # Effective index and TE polarization fraction of each solver mode
            neff[wd], polariz_frac[wd] = read_modes(mode, num_modes, n_found)

        mode.redrawon()
        mode.save(str(out["lumerical"] / ("waveguide_mode_width_sweep_" + str(wd) + ".lms")))

    polariz_mode = report_sweep(wg_width_array, neff, polariz_frac, loss)

    return neff, wg_width_array, polariz_frac, polariz_mode


if __name__ == "__main__":
    with lumapi.MODE() as mode:
        # Disable Rendering
        mode.redrawoff()

        # Draw the waveguide structure using a custom function
        waveguide_draw(mode)

        # Add a finite-difference eigenmode (FDE) region to the simulation environment
        add_fde_region(mode)

        # Plots effective index with widths

        neff_array, wg_width_array, polariz_frac, polariz_mode = widthSweep(mode=mode)

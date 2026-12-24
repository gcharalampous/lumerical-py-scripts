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
"""

# ----------------------------------------------------------------------------
# Imports from user files
# ---------------------------------------------------------------------------
# Import necessary modules
import lumapi
import numpy as np

from MODE.waveguide.fde_region import add_fde_region
from MODE.waveguide.neff_sweep.mode_labels import (
    apply_plot_style,
    figure_size,
    find_crossings,
    label_modes,
    plot_named_neff,
    plot_te_fraction,
    print_crossings,
    read_modes,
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

    for wd in range(0, len(wg_width_array)):
        mode.switchtolayout()
        mode.setnamed("waveguide", "x span", wg_width_array[wd])
        mode.setnamed("mesh", "x span", wg_width_array[wd])

        # Run the simulation, create a mesh, and compute the modes, then save
        mode.run()
        n_found = mode.findmodes()
        mode.redrawon()
        mode.save(str(out["lumerical"] / ("waveguide_mode_width_sweep_" + str(wd) + ".lms")))

        # Effective index and TE polarization fraction of each solver mode
        neff[wd], polariz_frac[wd] = read_modes(mode, num_modes, n_found)

    # Name the modes at each width (TE1, TE2, ..., TM1, ...)
    polariz_mode = label_modes(neff, polariz_frac)

    # Find where TE and TM modes cross, and whether they couple (anticrossing)
    crossings = find_crossings(wg_width_array * 1e6, neff, polariz_frac, polariz_mode)
    print_crossings(crossings, "width")

    # Plot neff per named mode and TE fraction per solver mode, as two figures
    title = "thickness " + str(np.round(wg_thickness * 1e6, 2)) + " um"
    figsize = figure_size(my_dpi)
    fig_neff = plot_named_neff(
        wg_width_array * 1e6,
        neff,
        polariz_mode,
        xlabel="width (um)",
        title=title,
        figsize=figsize,
        dpi=my_dpi,
        crossings=crossings,
    )
    fig_te = plot_te_fraction(
        wg_width_array * 1e6,
        polariz_frac,
        polariz_mode,
        xlabel="width (um)",
        title=title,
        figsize=figsize,
        dpi=my_dpi,
        crossings=crossings,
    )

    # Save the figure files as .png
    figures = out["figure_groups"]["Neff Sweep"]
    fig_neff.savefig(str(figures / "neff_width_sweep.png"), dpi=my_dpi, format="png")
    fig_te.savefig(str(figures / "neff_width_sweep_te_fraction.png"), dpi=my_dpi, format="png")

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

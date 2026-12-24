#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ----------------------------------------------------------------------------
# @author: Georgios Gcharalampous (gcharalampous)
# version ='1.0'
# ---------------------------------------------------------------------------
"""
No user-inputs are required.

The scripts sweeps the height of the waveguide and calculates the effective
index for the number of modes you defined.

The solver numbers its modes by neff at each height, so the numbers swap where
two neff curves cross. The modes are therefore named at each height (TE1, TE2,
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

# Import necessary libraries and modules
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


def heightSweep(mode):
    """Sweep the waveguide height and name the modes at each height.

    Returns
        neff_array: (num_heights, num_modes) complex neff per solver mode, NaN if missing
        wg_height_array: the heights (m)
        polariz_frac_array: (num_heights, num_modes) TE polarization fraction per solver mode
        polariz_mode: per height, the name of each solver mode ("TE1", "TM1", ...) or
            None when it is missing or not guided
    """
    warn_if_slab()

    # Sweep values, stop included
    wg_height_array = sweep_values(wg_height_start, wg_height_stop, wg_height_step)

    h, w = len(wg_height_array), num_modes
    neff = np.full((h, w), np.nan, dtype=complex)
    polariz_frac = np.full((h, w), np.nan)

    # Loop over each waveguide height value and simulate the waveguide for each height
    for wd in range(0, len(wg_height_array)):
        mode.switchtolayout()
        mode.setnamed("waveguide", "y max", wg_height_array[wd])
        mode.setnamed("mesh", "y max", wg_height_array[wd])
        mode.run()
        mode.mesh()
        n_found = mode.findmodes()
        # Turn on redraw feature to update simulation layout
        mode.redrawon()
        mode.save(str(out["lumerical"] / ("waveguide_mode_height_sweep_" + str(wd) + ".lms")))

        # Effective index and TE polarization fraction of each solver mode
        neff[wd], polariz_frac[wd] = read_modes(mode, num_modes, n_found)

    # Name the modes at each height (TE1, TE2, ..., TM1, ...)
    polariz_mode = label_modes(neff, polariz_frac)

    # Find where TE and TM modes cross, and whether they couple (anticrossing)
    crossings = find_crossings(wg_height_array * 1e6, neff, polariz_frac, polariz_mode)
    print_crossings(crossings, "height")

    # Plot neff per named mode and TE fraction per solver mode, as two figures
    title = "width " + str(np.round(wg_width * 1e6, 2)) + " um"
    figsize = figure_size(my_dpi)
    fig_neff = plot_named_neff(
        wg_height_array * 1e6,
        neff,
        polariz_mode,
        xlabel="height (um)",
        title=title,
        figsize=figsize,
        dpi=my_dpi,
        crossings=crossings,
    )
    fig_te = plot_te_fraction(
        wg_height_array * 1e6,
        polariz_frac,
        polariz_mode,
        xlabel="height (um)",
        title=title,
        figsize=figsize,
        dpi=my_dpi,
        crossings=crossings,
    )

    # Turn on redraw feature to update simulation layout
    mode.redrawon()

    # Save the figure files as .png
    figures = out["figure_groups"]["Neff Sweep"]
    fig_neff.savefig(str(figures / "neff_height_sweep.png"), dpi=my_dpi, format="png")
    fig_te.savefig(str(figures / "neff_height_sweep_te_fraction.png"), dpi=my_dpi, format="png")

    return neff, wg_height_array, polariz_frac, polariz_mode


if __name__ == "__main__":
    with lumapi.MODE() as mode:
        # Disable Rendering
        mode.redrawoff()

        # Draw the waveguide structure using a custom function
        waveguide_draw(mode)

        # Add a finite-difference eigenmode (FDE) region to the simulation environment
        add_fde_region(mode)

        # Plots effective index with heights
        neff_array, wg_height_array, polariz_frac_array, polariz_mode = heightSweep(mode=mode)

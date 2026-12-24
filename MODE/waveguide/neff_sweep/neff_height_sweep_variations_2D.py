#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ----------------------------------------------------------------------------
# @author: Georgios Gcharalampous (gcharalampous)
# version ='1.0'
# ---------------------------------------------------------------------------
"""
No user-inputs are required.

The scripts calculates the effective index variations with the height for
each named mode (TE1, TE2, ..., TM1, ...).

It runs the height sweep of neff_height_sweep_2D.py first.
"""


# ----------------------------------------------------------------------------
# Imports from user files
# ---------------------------------------------------------------------------

import lumapi
import matplotlib.pyplot as plt
import numpy as np

from MODE.waveguide.fde_region import add_fde_region
from MODE.waveguide.neff_sweep.mode_labels import (
    apply_plot_style,
    figure_size,
    mode_colors,
    named_curves,
    named_gradient,
)

# Runs the module to calculate the neff vs height
from MODE.waveguide.neff_sweep.neff_height_sweep_2D import heightSweep

# Import user-defined input parameters
from MODE.waveguide.user_inputs.user_sweep_parameters import *
from MODE.waveguide.waveguide_render import *
from project_layout import setup

spec, out, templates = setup("mode.waveguide", __file__)

# Font sizes of the figures (set in mode_labels.py)
apply_plot_style()


# Plots the effective index variations as a function of height
if __name__ == "__main__":
    with lumapi.MODE() as mode:
        # Disable Rendering
        mode.redrawoff()

        # Draw the waveguide structure using a custom function
        waveguide_draw(mode)

        # Add a finite-difference eigenmode (FDE) region to the simulation environment
        add_fde_region(mode)

        neff_array, wg_height_array, polariz_frac, polariz_mode = heightSweep(mode=mode)

        # Plots the effective index variations as a function of height
        plt.figure(2, figsize=figure_size(my_dpi), dpi=my_dpi)

        # Derivative per named mode (TE1, TE2, ..., TM1, ...), not per solver mode
        # number: the solver numbers swap where two neff curves cross.
        curves = named_curves(neff_array, polariz_mode)
        styles = mode_colors(curves.keys())
        for name, curve in curves.items():
            dneff = named_gradient(curve, wg_height_array)
            plt.semilogy(
                wg_height_array * 1e6,
                np.real(dneff) * 1e-9,
                marker="o",
                markersize=3,
                label=name,
                **styles[name],
            )

        plt.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0))
        plt.ylim([1e-5, 1e-2])
        plt.xlabel("height (um)")
        plt.ylabel(r"$\partial(n_{eff})/\partial(h)\quad (nm^{-1})$")
        plt.title("width " + str(round(wg_width * 1e6, 2)) + " um")
        plt.grid(True, which="both")
        plt.tight_layout()

        # Save the figure files as .png
        file_name_plot = str(
            out["figure_groups"]["Neff Sweep"] / "neff_height_sweep_variations.png"
        )
        plt.savefig(file_name_plot, dpi=my_dpi, format="png")

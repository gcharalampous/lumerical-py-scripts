#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ----------------------------------------------------------------------------
# @author: Georgios Gcharalampous (gcharalampous)
# version ='1.0'
# ---------------------------------------------------------------------------
"""
User-inputs are required.

Inputs of 'convergence/convergence_test_2D.py'. The waveguide itself (indices,
thickness, wavelength, ...) and the solver settings under test come from
'user_materials.py' and 'user_simulation_parameters.py'.
"""

# Length units are in meters!

# 1. Cases to test: (bend radius, core width, mode numbers)
# Bend radius 0 is the straight waveguide. The mode numbers count the core modes of
# the straight waveguide by descending neff (1 = fundamental). Give two modes, e.g.
# (2, 3), to also test the neff gap between them, as in an anticrossing.
conv_cases = [
    (0, 0.48e-6, (1,)),
    (5e-6, 0.48e-6, (1,)),
]


# 2. Settings to test, one at a time. The current value is always added to the list.
# Include values finer than the current one, otherwise it cannot be judged.
conv_cell_scale = [0.67, 1.33, 1.67]  # Multiplies the current FDE cell density in x and y
conv_mesh_d = [10e-9, 2.5e-9]  # dx = dy of the mesh over the core
conv_pml_layers = [24, 48]  # Used only for a bend with a PML boundary
conv_span_x = [4e-6, 6e-6, 7e-6]  # Width of the FDE window
conv_span_y = [3e-6, 5e-6, 6e-6]  # Height of the FDE window, scaled about y = 0


# 3. Tolerances, against the finest value of each setting
conv_tol_neff = 1e-4  # Absolute
conv_tol_gap = 0.02  # Relative
conv_tol_loss = 0.05  # Relative

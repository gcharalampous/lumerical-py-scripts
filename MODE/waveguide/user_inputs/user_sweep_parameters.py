#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ----------------------------------------------------------------------------
# @author: Georgios Gcharalampous (gcharalampous)
# version ='1.0'
# ---------------------------------------------------------------------------
"""
User-inputs are required.

In this file, the user is rmust enter the parameters required to sweep.

The waveguide parameters to sweep are 'wg_thickness' and 'wg_width' .



               ^
               |
               |
               |                    -
            wg_width
        <--------------->
       +-------|--------+ ^
       |       |        | |
       |   waveguide    | | wg_thickness
       |       |        | |
   ------------|----------v--------------------->
          (0,0)|
               |
               |
               |

"""

wg_width_start = 0.10e-6  # Choose the start waveguide width 'wg_width_start'
# you want to start sweeping
wg_width_stop = 1.10e-6  # Choose the stop waveguide width 'wg_width_stop' you
# want to finish sweeping
wg_width_step = 0.05e-6  # Choose the step of each sweep 'wg_width_step'


wg_height_start = 0.05e-6  # Choose the start waveguide height 'wg_height_start'
# you want to start sweeping
wg_height_stop = 0.55e-6  # Choose the stop waveguide height 'wg_height_stop' you
# want to finish sweeping
wg_height_step = 0.05e-6  # Choose the step of each sweep 'wg_height_step'


# Applies for Radius and PIN Clear width sweeps
track_mode = "TE"  # Select the fundamental mode to track 'track_mode = 'TE' or 'TM'


PropagationLoss_dB_cm = 2.5  # Propagation loss for the Q-factor radius sweep in dB/cm
wg_radius_start = (
    4.50e-6  # Choose the start waveguide radius 'wg_radius_start' you want to start sweeping
)
wg_radius_stop = (
    10.0e-6  # Choose the stop waveguide radius 'wg_radius_stop' you  want to finish sweeping
)
wg_radius_step = 0.50e-6  # Choose the step of each sweep 'radius'


offset_P_start = 0.0e-6  # Choose the start clear width (offset) 'offset_P_start'
offset_P_stop = 2.25e-6  # Choose the stop clear width (offset) 'offset_P_stop'
offset_P_step = 0.250e-6  # Choose the step clear width (offset) 'offset_P_step'

offset_N_start = offset_P_start  # Choose the start clear width (offset) 'offset_N_start'
offset_N_stop = offset_P_stop  # Choose the stop clear width (offset) 'offset_N_stop'
offset_N_step = offset_P_step  # Choose the step clear width (offset) 'offset_N_step'


# Strip-to-rib taper: slab extension from each core edge (m). 0 is the strip.
# Use multiples of 'mesh_dx', with small steps where the slab is narrow.
taper_slab_extension = [
    x * 1e-9 for x in (0, 20, 40, 60, 80, 100, 130, 160, 200, 250, 300, 400, 500, 700, 1000, 1500)
]
taper_conversion = 1e-3  # Largest fraction of power allowed to leave the fundamental mode

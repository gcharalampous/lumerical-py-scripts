#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ----------------------------------------------------------------------------
# @author: Georgios Gcharalampous (gcharalampous)
# version ='1.0'
# ---------------------------------------------------------------------------
"""
No user-inputs are required.

The purpose of this script is to take the parameters from the
'simulation_parameters.py' file and render the FDE region


                                ^ y-axis
                                |
                                |
                                |
                                |
                                |
                              z o ------------- >  x-axis


                     +---------------------------------+
                     |  +---------------------------+  |
                     |  ||-------------------------||  |
                     |  ||       Claddding         ||  |
                     |  ||      +----------+       ||  |
                     |  ||      |          |       ||  |
                     |  ||      |   Core   |       ||  |
                     |  ||      |          |       ||  |
                     +--||-------------------------||--+
                     |  ||           Box           ||  |
                     +--||-------------------------||--+
                     |  ||                         ||  |
                     |  ||                     FDE ||  |
                     |  ||-------------------------||  |
                     |  +---------------------------+  |
                     |            Substrate            |
                     +---------------------------------+

The dimensions of the FDE and mesh region are defined from the
'user_simulation_parameters.py'.

Remember to leave enough space within your FDE region to allow
the modes to decay enough avoiding interfering with the simulation
boundaries.

"""
# ----------------------------------------------------------------------------
# Imports from user files
# ---------------------------------------------------------------------------

from MODE.waveguide.user_inputs.user_simulation_parameters import *

if pcm_layer_enable:
    mesh_y_max = wg_thickness + pcm_thickness
else:
    mesh_y_max = wg_thickness

# Center the mesh on the core: waveguide_render.py puts it at x = -wg_width to 0 for a disk
if disk_enable:
    mesh_x = -wg_width / 2
else:
    mesh_x = 0.0


def add_fde_region(mode):
    # Add the mesh and the FDE regions
    mode.addmesh()
    mode.addfde()

    configuration = (
        (
            "mesh",
            (
                ("dx", mesh_dx),
                ("dy", mesh_dy),
                ("x", mesh_x),
                ("y min", 0.0),
                ("x span", wg_width),
                ("y max", mesh_y_max),
            ),
        ),
        (
            "FDE",
            (
                ("x", 0.0),
                ("y", 0.0),
                ("z", 0.0),
                ("x span", simulation_span_x),
                ("y min", simulation_min_y),
                ("y max", simulation_max_y),
                ("mesh cells x", fde_mesh_cell_x),
                ("mesh cells y", fde_mesh_cell_y),
                ("x max bc", fde_xmax_boundary),
                ("y max bc", fde_ymax_boundary),
                ("y min bc", fde_ymin_boundary),
                ("pml layers", fde_pml_layers),
                ("solver type", "2D Z normal"),
                ("wavelength", wavelength),
                ("number of trial modes", num_modes),
                ("bent waveguide", bend_waveguide),
                ("bend radius", bend_radius),
                ("bend orientation", bend_orientation),
                ("use max index", use_max_index),
                ("n", guess_max_index),
            ),
        ),
    )

    # Populate the waveguide simulation region

    for obj, parameters in configuration:
        for k, v in parameters:
            if k == "n" and use_max_index:
                continue
            mode.setnamed(obj, k, v)

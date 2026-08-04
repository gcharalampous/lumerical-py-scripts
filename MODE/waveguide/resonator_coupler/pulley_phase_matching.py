#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ----------------------------------------------------------------------------
# @author: Georgios Gcharalampous (gcharalampous)
# version ='1.0'
# ---------------------------------------------------------------------------
"""
No user-inputs are required.

The scripts sweeps the radius of the waveguide, tracks the TE or TM fundamental
modes and calculates the neff while keeps the pulley gap constant.


!! You may change the FDE Boundaries, for tight radius set at least xmax to PML
"""

# ----------------------------------------------------------------------------
# Imports from user files
# ---------------------------------------------------------------------------
# Import necessary modules
import lumapi
import matplotlib.pyplot as plt
import numpy as np

from MODE.waveguide.fde_region import add_fde_region

# Import user-defined input parameters
from MODE.waveguide.user_inputs.user_sweep_parameters import *
from MODE.waveguide.waveguide_render import *
from project_layout import setup

spec, out, templates = setup("mode.waveguide", __file__)

# ------------------------- You may change the FDE Boundaries ---------------------------

# Waveguide width array for the bus waveguide to sweep
num_points = int((wg_width_stop - wg_width_start) / wg_width_step) + 1
wg_bus = np.linspace(wg_width_start, wg_width_stop, num_points)

# Ring waveguide properties
R_ring = bend_radius
wg_ring = wg_width





# Bus waveguide Radius
R_bus = R_ring + gap + (wg_ring + wg_bus) / 2







# Initialize empty 2D lists to store effective index and polarization fraction for each mode and width
h, w = len(wg_bus) + 1, num_modes
neff = [[0 for y in range(w)] for x in range(h)]
polariz_frac = [[0 for y in range(w)] for x in range(h)]
prop_loss = [[0 for y in range(w)] for x in range(h)]















def radiusSweep(mode):
    # Create an empty list for waveguide widths and use numpy to generate a list based on user-defined parameters
    neff_TE = []
    neff_TM = []

    # Nested for loop to iterate over each waveguide width and mode
    for r in range(0, len(wg_bus) + 1):
        mode.switchtolayout()

        if r == 0:
            mode.setanalysis("bent waveguide", 1)
            mode.setanalysis("bend radius", R_ring)
            # Set the ring waveguide width
            # The first element in the neff array belongs to the ring waveguide
            mode.setnamed("waveguide", "x span", wg_ring)
            mode.setnamed("mesh", "x span", wg_ring)
        else:
            mode.setanalysis("bent waveguide", 1)
            mode.setanalysis("bend radius", R_bus[r-1])
            # Set the bus waveguide width
            mode.setnamed("waveguide", "x span", wg_bus[r-1])
            mode.setnamed("mesh", "x span", wg_bus[r-1])

        # Set the Boundaries to PML
        mode.setnamed("FDE", "x max bc", "Metal")
        mode.setnamed("FDE", "y min bc", "Metal")
        mode.setnamed("FDE", "y max bc", "Metal")


        # Run the simulation, create a mesh, and compute the modes, then save
        mode.run()
        mode.findmodes()
        mode.redrawon()
        mode.save(str(out["lumerical"] / ("waveguide_mode_radius_sweep_" + str(r) + ".lms")))

        for m in range(1, num_modes + 1):
            # Get effective index and polarization fraction for each mode and store in corresponding 2D list
            neff[r][m - 1] = mode.getdata("FDE::data::mode" + str(m), "neff")
            polariz_frac[r][m - 1] = mode.getdata(
                "FDE::data::mode" + str(m), "TE polarization fraction"
            )
            prop_loss[r][m - 1] = mode.getdata("FDE::data::mode" + str(m), "loss")

            if polariz_frac[r][m - 1] > 0.5:  # identify the TE-like or TM-like modes
                if track_mode == "TE":
                    # Extract scalar value from neff array
                    neff_val = neff[r][m - 1]
                    if hasattr(neff_val, '__len__'):
                        neff_val = neff_val.flatten()[0]
                    neff_TE.append(neff_val)
                    break
            else:
                if track_mode == "TM":
                    # Extract scalar value from neff array
                    neff_val = neff[r][m - 1]
                    if hasattr(neff_val, '__len__'):
                        neff_val = neff_val.flatten()[0]
                    neff_TM.append(neff_val)
                    break

    # Calculate Angular Propagation Constants
    k0 = 2 * np.pi / wavelength

    print(f"neff_TE length: {len(neff_TE)}, neff_TE: {neff_TE}")
    print(f"neff_TM length: {len(neff_TM)}, neff_TM: {neff_TM}")
    print(f"R_bus length: {len(R_bus)}, R_bus: {R_bus}")
    print(f"wg_bus length: {len(wg_bus)}, wg_bus: {wg_bus}")

    if track_mode == "TE":
        # Ring Waveguide Angular Propagation Constants
        beta_ring = k0 * np.array(neff_TE[0]) * R_ring
        # Bus Waveguide Angular Propagation Constants
        neff_bus = np.array(neff_TE[1:])
        print(f"neff_bus shape: {neff_bus.shape}, type: {type(neff_bus)}")
        beta_bus = k0 * neff_bus.flatten() * R_bus
        print(f"beta_bus shape: {beta_bus.shape}")
        return beta_ring, beta_bus
    else:
        # Ring Waveguide Angular Propagation Constants
        beta_ring = k0 * np.array(neff_TM[0]) * R_ring
        # Bus Waveguide Angular Propagation Constants
        neff_bus = np.array(neff_TM[1:])
        print(f"neff_bus shape: {neff_bus.shape}, type: {type(neff_bus)}")
        beta_bus = k0 * neff_bus.flatten() * R_bus
        print(f"beta_bus shape: {beta_bus.shape}")
        return beta_ring, beta_bus


if __name__ == "__main__":
    with lumapi.MODE() as mode:
        # Disable Rendering
        mode.redrawoff()

        # Draw the waveguide structure using a custom function
        waveguide_draw(mode)

        # Add a finite-difference eigenmode (FDE) region to the simulation environment
        add_fde_region(mode)

        beta_ring, beta_bus = radiusSweep(mode=mode)

        if track_mode == "TE":
            print("beta_ring_TE:", beta_ring)
            print("beta_bus_TE:", beta_bus)
        else:
            print("beta_ring_TM:", beta_ring)
            print("beta_bus_TM:", beta_bus)
      
        # Plot beta_bus vs waveguide width
        plt.figure(1, figsize=(512 / my_dpi, 256 / my_dpi), dpi=my_dpi)
        plt.plot(wg_bus * 1e6, beta_bus, 'o-')
        plt.axhline(y=beta_ring, color='r', linestyle='--', label=f'Ring (width={wg_ring*1e6:.2f} μm, R={R_ring*1e6:.1f} μm)')
        plt.xlabel('Bus Waveguide Width (μm)')
        plt.ylabel('Angular Propagation Constant')
        # plt.title(f'Angular Propagation Constant vs Width ({track_mode} mode)')
        plt.legend()

        # Add secondary x-axis for bus radius
        ax1 = plt.gca()
        ax1.grid(True)
        ax2 = ax1.twiny()
        ax2.set_xlabel('Bus Radius (μm)')
        ax2.set_xlim(wg_bus[0] * 1e6, wg_bus[-1] * 1e6)
        ax2.set_xticks(wg_bus * 1e6)
        ax2.set_xticklabels([f'{r*1e6:.2f}' for r in R_bus], rotation=45, ha='left')
        plt.tight_layout()
        # Save the plot
        file_name_plot = str(out["figure_groups"]["Resonator Coupler"] / "pulley_phase_matching.png")
        plt.savefig(file_name_plot)
        plt.show()


        # Find intersection point where beta_bus crosses beta_ring
        beta_bus_flat = beta_bus.flatten()
        diff = beta_bus_flat - beta_ring
        # Find sign changes
        sign_changes = np.where(np.diff(np.sign(diff)))[0]
        
        if len(sign_changes) > 0:
            idx = sign_changes[0]
            # Linear interpolation to find exact intersection
            x1, x2 = wg_bus[idx], wg_bus[idx + 1]
            y1, y2 = beta_bus_flat[idx], beta_bus_flat[idx + 1]
            # Interpolate x where y = beta_ring
            x_intersect = x1 + (beta_ring - y1) * (x2 - x1) / (y2 - y1)
            # Calculate corresponding bus radius
            R_intersect = R_bus[idx] + (R_bus[idx + 1] - R_bus[idx]) * (x_intersect - x1) / (x2 - x1)
            
            print(f"\nIntersection point found:")
            print(f"  Bus waveguide width: {x_intersect*1e6:.3f} μm")
            print(f"  Bus radius: {R_intersect*1e6:.3f} μm")
            print(f"  Angular propagation constant: {beta_ring:.4f}")
        else:
            print("\nNo intersection point found in the sweep range.")

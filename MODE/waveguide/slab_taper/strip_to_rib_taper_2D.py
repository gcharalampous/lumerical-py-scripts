#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ----------------------------------------------------------------------------
# @author: Georgios Gcharalampous (gcharalampous)
# version ='1.0'
# ---------------------------------------------------------------------------
"""
No user-inputs are required.

Strip-to-rib taper: the core width 'wg_width' is constant, and the slab grows from the
core edges outwards (top view, s = slab extension on each side):

        strip                        rib
                          ___________________
                 ________/   slab, s(z)
        ________/_____________________________
                     core, wg_width
        ______________________________________
                \\________
                         \\___________________

The cross-section is solved at each s of 'taper_slab_extension'. From two neighboring s:
    K    = how fast the fundamental mode changes shape, sqrt(1 - |overlap|^2) / ds
    dneff = neff of the fundamental mode - neff of the next mode, whatever that mode is

The local power that leaves the fundamental mode is at most about (2 K s' / dbeta)^2,
with s' = ds/dz and dbeta = 2 pi dneff / wavelength. Setting it equal to
'taper_conversion' gives the steepest slope at each s, and so the shape s(z) and the
length. This is a design estimate, not a simulation of the propagation: check it with EME
or FDTD. It is usually too long, because the next mode is used even when the symmetry of
the taper keeps the fundamental mode from coupling to it.

Set 'slab_thickness' > 0 in 'user_simulation_parameters.py' before running.

Outputs: a table on the screen, 'strip_to_rib_taper.csv' and a figure in 'Slab Taper'.
"""

# ----------------------------------------------------------------------------
# Imports from user files
# ---------------------------------------------------------------------------
import csv
import time
from concurrent.futures import ProcessPoolExecutor

import lumapi
import matplotlib.pyplot as plt
import numpy as np

from MODE.waveguide.fde_region import add_fde_region
from MODE.waveguide.neff_sweep.mode_labels import apply_plot_style, figure_size, read_modes

# Import user-defined input parameters
from MODE.waveguide.user_inputs.user_sweep_parameters import *
from MODE.waveguide.waveguide_render import *
from project_layout import setup

spec, out, templates = setup("mode.waveguide", __file__)

# ------------------------- No inputs are required ---------------------------

NUM_SESSIONS = 4  # MODE sessions open at the same time (each uses licenses)
START_DELAY = 5  # Seconds between two starts: the sessions share one license settings file
TRIAL_MODES = 4
FINE_MESH = 0.5e-6  # The fine mesh covers the slab up to this distance from the core


def solve_part(part, extensions):
    """Solve some slab extensions in one session. Return {extension: (neff, TE frac, fields)}."""
    time.sleep(part * START_DELAY)
    results = {}
    with lumapi.MODE(hide=True) as mode:
        mode.redrawoff()
        waveguide_draw(mode)
        add_fde_region(mode)
        # The same grid at every extension, so that the fields can be compared
        mode.setnamed("mesh", "x span", wg_width + 2 * FINE_MESH)
        mode.setnamed("FDE", "number of trial modes", TRIAL_MODES)
        for s in extensions:
            mode.switchtolayout()
            mode.setnamed("slab", "enabled", s > 0)
            if s > 0:
                mode.setnamed("slab", "x min", -wg_width / 2 - s)
                mode.setnamed("slab", "x max", wg_width / 2 + s)
            mode.run()
            neff, te_frac = read_modes(mode, TRIAL_MODES, mode.findmodes())
            name = "FDE::data::mode1"
            fields = [np.squeeze(mode.getdata(name, c)) for c in ("Ex", "Ey", "Hx", "Hy")]
            x, y = (np.ravel(mode.getdata(name, c)) for c in ("x", "y"))
            area = np.gradient(x)[:, None] * np.gradient(y)[None, :]
            results[s] = (np.real(neff), te_frac, fields, area)
    return results


def solve_extensions(extensions):
    """Solve every slab extension, NUM_SESSIONS at a time."""
    results = {}
    with ProcessPoolExecutor(NUM_SESSIONS) as pool:
        parts = [extensions[k::NUM_SESSIONS] for k in range(NUM_SESSIONS)]
        for part in pool.map(solve_part, range(NUM_SESSIONS), parts):
            results.update(part)
    return results


def overlap(a, b):
    """Return the fraction of power that mode a puts into mode b."""

    def product(f, g):
        area = a[3]
        cross = f[0] * np.conj(g[3]) - f[1] * np.conj(g[2])
        cross = cross + np.conj(g[0]) * f[3] - np.conj(g[1]) * f[2]
        return np.sum(cross * area)

    f, g = a[2], b[2]
    return abs(product(f, g)) ** 2 / (product(f, f).real * product(g, g).real)


def design_taper(s, results):
    """Return K, dneff (both between the extensions) and z at each extension."""
    lost = np.array([1 - overlap(results[a], results[b]) for a, b in zip(s[:-1], s[1:])])
    k = np.sqrt(np.clip(lost, 0, None)) / np.diff(s)
    gap = np.array([results[a][0][0] - results[a][0][1] for a in s])
    gap = (gap[:-1] + gap[1:]) / 2
    dz_ds = 2 * k / (2 * np.pi / wavelength * gap) / np.sqrt(taper_conversion)
    z = np.concatenate([[0], np.cumsum(dz_ds * np.diff(s))])
    return k, gap, dz_ds, z


def plot_taper(s, neff, z):
    """Plot neff against the slab extension, and the taper shape s(z)."""
    width, height = figure_size(my_dpi)
    fig, axes = plt.subplots(
        1, 2, figsize=(width * 1.4, height), dpi=my_dpi, constrained_layout=True
    )
    axes[0].plot(s * 1e6, neff[:, 0], "-o", color="#2a78d6", linewidth=2, label="fundamental (TE1)")
    axes[0].plot(s * 1e6, neff[:, 1], "-o", color="#eb6834", linewidth=2, label="next mode")
    axes[0].set_xlabel("slab extension per side (um)")
    axes[0].set_ylabel("neff")
    axes[0].set_title("core {:g} nm, slab {:g} nm".format(wg_width * 1e9, slab_thickness * 1e9))
    axes[0].legend(loc="center right")
    axes[1].plot(z * 1e6, s * 1e6, "-o", color="#2a78d6", linewidth=2)
    axes[1].set_xlabel("z (um)")
    axes[1].set_ylabel("slab extension per side (um)")
    axes[1].set_title("shortest shape, conversion < {:g} %".format(taper_conversion * 100))
    for ax in axes:
        ax.grid(True, color="0.9")
        ax.set_axisbelow(True)
    return fig


if __name__ == "__main__":
    if slab_thickness <= 0 or bend_waveguide or disk_enable:
        raise SystemExit("Needs slab_thickness > 0, bend_waveguide = False, disk_enable = False")
    apply_plot_style()

    s = np.array(sorted(taper_slab_extension))
    results = solve_extensions(s.tolist())
    neff = np.array([results[e][0] for e in s])
    te_frac = np.array([results[e][1] for e in s])
    k, gap, dz_ds, z = design_taper(s, results)

    with open(str(out["root"] / "strip_to_rib_taper.csv"), "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["slab_extension_um", "neff_1", "neff_2", "te_fraction_2", "K_per_um", "z_um"]
        )
        for i in range(len(s)):
            row = ["{:.3f}".format(s[i] * 1e6)]
            row += ["{:.4f}".format(v) for v in (neff[i, 0], neff[i, 1], te_frac[i, 1])]
            row += ["{:.4f}".format(k[i] * 1e-6) if i < len(k) else "", "{:.3f}".format(z[i] * 1e6)]
            writer.writerow(row)
            print("s {:>6} um  neff {}  next {} (TE {})  K {:>7} /um  z {} um".format(*row))
    print(
        "Direct step strip -> rib, power kept in TE1: {:.4f}".format(
            overlap(results[s[0]], results[s[-1]])
        )
    )
    print(
        "Length for conversion < {:g} %: shaped {:.2f} um, linear {:.2f} um".format(
            taper_conversion * 100, z[-1] * 1e6, dz_ds.max() * (s[-1] - s[0]) * 1e6
        )
    )

    folder = out["figures"] / "Slab Taper"
    folder.mkdir(exist_ok=True)
    plot_taper(s, neff, z).savefig(str(folder / "strip_to_rib_taper.png"), dpi=my_dpi)

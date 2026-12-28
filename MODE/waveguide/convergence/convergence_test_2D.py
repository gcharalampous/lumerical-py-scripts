#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ----------------------------------------------------------------------------
# @author: Georgios Gcharalampous (gcharalampous)
# version ='1.0'
# ---------------------------------------------------------------------------
"""
No user-inputs are required. The cases, the tested values and the tolerances are set
in 'user_convergence_parameters.py'.

Convergence test of neff and bend loss. Each solver setting (FDE cells, core mesh, PML
layers, window width and height) is changed one at a time, with the others at the
values of 'user_simulation_parameters.py'. Every result is compared with the finest
value of the same setting.

neff and loss come from the same solve, but they are judged separately, because the
loss converges much more slowly. For a pair of modes the neff gap is judged too.

How the modes are followed:
    1. The straight waveguide is solved, and its core modes are numbered by neff.
    2. For a bend, neff * (1 + x_core / R) is the index guess of each mode.
    3. The modes nearest to the guesses, with enough light in the core, are kept.
       The polarization is not used, because TE and TM mix at an anticrossing.
    4. Every other solve looks for the modes nearest to the ones of step 3.

The straight waveguide is solved with Metal boundaries and has no bend loss, so only
its neff is tested. The same holds for a bend without a PML boundary in
'user_simulation_parameters.py', because nothing absorbs the light that leaks.

Outputs: a table on the screen, 'convergence_test.csv' and two figures.
"""

# ----------------------------------------------------------------------------
# Imports from user files
# ---------------------------------------------------------------------------
import csv
import time
from itertools import combinations

import lumapi
import matplotlib.pyplot as plt
import numpy as np

from MODE.waveguide.fde_region import add_fde_region
from MODE.waveguide.neff_sweep.mode_labels import apply_plot_style
from MODE.waveguide.user_inputs.user_convergence_parameters import *
from MODE.waveguide.user_inputs.user_simulation_parameters import *
from MODE.waveguide.waveguide_render import waveguide_draw
from project_layout import setup

spec, out, templates = setup("mode.waveguide", __file__)

# ------------------------- No inputs are required ---------------------------

MIN_CORE_FRACTION = 0.25  # A mode with less |E|^2 in the core is not a core mode
MAX_NEFF_SHIFT = 0.05  # A mode further than this from its guess is another mode
TRIAL_MODES = 6
SPAN_Y = simulation_max_y - simulation_min_y
BOUNDARIES = {
    "x max bc": fde_xmax_boundary,
    "y max bc": fde_ymax_boundary,
    "y min bc": fde_ymin_boundary,
}
HAS_PML = "PML" in BOUNDARIES.values()  # Without it a bend has no loss to test

# name: (axis label, current value, tested values, scale of the axis, finer is smaller)
SETTINGS = {
    "cells": ("FDE cells (x current)", 1.0, conv_cell_scale, 1, False),
    "mesh": ("core mesh dx = dy (nm)", mesh_dx, conv_mesh_d, 1e9, True),
    "pml": ("PML layers", fde_pml_layers, conv_pml_layers, 1, False),
    "span_x": ("window width (um)", simulation_span_x, conv_span_x, 1e6, False),
    "span_y": ("window height (um)", SPAN_Y, conv_span_y, 1e6, False),
}
CURRENT = {name: s[1] for name, s in SETTINGS.items()}


def core_center(width):
    """x of the core center: a disk has its outer edge at x = 0."""
    return -width / 2 if disk_enable else 0.0


def tested_values(name):
    """Tested values of a setting, current one included, from coarse to fine."""
    _, current, values, _, reverse = SETTINGS[name]
    others = [v for v in values if not np.isclose(v, current, rtol=1e-6, atol=0)]
    return sorted(others + [current], reverse=reverse)


def configure(mode, radius, width, settings):
    """Set the geometry, the boundaries and the solver settings of one solve."""
    mode.switchtolayout()
    for name in ("waveguide", "mesh"):
        mode.setnamed(name, "x span", width)
        mode.setnamed(name, "x", core_center(width))
    mode.setnamed("mesh", "dx", settings["mesh"])
    mode.setnamed("mesh", "dy", settings["mesh"])

    # The layers must extend past the window
    span = settings["span_x"]
    for name in ("cladding", "box", "substrate"):
        mode.setnamed(name, "x span", span + 4e-6)
    mode.setnamed("slab", "x min", -span / 2 - 2e-6)
    mode.setnamed("slab", "x max", 0.0 if disk_enable else span / 2 + 2e-6)

    # The cell size stays the same when only the window changes
    stretch_x, stretch_y = span / simulation_span_x, settings["span_y"] / SPAN_Y
    mode.setnamed("FDE", "x span", span)
    mode.setnamed("FDE", "y min", simulation_min_y * stretch_y)
    mode.setnamed("FDE", "y max", simulation_max_y * stretch_y)
    mode.setnamed(
        "FDE", "mesh cells x", int(round(fde_mesh_cell_x * stretch_x * settings["cells"]))
    )
    mode.setnamed(
        "FDE", "mesh cells y", int(round(fde_mesh_cell_y * stretch_y * settings["cells"]))
    )

    mode.setnamed("FDE", "bent waveguide", radius > 0)
    if radius > 0:
        mode.setnamed("FDE", "bend radius", radius)
    for boundary, kind in BOUNDARIES.items():
        mode.setnamed("FDE", boundary, kind if radius > 0 else "Metal")
    if radius > 0 and HAS_PML:
        mode.setnamed("FDE", "pml layers", int(settings["pml"]))


def solve_core_modes(mode, width, guess=None):
    """Return (neff, loss in dB/m, TE fraction, core fraction) of each core mode.

    The solver searches around guess, or from the maximum index when it is None.
    """
    mode.switchtolayout()
    mode.setnamed("FDE", "number of trial modes", TRIAL_MODES)
    mode.setnamed("FDE", "use max index", guess is None)
    if guess is not None:
        mode.setnamed("FDE", "n", float(guess))
    mode.save(str(out["lumerical"] / "convergence_test.lms"))
    mode.run()

    modes = []
    for k in range(1, int(mode.findmodes()) + 1):
        name = "FDE::data::mode" + str(k)
        neff, loss, te = [
            float(np.real(np.ravel(mode.getdata(name, quantity))[0]))
            for quantity in ("neff", "loss", "TE polarization fraction")
        ]
        x, y = np.ravel(mode.getdata(name, "x")), np.ravel(mode.getdata(name, "y"))
        weight = np.real(np.squeeze(mode.getelectric(name)))
        weight = weight * np.gradient(x)[:, None] * np.gradient(y)[None, :]
        in_x = np.abs(x - core_center(width)) <= width / 2
        in_y = (y >= 0) & (y <= wg_thickness)
        core = weight[in_x[:, None] & in_y[None, :]].sum() / weight.sum()
        if core > MIN_CORE_FRACTION:
            modes.append((neff, loss, te, core))
    return modes


def follow_modes(mode, width, targets):
    """Find the core modes nearest to the target neffs (descending), or None."""
    guesses = [np.mean(targets)]
    if len(targets) > 1:
        guesses += list(targets)  # Used only if the first search misses a mode

    found = []
    for guess in guesses:
        for new in solve_core_modes(mode, width, guess):
            # Two searches can return the same mode
            if all(abs(new[0] - old[0]) > 1e-6 for old in found):
                found.append(new)
        found.sort(reverse=True)

        # Both lists are in descending neff, so the modes of a pair cannot swap
        options = [
            c
            for c in combinations(found, len(targets))
            if all(abs(m[0] - t) < MAX_NEFF_SHIFT for m, t in zip(c, targets))
        ]
        if options:
            return min(options, key=lambda c: sum(abs(m[0] - t) for m, t in zip(c, targets)))
    return None


def run_case(mode, radius, width, numbers):
    """Test every setting for one case. Return {setting: [(value, modes or None)]}."""
    configure(mode, 0, width, CURRENT)
    straight = sorted(solve_core_modes(mode, width), reverse=True)
    if len(straight) < max(numbers):
        print("  only {} core modes in the straight waveguide, skipped".format(len(straight)))
        return {}
    numbers = sorted(numbers)
    targets = [straight[n - 1][0] for n in numbers]

    if radius > 0:
        # neff of the bend refers to x = 0, but the mode sits near the core center
        targets = [t * (1 + core_center(width) / radius) for t in targets]
        configure(mode, radius, width, CURRENT)
    base = follow_modes(mode, width, targets)
    if base is None:
        print("  modes not found with the current settings, skipped")
        return {}
    for number, m in zip(numbers, base):
        print("  mode {}: neff {:.5f}, loss {:.4g} dB/m, TE {:.2f}, core {:.0%}".format(number, *m))

    results = {}
    for name in SETTINGS:
        if name == "pml" and (radius == 0 or not HAS_PML):
            continue
        results[name] = []
        for value in tested_values(name):
            modes = base
            if value != CURRENT[name]:
                configure(mode, radius, width, dict(CURRENT, **{name: value}))
                modes = follow_modes(mode, width, [m[0] for m in base])
            results[name].append((value, modes))
    return results


def errors(modes, finest, radius):
    """Largest neff, gap and loss change from the finest result (None if not tested)."""
    d_neff = max(abs(m[0] - f[0]) for m, f in zip(modes, finest))
    d_gap = d_loss = None
    if len(modes) == 2:
        gap = finest[0][0] - finest[1][0]
        d_gap = abs((modes[0][0] - modes[1][0]) / gap - 1)
    if radius > 0 and HAS_PML:
        d_loss = max(abs(m[1] / f[1] - 1) for m, f in zip(modes, finest))
    return d_neff, d_gap, d_loss


def print_table(results, radius):
    """Print the change of each result from the finest value of its setting."""
    print("  {:<24}{:>9}{:>12}{:>9}{:>9}".format("setting", "value", "neff", "gap", "loss"))
    for name, points in results.items():
        label, current, _, scale, _ = SETTINGS[name]
        finest = points[-1][1]
        for value, modes in points:
            row = "  {:<24}{:>9.4g}".format(label, value * scale)
            if modes is None or finest is None:
                row += "  mode not found" if modes is None else "  no finest result"
            elif value == points[-1][0]:
                row += "  finest (reference)"
            else:
                d_neff, d_gap, d_loss = errors(modes, finest, radius)
                row += "{:>12.1e}".format(d_neff)
                row += "{:>9}".format("-" if d_gap is None else "{:.1%}".format(d_gap))
                row += "{:>9}".format("-" if d_loss is None else "{:.1%}".format(d_loss))
                checks = (
                    ("neff", d_neff, conv_tol_neff),
                    ("gap", d_gap, conv_tol_gap),
                    ("loss", d_loss, conv_tol_loss),
                )
                failed = [q for q, error, tol in checks if error is not None and error > tol]
                row += "  not converged: " + ", ".join(failed) if failed else "  OK"
            print(row + ("  <- current" if value == current else ""))


def save_csv(all_results):
    """Save every solve, one row per mode."""
    with open(str(out["root"] / "convergence_test.csv"), "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            "radius_um width_um setting value mode neff loss_dB_m te_fraction core_fraction".split()
        )
        for (radius, width, numbers), results in all_results:
            for name, points in results.items():
                for value, modes in points:
                    shown = "{:.6g}".format(value * SETTINGS[name][3])
                    for k, number in enumerate(sorted(numbers)):
                        row = modes[k] if modes else [np.nan] * 4
                        case = ["{:.6g}".format(v * 1e6) for v in (radius, width)]
                        writer.writerow(case + [name, shown, number] + list(row))


def plot_errors(all_results, quantity):
    """Plot |change from the finest value|: one row per radius, one column per setting."""
    is_loss = quantity == "loss"
    cases = [(c, r) for c, r in all_results if r and (not is_loss or (c[0] > 0 and HAS_PML))]
    if not cases:
        return None
    radii = sorted({c[0] for c, _ in cases})
    names = [n for n in SETTINGS if any(n in r for _, r in cases)]
    colors = ("#257de0", "#f47230", "#00b894", "#6a4ce2")  # One per mode of a row
    markers = "osD^"
    tol = conv_tol_loss * 100 if is_loss else conv_tol_neff
    floor = 1e-2 if is_loss else 1e-6  # Smaller changes are drawn here

    fig, axes = plt.subplots(
        len(radii),
        len(names),
        figsize=(3.1 * len(names) + 2.6, 2.7 * len(radii) + 0.8),
        sharex="col",
        sharey=True,
        squeeze=False,
        dpi=my_dpi,
    )
    for i, radius in enumerate(radii):
        curves = [
            (width, number, k, results)
            for (r, width, numbers), results in cases
            if r == radius
            for k, number in enumerate(sorted(numbers))
        ]
        for j, name in enumerate(names):
            ax = axes[i, j]
            label, current, _, scale, reverse = SETTINGS[name]
            for c, (width, number, k, results) in enumerate(curves):
                points = results.get(name, [])
                if not points or points[-1][1] is None:
                    continue
                q, finest = int(is_loss), points[-1][1][k]
                # The finest point is the reference, so it has no error to draw
                kept = [(v, m[k]) for v, m in points[:-1] if m]
                change = np.array([abs(m[q] - finest[q]) for _, m in kept])
                if is_loss:
                    change = change / abs(finest[1]) * 100
                ax.plot(
                    [v * scale for v, _ in kept],
                    np.maximum(change, floor),
                    color=colors[c % 4],
                    marker=markers[c % 4],
                    markersize=8,
                    markeredgecolor="white",
                    linewidth=2,
                    label="w = {:.2f} um, mode {}".format(width * 1e6, number),
                )
            if name == "pml" and radius == 0:
                ax.text(0.5, 0.5, "not used", transform=ax.transAxes, ha="center")
            ax.axhline(tol, color="0.35", linestyle="--", linewidth=1)
            ax.axvline(current * scale, color="0.6", linestyle=":", linewidth=1.2)
            ax.set_yscale("log")
            ax.grid(True, color="0.9", linewidth=0.8)
            ax.set_axisbelow(True)
            if i == len(radii) - 1:
                ax.set_xlabel(label)
                if reverse:
                    ax.invert_xaxis()  # Finer to the right, as in the other columns
        geometry = "R = {:g} um".format(radius * 1e6) if radius > 0 else "straight"
        axes[i, 0].set_ylabel(geometry + "\n" + ("loss change (%)" if is_loss else "|neff change|"))
        handles, labels = axes[i, 0].get_legend_handles_labels()
        axes[i, -1].legend(handles, labels, loc="upper left", bbox_to_anchor=(1.02, 1.0))
    fig.suptitle(
        ("Bend loss" if is_loss else "neff")
        + ": change from the finest value (dashed: tolerance, dotted: current setting)"
    )
    fig.tight_layout()
    return fig


def convergence_test(mode):
    """Run all the cases, then print, save and plot the results."""
    all_results = []
    for case in conv_cases:
        start = time.time()
        radius, width, _ = case
        geometry = "R = {:g} um".format(radius * 1e6) if radius > 0 else "straight"
        print("\n{}, width {:.3f} um".format(geometry, width * 1e6))
        results = run_case(mode, *case)
        print_table(results, radius)
        print("  {:.0f} s".format(time.time() - start), flush=True)
        all_results.append((case, results))
        save_csv(all_results)  # After each case, so a crash keeps the finished ones

    for quantity in ("neff", "loss"):
        fig = plot_errors(all_results, quantity)
        if fig is not None:
            file_name = "convergence_" + quantity + ".png"
            fig.savefig(str(out["figure_groups"]["Convergence"] / file_name), dpi=my_dpi)
    return all_results


if __name__ == "__main__":
    apply_plot_style()
    with lumapi.MODE(hide=True) as mode:
        mode.redrawoff()
        waveguide_draw(mode)
        add_fde_region(mode)
        convergence_test(mode)
    plt.show()

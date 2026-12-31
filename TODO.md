# To-Do List

Backlog of improvements identified during the December 2026 repository review.

## Code health

- [x] **Remove `sys.path` hacks from FDTD scripts** — 13 scripts in
  `FDTD/coupled_ring_coupler`, `FDTD/ring_resonator_coupler`,
  `FDTD/disk_resonator_coupler`, and `FDTD/mmi_couplers` inserted their
  `user_inputs` folder into `sys.path` and imported a name-colliding
  `user_simulation_parameters` module. Replaced with fully-qualified absolute
  imports (e.g. `from FDTD.ring_resonator_coupler.user_inputs.user_simulation_parameters import file_index`),
  matching the clean pattern used by the DEVICE modules.

## Duplication / shared helpers

- [ ] **Extract a shared `lumapi_utils` helper** — the `getGapSweep.py` /
  `getFrequencyResponse.py` / `getLengthSweep.py` scripts are copy-pasted across
  ~8 FDTD modules with only sweep names differing. A shared module with sweep
  extraction and linear/dB plotting helpers would remove most of the duplication.
- [ ] **Unify the cross-section renderers** — `fde_region.py` and
  `waveguide_render.py` exist as near-identical per-module copies in MODE modules.
- [ ] **Share the TE/TM identification logic** — the loop that picks TE/TM modes by
  polarization fraction is repeated in the edge_coupler and waveguide sweep scripts.

## Lumerical API migration

- [ ] **Standardize on the modern result API** — scripts mix legacy
  `fdtd.getresult()` / `getsweepresult()` with newer `fdtd.result()` property
  access. Pick one style and migrate (the scripts in
  `MODE/waveguide/convergence/` are the best current template).
- [ ] **Use context managers for sessions** — replace bare `lumapi.MODE()` /
  `lumapi.FDTD()` + `close()` at end-of-script (e.g. `MODE/edge_coupler`
  overlap sweeps) with `with lumapi.MODE():` so an exception mid-sweep doesn't
  orphan a Lumerical server process.

## Packaging & CI

- [ ] **Document the `lumapi` dependency** — it is intentionally not pip-installed
  (it ships with Lumerical via PYTHONPATH), but neither `requirements.txt` nor
  `pyproject.toml` mentions this. Add a clarifying comment.
- [ ] **Align version floors** between `requirements.txt` and `pyproject.toml`
  (e.g. `numpy>=1.24.4` vs `numpy>=1.24`).
- [ ] **Add a CI consistency check** — a smoke test asserting every
  `sim_registry.SIMS` entry has a matching module folder on disk (and vice versa).
  The registry↔filesystem invariant is currently only coincidentally true.

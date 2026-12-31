# <Module Name>

**Purpose:**
One to two sentences describing what this simulation does and why it exists.


## What this module does
Brief description of the physical structure or simulation goal.
Mention:
- device type (waveguide, coupler, resonator, modulator, etc.)
- simulation domain (FDTD, MODE, DEVICE)
- what is being extracted (transmission, mode profiles, loss, tuning, etc.)


## Quick start

1. Open and edit the input parameters:
   ```
   user_inputs/
   ```
2. Run the main simulation script:
   ```
   python <main_script>.py
   ```
3. Results will be saved automatically under:
   ```
   Results/<DOMAIN>/<module_name>/
   ```


## Rendering scripts

- <main_script>.py : primary entrypoint for running the simulation
- <optional_script>.py : optional post-processing or sweep helper

These scripts are used for rendering and you are not required to directly run them


## Inputs

Editable files are located in:

```
user_inputs/
```

Typical inputs include:
- geometry parameters
- material properties
- wavelength or frequency settings
- sweep definitions


## Outputs

Results are saved automatically and may include:
- transmission or reflection spectra
- mode profiles or field plots
- CSV, NPZ, or MAT data files
- figures for quick inspection

Typical output location:

```
<DOMAIN>/Results/<module_name>/
```


## Folder structure

```
<module_name>/
├── README.md
├── user_inputs/
│   └── *.py
├── *.py
└── Results/
    └── ...
```


## Notes

- Requires Lumerical installed and accessible via lumapi
- Scripts use `project_layout.py` for all path and output directory management
- Designed to be run from the repository root


## Related modules

- FDTD/<related_module>
- MODE/<related_module>


## Status

- [ ] Verified
- [ ] Actively used
- [ ] Legacy or reference

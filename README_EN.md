# CycloidGear Designer

[中文](README.md) | **English**

[![Release](https://img.shields.io/github/v/release/aichiluosifen0/CycloidGearDesigner)](https://github.com/aichiluosifen0/CycloidGearDesigner/releases)
[![CI](https://github.com/aichiluosifen0/CycloidGearDesigner/actions/workflows/ci.yml/badge.svg)](https://github.com/aichiluosifen0/CycloidGearDesigner/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A parametric cycloidal gear design and mathematical verification application for RV reducer designers, students, and researchers. Built with Python, Streamlit, NumPy, and Plotly, it supports profile generation, synchronized 2D/3D meshing inspection, geometry checks, and common data exports.

[Download a release](https://github.com/aichiluosifen0/CycloidGearDesigner/releases) · [Changelog](CHANGELOG.md) · [Issues](https://github.com/aichiluosifen0/CycloidGearDesigner/issues)

> **Engineering boundary:** This project is a parametric geometry design and numerical checking tool. It is not CAD, CAE, or strength-design software. Its results do not replace contact-strength, fatigue-life, tolerance, lubrication, manufacturing-process, or physical testing validation. General tooth-difference profiles remain an experimental candidate algorithm.

## Core features

- Edit pin count, cycloidal tooth count, pin distribution radius, pin radius, eccentricity, and disc thickness.
- Generate the analytical envelope for Δ=1 and an experimental multi-branch envelope for Δ>1.
- Apply normal offset and pin-distribution-radius radial shift modifications.
- Recommend reverse-design candidates from target ratio, maximum outer diameter, and short-width coefficient.
- Link parameters, 2D profiles, and a 3D cycloidal disc with open output holes in the workspace.
- Play the 2D mathematical model and 3D solid together on the Meshing Motion page, with play, pause, and input-angle controls.
- Check closure, self-intersection, curvature, branch regularity, and full-cycle pin clearance.
- Run adaptive profile refinement, local worst-gap review, and B/C/D parameter studies.
- Check output-hole kinematics and hole-diameter sensitivity.
- Save, load, copy, and delete local JSON designs.
- Export CSV, DXF, JSON, and interactive HTML.
- Switch the interface between Chinese and English from the sidebar.

## Quick start

### Windows

Python 3.11 or 3.12 is required.

Double-click `start.bat`. On first run it creates `.venv`, installs dependencies, and starts Streamlit. If the app is already running, it only opens the browser.

You can also run it manually:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run app.py
```

### Linux / macOS

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

Open the local address printed by Streamlit after startup. No hosted online demo is included.

### Create a Windows desktop shortcut

```powershell
powershell -ExecutionPolicy Bypass -File create_desktop_shortcut.ps1
```

## Interface language

Use the “语言 / Language” selector at the top of the sidebar to switch between Chinese and English. Navigation, parameters, buttons, statuses, warnings, errors, and primary chart controls follow the selected language.

## Recommended workflow

1. Enter geometry, modification, and transmission parameters on the Workspace or Design Parameters page.
2. The default group A, `e=1.5 mm`, is intentionally retained as a failed diagnostic case and triggers regularity and interference warnings.
3. For normal studies, click “Load valid baseline V” to change eccentricity to `e=1.0 mm`.
4. Inspect the working profile, modified/unmodified comparison, and regularity metrics on the 2D Profile page.
5. Use “2D + 3D comparison” on the Meshing Motion page to play both models at the same input angle.
6. Run closure, self-intersection, curvature, adaptive review, and parameter studies on the Verification page.
7. Check ideal output-hole kinematics and diameter sensitivity on the Output Pins page.
8. Download data on the Export page, or save a local design on the Design Parameters page.

## Data and result interpretation

- The Python mathematical core performs the calculations; the browser handles interaction and visualization.
- User-saved designs are written to the local `data/` directory by default. That directory is not committed to Git.
- Pin-clearance results depend on profile discretization. The interface reports convergence, detection resolution, and classification together, so a single Boolean value should not be treated as engineering approval.
- Default parameters and example results are for demonstration, algorithm testing, and regression validation only. They are not strength- or process-optimized recommendations.
- Rated torque is currently stored as a design field and does not participate in contact-strength or life calculations.

## Tests

```bash
python -m pytest -q
```

Tests cover the mathematical core, general tooth differences, modifications, verification, project storage, CSV/DXF export, visualization meshes, and Streamlit pages, language switching, and motion-frame structure.

## Project structure

```text
app.py                       Streamlit entry point and page navigation
core.py                      Mathematical core for the standard tooth difference
adaptive_sampling.py         Adaptive profile sampling
general_profile.py           Experimental general tooth-difference profiles
modification.py              Normal offset and radial shift
reverse_design.py            Reverse-design candidate recommendations
design_studies.py            B/C/D parameter studies
verification/                Closure, self-intersection, pin clearance, and output-hole checks
storage/                     Local JSON design management
export/                      CSV and DXF export
ui/                          Seven interactive pages and bilingual text
tests/                       pytest tests
docs/                        Mathematical model, design method, and historical validation record
scripts/                     Release packaging and notes generation
.github/                     CI, release, and collaboration templates
licenses/                    License texts for direct dependencies
```

## Current limitations

- The general tooth-difference working profile has not been proven as a complete conjugate tooth surface.
- The 3D model is for interactive visualization and geometry inspection; it is not a STEP, SLDPRT, or manufacturable solid.
- Output holes are open in the visualization mesh but do not participate in solid Boolean, contact, or strength analysis.
- Contact strength, fatigue life, tolerances, lubrication, and manufacturing checks are not implemented.
- Batch parameter studies run in the current session and can occupy the page for extended periods.
- PDF calculation reports and SolidWorks integration are not implemented.
- `docs/test_report.md` is a historical validation record and is not the complete test report for every release.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## License

The source code is available under the [MIT License](LICENSE). Direct dependencies and their license texts are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

# Changelog

All notable changes to this project are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.1] - 2026-12-21

### Changed

- Rebuilt the published repository as a clean single-commit history without the original import commit.
- Removed the previously tracked empty Streamlit credentials placeholder from repository history.
- Updated release metadata and version references for v0.2.1.

## [0.2.0] - 2026-12-21

### Added

- Seven-page Streamlit interface with a persistent workspace.
- Synchronized 2D mathematical model and 3D solid visualization for meshing motion.
- Browser-side Plotly playback, pause, and input-angle slider controls.
- Chinese and English interface switching.
- Triangulated cycloidal disc mesh with open output holes.
- Invalid-input recovery that preserves the last valid design.
- Visualization, bilingual UI, and motion-frame regression tests.

### Changed

- Updated the project documentation for the seven-page interface and current limitations.
- Added `mapbox-earcut` for polygon triangulation with holes.
- Improved dynamic warnings, status messages, and project-management prompts.

### Known limitations

- General tooth-difference profile reconstruction remains experimental.
- The 3D view is an interactive visualization, not a CAD solid or Boolean analysis.
- Contact strength, fatigue life, tolerances, lubrication, and manufacturing checks are not implemented.
- No hosted online demo is included with this release.

## [0.1.0] - 2026-12-12

### Added

- Initial source import with the mathematical core, verification modules, exports, tests, and Streamlit interface.

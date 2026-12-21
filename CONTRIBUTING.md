# Contributing

Thank you for helping improve CycloidGear Designer.

## Before contributing

1. Read the engineering limitations in `README.md` or `README_EN.md`.
2. Keep mathematical definitions, units, signs, and validation tolerances explicit.
3. Do not describe numerical checks as strength, life, tolerance, or manufacturing approval.

## Development setup

```bash
python -m venv .venv
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

On Windows, `.venv\Scripts\python.exe` can be used without activating the environment.

## Tests

Run the complete suite before opening a pull request:

```bash
python -m pytest -q
```

For UI changes, also verify both Chinese and English modes and the main desktop and narrow layouts.

## Pull requests

- Keep changes focused and preserve existing widget keys unless a migration is required.
- Add or update tests for mathematical behavior, exports, state handling, and UI changes.
- Update both READMEs and `CHANGELOG.md` when user-facing behavior changes.
- Include screenshots for visual changes.
- State compatibility effects and known limitations in the pull request description.

## Security and privacy

Do not commit credentials, private configuration, logs, local project data, or unpublished engineering data. Report security issues privately as described in `SECURITY.md`.

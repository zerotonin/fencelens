# Checks

`bash scripts/redteam.sh` runs everything CI runs:

- ruff lint and format check (rules in `pyproject.toml`)
- `scripts/lean_check.py`: functions up to 40 lines, modules warned above
  400 and refused above 600 lines, explicit text encodings
- `lint-imports`: the import contracts (see *Architecture*)
- `vulture`: dead code
- a scan for machine-specific paths and for tracked data files
- pytest with coverage of at least 80 %

The docs are built with:

```bash
pip install -r docs/requirements.txt
sphinx-build -b html docs docs/_build/html
```

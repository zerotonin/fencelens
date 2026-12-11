# fencelens

[![tests](https://github.com/zerotonin/fencelens/actions/workflows/tests.yml/badge.svg)](https://github.com/zerotonin/fencelens/actions/workflows/tests.yml)
[![lint](https://github.com/zerotonin/fencelens/actions/workflows/lint.yml/badge.svg)](https://github.com/zerotonin/fencelens/actions/workflows/lint.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Desktop application to import, check and explore virtual-fencing collar
data from different vendors, together with weather and space weather.
The interface runs in English and German.

**Status:** pre-alpha. The program frame (menus, language switch, help
panel) is in place; importers and the dashboard follow.

## Install for development

```bash
conda env create -f environment.yml
conda activate fencelens
fencelens
```

## Checks

Every change must pass the full gate, which CI runs as well:

```bash
bash scripts/redteam.sh
```

It runs ruff (lint and format), size and encoding checks, import
contracts, a dead-code scan, a check for machine-specific paths and data
files, and the tests with coverage.

## Licence and citation

MIT licence. Please cite fencelens using the metadata in
[`CITATION.cff`](CITATION.cff).

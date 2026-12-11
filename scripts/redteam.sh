#!/usr/bin/env bash
# fencelens red-team gate: the automated checks of every sprint review.
# Usage: bash scripts/redteam.sh            (all checks)
#        bash scripts/redteam.sh --no-tests (CI lint job; tests run in their own job)
set -euo pipefail

cd "$(dirname "$0")/.."
# Check this checkout, not whichever fencelens is installed in the environment.
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
if [[ "${1:-}" == "--no-tests" ]]; then RUN_TESTS=false; else RUN_TESTS=true; fi

step() { printf '\n== %s\n' "$1"; }

step "ruff lint"
ruff check .

step "ruff format"
ruff format --check .

step "module size, function size, UTF-8 text I/O"
python scripts/lean_check.py src scripts tests

step "import contracts"
lint-imports

step "dead code"
vulture

step "machine-specific paths"
# One extended regex per line, no comments or blank lines (a blank line matches
# everything). The gitignored local file adds private names such as host and
# drive labels, which must not appear in the public repository themselves.
pattern_args=(-f scripts/path_audit_patterns.txt)
if [[ -f scripts/path_audit_local.txt ]]; then
    pattern_args+=(-f scripts/path_audit_local.txt)
fi
# Outside a git checkout (a copied or unpacked tree) every file is audited.
if git rev-parse --is-inside-work-tree > /dev/null 2>&1; then
    in_git=true
else
    in_git=false
    echo "not a git checkout: auditing every file instead of the tracked ones"
fi
skip_dirs=(--exclude-dir=.git --exclude-dir=build --exclude-dir=dist --exclude-dir=_build
    --exclude-dir=__pycache__ --exclude-dir=.pytest_cache --exclude-dir='*.egg-info')
if $in_git; then
    git grep --untracked -nE "${pattern_args[@]}" -- ':!scripts/path_audit_patterns.txt' && found=true || found=false
else
    grep -rnIE "${pattern_args[@]}" "${skip_dirs[@]}" --exclude=path_audit_patterns.txt \
        --exclude=path_audit_local.txt --exclude=.coverage . && found=true || found=false
fi
if $found; then
    echo "machine-specific path or name found (see above)" >&2
    exit 1
fi

step "data files"
if $in_git; then
    data_files=$(git ls-files --cached --others --exclude-standard -- '*.csv' '*.db' '*.sqlite' '*.sqlite3' ':!tests/fixtures/**')
else
    data_files=$(find . \( -name '*.csv' -o -name '*.db' -o -name '*.sqlite' -o -name '*.sqlite3' \) \
        -not -path './tests/fixtures/*' -not -path './.git/*' -not -path './build/*')
fi
if [[ -n "$data_files" ]]; then
    echo "data files must not be tracked:" >&2
    echo "$data_files" >&2
    exit 1
fi

if $RUN_TESTS; then
    step "tests with coverage"
    pytest --cov=fencelens --cov-report=term-missing
fi

printf '\ngate passed\n'

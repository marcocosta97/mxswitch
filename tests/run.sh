#!/usr/bin/env bash
# Run every hardware-free test that this machine can run.
#
#   ./tests/run.sh
#
# Use Python 3 and Bash 5+; the C suite needs macOS (IOKit); the PowerShell
# CLI uses pwsh. The PowerShell unit suite also needs Pester.

set -u

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
fail=0

if [ "$(uname)" = Darwin ] && command -v brew >/dev/null 2>&1; then
    if prefix=$(brew --prefix bash 2>/dev/null); then
        export PATH="$prefix/bin:$PATH"
    fi
fi

run() {
    printf '\n== %s ==\n' "$1"
    shift
    "$@" || fail=1
}

skip() { printf '\n== %s ==\nskipped (%s)\n' "$1" "$2"; }

run "Python" python3 -m unittest discover -s "$here" -p 'test_python.py'
run "Bash" bash "$here/test_bash.sh"

run "Shared CLI (Python, Bash)" python3 "$here/test_cli.py" --strict --expect-known python bash

if [ "$(uname)" = "Darwin" ]; then
    run "C and shared CLI (macOS)" bash "$here/run_c.sh"
else
    skip "C (macOS)" "needs IOKit"
fi

if command -v pwsh >/dev/null 2>&1; then
    run "Shared CLI (PowerShell)" python3 "$here/test_cli.py" --strict --expect-known pwsh
    if pwsh -NoProfile -Command 'Import-Module Pester -MinimumVersion 5.0 -ErrorAction Stop' >/dev/null 2>&1; then
        run "PowerShell" pwsh -NoProfile -NonInteractive -File "$here/run_pester.ps1"
    else
        skip "PowerShell" "Pester not installed"
    fi
else
    skip "PowerShell" "pwsh not installed"
fi

printf '\n'
[ "$fail" -eq 0 ] && echo "available suites completed without unexpected failures" || echo "FAILURES"
exit "$fail"

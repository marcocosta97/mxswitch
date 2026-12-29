#!/usr/bin/env bash
# macOS only. Keep generated headers and binaries outside the checkout.
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
python3 "$here/fixture_cases.py" c > "$tmp/frames.h"
cc -include "$tmp/frames.h" -O2 -Wall -Wextra -Wno-unused-function \
    -o "$tmp/test_c" "$here/test_c.c" \
    -framework IOKit -framework CoreFoundation -framework CoreGraphics
"$tmp/test_c"
python3 "$here/test_cli.py" --strict --expect-known c

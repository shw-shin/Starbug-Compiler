#!/usr/bin/env bash
# make_starbug_scalar.sh: generate the `starbug_scalar` core configuration used by the team's
# integer-kernel flow: identical to `starbug` except STARBUG_SUPPORTED = 0 (bundle issue off).
# The pinned cvw tree does not contain it; the team's bench/README describes it.
# Output: hw/cvw/config/deriv/starbug_scalar/config.vh (cvw's git-ignored folder for generated configs).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$ROOT/hw/cvw/config/starbug/config.vh"
DST="$ROOT/hw/cvw/config/deriv/starbug_scalar/config.vh"
[[ -f $SRC ]] || { echo "missing $SRC (run clone_all.sh)" >&2; exit 1; }
mkdir -p "$(dirname "$DST")"
sed -E 's/^(localparam[^=]*STARBUG_SUPPORTED[[:space:]]*=[[:space:]]*)[^;]+;/\10;/' "$SRC" > "$DST"
n=$(diff "$SRC" "$DST" | grep -c '^>' || true)
[[ $n -eq 1 ]] || { echo "expected exactly one changed line, got $n" >&2; exit 1; }
diff "$SRC" "$DST" || true
echo "wrote $DST"

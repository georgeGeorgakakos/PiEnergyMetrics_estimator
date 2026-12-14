#!/usr/bin/env bash
# Native board power on Raspberry Pi 5 / Pi 500 / CM5, from the PMIC.
# Pairs every rail's current (_A) with its voltage (_V), multiplies, sums.
# Usage: ./pi5_watts.sh            one reading
#        ./pi5_watts.sh -r         per-rail breakdown too
set -euo pipefail

out=$(vcgencmd pmic_read_adc 2>&1) || { echo "vcgencmd failed: $out" >&2; exit 1; }

echo "$out" | awk -F'[ =]+' -v rails="${1:-}" '
  { sub(/^[ \t]+/, "") }                    # names are right-aligned: drop leading spaces
  /_A / { sub(/A$/, "", $NF); a[substr($1, 1, length($1) - 2)] = $NF }
  /_V / { sub(/V$/, "", $NF); v[substr($1, 1, length($1) - 2)] = $NF }
  END {
    for (k in a) if (k in v) { w = a[k] * v[k]; s += w; n++; if (rails == "-r") printf "%-10s %7.3f W\n", k, w }
    if (n == 0) { print "no current/voltage pairs: this board has no PMIC current sensing (Pi 5 family only)" > "/dev/stderr"; exit 2 }
    printf "%.2f W\n", s
  }'

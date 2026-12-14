#!/usr/bin/env bash
# CPU utilisation u (0..1) using mpstat (package: sysstat).
#   u = 1 - (%idle + %iowait) / 100
# Columns are located from the header, so it works across sysstat versions and
# 12h/24h time formats. LC_ALL=C avoids decimal commas in non-English locales.
# Usage: ./mpstat_util.sh [seconds]   (default 1)
set -euo pipefail
command -v mpstat >/dev/null || { echo "mpstat not found: sudo apt install sysstat" >&2; exit 1; }

LC_ALL=C mpstat "${1:-1}" 1 | awk '
  /%idle/   { for (i = 1; i <= NF; i++) { if ($i == "%idle") ki = NF - i; if ($i == "%iowait") kw = NF - i } }
  /^Average/ { printf "%.3f\n", 1 - ($(NF - ki) + $(NF - kw)) / 100 }'

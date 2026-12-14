#!/usr/bin/env bash
# CPU utilisation u (0..1) of the whole system over an interval, from /proc/stat.
#   u = 1 - Δ(idle + iowait) / Δ(all fields)
# Usage: ./cpu_util.sh [seconds]   (default 1)
set -euo pipefail
PROC_STAT=${PIPOWER_PROC_STAT:-/proc/stat}
dt=${1:-1}

snap() { read -r _ a b c i w r s st _ < "$PROC_STAT"; echo "$((a+b+c+i+w+r+s+st)) $((i+w))"; }

read -r t1 id1 < <(snap); sleep "$dt"; read -r t2 id2 < <(snap)
awk -v t=$((t2 - t1)) -v d=$((id2 - id1)) 'BEGIN { printf "%.3f\n", (t > 0) ? 1 - d / t : 0 }'

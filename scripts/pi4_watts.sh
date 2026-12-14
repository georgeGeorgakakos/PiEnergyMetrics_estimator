#!/usr/bin/env bash
# Estimated board power for Raspberry Pi 4 (no current sensing on this board).
#
#   P = P_IDLE + (P_MAX - P_IDLE) * u * (f / f_max) * (V / V_MAX)^2
#
# u from /proc/stat, f from `vcgencmd measure_clock arm`, V from `vcgencmd measure_volts core`,
# f_max from sysfs. Set V_MAX to the core voltage you read under full load
# (`pipower calibrate` does this); leave it empty to disable the voltage term.
#
# Usage: ./pi4_watts.sh                 P_IDLE=2.7 P_MAX=6.4 by default (Pi 4, pidramble.com - see docs/CONSTANTS.md)
#        V_MAX=0.9 ./pi4_watts.sh
#        P_IDLE=2.6 P_MAX=6.2 ./pi4_watts.sh   (Raspberry Pi Ltd values; P_MAX throttled = lower bound)
set -euo pipefail
P_IDLE=${P_IDLE:-2.7}
P_MAX=${P_MAX:-6.4}
V_MAX=${V_MAX:-}
PROC_STAT=${PIPOWER_PROC_STAT:-/proc/stat}
CPUFREQ_DIR=${PIPOWER_CPUFREQ_DIR:-/sys/devices/system/cpu/cpu0/cpufreq}

snap() { read -r _ a b c i w r s st _ < "$PROC_STAT"; echo "$((a+b+c+i+w+r+s+st)) $((i+w))"; }
read -r t1 id1 < <(snap); sleep "${INTERVAL:-1}"; read -r t2 id2 < <(snap)

f=$(vcgencmd measure_clock arm | cut -d= -f2)
v=$(vcgencmd measure_volts core | sed 's/volt=//; s/V//')
temp=$(vcgencmd measure_temp | sed "s/temp=//; s/'C//")
thr=$(vcgencmd get_throttled | cut -d= -f2)
f_max=$(( $(cat "$CPUFREQ_DIR/cpuinfo_max_freq") * 1000 ))

awk -v ti=$((t2 - t1)) -v di=$((id2 - id1)) -v f="$f" -v fm="$f_max" -v v="$v" -v vm="$V_MAX" \
    -v T="$temp" -v thr=$(( thr & 0xF )) -v pi="$P_IDLE" -v pm="$P_MAX" 'BEGIN {
  u = (ti > 0) ? 1 - di / ti : 0
  vr = (vm != "" && vm > 0) ? v / vm : 1
  P = pi + (pm - pi) * u * (f / fm) * vr ^ 2
  warn = (thr != 0) ? "  WARNING: under-voltage/throttling now - reading not reliable" : ""
  printf "%.2f W  (u=%.0f%% f=%.0f MHz V=%.4f T=%.1fC)%s\n", P, u * 100, f / 1e6, v, T, warn
}'

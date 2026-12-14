"""Readers for the raw OS-level signals.

Every path and the vcgencmd binary can be overridden with environment
variables, so the whole package can be tested on any Linux machine:

  PIPOWER_PROC_STAT     default /proc/stat
  PIPOWER_CPUFREQ_DIR   default /sys/devices/system/cpu/cpu0/cpufreq
  PIPOWER_MODEL_FILE    default /proc/device-tree/model
  PIPOWER_VCGENCMD      default vcgencmd
"""
from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass


class SourceError(RuntimeError):
    """A signal is not available on this board / OS."""


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


# --------------------------------------------------------------------------- board

def board_model() -> str:
    """Human-readable board name, e.g. 'Raspberry Pi 4 Model B Rev 1.4'."""
    try:
        with open(_env("PIPOWER_MODEL_FILE", "/proc/device-tree/model"), "rb") as f:
            return f.read().decode(errors="replace").strip("\x00\n ")
    except OSError:
        return "unknown"


# --------------------------------------------------------------------------- vcgencmd

def vcgencmd(*args: str) -> str:
    """Run vcgencmd and return stdout. Raises SourceError if unusable."""
    cmd = [_env("PIPOWER_VCGENCMD", "vcgencmd"), *args]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
    except FileNotFoundError as exc:
        raise SourceError("vcgencmd not found (install raspi-utils / libraspberrypi-bin)") from exc
    except subprocess.TimeoutExpired as exc:
        raise SourceError(f"vcgencmd {' '.join(args)} timed out") from exc
    text = out.stdout.strip()
    if out.returncode != 0 or text.startswith("error=") or not text:
        msg = (out.stderr or text or "no output").strip()
        raise SourceError(f"vcgencmd {' '.join(args)} failed: {msg}")
    return text


def _value(text: str, unit: str) -> float:
    """Extract the number from outputs like 'volt=0.8500V' or "temp=48.2'C"."""
    m = re.search(r"=\s*([-\d.]+)\s*" + re.escape(unit), text)
    if not m:
        raise SourceError(f"cannot parse {text!r}")
    return float(m.group(1))


def arm_clock_hz() -> float:
    """Actual ARM clock (reflects throttling), from 'frequency(48)=1500398464'."""
    return float(vcgencmd("measure_clock", "arm").split("=")[1])


def core_volts() -> float:
    return _value(vcgencmd("measure_volts", "core"), "V")


def soc_temp_c() -> float:
    return _value(vcgencmd("measure_temp"), "'C")


def pmic_temp_c() -> float:
    return _value(vcgencmd("measure_temp", "pmic"), "'C")


THROTTLE_BITS = {
    0: "under-voltage now",
    1: "ARM frequency capped now",
    2: "throttled now",
    3: "soft temperature limit now",
    16: "under-voltage has occurred",
    17: "frequency capping has occurred",
    18: "throttling has occurred",
    19: "soft temperature limit has occurred",
}


def throttled() -> int:
    return int(vcgencmd("get_throttled").split("=")[1], 16)


def decode_throttled(value: int) -> list[str]:
    return [label for bit, label in THROTTLE_BITS.items() if value & (1 << bit)]


def throttled_now(value: int) -> bool:
    """True if any 'now' bit (0..3) is set: the current reading is not trustworthy."""
    return bool(value & 0xF)


# --------------------------------------------------------------------------- PMIC (Pi 5 family)

_PMIC_LINE = re.compile(r"^\s*(\S+)_([AV])\s+\w+\(\d+\)=([-\d.eE]+)[AV]\s*$")


def parse_pmic(text: str) -> dict[str, float]:
    """Pair each rail's current (_A) with its voltage (_V); return watts per rail."""
    amps: dict[str, float] = {}
    volts: dict[str, float] = {}
    for line in text.splitlines():
        m = _PMIC_LINE.match(line)
        if not m:
            continue
        rail, kind, val = m.group(1), m.group(2), float(m.group(3))
        (amps if kind == "A" else volts)[rail] = val
    return {rail: amps[rail] * volts[rail] for rail in sorted(amps) if rail in volts}


def pmic_rails() -> dict[str, float]:
    """Watts per PMIC rail. Raises SourceError on boards without current sensing."""
    rails = parse_pmic(vcgencmd("pmic_read_adc"))
    if not rails:
        raise SourceError("pmic_read_adc returned no current/voltage pairs "
                          "(only Pi 5 / Pi 500 / CM5 have current sensing)")
    return rails


def pmic_available() -> bool:
    try:
        pmic_rails()
        return True
    except SourceError:
        return False


# --------------------------------------------------------------------------- CPU load

@dataclass(frozen=True)
class CpuTimes:
    total: int  # all ticks
    idle: int   # idle + iowait ticks

    @property
    def busy(self) -> int:
        return self.total - self.idle


def cpu_times() -> CpuTimes:
    """Aggregate 'cpu' line of /proc/stat.

    Fields: user nice system idle iowait irq softirq steal [guest guest_nice].
    guest/guest_nice are already counted inside user/nice, so they are skipped.
    """
    with open(_env("PIPOWER_PROC_STAT", "/proc/stat")) as f:
        first = f.readline().split()
    if not first or first[0] != "cpu":
        raise SourceError("unexpected /proc/stat format")
    v = [int(x) for x in first[1:9]] + [0] * max(0, 8 - len(first[1:9]))
    return CpuTimes(total=sum(v), idle=v[3] + v[4])


def utilization(prev: CpuTimes, cur: CpuTimes) -> float:
    """u = 1 - Δ(idle+iowait) / Δtotal, in [0, 1]."""
    d_total = cur.total - prev.total
    if d_total <= 0:
        return 0.0
    return min(1.0, max(0.0, 1.0 - (cur.idle - prev.idle) / d_total))


def clk_tck() -> int:
    try:
        return os.sysconf("SC_CLK_TCK")
    except (ValueError, OSError):
        return 100


# --------------------------------------------------------------------------- frequency

def max_freq_hz() -> float:
    """cpuinfo_max_freq (kHz in sysfs) -> Hz."""
    path = os.path.join(_env("PIPOWER_CPUFREQ_DIR", "/sys/devices/system/cpu/cpu0/cpufreq"),
                        "cpuinfo_max_freq")
    try:
        with open(path) as f:
            return int(f.read()) * 1000.0
    except OSError as exc:
        raise SourceError(f"cannot read {path}") from exc

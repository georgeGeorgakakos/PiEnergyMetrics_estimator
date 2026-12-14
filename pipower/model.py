"""Power model for boards without current sensing (Pi 4 and older).

    P = P_idle + (P_max - P_idle) * u * (f / f_max) * (V / V_max)^2

u      CPU utilisation, 0..1, from /proc/stat
f      actual ARM clock (vcgencmd measure_clock arm)
V      core voltage (vcgencmd measure_volts core)
P_idle, P_max  board constants (published measurements, or your own calibration)
f_max  cpuinfo_max_freq
V_max  core voltage under full load (measured once with `pipower calibrate`)
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field


@dataclass
class Profile:
    name: str
    p_idle: float           # W
    p_max: float            # W, all cores at 100 %
    source: str
    v_max: float | None = None  # V; None -> voltage term disabled
    throttled: bool = False     # True if P_max was measured while the board throttled (lower bound)
    url: str = ""
    extra: dict = field(default_factory=dict)


_RPI = "https://www.raspberrypi.com/news/reducing-raspberry-pis-carbon-footprint-with-the-right-low-power-modes/"
_DRAMBLE = "https://www.pidramble.com/node/27.html"

# Published whole-board idle / full-CPU-load figures, measured at the 5 V input.
# Why these numbers (and why not others): docs/CONSTANTS.md
PROFILES: dict[str, Profile] = {
    # default for Pi 4: not reported as throttled, so P_max corresponds to f = f_max
    "pi4": Profile("Raspberry Pi 4 Model B", 2.7, 6.4,
                   "pidramble.com (J. Geerling): USB-C meter, idle vs stress --cpu 4", url=_DRAMBLE),
    "pi4-rpiltd": Profile("Raspberry Pi 4 Model B (Raspberry Pi Ltd)", 2.6, 6.2,
                          "Raspberry Pi Ltd, low-power-modes article: idle vs stress-ng/sysbench, "
                          "no cooler, THROTTLED at full load", throttled=True, url=_RPI),
    "pi400": Profile("Raspberry Pi 400", 2.6, 6.7,
                     "Raspberry Pi Ltd, low-power-modes article: idle vs stress-ng/sysbench, "
                     "not throttled (built-in heatsink)", url=_RPI),
    "pi5": Profile("Raspberry Pi 5 (Active Cooler)", 3.1, 10.1,
                   "Raspberry Pi Ltd, low-power-modes article: idle vs stress-ng/sysbench, "
                   "Active Cooler, full speed", url=_RPI),
    "pi5-nocooler": Profile("Raspberry Pi 5 (no cooler)", 3.0, 6.8,
                            "Raspberry Pi Ltd, low-power-modes article: no cooler, THROTTLED at full load",
                            throttled=True, url=_RPI),
    "pi500": Profile("Raspberry Pi 500", 2.9, 8.8,
                     "Raspberry Pi Ltd, low-power-modes article: not throttled", url=_RPI),
    "pi500plus": Profile("Raspberry Pi 500+", 2.9, 8.6,
                         "Raspberry Pi Ltd, low-power-modes article: not throttled", url=_RPI),
    "pi3b+": Profile("Raspberry Pi 3 Model B+", 1.9, 5.1,
                     "pidramble.com (J. Geerling): USB meter, idle vs stress --cpu 4", url=_DRAMBLE),
    "pi3b": Profile("Raspberry Pi 3 Model B", 1.4, 3.7,
                    "pidramble.com (J. Geerling): USB meter, idle vs stress --cpu 4", url=_DRAMBLE),
}


def detect_profile_key(model: str) -> str | None:
    m = model.lower()
    # order matters: "raspberry pi 500" contains "raspberry pi 5", "400" contains "4"
    if "raspberry pi 500+" in m or "raspberry pi 500 plus" in m:
        return "pi500plus"
    if "raspberry pi 500" in m:
        return "pi500"
    if "raspberry pi 5" in m or "compute module 5" in m:
        return "pi5"
    if "raspberry pi 400" in m:
        return "pi400"
    if "raspberry pi 4" in m or "compute module 4" in m:
        return "pi4"
    if "raspberry pi 3 model b plus" in m or "3 model b+" in m:
        return "pi3b+"
    if "raspberry pi 3 model b" in m:
        return "pi3b"
    return None


def estimate_watts(u: float, f_ratio: float, v_ratio: float, p_idle: float, p_max: float) -> float:
    """The model. With u=0 it returns P_idle; with u=f_ratio=v_ratio=1 it returns P_max."""
    return p_idle + (p_max - p_idle) * u * f_ratio * v_ratio ** 2


# --------------------------------------------------------------------------- config / calibration

def config_path() -> str:
    return os.environ.get("PIPOWER_CONFIG",
                          os.path.expanduser("~/.config/pipower/config.json"))


def load_config() -> dict:
    try:
        with open(config_path()) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_config(cfg: dict) -> str:
    path = config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(cfg, f, indent=2)
    return path


def resolve_profile(model: str, p_idle: float | None = None, p_max: float | None = None,
                    v_max: float | None = None, profile_key: str | None = None) -> Profile:
    """Published profile (auto-detected or --profile), overridden by calibration file,
    overridden by CLI flags."""
    key = profile_key or detect_profile_key(model)
    base = PROFILES.get(key) if key else None
    prof = Profile(**asdict(base)) if base else Profile(model or "unknown board", 0.0, 0.0,
                                                        "no published profile")
    cfg = load_config()
    if cfg.get("p_idle") is not None:
        prof.p_idle, prof.source = float(cfg["p_idle"]), "calibration file"
    if cfg.get("p_max") is not None:
        prof.p_max, prof.source = float(cfg["p_max"]), "calibration file"
    if cfg.get("v_max") is not None:
        prof.v_max = float(cfg["v_max"])
    if p_idle is not None:
        prof.p_idle, prof.source = p_idle, "command line"
    if p_max is not None:
        prof.p_max, prof.source = p_max, "command line"
    if v_max is not None:
        prof.v_max = v_max
    return prof

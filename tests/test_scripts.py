"""The zero-dependency shell scripts, run against the fake board."""
import os
import re
import subprocess

import pytest

from conftest import FIX, HERE

SCRIPTS = HERE.parent / "scripts"


def sh(name, *args, **env):
    return subprocess.run(["bash", str(SCRIPTS / name), *args], capture_output=True, text=True,
                          env={**os.environ, **{k: str(v) for k, v in env.items()}}, timeout=30)


def test_pi5_watts_total(fake_pi):
    fake_pi("pi5")
    r = sh("pi5_watts.sh")
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "1.92 W"


def test_pi5_watts_rails(fake_pi):
    fake_pi("pi5")
    r = sh("pi5_watts.sh", "-r")
    assert "VDD_CORE" in r.stdout and r.stdout.strip().endswith("1.92 W")


def test_pi5_watts_on_pi4_explains(fake_pi):
    fake_pi("pi4")
    r = sh("pi5_watts.sh")
    assert r.returncode != 0
    assert "no PMIC current sensing" in r.stderr


def test_pi4_watts_format(fake_pi):
    fake_pi("pi4")
    r = sh("pi4_watts.sh", INTERVAL="0.2")
    assert r.returncode == 0, r.stderr
    assert re.match(r"^\d+\.\d\d W  \(u=\d+% f=1500 MHz V=0\.8500 T=48\.2C\)$", r.stdout.strip())


def test_pi4_watts_throttle_warning(fake_pi):
    fake_pi("pi4", FAKE_THROTTLED="0x50005")
    r = sh("pi4_watts.sh", INTERVAL="0.2")
    assert "WARNING" in r.stdout


def test_cpu_util_range():
    r = sh("cpu_util.sh", "0.3")
    assert r.returncode == 0, r.stderr
    assert 0.0 <= float(r.stdout) <= 1.0


def test_mpstat_util_parses_idle_and_iowait(fake_pi):
    fake_pi("pi4", FAKE_MPSTAT_FILE=FIX / "mpstat.txt")
    r = sh("mpstat_util.sh")
    assert r.returncode == 0, r.stderr
    assert float(r.stdout) == pytest.approx(1 - (74.00 + 0.50) / 100)   # 0.255

"""End-to-end: run the real CLI against the fake board."""
import json
import subprocess
import sys

import pytest

from conftest import HERE


def pipower(*args):
    return subprocess.run([sys.executable, "-m", "pipower", *args],
                          capture_output=True, text=True, cwd=HERE.parent, timeout=60)


def test_info_pi4_reports_model_backend(fake_pi):
    fake_pi("pi4")
    r = pipower("info")
    assert r.returncode == 0, r.stderr
    assert "PMIC current   : no - model estimate only" in r.stdout
    assert "model profile  : Raspberry Pi 4 Model B  P_idle=2.7 W  P_max=6.4 W" in r.stdout
    assert "[model]" in r.stdout


def test_info_pi5_reports_native_backend(fake_pi):
    fake_pi("pi5")
    r = pipower("info")
    assert r.returncode == 0, r.stderr
    assert "yes - native measurement" in r.stdout
    assert "1.92 W  [pmic]" in r.stdout


def test_watch_json_pi5(fake_pi):
    fake_pi("pi5")
    r = pipower("watch", "--format", "json", "-n", "2", "-i", "0.2")
    rows = [json.loads(line) for line in r.stdout.splitlines()]
    assert len(rows) == 2
    assert all(row["backend"] == "pmic" and row["watts"] == pytest.approx(1.924, abs=1e-3)
               for row in rows)


def test_watch_flags_throttling(fake_pi):
    fake_pi("pi4", FAKE_THROTTLED="0x50005")
    r = pipower("watch", "-n", "1", "-i", "0.2")
    assert "⚠ under-voltage now, throttled now" in r.stdout


def test_forcing_pmic_on_pi4_fails_clearly(fake_pi):
    fake_pi("pi4")
    r = pipower("watch", "--backend", "pmic", "-n", "1")
    assert r.returncode != 0
    assert "only Pi 5" in r.stderr


def test_unknown_board_needs_constants(fake_pi, tmp_path):
    fake_pi("pi4")
    model = tmp_path / "model"
    model.write_bytes(b"Raspberry Pi Zero 2 W Rev 1.0\0")
    import os
    env = dict(os.environ, PIPOWER_MODEL_FILE=str(model))
    r = subprocess.run([sys.executable, "-m", "pipower", "watch", "-n", "1"],
                       capture_output=True, text=True, cwd=HERE.parent, env=env)
    assert r.returncode != 0 and "--p-idle and --p-max" in r.stderr


def test_run_reports_energy(fake_pi):
    fake_pi("pi4")
    r = pipower("run", "--json", "--baseline", "0", "--",
                sys.executable, "-c", "import time; t=time.time()\nwhile time.time()-t<1.5: pass")
    assert r.returncode == 0, r.stderr
    res = json.loads(r.stderr)
    assert res["backend"] == "model"
    assert 1.4 < res["duration_s"] < 3.0
    assert res["baseline_w"] == 2.7                     # --baseline 0 -> published P_idle
    assert res["energy_j"] == pytest.approx(res["mean_w"] * res["duration_s"], rel=0.02)
    assert res["mean_w"] > 2.7                          # the busy loop raised the estimate
    assert res["command_cpu_s"] > 1.0
    assert 0 < res["energy_attributed_j"] <= res["energy_above_idle_j"]


def test_profile_flag_and_throttle_warning(fake_pi):
    fake_pi("pi4")
    r = pipower("info", "--profile", "pi4-rpiltd")
    assert "P_idle=2.6 W  P_max=6.2 W" in r.stdout
    assert "measured while throttled" in r.stdout


def test_profiles_command_lists_sources(fake_pi):
    fake_pi("pi4")
    r = pipower("profiles")
    assert r.returncode == 0
    assert "pi4-rpiltd" in r.stdout and "pidramble" in r.stdout
    assert "default profile: pi4" in r.stdout


def test_compare_pi5_uses_published_profile_without_calibration(fake_pi):
    fake_pi("pi5")
    r = pipower("compare", "-n", "2", "-i", "0.2")
    assert r.returncode == 0, r.stderr
    assert "P_idle=3.1 W  P_max=10.1 W" in r.stdout and "MAPE=" in r.stdout


def test_run_propagates_exit_code(fake_pi):
    fake_pi("pi4")
    r = pipower("run", "--baseline", "0", "--", "false")
    assert r.returncode == 1


def test_calibrate_pi5_writes_config(fake_pi):
    cfg_dir = fake_pi("pi5")
    r = subprocess.run([sys.executable, "-m", "pipower", "calibrate", "--seconds", "4", "--idle", "1"],
                       capture_output=True, text=True, cwd=HERE.parent, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    cfg = json.loads((cfg_dir / "config.json").read_text())
    assert cfg["v_max"] == pytest.approx(0.85)
    assert cfg["p_idle"] == pytest.approx(1.924, abs=1e-3)

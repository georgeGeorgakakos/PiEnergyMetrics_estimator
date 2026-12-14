"""Test environment: a fake vcgencmd plus fixture files stand in for the Raspberry Pi,
so the whole suite runs on any Linux machine or in CI."""
import os
import pathlib

import pytest

HERE = pathlib.Path(__file__).parent
FIX = HERE / "fixtures"
FAKE_VCGENCMD = HERE / "bin" / "vcgencmd"


@pytest.fixture
def fake_pi(monkeypatch, tmp_path):
    """Returns a function that switches the fake board between 'pi4' and 'pi5'."""

    def use(board="pi4", **env):
        monkeypatch.setenv("PIPOWER_VCGENCMD", str(FAKE_VCGENCMD))
        monkeypatch.setenv("PIPOWER_MODEL_FILE", str(FIX / f"model_{board}"))
        monkeypatch.setenv("PIPOWER_CPUFREQ_DIR", str(FIX / "cpufreq"))
        monkeypatch.setenv("PIPOWER_CONFIG", str(tmp_path / "config.json"))
        monkeypatch.setenv("FAKE_BOARD", board)
        monkeypatch.setenv("FAKE_PMIC_FILE", str(FIX / "pmic_pi5.txt"))
        # scripts call plain `vcgencmd`, so put the fake first on PATH
        monkeypatch.setenv("PATH", f"{FAKE_VCGENCMD.parent}{os.pathsep}{os.environ['PATH']}")
        for k, v in env.items():
            monkeypatch.setenv(k, str(v))
        return tmp_path

    return use

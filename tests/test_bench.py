"""Experiment harness and analysis, on the fake board and on SYNTHETIC data."""
import csv
import json
import subprocess
import sys

import pytest

from conftest import HERE

REPO = HERE.parent


def bench(*args):
    return subprocess.run([sys.executable, str(REPO / "bench" / "run.py"), *args],
                          capture_output=True, text=True, timeout=120)


def test_matrix_logs_raw_signals_and_pmic(fake_pi, tmp_path):
    fake_pi("pi5")
    out = tmp_path / "run"
    r = bench("matrix", "--only", "idle,burn1,cpu1", "--repeats", "1", "--baseline", "0.5",
              "--load", "1.5", "--cooldown", "0.5", "-i", "0.25", "--out", str(out), "--note", "test")
    assert r.returncode == 0, r.stderr
    assert "skipped: stress-ng not installed" in r.stdout or "cpu1" in r.stdout
    rows = list(csv.DictReader(open(out / "samples.csv")))
    assert {r["phase"] for r in rows} == {"baseline", "load", "cooldown"}
    assert {r["workload"] for r in rows} >= {"idle", "burn1"}
    assert all(float(r["pmic_w"]) == pytest.approx(1.924, abs=1e-3) for r in rows)
    busy = [float(r["util"]) for r in rows if r["workload"] == "burn1" and r["phase"] == "load"]
    assert max(busy) > 0.2                                  # the burner really loaded a core
    meta = json.loads((out / "meta.json").read_text())
    assert meta["pmic_available"] and meta["note"] == "test" and meta["board"].startswith("Raspberry Pi 5")


def test_frequency_cap_is_restored(fake_pi, tmp_path, monkeypatch):
    fake_pi("pi4")
    pol = tmp_path / "policy0"
    pol.mkdir()
    (pol / "scaling_min_freq").write_text("600000")
    (pol / "scaling_max_freq").write_text("1500000")
    monkeypatch.setenv("PIPOWER_CPUFREQ_POLICY", str(pol))
    out = tmp_path / "run"
    r = bench("matrix", "--only", "idle", "--repeats", "1", "--baseline", "0.2", "--load", "0.3",
              "--cooldown", "0.2", "-i", "0.1", "--freqs", "1000000", "--out", str(out))
    assert r.returncode == 0, r.stderr
    assert (pol / "scaling_min_freq").read_text() == "600000"
    assert (pol / "scaling_max_freq").read_text() == "1500000"
    rows = list(csv.DictReader(open(out / "samples.csv")))
    assert {r["freq_cap_khz"] for r in rows} == {"1000000"}


def test_overhead_experiment(fake_pi, tmp_path):
    fake_pi("pi5")
    r = bench("overhead", "--intervals", "0.2", "--seconds", "0.6", "--out", str(tmp_path))
    assert r.returncode == 0, r.stderr
    rows = list(csv.DictReader(open(tmp_path / "overhead.csv")))
    assert {r["mode"] for r in rows} == {"model", "pmic"}
    assert all(float(r["cpu_ms_per_sample"]) > 0 for r in rows)


def test_analysis_recovers_known_model_on_synthetic_data(tmp_path):
    pytest.importorskip("pandas")
    pytest.importorskip("matplotlib")
    import synth_bench
    d = synth_bench.generate(tmp_path / "synth")
    r = subprocess.run([sys.executable, str(REPO / "bench" / "analyze.py"), str(d)],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    import pandas as pd
    m = pd.read_csv(d / "analysis" / "metrics.csv").set_index("model")
    fitted = m.drop(index="M0 published")
    assert fitted.MAPE_pct.idxmin() in ("M3 u·f·V²", "M5 two-point")   # the generating form wins
    assert m.loc["M3 u·f·V²", "MAPE_pct"] < 5
    assert m.loc["M1 linear-u", "MAPE_pct"] > m.loc["M3 u·f·V²", "MAPE_pct"]
    assert (d / "analysis" / "table_models.tex").read_text().startswith(r"\begin{table}")
    assert (d / "analysis" / "fig_pred_vs_ref.pdf").exists()

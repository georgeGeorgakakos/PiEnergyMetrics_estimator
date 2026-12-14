"""SYNTHETIC bench results for testing bench/analyze.py. Not measurements: never use for the paper.

Ground truth: P = 2.0 + 4.5 * u * (f/f_max) * (V/V_max)^2 + 0.4 * u^2 + noise (Pi 5-like scale).
"""
import csv
import json
import random
from pathlib import Path

FIELDS = ["run_id", "workload", "rep", "freq_cap_khz", "phase", "ts", "t_rel", "util", "freq_hz",
          "f_max_hz", "core_v", "soc_temp_c", "pmic_temp_c", "throttled", "pmic_w", "meter_w", "sample_s"]
WORKLOADS = {"idle": 0.02, "burn1-25": 0.07, "burn1": 0.25, "burn2": 0.5, "burn4-50": 0.5,
             "cpu3": 0.75, "burn4": 1.0, "cpu4": 1.0}
F_MAX = 2.4e9
DVFS = {1.5e9: 0.78, 2.0e9: 0.85, 2.4e9: 0.90}   # clock -> core voltage


def truth(u, f, v):
    return 2.0 + 4.5 * u * (f / F_MAX) * (v / 0.90) ** 2 + 0.4 * u ** 2


def generate(out: Path, seed: int = 1, noise: float = 0.05) -> Path:
    rnd = random.Random(seed)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "samples.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        t = 0.0
        for cap in (None, 1.5e9):
            for rep in (1, 2):
                for name, u0 in WORKLOADS.items():
                    rid = f"{name}-r{rep}" + (f"-f{int(cap / 1000)}" if cap else "")
                    for phase, n in (("baseline", 5), ("load", 30), ("cooldown", 5)):
                        for i in range(n):
                            t += 1
                            u = min(1.0, max(0.0, (u0 if phase == "load" else 0.02) + rnd.gauss(0, 0.01)))
                            f = cap or (F_MAX if u > 0.05 else 1.5e9)
                            v = DVFS[f]
                            w.writerow({"run_id": rid, "workload": name, "rep": rep,
                                        "freq_cap_khz": int(cap / 1000) if cap else "", "phase": phase,
                                        "ts": 1.8e9 + t, "t_rel": t, "util": round(u, 5), "freq_hz": f,
                                        "f_max_hz": F_MAX, "core_v": v, "soc_temp_c": 50, "pmic_temp_c": 45,
                                        "throttled": 0, "pmic_w": round(truth(u, f, v) + rnd.gauss(0, noise), 5),
                                        "meter_w": "", "sample_s": 0.02})
    (out / "meta.json").write_text(json.dumps({"board": "Raspberry Pi 5 Model B Rev 1.0",
                                               "synthetic": True}, indent=2))
    return out

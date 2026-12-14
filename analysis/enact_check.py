#!/usr/bin/env python3
"""Plausibility check of the ENACT telemetry dataset (Zenodo 10.5281/zenodo.18920397)
as a source of Raspberry Pi 4 power constants.

Usage:
    pip install pandas numpy matplotlib
    python3 analysis/enact_check.py path/to/node_telemetry_pods_on.csv [more node_telemetry_*.csv]

Prints summary statistics and a least-squares fit P = a + b*u for each node, and writes
docs/img/enact_rpi4_vs_published.png. The data files are not stored in this repository:
download them from Zenodo (CC BY 4.0). Background and conclusions: docs/CONSTANTS.md
"""
import pathlib
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parents[1]
FIG = REPO / "docs" / "img" / "enact_rpi4_vs_published.png"

# Published whole-board Pi 4 range used as the plausibility envelope (see docs/CONSTANTS.md)
PI4_IDLE_W, PI4_MAX_W = 2.6, 6.4

SERIES = "#257de0"   # categorical slot 1
TEXT, TEXT2, GRID = "#191919", "#666666", "#e5e5e5"


def load(paths):
    frames = [pd.read_csv(p, parse_dates=["timestamp"]) for p in paths]
    return pd.concat(frames, ignore_index=True)


def summarise(df):
    rows = []
    for node, g in df.groupby("node_name"):
        u, w = g["CPU (%)"].to_numpy(), g["Energy (watts)"].to_numpy()
        b, a = np.polyfit(u, w, 1)
        r = np.corrcoef(u, w)[0, 1]
        rows.append({
            "node": node, "samples": len(g),
            "cpu_mean": u.mean(), "cpu_p99": np.percentile(u, 99),
            "watts_mean": w.mean(), "watts_sd": w.std(),
            "watts_min": w.min(), "watts_max": w.max(),
            "fit_a_W": a, "fit_b_W": b, "r2": r * r,
        })
    return pd.DataFrame(rows).set_index("node")


def plot(df):
    rpi = df[df["node_name"] == "rpi4"]
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
    ax.axhspan(PI4_IDLE_W, PI4_MAX_W, color="#d9d9d9", lw=0)
    ax.text(0.765, PI4_MAX_W + 2.5,
            f"Published Pi 4 whole-board range: {PI4_IDLE_W}–{PI4_MAX_W} W (idle → 4 cores at 100 %)",
            va="bottom", ha="right", fontsize=8.5, color=TEXT)
    ax.scatter(rpi["CPU (%)"], rpi["Energy (watts)"], s=9, color=SERIES, alpha=0.35, lw=0)
    ax.text(0.01, 68,
            f'ENACT "rpi4" node, reported "Energy (watts)": mean {rpi["Energy (watts)"].mean():.1f} W '
            f'(n = {len(rpi):,})',
            ha="left", fontsize=8.5, color=TEXT)
    ax.set_xlim(0, 0.78)
    ax.set_ylim(0, 105)
    ax.set_xlabel('CPU utilisation as reported ("CPU (%)" column, 0–1)', color=TEXT2, fontsize=9)
    ax.set_ylabel('Power (W)', color=TEXT2, fontsize=9)
    ax.set_title("ENACT telemetry vs the physical power range of a Raspberry Pi 4",
                 loc="left", fontsize=11, color=TEXT)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=TEXT2, labelsize=8.5)
    fig.text(0.01, 0.01, "Data: ENACT, Zenodo 10.5281/zenodo.18920397 (CC BY 4.0). "
             "Range: pidramble.com, Raspberry Pi Ltd.", fontsize=7, color=TEXT2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    FIG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG)
    fig.savefig(FIG.with_suffix(".pdf"))
    return FIG


def main(paths):
    if not paths:
        sys.exit(__doc__)
    df = load(paths)
    stats = summarise(df)
    pd.set_option("display.width", 160)
    print(stats.round(3).to_string())
    rpi = stats.loc["rpi4"]
    print(f"\nrpi4 mean power is {rpi.watts_mean / PI4_MAX_W:.1f}x the published Pi 4 maximum "
          f"({PI4_MAX_W} W); fitted slope {rpi.fit_b_W:.1f} W per unit of CPU vs "
          f"{PI4_MAX_W - PI4_IDLE_W:.1f} W published idle-to-max range.")
    print(f"figure: {plot(df)}")


if __name__ == "__main__":
    main(sys.argv[1:])

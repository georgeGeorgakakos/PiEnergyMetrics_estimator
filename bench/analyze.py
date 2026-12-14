#!/usr/bin/env python3
"""Analysis of bench/run.py results: model variants vs a reference, tables and figures for the paper.

    pip install -e '.[analysis]'
    python3 bench/analyze.py results/<run-dir> [more dirs] [--reference pmic|meter] [--profile pi5]

The harness stores raw signals only, so every model is computed here on the same samples:

  M0 published  P = P_idle + (P_max-P_idle) * u * f/f_max * (V/V_max)^2  with a published profile (no fitting)
  M1 linear-u   P = a + b*u                                              fitted
  M2 u*f        P = a + b*u*f/f_max                                      fitted
  M3 u*f*V^2    P = a + b*u*f/f_max*(V/V_max)^2   (pipower's form)       fitted
  M4 poly-u     P = a + b*u + c*u^2 + d*u^3       (PowerJoular-style)    fitted
  M5 two-point  M3 form, a = mean idle power, a+b = mean power of the heaviest CPU workload
                (what `pipower calibrate` does on a board with a reference)

Fitted models are evaluated with leave-one-workload-out cross-validation: each workload is predicted
by a model fitted on all the others, so no model is scored on data it was trained on.

Outputs go to <first-dir>/analysis/: metrics.csv, per_workload.csv, energy_per_run.csv,
table_models.tex, and figures (PDF + PNG).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from pipower import model as PM  # noqa: E402

MODELS = ["M0 published", "M1 linear-u", "M2 u·f", "M3 u·f·V²", "M4 poly-u", "M5 two-point"]
HEAVY = ("cpu4", "burn4")       # candidates for the two-point calibration's full-load workload
SERIES = ["#257de0", "#e07a1f", "#2a9d8f", "#8e5bd0", "#c94a6e", "#7a7a7a"]  # fixed order per model


# --------------------------------------------------------------------------- loading

def load(dirs: list[str], settle_s: float, reference: str | None) -> tuple[pd.DataFrame, dict, str]:
    frames, meta = [], {}
    for d in dirs:
        df = pd.read_csv(Path(d) / "samples.csv")
        df["source_dir"] = d
        frames.append(df)
        meta = json.loads((Path(d) / "meta.json").read_text())
    df = pd.concat(frames, ignore_index=True)
    if reference is None:
        reference = "pmic" if df["pmic_w"].notna().any() else "meter"
    ref_col = f"{reference}_w"
    if df[ref_col].isna().all():
        sys.exit(f"no {reference} readings in the data: cannot evaluate against it")

    # keep steady-state load samples (drop the first settle_s seconds of each load phase)
    load_ = df[df.phase == "load"].copy()
    start = load_.groupby("run_id")["t_rel"].transform("min")
    load_ = load_[load_.t_rel - start >= settle_s]
    load_ = load_.dropna(subset=[ref_col, "util"])
    load_["P_ref"] = load_[ref_col]

    f_max = load_["f_max_hz"].dropna().max()
    load_["fr"] = (load_["freq_hz"] / f_max).fillna(1.0) if pd.notna(f_max) else 1.0
    full = load_[load_.util > 0.9]["core_v"].dropna()
    v_max = full.max() if len(full) else load_["core_v"].max()
    load_["vr"] = (load_["core_v"] / v_max).fillna(1.0) if pd.notna(v_max) else 1.0
    load_["throttled_now"] = load_["throttled"].fillna(0).astype(int) & 0xF != 0
    meta["_v_max"], meta["_f_max"] = v_max, f_max
    return load_, meta, reference


# --------------------------------------------------------------------------- models

def design(df: pd.DataFrame, model: str) -> np.ndarray:
    u, fr, vr = df.util.to_numpy(), df.fr.to_numpy(), df.vr.to_numpy()
    one = np.ones_like(u)
    if model == "M1 linear-u":
        return np.column_stack([one, u])
    if model == "M2 u·f":
        return np.column_stack([one, u * fr])
    if model in ("M3 u·f·V²", "M5 two-point", "M0 published"):
        return np.column_stack([one, u * fr * vr ** 2])
    if model == "M4 poly-u":
        return np.column_stack([one, u, u ** 2, u ** 3])
    raise ValueError(model)


def fit(df: pd.DataFrame, model: str, profile: PM.Profile | None) -> np.ndarray:
    if model == "M0 published":
        if profile is None or profile.p_max <= 0:
            return np.array([np.nan, np.nan])
        return np.array([profile.p_idle, profile.p_max - profile.p_idle])
    if model == "M5 two-point":
        if "freq_cap_khz" in df and df.freq_cap_khz.isna().any():
            df = df[df.freq_cap_khz.isna()]          # calibrate at the default (uncapped) clock
        idle = df[df.workload == "idle"].P_ref
        heavy = next((df[df.workload == h].P_ref for h in HEAVY if (df.workload == h).any()), None)
        if idle.empty or heavy is None:
            return np.array([np.nan, np.nan])
        return np.array([idle.mean(), heavy.mean() - idle.mean()])
    coef, *_ = np.linalg.lstsq(design(df, model), df.P_ref.to_numpy(), rcond=None)
    return coef


def predict(df: pd.DataFrame, model: str, coef: np.ndarray) -> np.ndarray:
    return design(df, model) @ coef


def cross_validate(df: pd.DataFrame, profile: PM.Profile | None) -> pd.DataFrame:
    """Leave-one-workload-out predictions for every model (M0 needs no training)."""
    out = df.copy()
    for m in MODELS:
        out[m] = np.nan
        for w in df.workload.unique():
            test = df.workload == w
            train = df[~test]
            if m == "M5 two-point" and w in ("idle",) + HEAVY:
                train = df   # the two calibration points are, by definition, measured
            coef = fit(train, m, profile)
            out.loc[test, m] = predict(df[test], m, coef)
    return out


# --------------------------------------------------------------------------- metrics

def metrics(pred: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rows, per_w = [], []
    for m in MODELS:
        if pred[m].isna().all():
            continue
        err = pred[m] - pred.P_ref
        rows.append({"model": m, "MAE_W": err.abs().mean(), "RMSE_W": np.sqrt((err ** 2).mean()),
                     "MAPE_pct": (err.abs() / pred.P_ref).mean() * 100, "bias_W": err.mean(),
                     "n": int(err.notna().sum())})
        for w, g in pred.groupby("workload"):
            e = g[m] - g.P_ref
            per_w.append({"model": m, "workload": w, "ref_W": g.P_ref.mean(), "pred_W": g[m].mean(),
                          "MAPE_pct": (e.abs() / g.P_ref).mean() * 100, "util": g.util.mean()})
    # energy per run (rectangle rule over the steady-state load window)
    energy = []
    for rid, g in pred.sort_values("t_rel").groupby("run_id"):
        dt = g.t_rel.diff().fillna(g.t_rel.diff().median()).to_numpy()
        e_ref = float((g.P_ref.to_numpy() * dt).sum())
        row = {"run_id": rid, "workload": g.workload.iloc[0], "E_ref_J": e_ref}
        for m in MODELS:
            if not g[m].isna().all():
                e = float((g[m].to_numpy() * dt).sum())
                row[f"{m} J"] = e
                row[f"{m} err%"] = (e - e_ref) / e_ref * 100
        energy.append(row)
    return pd.DataFrame(rows), pd.DataFrame(per_w), pd.DataFrame(energy)


def latex_table(mt: pd.DataFrame, reference: str, path: Path) -> None:
    lines = [r"\begin{table}[t]", r"\centering",
             rf"\caption{{Model accuracy against the {reference.upper()} reference "
             r"(leave-one-workload-out; steady-state samples).}}",
             r"\label{tab:models}", r"\begin{tabular}{lrrrr}", r"\toprule",
             r"Model & MAE (W) & RMSE (W) & MAPE (\%) & Bias (W) \\", r"\midrule"]
    for _, r in mt.iterrows():
        name = r.model.replace("·", r"$\cdot$").replace("²", r"$^2$")
        lines.append(f"{name} & {r.MAE_W:.3f} & {r.RMSE_W:.3f} & {r.MAPE_pct:.1f} & {r.bias_W:+.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    path.write_text("\n".join(lines) + "\n")


# --------------------------------------------------------------------------- figures

def figures(pred: pd.DataFrame, per_w: pd.DataFrame, reference: str, out: Path, label: str) -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    TEXT2, GRID = "#666666", "#e5e5e5"
    plt.rcParams.update({"font.size": 8, "axes.edgecolor": GRID, "axes.labelcolor": TEXT2,
                         "xtick.color": TEXT2, "ytick.color": TEXT2})
    paths = []

    def finish(fig, ax, name):
        ax.grid(axis="y", color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        if label:
            fig.text(0.99, 0.01, label, ha="right", va="bottom", fontsize=6, color="#c94a6e")
        fig.tight_layout()
        for ext in ("pdf", "png"):
            p = out / f"{name}.{ext}"
            fig.savefig(p, dpi=200)
            paths.append(p)
        plt.close(fig)

    shown = [m for m in ("M0 published", "M3 u·f·V²", "M4 poly-u") if not pred[m].isna().all()]

    # 1. predicted vs reference
    fig, ax = plt.subplots(figsize=(3.4, 3.0))
    lo, hi = pred.P_ref.min() * 0.9, max(pred.P_ref.max(), *(pred[m].max() for m in shown)) * 1.05
    ax.plot([lo, hi], [lo, hi], color=TEXT2, lw=0.8, ls="--", label="y = x")
    for m in shown:
        ax.scatter(pred.P_ref, pred[m], s=6, alpha=0.5, lw=0, color=SERIES[MODELS.index(m)], label=m)
    ax.set(xlim=(lo, hi), ylim=(lo, hi), xlabel=f"{reference.upper()} reference (W)", ylabel="Model (W)")
    ax.legend(frameon=False, fontsize=7, markerscale=2)
    finish(fig, ax, "fig_pred_vs_ref")

    # 2. power vs utilisation, reference only
    fig, ax = plt.subplots(figsize=(3.4, 2.6))
    ax.scatter(pred.util, pred.P_ref, s=5, alpha=0.5, lw=0, color=SERIES[0])
    ax.set(xlabel="CPU utilisation u", ylabel=f"{reference.upper()} power (W)")
    finish(fig, ax, "fig_power_vs_util")

    # 3. per-workload MAPE for the shown models
    pw = per_w[per_w.model.isin(shown)].pivot(index="workload", columns="model", values="MAPE_pct")
    pw = pw.loc[per_w.groupby("workload").util.mean().sort_values().index.intersection(pw.index)]
    fig, ax = plt.subplots(figsize=(7.0, 2.4))
    x = np.arange(len(pw.index))
    width = 0.8 / max(len(shown), 1)
    for i, m in enumerate(shown):
        if m in pw:
            ax.bar(x + (i - (len(shown) - 1) / 2) * width, pw[m], width * 0.9,
                   color=SERIES[MODELS.index(m)], label=m)
    ax.set_xticks(x, pw.index, rotation=30, ha="right")
    ax.set_ylabel("MAPE (%)")
    ax.legend(frameon=False, fontsize=7, ncol=len(shown), loc="lower left", bbox_to_anchor=(0, 1.0))
    finish(fig, ax, "fig_mape_per_workload")
    return paths


# --------------------------------------------------------------------------- main

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--reference", choices=["pmic", "meter"], help="default: pmic if present, else meter")
    ap.add_argument("--profile", help="published profile for M0 (default: auto-detected from meta.json)")
    ap.add_argument("--settle", type=float, default=5.0, help="seconds dropped at the start of each load phase")
    ap.add_argument("--label", default="", help="text stamped on figures, e.g. 'SYNTHETIC DATA'")
    args = ap.parse_args(argv)

    df, meta, reference = load(args.dirs, args.settle, args.reference)
    key = args.profile or PM.detect_profile_key(meta.get("board", ""))
    profile = PM.PROFILES.get(key) if key else None
    if meta.get("synthetic"):
        args.label = args.label or "SYNTHETIC DATA"

    pred = cross_validate(df, profile)
    mt, per_w, energy = metrics(pred)
    out = Path(args.dirs[0]) / "analysis"
    out.mkdir(exist_ok=True)
    mt.to_csv(out / "metrics.csv", index=False)
    per_w.to_csv(out / "per_workload.csv", index=False)
    energy.to_csv(out / "energy_per_run.csv", index=False)
    latex_table(mt, reference, out / "table_models.tex")
    figs = figures(pred, per_w, reference, out, args.label)

    pd.set_option("display.width", 160)
    print(f"board: {meta.get('board')}  reference: {reference}  profile for M0: {key}  "
          f"samples: {len(df)}  throttled samples: {int(df.throttled_now.sum())}  "
          f"V_max: {meta['_v_max']}")
    print(mt.round(3).to_string(index=False))
    e_cols = [c for c in energy.columns if c.endswith("err%")]
    if e_cols:
        print("\nenergy error per run (%), mean of |err|:")
        print(energy[e_cols].abs().mean().round(2).to_string())
    print(f"\noutputs: {out}  ({len(figs)} figure files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

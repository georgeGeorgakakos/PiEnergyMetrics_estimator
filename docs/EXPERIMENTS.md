# Experiment protocol

[⬅ Back to the main README](../README.md) · [Methodology](methodology.md) · [Where the numbers come from](CONSTANTS.md)

How to produce the evaluation data with `bench/run.py` and turn it into tables and figures with
`bench/analyze.py`. Written so every number can be reproduced and every run is traceable.

## Research questions

| ID | Question | Experiment |
|---|---|---|
| **RQ1** | How accurate is a hardware-free power model, compared with a native measurement on the same board? | **E1**: Pi 5, model variants vs PMIC |
| **RQ2** | How accurate are the published-constant estimates on a board without current sensing? | **E2**: Pi 4, model vs external meter |
| **RQ3** | How does the model compare with an existing software estimator? | **E3**: PowerJoular on the same runs |
| **RQ4** | What does the telemetry itself cost on the edge node? | **E4**: sampler overhead per interval |
| **RQ5** | How much does throttling bias the constants and the readings? | **E6**: with vs without cooling |

## Hardware

| Item | Purpose | Notes |
|---|---|---|
| Raspberry Pi 5 (4 or 8 GB) + **Active Cooler** + official 27 W PSU | E1, E4, E6 | PMIC gives the native reference |
| Raspberry Pi 4 Model B (existing, DietPi) + official PSU + heatsink/fan | E2, E4 | the board the published constants describe |
| **Shelly Plug (Gen2 or newer)** | E2 reference; cross-check of the PMIC on the Pi 5 | read automatically by the harness (`--meter shelly:<ip>`); measures at the wall, so it includes supply losses |
| Wired Ethernet for both Pis | stable network, Wi-Fi off during runs | |

A USB-C inline meter with only a display is not enough: readings must be logged with timestamps.

## Preparing a board

```bash
sudo apt install -y stress-ng git python3-venv
git clone https://github.com/georgeGeorgakakos/PiEnergyMetrics_estimator.git
cd PiEnergyMetrics_estimator
python3 -m venv .venv && . .venv/bin/activate && pip install -e '.[analysis]'
sudo usermod -aG video $USER          # vcgencmd without sudo, then log out and in
```

Before every session:

1. Same PSU, same cooling, same peripherals as recorded in `--note`.
2. Stop anything that loads the CPU (desktop, cron jobs, K3s agent unless the experiment needs it).
3. Let the board idle for 5 minutes after boot.
4. Record room temperature in `--note`.
5. Check with `python3 bench/run.py quick`: three short workloads, then look at `samples.csv`.

## Runs

### E1: Pi 5, model vs PMIC (RQ1)

```bash
# default clock, 15 workloads x 3 repeats, ~45 min
python3 bench/run.py matrix --meter shelly:<ip> --note "Pi5 8GB, Active Cooler, 27W PSU, 22C"

# frequency sweep (needs root to pin the clock), ~2 h
sudo .venv/bin/python bench/run.py matrix --freqs 1500000,2000000,2400000 \
     --meter shelly:<ip> --note "freq sweep, Active Cooler"
```

### E2: Pi 4, model vs external meter (RQ2)

```bash
python3 bench/run.py matrix --meter shelly:<ip> --note "Pi4 rev1.4 DietPi, heatsink+fan, official PSU"
```

The Shelly measures at the wall and the published constants are at the 5 V input. Report the error both
raw and after a constant supply-loss offset (fitted on the idle workload only), and say which one you use.

### E3: PowerJoular baseline (RQ3)

Run PowerJoular next to the harness during the same matrix and keep its CSV:

```bash
sudo powerjoular -f results/powerjoular.csv &      # build: https://github.com/joular/powerjoular
python3 bench/run.py matrix --meter shelly:<ip> --note "with powerjoular running"
```

Merge by timestamp in the analysis. Note that both tools load the CPU slightly; E4 quantifies `pipower`'s share.

### E4: overhead (RQ4)

```bash
python3 bench/run.py overhead --intervals 0.5,1,2,5 --seconds 300
```

Reports CPU-ms per sample and the share of one core and of the whole CPU, for model-only and PMIC sampling.

### E6: throttling (RQ5)

Repeat the `cpu4` and `burn4` workloads without the cooler (`--only cpu4,burn4 --note "no cooler"`).
The `throttled` column and the clock trace show when it starts; compare full-load power with the cooled runs.

## Analysis

```bash
python3 bench/analyze.py results/<E1-dir> [results/<E1-freq-dir>]          # PMIC reference
python3 bench/analyze.py results/<E2-dir> --reference meter --profile pi4  # Pi 4 vs Shelly
```

Outputs in `<first-dir>/analysis/`:

| File | Content | Paper |
|---|---|---|
| `metrics.csv`, `table_models.tex` | MAE, RMSE, MAPE, bias per model | Table: model accuracy |
| `per_workload.csv`, `fig_mape_per_workload.pdf` | error per workload, ordered by utilisation | Figure: where models fail |
| `fig_pred_vs_ref.pdf` | model vs reference scatter | Figure: overall agreement |
| `fig_power_vs_util.pdf` | measured power vs utilisation | Figure: linearity check |
| `energy_per_run.csv` | energy (J) error per run | Text: energy accuracy |

Fitted models are scored with **leave-one-workload-out** cross-validation, so no model is evaluated on
the workload it was fitted on. M0 uses published constants and is not fitted at all.

## Data management

- Each run directory holds `samples.csv` (raw signals, one row per sample) and `meta.json`
  (board, OS, kernel, firmware, durations, meter, note).
- Commit the run directories used in the paper under `results/` and archive the tagged release on
  Zenodo for a DOI before submission.
- Never mix synthetic data with measurements: `tests/synth_bench.py` exists only to test the analysis,
  and its figures are stamped **SYNTHETIC DATA**.

# Energy metrics guide

How `pipower` gets power (W) and energy (J) on a Raspberry Pi: what is measured natively, what is calculated,
which inputs are fixed and which change every sample, and how to read the values out.

[⬅ Back to the main README](../README.md) · [Methodology](methodology.md) · [Where the numbers come from](CONSTANTS.md) · [Published values](../Papers/README.md)

---

## 1. Two ways to get watts

| | **Native (measured)** | **Calculated (model)** |
|---|---|---|
| Boards | Pi 5, Pi 500, Pi 500+, CM5 | Pi 4, Pi 400, CM4, Pi 3 B/B+ (and any board when forced) |
| Source | PMIC ADC: `vcgencmd pmic_read_adc` | `/proc/stat`, `vcgencmd measure_clock arm`, `vcgencmd measure_volts core`, sysfs |
| Formula | P = Σ (V_rail × I_rail) | P = P_idle + (P_max − P_idle) · u · (f / f_max) · (V / V_max)² |
| Extra hardware | none | none |
| Needs constants | no | yes: P_idle, P_max (V_max optional) |
| Backend name | `pmic` | `model` |
| Chosen when | PMIC rails are readable (`--backend auto`, default) | no PMIC, or `--backend model` |

`pipower info` tells you which one your board uses.

### 1.1 Native: Pi 5 family

```bash
vcgencmd pmic_read_adc          # raw rails: <rail>_A current(..)=…A and <rail>_V volt(..)=…V
pipower watch                   # pairs each rail's A with its V, multiplies, sums
./scripts/pi5_watts.sh -r       # same in bash, with per-rail breakdown
```

What it covers: the power the PMIC delivers on its rails (SoC, RAM, I/O). What it does **not** cover: USB
devices, losses in the input regulator, and anything outside the PMIC. `EXT5V_V` is the 5 V input voltage only;
there is no input current. So a native reading is usually **lower** than a meter at the USB-C input.

### 1.2 Calculated: Pi 4 and older

The board has no current sensing, so power is estimated from four OS signals and two board constants.

| Symbol | Meaning | Read from | Unit |
|---|---|---|---|
| u | CPU utilisation of the whole system | `/proc/stat`: u = 1 − Δ(idle + iowait) / Δ(all fields) | 0–1 |
| f | actual ARM clock (drops when throttled) | `vcgencmd measure_clock arm` | Hz |
| f_max | maximum ARM clock | `/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq` (kHz) | Hz |
| V | core voltage now | `vcgencmd measure_volts core` | V |
| V_max | core voltage at full load | `pipower calibrate` (or `--v-max`) | V |
| P_idle | whole-board power at u = 0 | published profile, calibration file or `--p-idle` | W |
| P_max | whole-board power, all cores 100 % at f_max | published profile, calibration file or `--p-max` | W |

How the formula behaves:

- u = 0 → P = P_idle. u = 1, f = f_max, V = V_max → P = P_max.
- If f or f_max cannot be read, f/f_max = 1. If V_max is not set, (V/V_max)² = 1.
- So the model degrades gracefully: **u·f·V²** (Pi 4 after `calibrate`) → **u·f** (Pi 4 before `calibrate`) → **u only** (no `vcgencmd`, e.g. an emulator).

---

## 2. Static vs dynamic inputs

| Input | Type | Changes when | How often pipower reads it |
|---|---|---|---|
| Board model (`/proc/device-tree/model`) | **static** | never | once at start |
| f_max | **static** | never (hardware/firmware limit) | once at start |
| P_idle, P_max | **static** per board | when you recalibrate or change profile/flags | once at start |
| V_max | **static** per board | when you rerun `pipower calibrate` | once at start |
| Baseline for `run` | **per run** | each `pipower run` (3 s idle measurement by default) | once per run |
| CPU governor / clock cap | **semi-static** | when you change it | not read (record it in your notes) |
| u (CPU utilisation) | **dynamic** | every scheduler tick | every sample, as a difference between two reads |
| f (ARM clock) | **dynamic** | DVFS, throttling | every sample |
| V (core voltage) | **dynamic** | follows f | every sample |
| SoC temperature | **dynamic** | load, cooling | every sample (logged, not in the formula) |
| Throttle bits (`get_throttled`) | **dynamic** | under-voltage, heat | every sample; any "now" bit marks the reading untrustworthy |
| PMIC rails (Pi 5) | **dynamic** | continuously | every sample |

Practical meaning:

- **Static inputs set the scale.** On a Pi 4, P_idle and P_max decide the absolute watts. A wrong P_idle shifts
  every reading by the same amount; a wrong P_max stretches or squeezes the range.
- **Dynamic inputs set the shape.** u, f and V decide where between P_idle and P_max each sample falls.
- **Static inputs differ between sources** (see `Papers/README.md`, Table 1 and 2): the Pi 4 idle ranges from about
  2.2 to 2.7 W and full load from about 5.7 to 6.8 W, depending on firmware, 32/64-bit OS, cooling and instrument.
  Calibrating on your own board removes this spread.

Sampling interval: `watch` 1 s (`-i` to change), `run` 0.5 s, `calibrate` 0.5 s. u is always the average over the
interval, so shorter intervals show more detail but cost more CPU (measure it with `bench/run.py overhead`).

---

## 3. From watts to joules

Energy is power summed over time:

$$E = \sum_k P_k \cdot \Delta t_k \quad\text{(J)}$$

`pipower run -- CMD` reports four energy figures:

| Field | Formula | Meaning |
|---|---|---|
| `energy_j` | Σ P·Δt over the run | everything the board used during the command |
| `energy_above_idle_j` | max(0, energy_j − baseline_w × duration_s) | energy caused by activity, not by being switched on |
| `energy_attributed_j` | energy_above_idle_j × share, share = command CPU time / all busy CPU time | the part caused by **your** command, not by other processes |
| `energy_per_run_j` | energy_j / repeat | average per repetition |

Also reported: `mean_w`, `peak_w`, `baseline_w`, `duration_s`, `command_cpu_s`, `system_busy_cpu_s`, and
`trustworthy` (false if the board throttled during the run).

---

## 4. Worked examples

**Pi 4, default profile (P_idle = 2.7 W, P_max = 6.4 W), no voltage term**

| u | f / f_max | P = 2.7 + 3.7 · u · f/f_max |
|---:|---:|---:|
| 0 | 1 | 2.70 W |
| 0.5 | 1 | 4.55 W |
| 1 | 1 | 6.40 W |
| 1 | 0.8 (throttled) | 5.66 W |

**Pi 4 after calibration (V_max = 0.90 V), full load while throttled: u = 1, f/f_max = 0.8, V = 0.85 V**

(V/V_max)² = (0.85/0.90)² = 0.892 → P = 2.7 + 3.7 × 1 × 0.8 × 0.892 = **5.34 W**.
Ten seconds like that: E = 5.34 W × 10 s = **53.4 J**.

**Attribution:** a 20 s command, measured E = 100 J, baseline 2.7 W → above idle = 100 − 2.7 × 20 = 46 J.
The command used 15 s of CPU out of 18 s of busy CPU → share = 0.833 → attributed = **38.3 J**.

---

## 5. How to receive the values

| Need | Command | Output |
|---|---|---|
| What can this board do? | `pipower info` | board, backend, profile, f_max, throttle state, one reading |
| Live watts | `pipower watch` | one line per sample: time, W, backend, u, f, V, T, throttle |
| Log to file | `pipower watch --format csv > log.csv` | `ts,watts,backend,util,freq_mhz,core_v,temp_c,throttled` |
| Machine-readable stream | `pipower watch --format json` | one JSON object per sample |
| Publish to a broker | `pipower watch --mqtt HOST:1883 --sensor-id ID` | `{"measurement": W}` on `ID/measurement` (OpenSwarm format) |
| Energy of a command | `pipower run --repeat 5 -- CMD` (add `--json`) | the fields in section 3 |
| Model vs measurement (Pi 5) | `pipower compare -n 60` | PMIC W, model W, error per sample; MAE and MAPE |
| Pin down V_max (and P_idle/P_max on Pi 5) | `pipower calibrate` | `~/.config/pipower/config.json` |
| Your own constants | `--p-idle X --p-max Y [--v-max Z]` on any command | overrides profile and calibration |
| Without Python | `./scripts/pi4_watts.sh`, `./scripts/pi5_watts.sh`, `./scripts/cpu_util.sh` | one reading |

---

## 6. Accuracy checklist

- **Pi 5:** measured, but rails only. Expect readings below a USB-C meter by the USB load and regulator losses.
- **Pi 4:** estimated. The error is set mainly by P_idle and P_max. Use published values only as a start;
  measure your own idle and full load once (USB-C meter or smart plug) and pass them as `--p-idle` / `--p-max`,
  or write them into `~/.config/pipower/config.json`. `pipower calibrate` on a Pi 4 sets V_max only.
- **Throttling:** if `trustworthy` is false or `get_throttled` shows "now" bits, the reading is not reliable
  (under-voltage or heat). Fix the supply or cooling and repeat.
- **What the model ignores:** memory, storage, network and USB load are not separate terms; they show up only
  through u. I/O-heavy workloads are likely to be under-estimated.
- **Report** board revision, firmware, OS (32/64-bit), governor, cooling, supply and sampling interval with every result.

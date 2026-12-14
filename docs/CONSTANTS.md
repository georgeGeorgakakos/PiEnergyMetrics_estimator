<div align="center">

# 📐 Where the numbers come from

**Justification of the power constants used by `pipower`, the sources behind them,
and the datasets that were examined and rejected.**

[⬅ Back to the main README](../README.md) ·
[Methodology](methodology.md) ·
[Reproduce the dataset check](#-reproduce-the-enact-check)

</div>

---

## TL;DR

| Profile (`--profile`) | P_idle | P_max | Source | Throttled at P_max? | Default for |
|---|---:|---:|---|:---:|---|
| `pi4` | **2.7 W** | **6.4 W** | pidramble.com | not reported | Pi 4 Model B, CM4 |
| `pi4-rpiltd` | 2.6 W | 6.2 W | Raspberry Pi Ltd | ⚠ yes → lower bound | — (cross-check) |
| `pi400` | 2.6 W | 6.7 W | Raspberry Pi Ltd | no | Pi 400 |
| `pi5` | 3.1 W | 10.1 W | Raspberry Pi Ltd (Active Cooler) | no | Pi 5, CM5 (model mode / `compare`) |
| `pi5-nocooler` | 3.0 W | 6.8 W | Raspberry Pi Ltd | ⚠ yes → lower bound | — |
| `pi500` | 2.9 W | 8.8 W | Raspberry Pi Ltd | no | Pi 500 |
| `pi500plus` | 2.9 W | 8.6 W | Raspberry Pi Ltd | no | Pi 500+ |
| `pi3b+` | 1.9 W | 5.1 W | pidramble.com | not reported | Pi 3 Model B+ |
| `pi3b` | 1.4 W | 3.7 W | pidramble.com | not reported | Pi 3 Model B |

All values are **whole-board power at the 5 V input**, idle versus all four cores at 100 %.
List them on a device with `pipower profiles`.

> [!IMPORTANT]
> On the Pi 5 family these profiles are only used by the model backend and by `pipower compare`.
> Normal readings on those boards come from the PMIC and are **measured**, not estimated.

---

## Why two numbers are enough

The model (derivation in [methodology.md](methodology.md)) is

$$P = P_{\text{idle}} + (P_{\text{max}} - P_{\text{idle}})\cdot u \cdot \frac{f}{f_{\max}} \cdot \left(\frac{V}{V_{\max}}\right)^2$$

It needs exactly two anchors per board:

- $P_{\text{idle}}$: the board doing nothing (u ≈ 0)
- $P_{\text{max}}$: all cores at 100 % **at full clock** (u = 1, f = f_max)

The second condition matters. If $P_{\text{max}}$ was measured while the chip was throttling, the clock was below
$f_{\max}$, so the published watts are lower than the true full-speed value and the model will under-estimate
heavy loads. That single criterion drives most of the choices below.

---

## Source 1 · Raspberry Pi Ltd, *Reducing Raspberry Pi's carbon footprint with the right low-power modes*

**Reference:** I. Plakhotnyk, Raspberry Pi News, 11 December 2026.
https://www.raspberrypi.com/news/reducing-raspberry-pis-carbon-footprint-with-the-right-low-power-modes/

**How they measured**

- An oscilloscope captured current on the USB-C cable near the board and voltage on the 5 V rail at the GPIO header.
- A second Pi started each workload over Ethernet.
- Each board had an HDMI monitor, Ethernet, the official keyboard with hub, a mouse and the official 27 W supply
  attached. The keyboard computers (400, 500, 500+) used their built-in keyboard only.
- Room at 24 °C. Workloads: idle, sysbench and stress-ng on all four cores. Each value is an average of
  once-per-second readings over two to five minutes.
- A full white paper, *Power consumption of Raspberry Pi products*, is announced as upcoming.
  Cite it instead once it is published.

**Values (W)**

| Board | Idle | Heaviest CPU load | Note |
|---|---:|---:|---|
| Pi 4 | 2.6 | 6.2 | **throttled**: chip passed 80 °C without cooling |
| Pi 400 | 2.6 | 6.7 | full speed (large internal heatsink) |
| Pi 5, no cooler | 3.0 | 6.8 | **throttled** |
| Pi 5, Active Cooler | 3.1 | 10.1 | full speed |
| Pi 500 | 2.9 | 8.8 | full speed |
| Pi 500+ | 2.9 | 8.6 | full speed |

**Decision**

- ✅ **Used** for Pi 400, Pi 5 (Active Cooler), Pi 500 and Pi 500+: same method for every board, full speed, primary source.
- ⚠️ **Kept as an alternative profile** for Pi 4 (`pi4-rpiltd`) and Pi 5 without a cooler (`pi5-nocooler`),
  flagged as throttled. Their $P_{\text{max}}$ is a **lower bound**, so they are not the defaults.
- Their idle values include the keyboard, hub and mouse, so a headless board idles slightly lower.

---

## Source 2 · pidramble.com, *Power Consumption Benchmarks*

**Reference:** J. Geerling, Raspberry Pi Dramble wiki. https://www.pidramble.com/node/27.html (no date on the page).

**How they measured**

- USB inline power meters: a PowerJive USB meter for micro-USB boards, a SATECHI USB-C meter for the Pi 4.
- Nothing plugged into USB unless stated. Cooling and HDMI/LED state are not stated.
- Values given in mA at 5 V and converted to W (e.g. 540 mA = 2.7 W).

**Values (W)**

| Board | Idle | `ab -n 100 -c 10` | `stress --cpu 4` |
|---|---:|---:|---:|
| Pi 4 B | 2.7 | 5.1 | 6.4 |
| Pi 3 B+ | 1.9 | 5.0 | 5.1 |
| Pi 3 B | 1.4 | 2.4 | 3.7 |

**Decision**

- ✅ **Used as the default for Pi 4** (2.7 / 6.4 W): the full-load figure is not reported as throttled, so it is the
  better match for the model's requirement f = f_max.
- ✅ **Used for Pi 3 B+ and Pi 3 B**: the only consistent idle/full-load pair found for these boards.
- Limits: a hobbyist-grade meter, unspecified cooling and an undated page. The cross-check below is what makes it credible.

### Cross-check: the two Pi 4 sources agree

| | Raspberry Pi Ltd | pidramble.com | Difference |
|---|---:|---:|---:|
| Idle | 2.6 W | 2.7 W | +0.1 W |
| 4 cores at 100 % | 6.2 W (throttled) | 6.4 W | +0.2 W |

Two independent setups (oscilloscope vs USB-C meter, with vs without peripherals) agree on idle within 0.1 W.
At full load pidramble reads **higher**, which is exactly the direction expected when one measurement throttled
and the other did not. The model's dynamic range is 3.7 W with the default profile and 3.6 W with the alternative,
so switching profile moves a full-load estimate by about 0.2 W (≈ 3 %).

---

## Source 3 · ENACT telemetry dataset (Zenodo) — **examined and rejected**

**Reference:** I. A. Kapetanidou et al., *Resource Utilisation and Energy Consumption Telemetry for a Weather
Forecasting Scenario in the ENACT Continuum*, Zenodo, v1.0.0, 2026. DOI
[10.5281/zenodo.18920397](https://zenodo.org/records/18920397) (CC BY 4.0). Companion article: *Data in Brief*,
DOI 10.1016/j.dib.2026.112734.

**What it contains:** node-level rows every 30 s for a VM node and a Raspberry Pi 4 node (`rpi4`), with
CPU, memory, filesystem, network and a column `Energy (watts)`, plus pod-level files. According to the
dataset description, the values come from the project's own telemetry collector and monitoring engine. Neither
the Zenodo page nor the abstract names a physical meter.

**Why it looked promising:** it is the only public Pi 4 dataset found with CPU utilisation and watts in the same rows,
which is exactly what fitting $P = a + b\,u$ needs.

**What the data shows** (`node_telemetry_pods_on.csv`, 9,072 rows per node):

| Node | CPU mean | CPU p99 | Power mean | Power SD | Power range | Fit $P = a + b\,u$ | $R^2$ |
|---|---:|---:|---:|---:|---:|---|---:|
| `rpi4` | 0.119 | 0.272 | **83.6 W** | 1.0 W | 82.2 – 98.5 W | a = 81.7 W, b = 15.8 W | 0.35 |
| `vm-node` | 0.207 | 0.339 | 84.4 W | 1.1 W | 47.8 – 102.1 W | a = 83.6 W, b = 3.7 W | 0.02 |

![ENACT rpi4 power vs the published Pi 4 range](img/enact_rpi4_vs_published.png)

**Verdict: not usable for Pi 4 constants.**

1. **Physically implausible for a Pi 4.** The `rpi4` node's mean of 83.6 W is about **13×** the published Pi 4
   maximum of 6.4 W, and even its lowest reading (82.2 W) is far above it. Both independent sources above place
   the entire Pi 4 operating range between 2.6 and 6.4 W.
2. **The slope is also implausible.** The fitted 15.8 W per unit of CPU is about four times the 3.7 W idle-to-max
   range the board can physically span.
3. **It mirrors the VM node.** Both nodes report almost the same baseline (≈ 83–84 W) even though one is a cloud
   VM and the other a 5 V single-board computer. That pattern is typical of a value that does not come from the
   Pi's own supply: for example, a shared or upstream meter, or a modelled estimate. The documentation available
   does not say which.
4. **The measurement method is not documented** in the material that could be retrieved, so the column cannot
   be traced to an instrument.

Fitting `pipower` to these numbers would have produced constants of ≈ 82 W idle and ≈ 98 W full load. So the
dataset is cited here as **examined**, not used. Its CPU traces remain useful as realistic edge workload profiles,
just not as a power reference for the Pi itself.

---

## Source 4 · Mendeley Data, *Experimental datasets of the three-tier fog computing based gateway node* — **not used**

**Reference:** K. Habib, M. H. Md Saad, A. Hussain, Y. Yew (Universiti Kebangsaan Malaysia), Mendeley Data, V2,
21 September 2022. DOI [10.17632/8j3wnn5dcc.2](https://data.mendeley.com/datasets/8j3wnn5dcc/2) (CC BY 4.0).

**What it contains:** gateway measurements on an Intel NUC and a **Raspberry Pi 3B+**: current (A, Pi only),
power (W), CPU temperature, network bandwidth and CPU utilisation, across three test scenarios.

**Decision: not used, for now.**

- It covers the Pi 3B+ only, not the Pi 4 this case study targets.
- The landing page does not name the measurement instrument or the sampling rate.
- The files were not part of this analysis, so they have not been checked for plausibility the way ENACT was.

If Pi 3B+ support matters later, this is the dataset to evaluate next. `analysis/enact_check.py` shows the
procedure: plot watts against CPU, compare with the published envelope (1.9 – 5.1 W), then fit.

---

## Changes made to the code after this review

| Change | Reason |
|---|---|
| Pi 4 default changed from 2.6 / 6.2 W to **2.7 / 6.4 W** | Raspberry Pi Ltd's 6.2 W was measured while throttled, which breaks the model's f = f_max assumption |
| Raspberry Pi Ltd Pi 4 values kept as `pi4-rpiltd` | Still a primary source and useful as a cross-check and lower bound |
| New `throttled` flag on profiles, shown by `pipower info` | Makes lower-bound constants visible wherever they are used |
| New profiles for Pi 5, Pi 500, Pi 500+ | Lets `pipower compare` run on a Pi 5 before calibration, and the model run on those boards if forced |
| New `--profile` option and `pipower profiles` command | Every number is selectable and traceable to its source |
| Linear form in $u$ kept | No trustworthy public Pi 4 dataset was found to justify a different curve (ENACT rejected). PowerJoular's polynomial models remain the alternative if curvature is needed |
| Frequency scales only the dynamic part | Consistent with Lambert, Monahan & Casey (2021), who found the Pi 4's booted-OS median power rose only about 31 mW from 600 to 1500 MHz: most of the board's baseline does not scale with clock |

---

## Uncertainty you should report

| Item | Size | Why |
|---|---|---|
| Idle | ± 0.1 – 0.3 W | peripherals, Wi-Fi/Ethernet state, firmware |
| Full load | + 0.2 W or more above the throttled value | cooling decides whether the board throttles |
| Board to board | not quantified by any source used | each source measured a single unit |
| Meter class | unspecified | USB inline meters vs oscilloscope |

For absolute watts on your own boards, take one idle and one full-load reading with any meter and pass them as
`--p-idle` / `--p-max`, or put them in `~/.config/pipower/config.json`. That overrides everything on this page.

---

## 🔁 Reproduce the ENACT check

```bash
pip install pandas numpy matplotlib          # or: pip install -e '.[analysis]'
# download node_telemetry_pods_on.csv (and _off) from https://zenodo.org/records/18920397
python3 analysis/enact_check.py node_telemetry_pods_on.csv
```

Expected MD5 for `node_telemetry_pods_on.csv` (Zenodo listing): `b5b1753fa1484c9ab5419518fadf6eb2`.
The script prints the statistics table above and regenerates `docs/img/enact_rpi4_vs_published.png`.
The CSV files are not committed to this repository; download them from Zenodo.

---

## References

1. I. Plakhotnyk, "Reducing Raspberry Pi's carbon footprint with the right low-power modes", *Raspberry Pi News*, 11 Dec 2026. https://www.raspberrypi.com/news/reducing-raspberry-pis-carbon-footprint-with-the-right-low-power-modes/
2. J. Geerling, "Power Consumption Benchmarks", *Raspberry Pi Dramble*. https://www.pidramble.com/node/27.html
3. I. A. Kapetanidou et al., "Resource Utilisation and Energy Consumption Telemetry for a Weather Forecasting Scenario in the ENACT Continuum", Zenodo, 2026. https://doi.org/10.5281/zenodo.18920397
4. K. Habib, M. H. Md Saad, A. Hussain, Y. Yew, "Experimental datasets of the three-tier fog computing based gateway node for smart home automation applications", Mendeley Data, V2, 2022. https://doi.org/10.17632/8j3wnn5dcc.2
5. J. Lambert, R. Monahan, K. Casey, "Power Consumption Profiling of a Lightweight Development Board: Sensing with the INA219 and Teensy 4.0 Microcontroller", *Electronics* 10(7):775, 2021. https://www.mdpi.com/2079-9292/10/7/775

[⬅ Back to the main README](../README.md)

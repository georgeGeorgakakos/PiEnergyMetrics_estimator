# Methodology

[⬅ Back to the main README](../README.md) · [Where the numbers come from](CONSTANTS.md)

How `pipower` turns OS-level signals into watts and joules, which assumptions that rests on,
and where the error comes from. Written so it can be cited or adapted in a methods section.

## 1. Signals available without external hardware

| Signal | Command / file | Unit | Pi 5 family | Pi 4 / 3 |
|---|---|---|:---:|:---:|
| Per-rail current and voltage | `vcgencmd pmic_read_adc` | A, V | ✅ | ❌ |
| Input voltage | `vcgencmd pmic_read_adc EXT5V_V` | V | ✅ | ❌ |
| ARM clock (actual) | `vcgencmd measure_clock arm` | Hz | ✅ | ✅ |
| Core voltage | `vcgencmd measure_volts core` | V | ✅ | ✅ |
| SoC temperature | `vcgencmd measure_temp` | °C | ✅ | ✅ |
| PMIC temperature | `vcgencmd measure_temp pmic` | °C | ✅ | Pi 4 / CM4 |
| Throttling / under-voltage | `vcgencmd get_throttled` | bit field | ✅ | ✅ |
| CPU time | `/proc/stat` | ticks | ✅ | ✅ |
| Max clock | `.../cpufreq/cpuinfo_max_freq` | kHz | ✅ | ✅ |

Only the first row contains **current**. Power is $P = V \cdot I$, so only boards with that row can *measure* power.
Every other board can only *estimate* it.

## 2. Native measurement (Pi 5, Pi 500/500+, CM5)

Each of the 12 PMIC output rails reports a current $I_r$ and voltage $V_r$. Board power is

$$P_{\text{board}} = \sum_{r} V_r I_r .$$

Rails reported with a voltage but no current (`EXT5V`, `BATT`) are ignored.

**Coverage.** The sum includes everything supplied *through* the PMIC: CPU cores, RAM, I/O, wireless module and HDMI.
It excludes (a) devices fed directly from the 5 V input, most notably USB peripherals, (b) conversion losses in the PMIC,
and (c) losses in the external power supply. The PMIC sum is therefore a lower bound on wall power, offset by a roughly
load-dependent amount. Because the input current is not reported, that offset cannot be closed in software.

**Sampling.** Each `pmic_read_adc` call takes a noticeable fraction of a second, so `pipower` samples at 0.5–1 s and
treats power as constant within an interval.

## 3. Model estimate (Pi 4, Pi 400, Pi 3B/3B+)

### 3.1 Form

Switching power of CMOS logic is

$$P_{\text{dyn}} = \alpha \, C \, V^2 f ,$$

with activity factor $\alpha$, switched capacitance $C$, supply voltage $V$ and clock $f$. The rest of the board
(RAM refresh, USB/Ethernet controller, regulators, leakage) is modelled as a constant $P_{\text{idle}}$.
Using CPU utilisation $u$ as a proxy for $\alpha$ and normalising each term by its full-load value gives

$$P = P_{\text{idle}} + (P_{\text{max}} - P_{\text{idle}})\; u \;\frac{f}{f_{\max}}\;\left(\frac{V}{V_{\max}}\right)^2 .$$

By construction $P = P_{\text{idle}}$ at $u = 0$, and $P = P_{\text{max}}$ at full utilisation, full clock and full-load voltage,
which are exactly the conditions under which $P_{\text{idle}}$ and $P_{\text{max}}$ were measured.

### 3.2 Constants

| Board | $P_{\text{idle}}$ | $P_{\text{max}}$ | Measured by |
|---|---|---|---|
| Pi 4 Model B (default) | 2.7 W | 6.4 W | pidramble.com (`stress --cpu 4`, USB-C meter) |
| Pi 4 Model B (`pi4-rpiltd`) | 2.6 W | 6.2 W | Raspberry Pi Ltd; full load throttled → lower bound |
| Pi 400 | 2.6 W | 6.7 W | Raspberry Pi Ltd (`stress-ng`/`sysbench`, all four cores) |
| Pi 5 / 500 / 500+ | 3.1 / 2.9 / 2.9 W | 10.1 / 8.8 / 8.6 W | Raspberry Pi Ltd |
| Pi 3 Model B+ | 1.9 W | 5.1 W | pidramble.com (`stress --cpu 4`) |
| Pi 3 Model B | 1.4 W | 3.7 W | pidramble.com |

Why these and not others, the cross-check between the two Pi 4 sources, and the public datasets that were
examined and rejected: [CONSTANTS.md](CONSTANTS.md).

$f_{\max}$ is read from sysfs. $V_{\max}$ is board-specific (DVFS tables differ per chip) and is measured by
`pipower calibrate`, which loads every core for a fixed time and records the highest core voltage seen with $u > 0.9$.
Without calibration the voltage term is disabled ($V/V_{\max} = 1$); on a Pi 4 the core voltage varies little,
so the effect is small.

### 3.3 Terms deliberately left out

- **Temperature.** Leakage grows with die temperature, but identifying that coefficient requires a power reference.
  Temperature also lags power by minutes, so a naïve term would smear transients. It is logged, not modelled.
- **PMIC temperature.** Correlates with regulator losses, same identification problem.
- **Throttling bits.** Throttling already lowers $f$, which the model sees. The bits are used as a validity flag instead:
  under-voltage or active throttling means the board is outside the conditions in which the constants were taken.

### 3.4 Validating the form on a Pi 5

On the Pi 5 family both approaches are available on the same board. `pipower calibrate` measures $P_{\text{idle}}$ and
$P_{\text{max}}$ from the PMIC and $V_{\max}$ from `measure_volts`. `pipower compare` then reports the model estimate and the
PMIC measurement side by side and summarises the error as MAE and MAPE. This tests the **form** of the model
(linearity in $u$, scaling with $f$ and $V^2$) under real workloads. It does **not** validate the published Pi 4 constants.

## 4. CPU utilisation

From the aggregate `cpu` line of `/proc/stat` (fields in ticks):

$$u = 1 - \frac{\Delta(\text{idle} + \text{iowait})}{\Delta(\text{user} + \text{nice} + \text{system} + \text{idle} + \text{iowait} + \text{irq} + \text{softirq} + \text{steal})}$$

- `guest` and `guest_nice` are excluded from the sum because the kernel already counts them in `user` and `nice`.
- `iowait` is treated as idle: the CPU is not switching while it waits. The energy of the device being waited on
  (SD card, network) is invisible to the model.
- With `CLK_TCK = 100`, one tick is 10 ms; intervals below ~0.1 s are noisy.

`mpstat` reads the same counters: $u = 1 - (\%\text{idle} + \%\text{iowait})/100$.

## 5. Energy of a command

Samples $P_k$ are taken every $\Delta t \approx 0.5$ s while the command runs; a last sample covers the tail after it exits.

| Quantity | Definition |
|---|---|
| Total energy | $E = \sum_k P_k \, \Delta t_k$ |
| Baseline | $P_{\text{base}}$: mean power over `--baseline` seconds before the run (or $P_{\text{idle}}$ with `--baseline 0`) |
| Above idle | $E_{+} = \max(0,\; E - P_{\text{base}} \, T)$ |
| Attributed | $E_{\text{cmd}} = E_{+} \cdot \min\!\left(1, \dfrac{\text{CPU}_{\text{cmd}}}{\text{CPU}_{\text{busy}}}\right)$ |

$\text{CPU}_{\text{cmd}}$ is user + system time of the command and its children (`getrusage(RUSAGE_CHILDREN)`),
and $\text{CPU}_{\text{busy}}$ is all non-idle CPU time on the system in the same window. Use `--repeat N`
for short commands so that the run spans many sampling intervals.

## 6. Error sources (checklist for reporting)

| Source | Affects | Direction / size | Mitigation |
|---|---|---|---|
| USB peripherals, supply losses | Pi 5 measurement | under-reads | state it; external reference if absolute watts matter |
| Generic constants | Pi 4 estimate | either direction | one-off meter reading → `--p-idle/--p-max` |
| Non-CPU activity (I/O, network, GPU) | Pi 4 estimate | under-reads | keep workloads CPU-bound, or measure on a Pi 5 |
| Throttling / under-voltage | both | breaks assumptions | official power supply, cooling; runs are flagged |
| Sampling (rectangle rule) | energy | small for long runs | `--repeat`, longer runs |
| Observer effect | both | slight over-read of $u$ | interval ≥ 0.5 s |
| Baseline drift | above-idle energy | either direction | quiet system, longer `--baseline` |
| CPU-time attribution | attributed energy | heuristic | report total and above-idle energy too |

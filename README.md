<div align="center">

# ⚡ PiEnergyMetrics_estimator

**Power and energy readings for Raspberry Pi edge devices — from OS-level commands only.**
Native measurement where the board supports it, a transparent model where it does not.

<sub>by <b>George Georgakakos</b> · Associate Researcher, AUEB &amp; ICCS</sub>

![Python](https://img.shields.io/badge/python-3.9%2B-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/platform-Raspberry%20Pi%20OS%20%7C%20DietPi-C51A4A?logo=raspberrypi&logoColor=white)
![Dependencies](https://img.shields.io/badge/runtime%20deps-none-success)
![Tests](https://img.shields.io/badge/tests-run%20without%20a%20Pi-blue)
![License](https://img.shields.io/badge/license-MIT-green)

[Context & goals](#-context--motivation) ·
[Requirements](#requirements) ·
[What this is](#-what-this-is) ·
[Which board gives what](#-which-board-gives-what) ·
[Quick start](#-quick-start) ·
[How the numbers are calculated](#-how-the-numbers-are-calculated) ·
[Install](#-prerequisites--installation) ·
[Testing](#-testing) ·
[Implications](#%EF%B8%8F-implications--limitations) ·
[📐 Where the numbers come from](docs/CONSTANTS.md) ·
[Author & license](#-author--affiliation)

</div>

---

## 🌍 Context & motivation

Modern applications no longer run in one place. In the **cloud–edge continuum**, the same workload can be
placed on a cloud VM, an on-premises server or a small device at the edge, such as a **Raspberry Pi** next to a
sensor, a machine or a building. Deciding *where* to run it is the job of the orchestrator, and **energy** is
becoming one of the criteria it has to weigh alongside latency, capacity and cost.

This repository was developed as part of research on the **Horizon Europe Swarmchestrate project**
(grant 101135012), which studies decentralised orchestration of applications as *swarms* of cooperating
resources across that continuum. In that setting:

- **Clusters are lightweight Kubernetes (K3s)**, deployed per application orchestration on cloud VMs,
  bare-metal hosts and edge boards alike.
- **Monitoring has to work everywhere.** The orchestration's monitoring service (EMS) collects metrics from each
  K3s cluster through a per-cluster metrics gateway (`k3s-metrics-gateway`), and raw observations are persisted,
  time-stamped and un-aggregated, in the knowledge base (**OptimusDB**) so later decisions can be audited.
- **Energy is a first-class metric**, but the *source* of each number must be honest: a **measurement** from
  the hardware, or an **estimate** from a model, never one disguised as the other.

Cloud VMs and x86 servers have established ways to report power (hypervisor or RAPL interfaces).
**Edge boards are the gap.** A Raspberry Pi has no standard power interface, most models have no current
sensor at all, and adding smart plugs or meters to every node of a swarm does not scale.
That gap is what this repository addresses.

## 🧩 What we are trying to achieve

**Give every Raspberry Pi node in a K3s cluster a power reading in watts, and every workload an energy figure
in joules, using only what the operating system can see: no extra hardware, labelled honestly as measured or
estimated.**

```mermaid
flowchart LR
    subgraph EDGE["Edge node: Raspberry Pi running a K3s agent"]
        W[Workloads / pods] --> OS[(OS signals<br/>vcgencmd · /proc/stat · sysfs)]
        OS --> PP[pipower<br/>measured or estimated W, J]
    end
    PP -- "JSON / CSV / MQTT<br/>raw, time-stamped samples" --> GW[k3s-metrics-gateway<br/>per cluster]
    GW --> EMS[EMS sidecar client]
    EMS --> KB[(OptimusDB<br/>knowledge base)]
    KB --> ORC{{Swarm orchestration<br/>energy-aware decisions}}
```

<sub>This repository implements the node-side part (`pipower`). Feeding its output into `k3s-metrics-gateway` is the
intended integration path; the gateway and EMS live in their own repositories.</sub>

### Requirements

<details open>
<summary><b>Functional</b></summary>

| ID | Requirement | How this repo meets it |
|---|---|---|
| **F1** | Report node power (W) on Raspberry Pi using OS-level commands only, without external meters | `vcgencmd`, `/proc/stat`, sysfs → `pipower watch` |
| **F2** | **Native first**: use a real measurement wherever the board has one | Pi 5 / 500 / CM5: PMIC rail currents × voltages |
| **F3** | Where no sensor exists, provide an **estimate** through a transparent, documented model | Pi 4 / 400 / 3: P = P_idle + ΔP · u · f/f_max · (V/V_max)² |
| **F4** | Every reading states its origin (`pmic` = measured, `model` = estimate) | `backend` field on every sample |
| **F5** | Energy of a command or workload in joules, including the share above idle | `pipower run` → total, above-idle, attributed J |
| **F6** | Flag readings taken outside valid conditions (under-voltage, throttling) | `get_throttled` bits → `trustworthy` / ⚠ |
| **F7** | Emit raw, time-stamped samples with no aggregation, ready for a collector | `watch --format json/csv`, `--mqtt` |
| **F8** | Every constant traceable to a published source | `pipower profiles`, [docs/CONSTANTS.md](docs/CONSTANTS.md) |

</details>

<details open>
<summary><b>Non-functional</b></summary>

| ID | Requirement | How this repo meets it |
|---|---|---|
| **N1** | Light enough for the edge: no runtime dependencies, negligible CPU | pure Python stdlib, ≥ 0.5 s sampling; bash/awk scripts as an alternative |
| **N2** | Runs unprivileged on the node | needs only membership of the `video` group for `/dev/vcio` |
| **N3** | Works on the OS images used at the edge | Raspberry Pi OS and DietPi, 32- and 64-bit |
| **N4** | Testable without hardware, in CI | fake `vcgencmd` / `mpstat`, fixtures, GitHub Actions |
| **N5** | Reproducible and citable for research | methodology, constants, dataset checks and scripts in the repo |

</details>

### Devices in scope

| Device class | Power source | Status in this repo |
|---|---|---|
| Raspberry Pi 5, Pi 500 / 500+, CM5 | PMIC (native measurement) | ✅ measured |
| Raspberry Pi 4, Pi 400, CM4 | model on OS signals | ✅ estimated · **reference testbed: Pi 4 on DietPi** |
| Raspberry Pi 3 B / 3 B+ | model on OS signals | ✅ estimated |
| Pi Zero / 1 / 2 | model, constants supplied by the user | ⚙️ supported with `--p-idle/--p-max` |
| Cloud VMs, x86 bare metal | hypervisor / RAPL interfaces | ➖ out of scope here (handled at the gateway level) |

### Running it inside a K3s cluster

`pipower` reads host-level interfaces, so it belongs **on the node**, not inside an application pod.
It can run as a systemd service on each Pi or, in a K3s cluster, as a DaemonSet that mounts `/dev/vcio`
and the host's `/proc` and `/sys` read-only. Either way the node keeps a single power reading that the
cluster's metrics gateway collects. The model approach also needs the **node-wide** CPU utilisation, which
is why it reads the host's `/proc/stat` and not a container's view.

### What is *not* a goal

- Replacing a calibrated power meter. Pi 4 numbers are estimates; for absolute accuracy calibrate once with a meter.
- Per-pod power attribution inside Kubernetes. `pipower run` attributes energy to a *command*; per-pod
  attribution belongs to the cluster-level collector.
- A Prometheus exporter or long-term storage. `pipower` produces samples; storing them is the knowledge base's job.

---

## 🎯 What this is

You want to run commands on a Raspberry Pi and know **how much power the device draws and how much energy a command costs** — without smart plugs, clamps or USB meters.

`pipower` answers that with whatever the board itself can report:

```text
$ pipower run --repeat 5 -- python3 my_inference.py          # illustrative output
command               : python3 my_inference.py
backend               : pmic            ← native measurement (Pi 5)   |   model ← estimate (Pi 4)
duration_s            : 12.84
mean_w                : 6.91
energy_j              : 88.7            ← total energy while it ran
energy_above_idle_j   : 31.2            ← what the command added on top of idle
energy_attributed_j   : 29.8            ← share attributable to the command's own CPU time
trustworthy           : True            ← no under-voltage / throttling during the run
```

---

## 🧭 Which board gives what

| Board | Native watts? | OS source | What `pipower` does | Why |
|---|:---:|---|---|---|
| **Raspberry Pi 5** | ✅ | `vcgencmd pmic_read_adc` | **Measures** (PMIC) | The DA9091 PMIC reports current **and** voltage for each power rail |
| **Raspberry Pi 500 / 500+** | ✅ | same | **Measures** | Same PMIC interface as Pi 5 |
| **Compute Module 5** | ✅ | same | **Measures** | Same PMIC interface as Pi 5 |
| **Raspberry Pi 4 / CM4** | ❌ | `measure_volts`, `measure_clock`, `/proc/stat` | **Estimates** (model) | The MxL7704 PMIC reports voltages and temperature, but **no current** → no V × I |
| **Raspberry Pi 400** | ❌ | same | **Estimates** | Same as Pi 4 |
| **Raspberry Pi 3B / 3B+** | ❌ | same | **Estimates** | No current sensing on the board |
| **Zero 2 W, Zero, Pi 1, Pi 2** | ❌ | `get_throttled` only | Needs your constants (`--p-idle/--p-max`) | No current sensing and no published profile bundled |

```mermaid
flowchart TD
    A([pipower starts]) --> B{vcgencmd pmic_read_adc<br/>returns current + voltage pairs?}
    B -- "yes: Pi 5 / 500 / CM5" --> C[["PMIC backend<br/>P = Σ V·I over all rails<br/><b>measured</b>"]]
    B -- no --> D{Known board profile?<br/>Pi 4 · 400 · 3B · 3B+}
    D -- yes --> E[["Model backend<br/>P = P_idle + ΔP · u · f/f_max · (V/V_max)²<br/><b>estimated</b>"]]
    D -- no --> F[/"Pass --p-idle and --p-max<br/>(from a datasheet or a one-off meter reading)"/]
    F --> E
    C --> G{get_throttled<br/>'now' bits set?}
    E --> G
    G -- yes --> H[⚠ reading flagged as not trustworthy]
    G -- no --> I[✓ reading]
```

---

## 🚀 Quick start

```bash
git clone https://github.com/georgeGeorgakakos/PiEnergyMetrics_estimator.git && cd PiEnergyMetrics_estimator
sudo apt install pipx           # once
pipx install .                  # installs the `pipower` command (no runtime dependencies)
pipower info                    # what can THIS board measure?
# no install at all: run `python3 -m pipower info` from inside the repo folder
```

<details>
<summary><b>🟢 On a Raspberry Pi 5 / 500 / CM5</b> — native measurement</summary>

```bash
pipower watch                         # live watts, one line per second
pipower watch --format csv > log.csv  # log for analysis
pipower run -- ./my_command.sh        # energy of a command

# zero-dependency alternative
./scripts/pi5_watts.sh                # → 3.84 W
./scripts/pi5_watts.sh -r             # per-rail breakdown
```

Optional — validate the Pi 4 model approach against real measurements on the same board:

```bash
pipower calibrate        # ~25 s: measures idle W, full-load W and full-load core voltage
pipower compare -n 60    # model estimate vs PMIC, with MAE / MAPE at the end
```
</details>

<details>
<summary><b>🟡 On a Raspberry Pi 4 / 400 / 3B / 3B+</b> — model estimate</summary>

```bash
pipower calibrate        # optional but recommended: measures V_max (core voltage at full load)
pipower watch            # live estimated watts
pipower run --repeat 5 -- ./my_command.sh

# zero-dependency alternative
./scripts/pi4_watts.sh                    # → 4.37 W  (u=49% f=1500 MHz V=0.8500 T=51.2C)
V_MAX=0.90 ./scripts/pi4_watts.sh         # with the voltage term enabled
```

> [!TIP]
> If you ever get access to a meter (even once), put the measured idle and full-load watts in
> `~/.config/pipower/config.json` as `p_idle` / `p_max`, or pass `--p-idle` / `--p-max`.
> That turns a generic estimate into one calibrated for *your* board.
</details>

<details>
<summary><b>🔵 Feeding an OpenSwarm energy-community node (MQTT)</b></summary>

```bash
pipx install '.[mqtt]'
pipower watch --mqtt 192.168.1.10:1883 --sensor-id sensor1 --scale 0.001
#   → publishes {"measurement": 0.00384} to sensor1/measurement every second (kW)
```

This is exactly the input format the OpenSwarm `sensor` node listens for.
See [docs/openswarm.md](docs/openswarm.md) for how OpenSwarm collects metrics and where the code lives.
</details>

---

## 🧮 How the numbers are calculated

### 1 · Native measurement (Pi 5 family)

`vcgencmd pmic_read_adc` prints a current line (`…_A`) and a voltage line (`…_V`) for each of the PMIC's 12 output rails:

```text
  VDD_CORE_A current(7)=0.71284400A
  VDD_CORE_V volt(15)=0.72000000V
     EXT5V_V volt(24)=5.13310500V      ← input voltage only, no matching current
```

Board power is the sum over the rails that have both:

$$
P_{\text{board}} = \sum_{r \,\in\, \text{rails}} V_r \cdot I_r
$$

<details>
<summary>What this does and does not include</summary>

- ✅ SoC cores, RAM, Wi-Fi/BT module, I/O rails, HDMI rail.
- ❌ Devices powered from the USB ports (they hang off the 5 V input, not a PMIC rail).
- ❌ Conversion losses inside the PMIC and the power supply.
- ❌ Input current: `EXT5V_V` has no matching current, so wall power cannot be computed directly.

Result: the value is a **lower bound** on what a wall meter would show, and it moves faithfully with load.
</details>

### 2 · Model estimate (Pi 4 and older)

There is no current sensor, so watts cannot be *measured*. They are *estimated* from what the OS can see.
CMOS dynamic power scales as $P_{\text{dyn}} \propto C \cdot V^2 \cdot f \cdot \text{activity}$.
Anchoring that to two published measurements of the whole board gives:

$$
\boxed{\,P = P_{\text{idle}} + \left(P_{\text{max}} - P_{\text{idle}}\right)\cdot u \cdot \frac{f}{f_{\text{max}}} \cdot \left(\frac{V}{V_{\text{max}}}\right)^{2}\,}
$$

| Symbol | Meaning | Source on the Pi | Pi 4 value |
|---|---|---|---|
| $u$ | CPU utilisation, 0 – 1 | `/proc/stat` (see below) | measured |
| $f$ | actual ARM clock | `vcgencmd measure_clock arm` | measured |
| $f_{\text{max}}$ | maximum ARM clock | `/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq` | read from sysfs (1.5 GHz, or 1.8 GHz on newer boards) |
| $V$ | core voltage | `vcgencmd measure_volts core` | measured |
| $V_{\text{max}}$ | core voltage at full load | `pipower calibrate` (once) | board-specific |
| $P_{\text{idle}}$ | whole-board idle power | published measurement | **2.7 W** |
| $P_{\text{max}}$ | whole-board power, 4 cores at 100 % at full clock | published measurement | **6.4 W** |

Sanity checks built into the tests: $u=0 \Rightarrow P = 2.7$ W, $u=f/f_{max}=V/V_{max}=1 \Rightarrow P = 6.4$ W,
one core flat out on a quad-core ($u=0.25$) $\Rightarrow 3.6$ W.

> [!NOTE]
> **Why 2.7 W and 6.4 W, and not Raspberry Pi Ltd's 2.6 / 6.2 W?** The 6.2 W figure was measured while the Pi 4
> was throttling, so it is a lower bound. Every constant, its source, the cross-check between sources, and the
> public datasets that were examined and rejected are documented in **[docs/CONSTANTS.md](docs/CONSTANTS.md)**.

<details>
<summary>Bundled profiles</summary>

| `--profile` | P_idle | P_max | Source | Note |
|---|---|---|---|---|
| `pi4` *(default Pi 4 / CM4)* | 2.7 W | 6.4 W | pidramble.com (idle vs `stress --cpu 4`) | not reported as throttled |
| `pi4-rpiltd` | 2.6 W | 6.2 W | Raspberry Pi Ltd, *low-power modes* article | ⚠ throttled → lower bound |
| `pi400` | 2.6 W | 6.7 W | Raspberry Pi Ltd | full speed |
| `pi5` | 3.1 W | 10.1 W | Raspberry Pi Ltd (Active Cooler) | full speed; used by `compare` |
| `pi5-nocooler` | 3.0 W | 6.8 W | Raspberry Pi Ltd | ⚠ throttled |
| `pi500` / `pi500plus` | 2.9 W | 8.8 / 8.6 W | Raspberry Pi Ltd | full speed |
| `pi3b+` | 1.9 W | 5.1 W | pidramble.com | |
| `pi3b` | 1.4 W | 3.7 W | pidramble.com | |

`pipower profiles` prints this table on the device. Full justification: [docs/CONSTANTS.md](docs/CONSTANTS.md).

Override order: published profile → `~/.config/pipower/config.json` → command-line flags.
</details>

<details>
<summary>Why temperature, PMIC temperature and <code>get_throttled</code> are <b>not</b> terms in the formula</summary>

| Signal | Role | Reason |
|---|---|---|
| `measure_temp` (SoC) | reported only | Leakage power rises with temperature, but its coefficient cannot be identified without a meter, and on a Pi 4 the effect is small next to the dynamic term. Temperature also lags power by minutes. |
| `measure_temp pmic` | reported only | Tracks regulator losses, but cannot be turned into watts without calibration. |
| `get_throttled` | **validity flag** | Throttling already shows up in a lower $f$. The bits tell you *whether to trust* a reading: under-voltage or active throttling means the board is outside the conditions the constants were measured in. |

`get_throttled` bits decoded by `pipower`:

| Bit | Meaning | Bit | Meaning |
|---|---|---|---|
| 0 | under-voltage **now** | 16 | under-voltage has occurred |
| 1 | ARM frequency capped **now** | 17 | capping has occurred |
| 2 | throttled **now** | 18 | throttling has occurred |
| 3 | soft temperature limit **now** | 19 | soft temperature limit has occurred |
</details>

### 3 · CPU utilisation $u$

The first line of `/proc/stat` holds cumulative CPU time (in ticks of 1/`CLK_TCK` s) for all cores:

```text
cpu  user nice system idle iowait irq softirq steal guest guest_nice
```

Two snapshots Δt apart give:

$$
u = 1 - \frac{\Delta(\text{idle} + \text{iowait})}{\Delta(\text{user}+\text{nice}+\text{system}+\text{idle}+\text{iowait}+\text{irq}+\text{softirq}+\text{steal})}
$$

`guest`/`guest_nice` are skipped because the kernel already counts them inside `user`/`nice`.

<details>
<summary>Same thing with <code>mpstat</code></summary>

```bash
sudo apt install sysstat
./scripts/mpstat_util.sh        # u = 1 - (%idle + %iowait) / 100
```

- `mpstat` reads `/proc/stat` too, so results are identical.
- `%iowait` is its own column and must be subtracted as well — `100 - %idle` alone overstates $u$.
- The script runs with `LC_ALL=C` (a Greek or German locale prints `74,00`, which `awk` misreads) and finds columns from the header, so it survives different sysstat versions and AM/PM time stamps.
- Per core: `mpstat -P ALL 1 1`.
</details>

### 4 · Energy of a command (`pipower run`)

```mermaid
sequenceDiagram
    participant P as pipower
    participant B as Board (PMIC or model)
    participant C as Your command
    P->>B: sample for --baseline s (default 3) → P_base
    P->>C: start (repeated --repeat N times)
    loop every 0.5 s
        P->>B: sample P(t), u, f, V, throttled
    end
    C-->>P: exit
    P->>P: integrate, compare with baseline, attribute
```

$$
E = \sum_k P_k\,\Delta t_k
\qquad
E_{\text{above idle}} = \max\!\left(0,\; E - P_{\text{base}}\cdot T\right)
\qquad
E_{\text{attributed}} = E_{\text{above idle}} \cdot \min\!\left(1,\; \frac{\text{CPU}_{\text{cmd}}}{\text{CPU}_{\text{busy}}}\right)
$$

- $\text{CPU}_{\text{cmd}}$: user + system time of the command and its children (`getrusage(RUSAGE_CHILDREN)`).
- $\text{CPU}_{\text{busy}}$: all non-idle CPU time on the system over the same window (`/proc/stat`).
- The attribution splits the extra energy in proportion to CPU time, so background activity during the run is not charged to your command.

The full derivation and error discussion is in [docs/methodology.md](docs/methodology.md).

---

## 📦 Prerequisites & installation

| Requirement | Needed for | How to get it |
|---|---|---|
| Raspberry Pi OS, DietPi or another Linux with the Raspberry Pi firmware tools | everything | — |
| **Python ≥ 3.9** | `pipower` CLI | preinstalled on Raspberry Pi OS; DietPi: `sudo apt install python3 python3-pip` |
| **`vcgencmd`** | clock, voltage, temperature, throttling, PMIC | usually preinstalled. If missing: `sudo apt install raspi-utils` (Bookworm and later) or `libraspberrypi-bin` (older releases) |
| Access to `/dev/vcio` | running `vcgencmd` without sudo | `sudo usermod -aG video $USER`, then log out and in |
| Up-to-date firmware (Pi 5 family) | `pmic_read_adc` | `sudo rpi-eeprom-update -a` (DietPi: `sudo dietpi-update`), then reboot |
| `sysstat` *(optional)* | `scripts/mpstat_util.sh` | `sudo apt install sysstat` |
| `paho-mqtt ≥ 2` *(optional)* | `watch --mqtt` | `pipx install '.[mqtt]'` |
| `stress-ng` *(optional)* | on-device validation | `sudo apt install stress-ng` |
| `pytest` *(dev)* | test suite | `pip install -e '.[dev]'` |

```bash
# on the Pi
git clone https://github.com/georgeGeorgakakos/PiEnergyMetrics_estimator.git && cd PiEnergyMetrics_estimator
sudo apt install pipx                # Bookworm blocks plain `pip install` system-wide; pipx avoids that
pipx install .                       # add '.[mqtt]' for MQTT publishing
sudo usermod -aG video $USER         # once, then re-login
pipower info
```

> [!NOTE]
> The four shell scripts in `scripts/` need nothing but `bash`, `awk` and `vcgencmd`.
> Copy them to any Pi and run them directly if you do not want to install Python packages.

---

## 🧪 Testing

### On any Linux machine or in CI (no Pi needed)

```bash
pip install -e '.[dev]'
make test            # or: python3 -m pytest -q
```

The suite replaces the hardware with a **fake `vcgencmd`** ([tests/bin/vcgencmd](tests/bin/vcgencmd)) and fixture files
(`/proc/stat` snapshots, a Pi 5 `pmic_read_adc` dump, board-model strings). Environment variables switch between a
fake Pi 4 and a fake Pi 5 and inject throttling, clocks and voltages:

| Variable | Effect |
|---|---|
| `PIPOWER_VCGENCMD`, `PIPOWER_PROC_STAT`, `PIPOWER_CPUFREQ_DIR`, `PIPOWER_MODEL_FILE`, `PIPOWER_CONFIG` | point `pipower` at fakes / fixtures |
| `FAKE_BOARD=pi4\|pi5`, `FAKE_CLOCK`, `FAKE_VOLT`, `FAKE_TEMP`, `FAKE_THROTTLED` | drive the fake `vcgencmd` |

What is covered: PMIC parsing and the V·I sum (checked against a hand-computed total), `/proc/stat` and `mpstat`
utilisation, the model's endpoints and scaling, profile detection and override order, throttle decoding,
every CLI command end-to-end, and all four shell scripts.

### On the Raspberry Pi (validation checklist)

<details open>
<summary><b>Step-by-step</b></summary>

1. **Capability** — `pipower info`. Confirms board, backend (pmic / model) and that `vcgencmd` works.
2. **Idle** — leave the Pi idle, `pipower watch -n 30`.
   Pi 4 should sit near 2.7 W by construction; on a Pi 5 note your board's real idle value.
3. **Full load** — terminal 1: `stress-ng --cpu 4 --timeout 60`; terminal 2: `pipower watch`.
   Pi 4 → close to 6.4 W. Check that no ⚠ throttling flag appears; if it does, add cooling and repeat.
4. **Linearity** — repeat step 3 with `--cpu 1`, `2`, `3`. On a Pi 5 this shows how well a linear-in-$u$ model fits real data.
5. **Your workload** — `pipower run --repeat 5 --json -- <your command>`. Use `--repeat` for anything shorter than ~5 s.
6. **Model vs measurement (Pi 5 only)** — `pipower calibrate`, then `pipower compare -n 120` while running mixed workloads.
   The MAE / MAPE printed at the end quantifies how good the model *form* is.
7. **Absolute check (optional)** — one reading with any external meter (smart plug, USB-C meter) pins down the offset.
</details>

### Evaluation harness (research use)

`bench/run.py` runs a workload matrix (idle, duty-cycled CPU burners, stress-ng CPU / memory / SD I/O) and
logs the raw signals of every sample together with every available reference: the PMIC on a Pi 5 and an
external Shelly plug. `bench/analyze.py` then compares six model variants with leave-one-workload-out
cross-validation and writes the tables and figures. Protocol: **[docs/EXPERIMENTS.md](docs/EXPERIMENTS.md)**.

```bash
python3 bench/run.py quick                              # 3 short workloads, checks the setup
python3 bench/run.py matrix --meter shelly:192.168.1.50 --note "Pi 5, Active Cooler"
python3 bench/analyze.py results/<run-dir>
```

---

## ⚠️ Implications & limitations

> [!IMPORTANT]
> **Pi 5 numbers are measurements; Pi 4 numbers are estimates.** Keep that distinction in anything you publish or show a client.

| Topic | Implication |
|---|---|
| **Pi 5 scope** | PMIC rails exclude USB-powered devices and supply/regulator losses → readings are lower than a wall meter. |
| **Pi 4 accuracy** | Constants describe a *typical* Pi 4. Board revision, firmware, cooling and attached peripherals shift the real values. Good for **comparing commands with each other**; for absolute watts, calibrate once with a meter. |
| **What the model cannot see** | USB devices, Ethernet, Wi-Fi traffic, SD-card I/O, GPU/video. I/O-heavy or GPU workloads will be **under-estimated**. iowait counts as idle. |
| **Throttling / under-voltage** | Breaks the assumptions behind $P_{max}$ and $V_{max}$. Readings are flagged; a weak power supply is the most common cause. |
| **Observer effect** | Each sample calls `vcgencmd` a few times, which costs a little CPU. Keep the interval ≥ 0.5 s. |
| **Short commands** | With 0.5 s sampling, sub-second commands are poorly resolved → use `--repeat N` and divide. |
| **Baseline drift** | `energy_above_idle_j` assumes idle stays constant. Stop noisy background services (or measure a longer baseline). |
| **Attribution** | Splitting energy by CPU-time share is a heuristic: it ignores memory/I/O differences between processes. |
| **Calibration file** | `pipower calibrate` writes `~/.config/pipower/config.json` per board. Do not copy it between boards. |
| **Research use** | Report: backend, constants and their source, sampling interval, whether throttling occurred, and (on Pi 5) the `compare` error. Note that Pi 5 self-calibration validates the model *form*, not the published Pi 4 constants. |

---

## 🗂️ Repository layout

```text
PiEnergyMetrics_estimator/
├── pipower/                 # Python package (no runtime dependencies)
│   ├── sources.py           #   vcgencmd, /proc/stat, sysfs readers; PMIC parser; throttle decoding
│   ├── model.py             #   the power model, bundled profiles, calibration file
│   └── cli.py               #   info · watch · run · calibrate · compare · profiles
├── scripts/                 # zero-dependency bash equivalents
│   ├── pi5_watts.sh         #   Σ V·I from the PMIC
│   ├── pi4_watts.sh         #   the model in bash + awk
│   ├── cpu_util.sh          #   u from /proc/stat
│   └── mpstat_util.sh       #   u from mpstat
├── tests/                   # pytest suite with fake vcgencmd / mpstat and fixtures
├── bench/                   # experiment harness for the evaluation
│   ├── run.py               #   workload matrix, frequency sweep, overhead; logs raw signals + references
│   ├── analyze.py           #   model variants, leave-one-workload-out, tables and figures
│   └── workloads.json       #   the workload matrix
├── analysis/
│   └── enact_check.py       # reproducible plausibility check of the ENACT dataset
├── docs/
│   ├── CONSTANTS.md         # where every number comes from; datasets examined and rejected
│   ├── EXPERIMENTS.md       # evaluation protocol: research questions, hardware, runs, analysis
│   ├── img/                 # figures used by the docs
│   ├── methodology.md       # derivations, assumptions, error sources
│   ├── openswarm.md         # how OpenSwarm collects energy metrics, and how to feed it
│   └── hardware-options.md  # if you later add external meters
├── .github/workflows/tests.yml
├── LICENSE                  # MIT
├── Makefile
└── pyproject.toml
```

---

## 📚 References

- I. Plakhotnyk, Raspberry Pi Ltd — [Reducing Raspberry Pi's carbon footprint with the right low-power modes](https://www.raspberrypi.com/news/reducing-raspberry-pis-carbon-footprint-with-the-right-low-power-modes/) (Pi 4, 400, 5, 500 idle and full-load figures)
- Raspberry Pi Ltd — [Extra PMIC features on Raspberry Pi 4, 5 and CM4](https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-004340-WP-2-Extra%20PMIC%20features%20on%20Raspberry%20Pi%204%20and%20Compute%20Module%204.pdf)
- Linux kernel — [raspberrypi-pmic-hwmon driver](https://docs.kernel.org/next/hwmon/raspberrypi-pmic-hwmon.html) (Pi 5, CM5, 500, 500+)
- Arm Learning Paths — [Read the Raspberry Pi 5 PMIC](https://learn.arm.com/learning-paths/cross-platform/rpi5-energy-per-token/read-the-pmic/)
- [jfikar/RPi5-power](https://github.com/jfikar/RPi5-power) — summing the Pi 5 PMIC rails
- J. Geerling — [Power Consumption Benchmarks, pidramble.com](https://www.pidramble.com/node/27.html) (Pi 4, 3B+, 3B figures)
- I. A. Kapetanidou et al. — [ENACT telemetry dataset, Zenodo](https://zenodo.org/records/18920397) (examined, rejected — see [CONSTANTS.md](docs/CONSTANTS.md))
- K. Habib et al. — [Fog gateway dataset (Pi 3B+), Mendeley Data](https://data.mendeley.com/datasets/8j3wnn5dcc/2) (examined, not used)
- [PowerJoular](https://joular.github.io/powerjoular/guide/supported_platforms.html) — regression-model power estimation for Raspberry Pi
- [OpenSwarm](https://openswarm.eu) · [openswarm-eu/bifrost-openswarm-module-controller](https://github.com/openswarm-eu/bifrost-openswarm-module-controller) · [openswarm-eu/dda](https://github.com/openswarm-eu/dda)

---

## 👤 Author & affiliation

**George Georgakakos**<br>
Associate Researcher at the **Athens University of Economics and Business (AUEB)** and the
**Institute of Communication and Computer Systems (ICCS)**, National Technical University of Athens.

This repository is part of his research work as an associate researcher at AUEB and ICCS.

---

## 📄 License

Released under the [MIT License](LICENSE). © 2026 George Georgakakos.

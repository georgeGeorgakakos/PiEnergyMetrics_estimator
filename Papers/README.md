# Published Raspberry Pi power values

Every value below is copied from the source named in its row, with the source's own units and rounding.
Values marked **derived** are computed from a published model at u = 0 (idle) and u = 1 (all cores busy);
nothing else is computed here. Reference keys (e.g. `[R2]`) point to the list at the bottom, which also gives
the file name of each document in this folder.

Run `download_papers.sh` (Linux/macOS) or `download_papers.ps1` (Windows) from this folder to fetch the open-access files.
The papers themselves are not stored in the repository (copyright); the scripts list the few that must be downloaded by hand.

---

## Table 1 · Measured whole-board power: idle vs full CPU load

| Board | Idle | Full CPU load | Load used | Instrument / point of measurement | Throttled at load | Ref. | pipower profile |
|---|---:|---:|---|---|---|:---:|---|
| Pi 4 B | 540 mA (2.7 W) | 1280 mA (6.4 W) | `stress --cpu 4` | SATECHI USB-C power meter, nothing plugged into USB | not reported | [R1] | `pi4` (default) |
| Pi 3 B+ | 350 mA (1.9 W) | 980 mA (5.1 W) | `stress --cpu 4` | PowerJive USB power meter, nothing plugged into USB | not reported | [R1] | `pi3b+` |
| Pi 3 B | 260 mA (1.4 W) | 730 mA (3.7 W) | `stress --cpu 4` | PowerJive USB power meter, nothing plugged into USB | not reported | [R1] | `pi3b` |
| Pi 2 B | 220 mA (1.1 W) | 400 mA (~2.1 W) | `stress --cpu 4` | PowerJive USB power meter, nothing plugged into USB | not reported | [R1] | — |
| Pi 4 | 2.6 W | 6.2 W | sysbench, stress-ng (heaviest) | Oscilloscope: current probe on USB-C cable, voltage probe on 5 V rail at GPIO header; monitor, keyboard, mouse, official 27 W PSU, 24 °C | **yes** | [R2] | `pi4-rpiltd` |
| Pi 400 | 2.6 W | 6.7 W | sysbench, stress-ng (heaviest) | as above (built-in keyboard only) | no | [R2] | `pi400` |
| Pi 5, no cooler | 3.0 W | 6.8 W | sysbench, stress-ng (heaviest) | as above | **yes** | [R2] | `pi5-nocooler` |
| Pi 5, Active Cooler | 3.1 W | 10.1 W | sysbench, stress-ng (heaviest) | as above | no | [R2] | `pi5` |
| Pi 500 | 2.9 W | 8.8 W | sysbench, stress-ng (heaviest) | as above (built-in keyboard only) | no | [R2] | `pi500` |
| Pi 500+ | 2.9 W | 8.6 W | sysbench, stress-ng (heaviest) | as above (built-in keyboard only) | no | [R2] | `pi500plus` |
| Pi 3 B, `ondemand` governor | 0.78 W | 3.08 W | 8 × prime-number TA (OP-TEE) | Power-Z KM001 between USB supply and Pi, 1 record/s | no (actively cooled) | [R4] | — |
| Pi 3 B, `performance` governor | 0.86 W | 3.32 W | as above | as above | no (actively cooled) | [R4] | — |
| Pi 3 B, `powersave` governor | 0.78 W | 1.65 W | as above | as above | no (actively cooled) | [R4] | — |
| Pi 3 B, single board | — | 5.66 W (average during HPL) | HPL Linpack | Power-Z KM001 USB logger at 1 kHz, standalone 5 V 3 A supply | — | [R18] | — |
| Pi 3 B+, single board | approximately 2.5 W | 6.95 W (average during HPL); "7 W during the main calculation" | HPL Linpack | as above | — | [R18] | — |

Notes
- [R18] gives the 3 B+ idle and load in text and a figure ("idling at approximately 2.5W", "7W during the main
  calculation"); the 5.66 W and 6.95 W averages are from its Table 4. No idle value is given for the 3 B.
- [R1] gives current at 5 V and the watts in brackets; both are copied as printed.
- [R2] averages once-per-second readings over 2 to 5 minutes; the row marked throttled means the chip passed 80 °C and slowed down, so the full-load value is a **lower bound** for full clock speed.
- [R4] idle is the OP-TEE reference kernel with no user applications, so it is lower than an idle desktop or server OS.

---

## Table 2 · Published power models (CPU utilisation → watts)

Linear form **P = a + b · u**, with u = CPU utilisation from 0 to 1 (busy ticks / total ticks from `/proc/stat`).
`a` and `b` are copied with all printed digits. Idle and full load are **derived**: P(u=0) = a and P(u=1) = a + b.

| Board (model key) | OS | a (W) | b (W) | Idle, derived (W) | Full load, derived (W) | Ref. |
|---|---|---:|---:|---:|---:|:---:|
| Pi 4 B rev 1.2 (`rbp4b1.2-64`) | 64-bit | 2.2856926184722672 | 4.534426720546654 | 2.286 | 6.820 | [R5] [R7] |
| Pi 4 B rev 1.2 (`rbp4b1.2`) | 32-bit | 2.243353676359355 | 3.484191712285443 | 2.243 | 5.728 | [R5] [R7] |
| Pi 4 B rev 1.1 (`rbp4b1.1-64`) | 64-bit | 2.307256151537276 | 4.495800769695992 | 2.307 | 6.803 | [R5] [R7] |
| Pi 4 B rev 1.1 (`rbp4b1.1`) | 32-bit | 2.2057553699838475 | 3.7120866521147464 | 2.206 | 5.918 | [R5] [R7] |
| Pi 400 rev 1.0 (`rbp4001.0-64`) | 64-bit | 1.8221330203847232 | 5.025368568347057 | 1.822 | 6.848 | [R5] [R7] |
| Pi 3 B+ rev 1.3 (`rbp3b+1.3`) | 32-bit | 2.002229902630705 | 3.298332817557656 | 2.002 | 5.301 | [R5] [R7] |
| Pi 3 B rev 1.2 (`rbp3b1.2`) | 32-bit | 1.078203625009793 | 3.477373034437569 | 1.078 | 4.556 | [R5] [R7] |
| Pi 5 B rev 1.0 (`rbp5b1.0-64`) | 64-bit | 4.403192179893827 | 3.457855981342954 | 4.403 | 7.861 | [R7] only |

Notes
- The coefficients are taken from the authors' released implementation [R7] (PowerJoular 1.1.1,
  `src/raspberry_pi_cpu_formula.adb`), which implements the models of [R5]. The Pi 4, Pi 400 and Pi 3 models were
  added to that code in August 2022; the **Pi 5 model was added in January 2024, after [R5]**, so it is not part of a
  peer-reviewed publication.
- **Cross-check:** [R10] uses the Pi 4 line from [R5] as a baseline and prints it as P = 4.5344 × U + 2.2857,
  which matches the `rbp4b1.2-64` row to four decimals.
- [R5] itself is not open access; its tables were not checked against these coefficients.
- The same code also contains 9th-degree polynomial models; they are not reproduced here.

---

## Table 3 · Idle-only measurements (no full-load value published)

| Board | Condition | Median (mW) | Mean (mW) | Max (mW) | Ref. |
|---|---|---:|---:|---:|:---:|
| Pi 4 B | bare metal, no fan | 328 | 1392 | 8365 | [R3] |
| Pi 4 B | bare metal, with fan | 386 | 1697 | 10,398 | [R3] |
| Pi 4 B | bare metal, minimal kernel | 491 | 1886 | 11,026 | [R3] |
| Pi 4 B | Raspbian booted, 600 MHz | 446 | 1967 | 12,304 | [R3] |
| Pi 4 B | Raspbian booted, 900 MHz | 462 | 2087 | 13,758 | [R3] |
| Pi 4 B | Raspbian booted, 1200 MHz | 468 | 2064 | 13,016 | [R3] |
| Pi 4 B | Raspbian booted, 1500 MHz | 477 | 2073 | 12,958 | [R3] |

Instrument [R3]: Adafruit INA219 high-side breakout sampled by a Teensy 4.0; minimum resolution 0.2 mW.

| Board | Minimum power (manufacturer range) | Ref. |
|---|---|:---:|
| Pi Zero 2 W | 0.6–1.2 W | [R6] |
| Pi 3 Model B | 2.5–3 W | [R6] |
| Pi 4 Model B | 3–4 W | [R6] |
| Pi 5 | 4–5 W | [R6] |

---

## Table 3b · Other published values (partial ranges and relative changes)

| Board | Published value | Condition | Instrument | Ref. |
|---|---|---|---|:---:|
| Pi 4 | 2.0 to 2.5 W | stress-ng workload, CPU at 600 MHz to 1.2 GHz | FNIRSI FNB58 | [R21] |
| Pi 4 | approximately 4.75 W | stress-ng workload, CPU at 1.8 GHz | FNIRSI FNB58 | [R21] |
| Pi 3 B+, single board | 7.61 W | 0.5 s peak during HPL | Power-Z KM001, 1 kHz | [R18] |
| Pi 3 B, single board | 6.08 W | 0.5 s peak during HPL | Power-Z KM001, 1 kHz | [R18] |
| Pi 3 B, 16-node cluster | 103.4 W average, 127.2 W 0.5 s peak | HPL; switch and fans excluded | scope + Fluke i30s clamp | [R18] |
| Pi 3 B+, 16-node cluster | 142.7 W average, 168 W 0.5 s peak | HPL; switch and fans excluded | scope + Fluke i30s clamp | [R18] |
| Pi cluster, 20 nodes | 34.1 W idle, 46.4 W stress | whole cluster; upper bound over 23 h of logs | Watts up Pro | [R26] |
| Pi 4 | +8 % to +32 % over idle | federated-learning communication | INA219 | [R24] |
| Pi 4 | up to +32 % (CNN), up to +40 % (RNN) over idle | federated-learning local training | INA219 | [R24] |

---

## Table 4 · Related work used for method, not for constants

| Ref. | What it contributes | Why no value is listed |
|---|---|---|
| [R8] | CPU Power Bench, the automated benchmark that generates the models in Table 2; reports error rates of 0.33 %–7.81 % (linear) and 0.3 %–3.83 % (polynomial) across devices | no per-board values in the paper |
| [R9] | Frequency-aware power model for 10 × Pi 4 B rev 1.4, INA260 meters read by BeagleBone Black boards | values only in figures |
| [R10] | Container-level power model on a Pi 4 B rev 1.5 in K3s, Ruideng UM25C meter at 1 Hz; uses [R5] as a baseline | no idle/full-load values printed |
| [R11] | Tool paper for PowerJoular / JoularJX | describes the tool, not the measurements |

---

## Table 5 · Literature on measuring and modelling Raspberry Pi power

Only papers that measure Raspberry Pi power or build a power/energy model for it are listed. Every entry was
located and its content checked on 17 Dec 2026; the summary column states only what the paper itself reports.
Papers that merely use a Pi as an application platform were left out.

### 5a · Software power models and estimators (closest to pipower)

| Key | Paper | Boards | What it does / reports |
|:---:|---|---|---|
| R12 | Kaup, Gottschling, Hausheer, *PowerPi* (LCN 2014) | Pi Model B | Power model from CPU and network utilisation only; RMSE below 3.3 % |
| R13 | Kesrouani, Kanso, Noureddine (WETICE 2020) | Pi 3 B+ | EMM: software model of energy from CPU utilisation; average error 1.25 % |
| R5 | Kanso, Noureddine, Exposito (SUSCOM 2023) | Pi family | Automated linear and polynomial power models per board (Table 2 above) |
| R8 | Kanso, Noureddine, Exposito (ICT4S 2023, CEUR) | Pi Zero W – 4 B, Tinker Board | CPU Power Bench; reports 14.56 % error for PowerPi and 40.76 % for EMM vs. its own models |
| R11 | Noureddine (IE 2022) | Pi family, x86 | PowerJoular / JoularJX tools that ship the R5 models |
| R14 | Paniego et al., *Modelado estadístico de potencia usando contadores de rendimiento sobre Raspberry Pi* | Pi 3 | Statistical power model from hardware performance counters (Spanish) |
| R15 | Wang, Li, Zhou, Lin (IEEE TSUSC 2025) | Jetson Nano, Raspberry Pi | Data-driven software power estimation from utilisation and frequency |
| R9 | Ostapenco et al. (MASCOTS 2025) | 10 × Pi 4 B rev 1.4 | Frequency-aware power model; INA260 meters read by BeagleBone Black |
| R10 | Wang, Liu, Taherkordi, Guitart, *GreenPipe* (arXiv 2026) | Pi 4 B rev 1.5 in K3s | Container-level power model; UM25C at 1 Hz; system-level MAPE 6.3–9.4 % |

### 5b · Measurement and characterisation studies

| Key | Paper | Boards | Instrument | What it reports |
|:---:|---|---|---|---|
| R3 | Lambert, Monahan, Casey (Electronics 2021) | Pi 4 B | INA219 + Teensy 4.0 | Idle baselines, bare metal and OS at 600–1500 MHz (Table 3 above) |
| R16 | Bekaroo, Santokhee (EmergiTech 2016) | Raspberry Pi | — | How end-user functionalities affect Pi power consumption |
| R17 | Cloutier, Paradis, Weaver (Electronics 2016) | Pi (cluster), 17 ARM boards compared | per-node power circuitry | Raspberry Pi cluster instrumented for per-node power measurement |
| R18 | Basford et al. (FGCS 2020) | Pi 3 B, Pi 3 B+, Odroid C2 | Power-Z KM001 at 1 kHz; scope + Fluke i30s clamp for clusters | HPL average power: Pi 3 B 5.66 W, Pi 3 B+ 6.95 W (single board); Pi 3 B+ idles at about 2.5 W |
| R4 | Amacher, Schiavoni (DAIS 2019) | Pi 3 B | Power-Z KM001, 1 record/s | Idle and burn power per CPU governor (Table 1 above) |
| R19 | Tofaily, Raïs, Anshus (UrbCom 2023) | Pi 3 B | external monitoring | Variability of power and energy on one node and across identical nodes: idle, matrix product, flip |
| R20 | Tofaily, Raïs, Anshus (iThings/GreenCom/CPSCom 2023) | 3 Raspberry Pi nodes | — | Idle-power variability and how to represent it in the Power State Model |
| R21 | Szydlo et al. (arXiv 2025) | Pi 4 | FNIRSI FNB58 | Power vs CPU frequency with stress-ng: 2.0–2.5 W at 600 MHz–1.2 GHz, about 4.75 W at 1.8 GHz |
| R22 | Oliveira (arXiv 2026) | Pi 5 | on-board PMIC via `vcgencmd pmic_read_adc`, 1 Hz | Uses summed PMIC rails as the power reference; notes ±10 % accuracy and exclusion of input-regulator losses |
| R23 | Amirtharaj, Groot, Dezfouli (arXiv 2018) | Pi 3, Pi Zero W | — | Energy of boot/shutdown duty cycles; lifetime +13.9 % to +30.2 % with the proposed Pallex |

### 5c · Edge and cluster workloads with measured Pi power

| Key | Paper | Boards | Instrument | What it reports |
|:---:|---|---|---|---|
| R24 | Sebbio et al. (UCC 2023) | Pi 4 | INA219 | Federated learning: communication +8 % to +32 % over idle; training up to +32 % (CNN), +40 % (RNN) |
| R25 | Agrawal, Wiesner, Kao (MaLeNe @ NetSys 2023) | Raspberry Pi | WLAN power socket | Power-performance of FL training under performance / powersave / ondemand governors and background load |
| R26 | Qureshi, Koubaa (arXiv 2019) | 20-node SBC clusters (Raspberry Pi, Odroid XU-4) | Watts up Pro | Pi cluster: 34.1 W idle, 46.4 W stress (whole cluster) |
| R27 | Morabito (arXiv 2016) | Raspberry Pi | — | Container (Docker) overhead on a Pi, including power consumption; overhead found negligible |

---

## Why each table is here

| Table | Purpose in pipower and in the paper |
|---|---|
| Table 1 | The model needs two anchors per board, P_idle and P_max at full clock. These are the measured whole-board pairs available in print; the bundled profiles (`pipower profiles`) are taken from [R1] and [R2]. Rows from other sources show how much the anchors move with instrument, OS and cooling. |
| Table 2 | The only peer-reviewed per-board models found. They give an independent idle/full pair for the same boards and a published baseline (linear in u) that pipower's u·f·V² form must beat in the evaluation (`bench/analyze.py` model M1/M4). |
| Table 3 | Idle is the largest share of a Pi's energy at low load. These values show how far idle depends on firmware, OS state and clock, which bounds the error of a fixed P_idle. |
| Table 3b | Values that cannot serve as P_idle/P_max but locate pipower's estimates: power vs CPU frequency [R21] supports the frequency term; peaks vs averages [R18] show why sampling interval matters; relative increases [R24] and cluster totals [R26] are typical claims an edge-energy paper must be comparable with. |
| Tables 4–5 | Related work: who else estimates Pi power without hardware, how, and with what error. This is the positioning section of the paper. |

## Why each source is included

| Key | Role | Reason |
|:---:|---|---|
| R1 | **Constant source** (`pi4`, `pi3b+`, `pi3b`) | Only consistent idle / `stress --cpu 4` pairs for Pi 4, 3 B+ and 3 B from one setup; full load not reported as throttled, matching the model's f = f_max anchor. Already cited as a Pi 4 power reference in later papers. |
| R2 | **Constant source** (`pi4-rpiltd`, `pi400`, `pi5`, `pi5-nocooler`, `pi500`, `pi500plus`) | Manufacturer, one method for all boards, oscilloscope-grade, states throttling explicitly. Only source for Pi 400/500/500+ and Pi 5 with cooler. |
| R3 | Idle cross-check | Peer-reviewed, instrumented (INA219) Pi 4 idle across clock speeds; supports scaling only the dynamic part with frequency. |
| R4 | Governor cross-check | Peer-reviewed Pi 3 B idle/burn per CPU governor, actively cooled; shows the governor alone changes full-load power by about 2×. |
| R5 | **Peer-reviewed constants and baseline** | Journal paper with automated per-board models; the comparison baseline in the evaluation. |
| R6 | Manufacturer context | Official minimum-power ranges and measurement guidance (INA219, stress-ng); supports the method, not the constants. |
| R7 | Exact coefficients of R5 | R5 is paywalled; the authors' released code is the citable source of the exact numbers. |
| R8 | Baseline error figures | Reports errors of earlier models (PowerPi, EMM) under one benchmark; useful for the comparison table. |
| R9 | Closest related work | Frequency-aware Pi 4 power model, the same idea as pipower's f term; must be cited and contrasted. |
| R10 | Closest related work (K3s) | Pi 4 in a K3s testbed, container-level attribution; matches the Swarmchestrate/K3s context and confirms R5's Pi 4 line. |
| R11 | Tool reference | Citable paper for PowerJoular, the existing tool pipower is compared with. |
| R12 | Foundational model | First Pi power model from CPU and network utilisation (RMSE < 3.3 %); the origin of this line of work. |
| R13 | Early CPU-utilisation model | Pi 3 B+ software estimator (EMM); shows the linear-in-u approach and its reported error. |
| R14 | Performance-counter model | Pi 3 power from hardware counters; an alternative to pipower's OS-signal inputs. |
| R15 | Utilisation + frequency model | Software estimator using utilisation and frequency on Raspberry Pi and Jetson Nano; closest in inputs to pipower. |
| R16 | Measurement study | Early comparative analysis of how user activities affect Pi power. |
| R17 | Instrumented testbed | Per-node power measurement in a Pi cluster; reference design for a measured reference. |
| R18 | Measured values, Pi 3 B/B+ | Peer-reviewed single-board and cluster power under HPL at 1 kHz; independent check of the [R1] Pi 3 values and of peak vs average. |
| R19 | Variability | Quantifies run-to-run and node-to-node power variability on identical Pis; justifies reporting repeats and spread. |
| R20 | Idle variability | Shows a single idle value misrepresents an idle node; supports reporting P_idle as a range. |
| R21 | Power vs frequency, Pi 4 | Measured power at several CPU frequencies with stress-ng; supports the f/f_max term. |
| R22 | Pi 5 PMIC as reference | Uses `pmic_read_adc` as the power source, as pipower does on Pi 5; states its ±10 % accuracy and regulator-loss exclusion. |
| R23 | Energy of Linux Pis | Energy of boot/shutdown cycles; context for duty-cycled edge nodes. |
| R24 | Workload energy on Pi 4 | INA219-measured increases over idle for federated learning; the kind of result `pipower run` must reproduce without hardware. |
| R25 | Governors and background load | Shows energy per sample depends on CPU governor and co-running load; supports logging governor and attributing energy per command. |
| R26 | Cluster-level energy | Idle vs stress for a 20-node Pi cluster; scale reference for multi-node (swarm) results. |
| R27 | Containers on a Pi | Container overhead, including power, on a Pi; relevant to running workloads under K3s. |

---

## References

| Key | Reference | Type | File in this folder |
|---|---|---|---|
| R1 | J. Geerling, "Power Consumption Benchmarks," *Raspberry Pi Dramble* (no date on page; cited as 2019 in later literature). https://www.pidramble.com/node/27 | web page | `Power Consumption Benchmarks _ Raspberry Pi Dramble.pdf` |
| R2 | I. Plakhotnyk, "Reducing Raspberry Pi's carbon footprint with the right low-power modes," *Raspberry Pi News*, 11 Dec 2026. https://www.raspberrypi.com/news/reducing-raspberry-pis-carbon-footprint-with-the-right-low-power-modes/ | manufacturer article | `R2_RaspberryPi_low-power-modes_2026.html` |
| R3 | J. Lambert, R. Monahan, K. Casey, "Power Consumption Profiling of a Lightweight Development Board: Sensing with the INA219 and Teensy 4.0 Microcontroller," *Electronics*, 10(7):775, 2021. https://www.mdpi.com/2079-9292/10/7/775 | journal (open access) | `R3_Lambert_2021_Electronics.pdf` |
| R4 | J. Amacher, V. Schiavoni, "On the Performance of ARM TrustZone," *Distributed Applications and Interoperable Systems (DAIS)*, 2019. arXiv:1906.09799 | conference (preprint) | `R4_Amacher_2019_DAIS_arXiv.pdf` |
| R5 | H. Kanso, A. Noureddine, E. Exposito, "Automated power modeling of computing devices: Implementation and use case for Raspberry Pis," *Sustainable Computing: Informatics and Systems*, 37:100837, 2023. https://doi.org/10.1016/j.suscom.2022.100837 | journal (paywalled) | `R5_Kanso_2023_SUSCOM.pdf` (add manually) |
| R6 | Raspberry Pi Ltd, *Use-case-specific thermal performance of Raspberry Pi SBCs*, white paper, Release 1, 1 Jun 2026. https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-010139-WP-1-Use-case-specific%20thermal%20performance%20of%20Raspberry%20Pi%20SBCs.pdf | manufacturer white paper | `R6_RaspberryPi_thermal_whitepaper_2026.pdf` |
| R7 | A. Noureddine, PowerJoular 1.1.1, `src/raspberry_pi_cpu_formula.adb`, commit 69a5a51 (2025-09-19). https://github.com/joular/powerjoular/blob/1.1.1/src/raspberry_pi_cpu_formula.adb | source code | `R7_powerjoular_1.1.1_raspberry_pi_cpu_formula.adb` |
| R8 | H. Kanso, A. Noureddine, E. Exposito, "CPU Power Bench," ICT4S 2023 Doctoral Symposium, Demonstrations & Posters, CEUR-WS Vol-3562. https://ceur-ws.org/Vol-3562/DemoPosters-short3.pdf | workshop (open access) | `R8_Kanso_2023_CPUPowerBench_CEUR.pdf` |
| R9 | V. Ostapenco, L. Guégan, S. Tofaily, I. Raïs, L. Lefèvre, "CPU Frequency Aware Power Modeling for IoT Edge Nodes," MASCOTS 2025. https://perso.ens-lyon.fr/laurent.lefevre/pdf/MASCOTS2025_Ostapenco_Guegan_Tofaily_Rais_Lefevre.pdf | conference (author copy) | `R9_Ostapenco_2025_MASCOTS.pdf` |
| R10 | M. Wang, P. Liu, A. Taherkordi, J. Guitart, "GreenPipe: Power Modeling for Containerized DNN Inference on Kubernetes Edge Nodes," arXiv:2609.04952, 2026 | preprint | `R10_Wang_2026_GreenPipe_arXiv.pdf` |
| R11 | A. Noureddine, "PowerJoular and JoularJX: Multi-Platform Software Power Monitoring Tools," 18th Int. Conf. on Intelligent Environments (IE 2022). https://doi.org/10.1109/IE54923.2022.9826760 (open copy: https://hal.science/hal-03608223) | conference | `R11_Noureddine_2022_IE.pdf` |
| R12 | F. Kaup, P. Gottschling, D. Hausheer, "PowerPi: Measuring and modeling the power consumption of the Raspberry Pi," IEEE 39th Conf. on Local Computer Networks (LCN), 8–11 Sept 2014, pp. 236–243 | conference (paywalled) | `R12_Kaup_2014_PowerPi_LCN.pdf` (add manually) |
| R13 | K. Kesrouani, H. Kanso, A. Noureddine, "A Preliminary Study of the Energy Impact of Software in Raspberry Pi devices," 29th IEEE WETICE 2020, pp. 231–234. https://hal-univ-pau.archives-ouvertes.fr/hal-02936861 | conference (open on HAL) | `R13_Kesrouani_2020_WETICE.pdf` |
| R14 | J. M. Paniego et al., "Modelado estadístico de potencia usando contadores de rendimiento sobre Raspberry Pi" (Spanish; listed on ResearchGate, venue not confirmed here). https://www.researchgate.net/publication/369879689 | conference paper | `R14_Paniego_RaspberryPi3_PMC.pdf` (add manually) |
| R15 | H. Wang, X. Li, T. Zhou, M. Lin, "Data-driven software-based power estimation for embedded devices," *IEEE Transactions on Sustainable Computing*, 10(5):937–948, 2025. arXiv:2407.02764 | journal | `R15_Wang_2025_TSUSC_arXiv.pdf` |
| R16 | G. Bekaroo, A. Santokhee, "Power consumption of the Raspberry Pi: A comparative analysis," IEEE EmergiTech 2016, pp. 361–366. https://doi.org/10.1109/EmergiTech.2016.7737367 (accepted author version: https://repository.mdx.ac.uk/item/88y77) | conference (author manuscript) | `R16_Bekaroo_2016_EmergiTech.pdf` |
| R17 | M. Cloutier, C. Paradis, V. Weaver, "A Raspberry Pi Cluster Instrumented for Fine-Grained Power Measurement," *Electronics*, 5(4):61, 2016. https://doi.org/10.3390/electronics5040061 | journal (open access) | `R17_Cloutier_2016_Electronics.pdf` |
| R18 | P. J. Basford, S. J. Johnston, C. S. Perkins, T. Garnock-Jones, F. P. Tso, D. Pezaros, R. D. Mullins, E. Yoneki, J. Singer, S. J. Cox, "Performance analysis of single board computer clusters," *Future Generation Computer Systems*, 102:278–291, 2020. https://doi.org/10.1016/j.future.2019.07.040 | journal (open access) | `R18_Basford_2020_FGCS.pdf` |
| R19 | S. Tofaily, I. Raïs, O. Anshus, "Quantifying the variability of power and energy consumption for IoT edge nodes," UrbCom 2023. https://hdl.handle.net/10037/31450 | workshop | `R19_Tofaily_2023_UrbCom.pdf` |
| R20 | S. Tofaily, I. Raïs, O. Anshus, "Representing Power Variability of an Idle IoT Edge Node in the Power State Model," iThings-GreenCom-CPSCom-SmartData-Cybermatics 2023, IEEE, pp. 540–546. https://hdl.handle.net/10037/35822 | conference | `R20_Tofaily_2023_CPSCom.pdf` |
| R21 | T. Szydlo, V. Horbanow, D. N. Jha, S. Ilager, A. Slominski, R. Ranjan, "Benchmarking of CPU-intensive Stream Data Processing in The Edge Computing Systems," arXiv:2505.07755, 2025 | preprint | `R21_Szydlo_2025_arXiv.pdf` |
| R22 | W. Oliveira, "Throughput per Megabyte: A Pilot Benchmark of Language-Stack Efficiency for Self-Hosted HTTP Services on a Raspberry Pi 5," arXiv:2609.11932, 2026 | preprint | `R22_Oliveira_2026_Pi5_PMIC_arXiv.pdf` |
| R23 | I. Amirtharaj, T. Groot, B. Dezfouli, "Profiling and Improving the Duty-Cycling Performance of Linux-based IoT Devices," arXiv:1808.10097, 2018 (rev. 2019) | preprint | `R23_Amirtharaj_2018_arXiv.pdf` |
| R24 | S. Sebbio, G. Morabito, A. Catalfamo et al., "Federated Learning on Raspberry Pi 4: A Comprehensive Power Consumption Analysis," IEEE/ACM 16th Int. Conf. on Utility and Cloud Computing (UCC '23), 2023. https://doi.org/10.1145/3603166.3632545 | conference | `R24_Sebbio_2023_UCC.pdf` (add manually) |
| R25 | P. Agrawal, P. Wiesner, O. Kao, "Towards Benchmarking Power-Performance Characteristics of Federated Learning Clients," 2nd Workshop on Machine Learning & Networking (MaLeNe), NetSys 2023. arXiv:2308.08270 | workshop | `R25_Agrawal_2023_MaLeNe_arXiv.pdf` |
| R26 | B. Qureshi, A. Koubaa, "On Energy Efficiency and Performance Evaluation of SBC based Clusters: A Hadoop case study," arXiv:1903.06648, 2019 | preprint | `R26_Qureshi_2019_arXiv.pdf` |
| R27 | R. Morabito, "A Performance Evaluation of Container Technologies on Internet of Things Devices," arXiv:1603.02955, 2016 | preprint | `R27_Morabito_2016_arXiv.pdf` |

Values were checked against the sources on 17 Dec 2026. When Raspberry Pi Ltd publishes its announced white paper
*Power consumption of Raspberry Pi products*, it should replace [R2].

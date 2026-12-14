#!/usr/bin/env python3
"""Experiment harness for the evaluation of pipower.

It runs a matrix of workloads and logs, for every sample, the RAW signals the models need
(CPU utilisation, ARM clock, core voltage, temperatures, throttle bits) together with every
reference that is available: the PMIC sum (Pi 5 family) and an external meter (Shelly plug).
No model is applied here: all model variants are computed afterwards by bench/analyze.py,
so they can be fitted and compared on exactly the same data.

  python3 bench/run.py matrix   [--workloads bench/workloads.json] [--meter shelly:IP] [--freqs 600000,1000000,1500000]
  python3 bench/run.py overhead [--intervals 0.5,1,2,5] [--seconds 120]
  python3 bench/run.py quick                     # 3 short workloads, to check the setup

Results go to results/<hostname>-<timestamp>/ : samples.csv, meta.json (and overhead.csv).
See docs/EXPERIMENTS.md for the full protocol.
"""
from __future__ import annotations

import argparse
import csv
import json
import multiprocessing as mp
import os
import platform
import resource
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from pipower import __version__  # noqa: E402
from pipower import sources as S  # noqa: E402

SAMPLE_FIELDS = [
    "run_id", "workload", "rep", "freq_cap_khz", "phase", "ts", "t_rel",
    "util", "freq_hz", "f_max_hz", "core_v", "soc_temp_c", "pmic_temp_c", "throttled",
    "pmic_w", "meter_w", "sample_s",
]


# --------------------------------------------------------------------------- references

class ShellyMeter:
    """External reference: Shelly Plug (Gen2+ RPC API) measuring the Pi's power supply at the wall."""

    def __init__(self, host: str):
        self.url = f"http://{host}/rpc/Switch.GetStatus?id=0"

    def read(self) -> float | None:
        try:
            with urllib.request.urlopen(self.url, timeout=0.4) as r:
                return float(json.load(r)["apower"])
        except Exception:
            return None


def make_meter(spec: str | None):
    if not spec or spec == "none":
        return None
    kind, _, arg = spec.partition(":")
    if kind == "shelly" and arg:
        return ShellyMeter(arg)
    sys.exit(f"unknown --meter {spec!r} (use shelly:<ip> or none)")


# --------------------------------------------------------------------------- workloads

def _burn(duty: float, stop_at: float) -> None:
    """Busy loop on one core at the given duty cycle (10 ms period)."""
    period = 0.01
    while time.time() < stop_at:
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < period * duty:
            pass
        if duty < 1.0:
            time.sleep(period * (1.0 - duty))


class Workload:
    """Starts and stops one workload; builtins need nothing installed."""

    def __init__(self, cmd):
        self.cmd = cmd
        self.procs: list = []
        self.popen: subprocess.Popen | None = None

    def available(self) -> str | None:
        """None if the workload can run, else the reason it cannot."""
        if isinstance(self.cmd, str):
            return None
        if shutil.which(self.cmd[0]) is None:
            return f"{self.cmd[0]} not installed (sudo apt install {self.cmd[0]})"
        return None

    def start(self, seconds: float) -> None:
        stop_at = time.time() + seconds
        if isinstance(self.cmd, str) and self.cmd.startswith("builtin:"):
            parts = self.cmd.split(":")
            if parts[1] == "idle":
                return
            if parts[1] == "burn":
                cores = int(parts[2])
                duty = float(parts[3]) if len(parts) > 3 else 1.0
                self.procs = [mp.Process(target=_burn, args=(duty, stop_at), daemon=True)
                              for _ in range(cores)]
                for p in self.procs:
                    p.start()
                return
            raise ValueError(f"unknown builtin {self.cmd}")
        if shutil.which(self.cmd[0]) is None:
            raise FileNotFoundError(f"{self.cmd[0]} not installed (sudo apt install {self.cmd[0]})")
        self.popen = subprocess.Popen(self.cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                      start_new_session=True)

    def stop(self) -> None:
        for p in self.procs:
            p.join(timeout=2)
            if p.is_alive():
                p.terminate()
        if self.popen and self.popen.poll() is None:
            os.killpg(self.popen.pid, signal.SIGTERM)
            try:
                self.popen.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(self.popen.pid, signal.SIGKILL)


# --------------------------------------------------------------------------- frequency control

def _policy_dir() -> Path:
    return Path(os.environ.get("PIPOWER_CPUFREQ_POLICY", "/sys/devices/system/cpu/cpufreq/policy0"))


def read_freq_limits() -> tuple[str, str]:
    d = _policy_dir()
    return (d / "scaling_min_freq").read_text().strip(), (d / "scaling_max_freq").read_text().strip()


def set_freq_cap(khz: int | None, original: tuple[str, str]) -> None:
    """Pin the clock by setting min = max = khz (needs root). None restores the original limits."""
    d = _policy_dir()
    lo, hi = (original if khz is None else (str(khz), str(khz)))
    # order matters: never set min above the current max
    if khz is not None and int(lo) > int((d / "scaling_max_freq").read_text()):
        (d / "scaling_max_freq").write_text(hi)
        (d / "scaling_min_freq").write_text(lo)
    else:
        (d / "scaling_min_freq").write_text(lo)
        (d / "scaling_max_freq").write_text(hi)


# --------------------------------------------------------------------------- sampling

def _safe(fn):
    try:
        return fn()
    except S.SourceError:
        return None


class Recorder:
    def __init__(self, writer: csv.DictWriter, meter, interval: float, pmic: bool):
        self.w, self.meter, self.interval, self.pmic = writer, meter, interval, pmic
        self.f_max = _safe(S.max_freq_hz)
        self.prev = S.cpu_times()

    def sample_for(self, seconds: float, tags: dict, t_ref: float) -> None:
        end = time.monotonic() + seconds
        next_t = time.monotonic()
        while True:
            next_t += self.interval
            delay = next_t - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            t0 = time.perf_counter()
            cur = S.cpu_times()
            row = dict(tags)
            row.update(
                ts=round(time.time(), 3), t_rel=round(time.monotonic() - t_ref, 3),
                util=round(S.utilization(self.prev, cur), 5),
                freq_hz=_safe(S.arm_clock_hz), f_max_hz=self.f_max, core_v=_safe(S.core_volts),
                soc_temp_c=_safe(S.soc_temp_c), pmic_temp_c=_safe(S.pmic_temp_c),
                throttled=_safe(S.throttled),
                pmic_w=round(sum(S.pmic_rails().values()), 5) if self.pmic else None,
                meter_w=self.meter.read() if self.meter else None,
            )
            self.prev = cur
            row["sample_s"] = round(time.perf_counter() - t0, 4)
            self.w.writerow(row)
            if time.monotonic() >= end:
                return


# --------------------------------------------------------------------------- metadata

def _cmd(*args) -> str:
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        return ""


def metadata(args, extra: dict) -> dict:
    os_name = ""
    try:
        for line in Path("/etc/os-release").read_text().splitlines():
            if line.startswith("PRETTY_NAME="):
                os_name = line.split("=", 1)[1].strip('"')
    except OSError:
        pass
    return {
        "board": S.board_model(),
        "pmic_available": S.pmic_available(),
        "os": os_name,
        "kernel": platform.release(),
        "arch": platform.machine(),
        "python": platform.python_version(),
        "firmware": _cmd(os.environ.get("PIPOWER_VCGENCMD", "vcgencmd"), "version").splitlines()[:1],
        "cpu_count": os.cpu_count(),
        "f_max_hz": _safe(S.max_freq_hz),
        "pipower_version": __version__,
        "hostname": platform.node(),
        "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "interval_s": args.interval,
        "meter": args.meter or "none",
        "note": args.note,
        **extra,
    }


def out_dir(base: str | None) -> Path:
    d = Path(base) if base else REPO / "results" / f"{platform.node()}-{time.strftime('%Y%m%d-%H%M%S')}"
    d.mkdir(parents=True, exist_ok=True)
    return d


# --------------------------------------------------------------------------- commands

def run_matrix(args, spec: dict) -> Path:
    d = out_dir(args.out)
    durations = {**spec.get("durations_s", {}), **{k: v for k, v in
                 (("baseline", args.baseline), ("load", args.load), ("cooldown", args.cooldown)) if v is not None}}
    repeats = args.repeats or spec.get("repeats", 3)
    workloads = [w for w in spec["workloads"] if not args.only or w["name"] in args.only.split(",")]
    freqs = [int(f) for f in args.freqs.split(",")] if args.freqs else [None]
    meter = make_meter(args.meter)
    pmic = S.pmic_available()

    meta = metadata(args, {"durations_s": durations, "repeats": repeats, "freq_caps_khz": freqs,
                           "workloads": workloads})
    (d / "meta.json").write_text(json.dumps(meta, indent=2))
    original = read_freq_limits() if args.freqs else None
    total = len(freqs) * len(workloads) * repeats
    n = 0
    try:
        with open(d / "samples.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=SAMPLE_FIELDS)
            w.writeheader()
            rec = Recorder(w, meter, args.interval, pmic)
            for cap in freqs:
                if cap is not None:
                    set_freq_cap(cap, original)
                for rep in range(1, repeats + 1):
                    for wl in workloads:
                        n += 1
                        run_id = f"{wl['name']}-r{rep}" + (f"-f{cap}" if cap else "")
                        print(f"[{n}/{total}] {run_id}", flush=True)
                        tags = {"run_id": run_id, "workload": wl["name"], "rep": rep, "freq_cap_khz": cap}
                        job = Workload(wl["cmd"])
                        reason = job.available()
                        if reason:
                            print(f"   skipped: {reason}", flush=True)
                            continue
                        t_ref = time.monotonic()
                        rec.sample_for(durations["baseline"], {**tags, "phase": "baseline"}, t_ref)
                        job.start(durations["load"])
                        rec.sample_for(durations["load"], {**tags, "phase": "load"}, t_ref)
                        job.stop()
                        rec.sample_for(durations["cooldown"], {**tags, "phase": "cooldown"}, t_ref)
                        f.flush()
    finally:
        if original:
            set_freq_cap(None, original)
    print(f"results: {d}")
    return d


def run_overhead(args) -> Path:
    """E4: CPU cost of the sampler itself (own process + vcgencmd children) per interval."""
    d = out_dir(args.out)
    pmic = S.pmic_available()
    rows = []
    for interval in [float(x) for x in args.intervals.split(",")]:
        for mode in ("model", "pmic") if pmic else ("model",):
            ru0, rc0 = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
            t0, n = time.monotonic(), 0
            prev = S.cpu_times()
            while time.monotonic() - t0 < args.seconds:
                time.sleep(interval)
                cur = S.cpu_times()
                S.utilization(prev, cur)
                prev = cur
                _safe(S.arm_clock_hz), _safe(S.core_volts), _safe(S.soc_temp_c), _safe(S.throttled)
                if mode == "pmic":
                    S.pmic_rails()
                n += 1
            wall = time.monotonic() - t0
            ru1, rc1 = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
            cpu = (ru1.ru_utime + ru1.ru_stime - ru0.ru_utime - ru0.ru_stime
                   + rc1.ru_utime + rc1.ru_stime - rc0.ru_utime - rc0.ru_stime)
            row = {"interval_s": interval, "mode": mode, "samples": n, "wall_s": round(wall, 3),
                   "cpu_s": round(cpu, 4), "cpu_share_one_core": round(cpu / wall, 5),
                   "cpu_share_all_cores": round(cpu / wall / (os.cpu_count() or 1), 6),
                   "cpu_ms_per_sample": round(cpu / max(n, 1) * 1000, 3)}
            rows.append(row)
            print(row, flush=True)
    with open(d / "overhead.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (d / "meta.json").write_text(json.dumps(metadata(args, {"experiment": "overhead"}), indent=2))
    print(f"results: {d}")
    return d


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--out", help="output directory (default results/<host>-<time>)")
    common.add_argument("-i", "--interval", type=float, default=1.0, help="seconds between samples")
    common.add_argument("--meter", help="external reference: shelly:<ip> or none")
    common.add_argument("--note", default="", help="free text stored in meta.json (cooling, PSU, ...)")

    m = sub.add_parser("matrix", parents=[common], help="run the workload matrix")
    m.add_argument("--workloads", default=str(REPO / "bench" / "workloads.json"))
    m.add_argument("--only", help="comma-separated workload names")
    m.add_argument("--repeats", type=int)
    m.add_argument("--baseline", type=float)
    m.add_argument("--load", type=float)
    m.add_argument("--cooldown", type=float)
    m.add_argument("--freqs", help="kHz caps, e.g. 600000,1000000,1500000 (needs root)")

    q = sub.add_parser("quick", parents=[common], help="3 short workloads to check the setup")
    q.add_argument("--workloads", default=str(REPO / "bench" / "workloads.json"))

    o = sub.add_parser("overhead", parents=[common], help="sampler CPU cost per interval (E4)")
    o.add_argument("--intervals", default="0.5,1,2,5")
    o.add_argument("--seconds", type=float, default=120)

    args = p.parse_args(argv)
    if args.cmd == "overhead":
        run_overhead(args)
        return 0
    spec = json.loads(Path(args.workloads).read_text())
    if args.cmd == "quick":
        args.only, args.repeats, args.freqs = "idle,burn1,burn4", 1, None
        args.baseline, args.load, args.cooldown = 5, 10, 5
    run_matrix(args, spec)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

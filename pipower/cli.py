"""pipower command-line interface.

  pipower info                         what this board can measure, one reading
  pipower watch [-i 1] [--format csv]  continuous power readings
  pipower run [--repeat N] -- CMD ...  energy of a command (J), above-idle and attributed
  pipower calibrate [--seconds 20]     measure V_max (all boards) and P_idle/P_max (Pi 5 family)
  pipower compare [--count 30]         Pi 5 family only: model estimate vs PMIC measurement
  pipower profiles                     published power profiles and their sources

Why the profile numbers are what they are: docs/CONSTANTS.md
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import resource
import subprocess
import sys
import time
from dataclasses import asdict, dataclass

from . import __version__
from . import model as M
from . import sources as S


# --------------------------------------------------------------------------- sampling

@dataclass
class Reading:
    ts: float
    watts: float
    backend: str
    util: float
    freq_mhz: float | None
    core_v: float | None
    temp_c: float | None
    throttled: int | None

    @property
    def trustworthy(self) -> bool:
        return self.throttled is None or not S.throttled_now(self.throttled)


def _safe(fn):
    try:
        return fn()
    except S.SourceError:
        return None


class Sampler:
    """Produces one Reading per call. CPU load is measured between consecutive calls."""

    def __init__(self, backend: str, profile: M.Profile):
        self.backend = backend
        self.profile = profile
        self.f_max = _safe(S.max_freq_hz)
        self.prev = S.cpu_times()

    def reset(self) -> None:
        self.prev = S.cpu_times()

    def model_watts(self, u: float, f: float | None, v: float | None) -> float:
        p = self.profile
        f_ratio = f / self.f_max if f and self.f_max else 1.0
        v_ratio = v / p.v_max if v and p.v_max else 1.0
        return M.estimate_watts(u, f_ratio, v_ratio, p.p_idle, p.p_max)

    def sample(self) -> Reading:
        cur = S.cpu_times()
        u = S.utilization(self.prev, cur)
        self.prev = cur
        f = _safe(S.arm_clock_hz)
        v = _safe(S.core_volts)
        if self.backend == "pmic":
            watts = sum(S.pmic_rails().values())
        else:
            watts = self.model_watts(u, f, v)
        return Reading(time.time(), watts, self.backend, u,
                       f / 1e6 if f else None, v, _safe(S.soc_temp_c), _safe(S.throttled))


def choose_backend(requested: str, profile: M.Profile) -> str:
    if requested in ("auto", "pmic") and S.pmic_available():
        return "pmic"
    if requested == "pmic":
        sys.exit("pipower: PMIC current sensing is not available on this board "
                 "(only Pi 5 / Pi 500 / CM5). Use --backend model.")
    if profile.p_max <= 0:
        sys.exit(f"pipower: no power profile for '{profile.name}'. "
                 "Pass --p-idle and --p-max (watts) or calibrate with an external meter.")
    return "model"


def make_sampler(args) -> Sampler:
    profile = M.resolve_profile(S.board_model(), args.p_idle, args.p_max, args.v_max, args.profile)
    return Sampler(choose_backend(args.backend, profile), profile)


# --------------------------------------------------------------------------- output

CSV_FIELDS = ["ts", "watts", "backend", "util", "freq_mhz", "core_v", "temp_c", "throttled"]


def fmt_text(r: Reading) -> str:
    parts = [time.strftime("%H:%M:%S", time.localtime(r.ts)),
             f"{r.watts:6.2f} W", f"[{r.backend}]", f"u={r.util * 100:5.1f}%"]
    if r.freq_mhz is not None:
        parts.append(f"f={r.freq_mhz:6.0f} MHz")
    if r.core_v is not None:
        parts.append(f"V={r.core_v:.4f}")
    if r.temp_c is not None:
        parts.append(f"T={r.temp_c:.1f}°C")
    if r.throttled is not None:
        parts.append(f"throttled=0x{r.throttled:x}")
    if not r.trustworthy:
        parts.append("⚠ " + ", ".join(S.decode_throttled(r.throttled & 0xF)))
    return "  ".join(parts)


def fmt_csv(r: Reading) -> str:
    d = asdict(r)
    return ",".join("" if d[k] is None else (f"{d[k]:.4f}" if isinstance(d[k], float) else str(d[k]))
                    for k in CSV_FIELDS)


class MqttSink:
    """Publishes {"measurement": watts*scale} to <sensor_id>/measurement (OpenSwarm sensor format)."""

    def __init__(self, target: str, sensor_id: str, scale: float):
        try:
            import paho.mqtt.client as mqtt
        except ImportError:
            sys.exit("pipower: --mqtt needs paho-mqtt (pipx install '.[mqtt]' from the repo folder)")
        host, _, port = target.partition(":")
        self.topic = f"{sensor_id}/measurement"
        self.scale = scale
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                  client_id=f"{sensor_id}-pipower", protocol=mqtt.MQTTv5)
        self.client.connect(host, int(port or 1883), keepalive=30)
        self.client.loop_start()

    def send(self, r: Reading) -> None:
        payload = json.dumps({"measurement": round(r.watts * self.scale, 6)})
        self.client.publish(self.topic, payload, qos=1)


# --------------------------------------------------------------------------- commands

def cmd_info(args) -> int:
    model = S.board_model()
    profile = M.resolve_profile(model, args.p_idle, args.p_max, args.v_max, args.profile)
    pmic = S.pmic_available()
    print(f"board          : {model}")
    print(f"PMIC current   : {'yes - native measurement' if pmic else 'no - model estimate only'}")
    if profile.p_max > 0:
        print(f"model profile  : {profile.name}  P_idle={profile.p_idle} W  P_max={profile.p_max} W  "
              f"V_max={profile.v_max or 'not calibrated'}  ({profile.source})")
        if profile.throttled:
            print("                 ⚠ P_max was measured while throttled: it is a lower bound")
    else:
        print("model profile  : none" + (" (not needed: PMIC measures directly; "
                                         "run `pipower calibrate` to enable `compare`)" if pmic else
                                         " - pass --p-idle/--p-max"))
    print(f"f_max          : {(_safe(S.max_freq_hz) or 0) / 1e6:.0f} MHz")
    print(f"PMIC temp      : {_safe(S.pmic_temp_c)}")
    thr = _safe(S.throttled)
    if thr is not None:
        flags = S.decode_throttled(thr)
        print(f"get_throttled  : 0x{thr:x}  {', '.join(flags) if flags else 'ok'}")
    if pmic:
        rails = S.pmic_rails()
        print("PMIC rails (W) : " + ", ".join(f"{k}={v:.3f}" for k, v in rails.items()))
    if not pmic and profile.p_max <= 0:
        return 0
    sampler = Sampler("pmic" if pmic else "model", profile)
    time.sleep(1)
    print("reading        : " + fmt_text(sampler.sample()))
    return 0


def cmd_watch(args) -> int:
    sampler = make_sampler(args)
    sink = MqttSink(args.mqtt, args.sensor_id, args.scale) if args.mqtt else None
    if args.format == "csv":
        print(",".join(CSV_FIELDS), flush=True)
    n = 0
    try:
        while args.count == 0 or n < args.count:
            time.sleep(args.interval)
            r = sampler.sample()
            n += 1
            if args.format == "json":
                print(json.dumps(asdict(r)), flush=True)
            elif args.format == "csv":
                print(fmt_csv(r), flush=True)
            else:
                print(fmt_text(r), flush=True)
            if sink:
                sink.send(r)
    except KeyboardInterrupt:
        pass
    return 0


def _mean_power(sampler: Sampler, seconds: float, interval: float) -> float:
    sampler.reset()
    vals = []
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        time.sleep(interval)
        vals.append(sampler.sample().watts)
    return sum(vals) / len(vals) if vals else 0.0


def cmd_run(args) -> int:
    cmd = args.cmd[1:] if args.cmd[:1] == ["--"] else args.cmd
    if not cmd:
        sys.exit("pipower run: give a command after --")
    sampler = make_sampler(args)
    interval = args.interval
    baseline = _mean_power(sampler, args.baseline, interval) if args.baseline > 0 \
        else sampler.profile.p_idle

    ru0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    t0 = S.cpu_times()
    sampler.prev = t0
    start = last = time.monotonic()
    energy, peak, untrusted, rc = 0.0, 0.0, False, 0

    for _ in range(args.repeat):
        proc = subprocess.Popen(cmd)
        while True:
            try:
                rc = proc.wait(timeout=interval)
                break
            except subprocess.TimeoutExpired:
                pass
            r = sampler.sample()
            now = time.monotonic()
            energy += r.watts * (now - last)
            last, peak = now, max(peak, r.watts)
            untrusted |= not r.trustworthy
        if rc != 0:
            break

    r = sampler.sample()  # covers the tail since the last sample
    now = time.monotonic()
    energy += r.watts * (now - last)
    peak = max(peak, r.watts)
    untrusted |= not r.trustworthy

    ru1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    t1 = S.cpu_times()
    duration = now - start
    cmd_cpu_s = (ru1.ru_utime + ru1.ru_stime) - (ru0.ru_utime + ru0.ru_stime)
    busy_cpu_s = (t1.busy - t0.busy) / S.clk_tck()
    above_idle = max(0.0, energy - baseline * duration)
    share = min(1.0, cmd_cpu_s / busy_cpu_s) if busy_cpu_s > 0 else 0.0

    result = {
        "command": " ".join(cmd),
        "repeat": args.repeat,
        "exit_code": rc,
        "backend": sampler.backend,
        "duration_s": round(duration, 3),
        "baseline_w": round(baseline, 3),
        "mean_w": round(energy / duration, 3) if duration else 0.0,
        "peak_w": round(peak, 3),
        "energy_j": round(energy, 3),
        "energy_above_idle_j": round(above_idle, 3),
        "command_cpu_s": round(cmd_cpu_s, 3),
        "system_busy_cpu_s": round(busy_cpu_s, 3),
        "energy_attributed_j": round(above_idle * share, 3),
        "energy_per_run_j": round(energy / args.repeat, 3),
        "trustworthy": not untrusted,
    }
    if args.json:
        print(json.dumps(result, indent=2), file=sys.stderr)
    else:
        print("\n".join(f"{k:22}: {v}" for k, v in result.items()), file=sys.stderr)
    return rc


def _burn(until: float) -> None:
    x = 0
    while time.time() < until:
        x += 1


def cmd_calibrate(args) -> int:
    model = S.board_model()
    profile = M.resolve_profile(model)
    pmic = S.pmic_available()
    sampler = Sampler("pmic" if pmic else "model", profile)
    if not pmic and profile.p_max <= 0:
        sampler.profile = M.Profile(model, 1.0, 1.0, "placeholder")  # only V is needed

    print(f"board: {model}\nmeasuring idle for {args.idle:.0f} s ... (keep the Pi otherwise idle)")
    p_idle = _mean_power(sampler, args.idle, 0.5)

    n = mp.cpu_count()
    print(f"loading all {n} cores for {args.seconds:.0f} s ...")
    until = time.time() + args.seconds
    workers = [mp.Process(target=_burn, args=(until,)) for _ in range(n)]
    for w in workers:
        w.start()
    time.sleep(min(3.0, args.seconds / 3))  # let clocks and voltage settle
    sampler.reset()
    volts, watts, flags = [], [], 0
    while time.time() < until - 0.5:
        time.sleep(0.5)
        r = sampler.sample()
        if r.util > 0.9:
            if r.core_v:
                volts.append(r.core_v)
            watts.append(r.watts)
        flags |= r.throttled or 0
    for w in workers:
        w.join()

    if not volts:
        sys.exit("calibration failed: no full-load samples with a core voltage reading")
    cfg = M.load_config()
    cfg.update({"board": model, "v_max": max(volts), "calibrated_at": time.strftime("%Y-%m-%d %H:%M")})
    if pmic:
        cfg["p_idle"] = round(p_idle, 3)
        cfg["p_max"] = round(sum(watts) / len(watts), 3)
    path = M.save_config(cfg)
    print(json.dumps(cfg, indent=2))
    print(f"saved to {path}")
    if S.throttled_now(flags) or flags & 0x4:
        print("⚠ the board throttled during calibration (heat or power supply): "
              "P_max / V_max are lower than the true full-speed values. Add cooling and repeat.")
    if not pmic:
        print("note: P_idle/P_max stay at the published values - this board cannot measure watts itself.")
    return 0


def cmd_compare(args) -> int:
    if not S.pmic_available():
        sys.exit("pipower compare needs PMIC current sensing (Pi 5 / Pi 500 / CM5).")
    profile = M.resolve_profile(S.board_model(), args.p_idle, args.p_max, args.v_max, args.profile)
    if profile.p_max <= 0:
        sys.exit("no model constants for this board: run `pipower calibrate` or pass --profile.")
    print(f"model: {profile.name}  P_idle={profile.p_idle} W  P_max={profile.p_max} W  "
          f"V_max={profile.v_max or 'n/a'}  ({profile.source})")
    if "calibration" not in profile.source:
        print("note: published constants are whole-board at the 5 V input; the PMIC sum excludes USB "
              "devices and conversion losses, so expect the model to read higher. "
              "`pipower calibrate` removes that offset.")
    sampler = Sampler("pmic", profile)
    errs = []
    print(f"{'time':8}  {'PMIC W':>7}  {'model W':>7}  {'error':>7}  {'u':>5}")
    try:
        while args.count == 0 or len(errs) < args.count:
            time.sleep(args.interval)
            r = sampler.sample()
            est = sampler.model_watts(r.util, (r.freq_mhz or 0) * 1e6 or None, r.core_v)
            errs.append((r.watts, est))
            print(f"{time.strftime('%H:%M:%S')}  {r.watts:7.2f}  {est:7.2f}  "
                  f"{(est - r.watts) / r.watts * 100:+6.1f}%  {r.util * 100:4.0f}%", flush=True)
    except KeyboardInterrupt:
        pass
    if errs:
        mae = sum(abs(e - m) for m, e in errs) / len(errs)
        mape = sum(abs(e - m) / m for m, e in errs) / len(errs) * 100
        print(f"\nsamples={len(errs)}  MAE={mae:.3f} W  MAPE={mape:.1f}%")
    return 0


def cmd_profiles(args) -> int:
    print(f"{'key':13} {'P_idle':>7} {'P_max':>7}  {'thr':3}  source")
    for key, p in M.PROFILES.items():
        print(f"{key:13} {p.p_idle:6.1f}W {p.p_max:6.1f}W  {'yes' if p.throttled else '-':3}  {p.source}")
    detected = M.detect_profile_key(S.board_model())
    print(f"\nthis board: {S.board_model()} -> default profile: {detected or 'none'}")
    print("details and references: docs/CONSTANTS.md")
    return 0


# --------------------------------------------------------------------------- entry point

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pipower", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=f"pipower {__version__}")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--backend", choices=["auto", "pmic", "model"], default="auto")
    common.add_argument("--p-idle", type=float, help="override idle power (W)")
    common.add_argument("--p-max", type=float, help="override full-load power (W)")
    common.add_argument("--v-max", type=float, help="override full-load core voltage (V)")
    common.add_argument("--profile", choices=list(M.PROFILES),
                        help="use a named published profile instead of the auto-detected one "
                             "(see `pipower profiles`)")
    common.add_argument("-i", "--interval", type=float, default=1.0, help="seconds per sample")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("info", parents=[common], help="capabilities and one reading").set_defaults(fn=cmd_info)

    w = sub.add_parser("watch", parents=[common], help="continuous readings")
    w.add_argument("--format", choices=["text", "csv", "json"], default="text")
    w.add_argument("-n", "--count", type=int, default=0, help="stop after N samples (0 = forever)")
    w.add_argument("--mqtt", metavar="HOST[:PORT]", help="also publish to an MQTT broker")
    w.add_argument("--sensor-id", default="pi", help="MQTT topic prefix: <id>/measurement")
    w.add_argument("--scale", type=float, default=1.0, help="multiply watts before publishing (0.001 = kW)")
    w.set_defaults(fn=cmd_watch)

    r = sub.add_parser("run", parents=[common], help="energy of a command")
    r.add_argument("--baseline", type=float, default=3.0,
                   help="seconds of idle measurement before the command (0 = use P_idle)")
    r.add_argument("--repeat", type=int, default=1, help="run the command N times back to back")
    r.add_argument("--json", action="store_true", help="report as JSON")
    r.add_argument("cmd", nargs=argparse.REMAINDER)
    r.set_defaults(fn=cmd_run, interval=0.5)

    c = sub.add_parser("calibrate", help="measure V_max (and P_idle/P_max on Pi 5 family)")
    c.add_argument("--seconds", type=float, default=20.0, help="full-load duration")
    c.add_argument("--idle", type=float, default=5.0, help="idle measurement duration")
    c.set_defaults(fn=cmd_calibrate)

    sub.add_parser("profiles", help="published power profiles and sources").set_defaults(fn=cmd_profiles)

    k = sub.add_parser("compare", parents=[common], help="Pi 5 family: model vs PMIC")
    k.add_argument("-n", "--count", type=int, default=0)
    k.set_defaults(fn=cmd_compare)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())

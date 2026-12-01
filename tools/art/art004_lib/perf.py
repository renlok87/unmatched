"""GPU samplers, CSV/trace performance parsers, baseline, perf summary, and PERF-02 evaluation."""
from __future__ import annotations

import datetime as dt
import json
import math
import re
import subprocess
import time
from pathlib import Path

from .config import (
    NO_WINDOW,
    RAW_ROOT,
    REPO,
    THRESHOLD_SET_REGISTERED,
    load_json,
    load_threshold_set,
    rel,
    sha256_file,
    write_json,
)

TRACE_TS = re.compile(r"^(\d{4})\.(\d{2})\.(\d{2})-(\d{2})\.(\d{2})\.(\d{2})")


class Samplers:
    def __init__(self, out: Path):
        self.out = out
        self.gpu_csv = out / "nvidia-smi-gpu.csv"
        self.pmon_txt = out / "nvidia-smi-pmon.txt"
        self.procs: list[subprocess.Popen] = []

    def start(self):
        self.out.mkdir(parents=True, exist_ok=True)
        self._g = self.gpu_csv.open("w", encoding="utf-8", newline="\n")
        self._g.write("timestamp,utilization.gpu,utilization.memory,memory.used,power.draw,clocks.gr,temperature.gpu\n")
        self._g.flush()
        self.procs.append(subprocess.Popen(
            ["nvidia-smi", "--query-gpu=timestamp,utilization.gpu,utilization.memory,memory.used,power.draw,"
             "clocks.gr,temperature.gpu", "--format=csv,noheader,nounits", "-lms", "500"],
            stdout=self._g, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW))
        self._p = self.pmon_txt.open("w", encoding="utf-8", newline="\n")
        self.procs.append(subprocess.Popen(["nvidia-smi", "pmon", "-s", "um", "-d", "1", "-o", "DT"],
                                           stdout=self._p, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW))

    def stop(self):
        for p in self.procs:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(10)
                except subprocess.TimeoutExpired:
                    p.kill()
        self._g.close()
        self._p.close()


def parse_gpu_csv(p: Path) -> list[dict]:
    rows = []
    for ln in p.read_text(encoding="utf-8", errors="replace").splitlines()[1:]:
        f = [x.strip() for x in ln.split(",")]
        if len(f) < 7:
            continue
        try:
            t = dt.datetime.strptime(f[0], "%Y/%m/%d %H:%M:%S.%f")
            rows.append({"t": t, "gpu": float(f[1]), "mem": float(f[2]), "memUsedMiB": float(f[3]),
                         "powerW": float(f[4]), "clockMHz": float(f[5])})
        except ValueError:
            continue
    return rows


def parse_pmon(p: Path) -> list[dict]:
    rows = []
    for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if ln.startswith("#") or not ln.strip():
            continue
        f = ln.split()
        # Date Time gpu pid type sm mem enc dec jpg ofa fb ccpm command
        if len(f) < 13:
            continue
        try:
            t = dt.datetime.strptime(f[0] + " " + f[1], "%Y%m%d %H:%M:%S")
            rows.append({"t": t, "pid": int(f[3]), "sm": None if f[5] == "-" else float(f[5]),
                         "mem": None if f[6] == "-" else float(f[6]),
                         "fbMiB": None if f[11] == "-" else float(f[11]), "name": " ".join(f[13:])})
        except (ValueError, IndexError):
            continue
    return rows


def stats(values: list[float]) -> dict:
    v = sorted(x for x in values if x is not None)
    if not v:
        return {"n": 0}
    pct = lambda q: v[min(len(v) - 1, max(0, math.ceil(q * len(v)) - 1))]  # noqa: E731  nearest rank
    return {"n": len(v), "mean": round(sum(v) / len(v), 2), "p50": pct(0.5), "p95": pct(0.95), "max": v[-1]}


def summarize_csv(path: Path, warmup_frames: int = 150) -> dict:
    """Per-frame stats from a UE CSV profiler capture. GPU busy = sum of the GPU/<pass> columns
    (r.GPUCsvStatsEnabled via -csvGpuStats). GPUTime is the D3D11 BeginWork..EndWork interval of the
    frame, which spans the whole frame period under t.MaxFPS (not GPU busy time)."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    header = lines[0].split(",")
    idx = {name: i for i, name in enumerate(header)}
    gpu_cols = [i for i, name in enumerate(header) if name.startswith("GPU/") and name != "GPU/Unaccounted"]
    unacc = idx.get("GPU/Unaccounted")
    cols = {k: idx.get(k) for k in ("FrameTime", "GameThreadTime", "RenderThreadTime", "RHIThreadTime", "GPUTime")}
    data = {k: [] for k in cols}
    data["GPUBusy"] = []
    data["GPUUnaccounted"] = []
    for ln in lines[1:]:
        f = ln.split(",")
        if len(f) < len(header) - 1 or cols["FrameTime"] is None:
            continue
        try:
            float(f[cols["FrameTime"]])
        except (ValueError, IndexError):
            continue
        for k, i in cols.items():
            try:
                data[k].append(float(f[i]) if i is not None and f[i] != "" else None)
            except (ValueError, IndexError):
                data[k].append(None)
        busy = 0.0
        for i in gpu_cols:
            try:
                busy += float(f[i]) if i < len(f) and f[i] != "" else 0.0
            except ValueError:
                pass
        data["GPUBusy"].append(busy)
        try:
            data["GPUUnaccounted"].append(float(f[unacc]) if unacc is not None and f[unacc] != "" else None)
        except (ValueError, IndexError):
            data["GPUUnaccounted"].append(None)
    n = len(data["FrameTime"])
    sl = slice(min(warmup_frames, n), n)
    meta = {}
    if lines and lines[-1].startswith("["):
        m = lines[-1].split(",")
        meta = {m[i].strip("[]"): m[i + 1] for i in range(0, len(m) - 1, 2)}
    out = {"file": path.name, "framesTotal": n, "warmupFramesSkipped": min(warmup_frames, n),
           "gpuPassColumns": len(gpu_cols),
           "metadata": {k: meta.get(k) for k in ("config", "buildversion", "targetframerate", "vsyncenabled", "commandline")
                        if k in meta}}
    for k, v in data.items():
        out[k] = stats([x for x in v[sl] if x is not None])
    ft = [x for x in data["FrameTime"][sl] if x is not None]
    out["effectiveFps"] = round(1000.0 * len(ft) / sum(ft), 2) if ft else None
    out["hitchesOver50ms"] = sum(1 for x in ft if x > 50)
    return out


def write_csv_summary(run_dir: Path, status: str | None = None) -> dict | None:
    csv_dir = RAW_ROOT / run_dir.name / "client-csv"
    if not csv_dir.is_dir():
        csv_dir = run_dir / "client-csv"
    if not csv_dir.is_dir():
        return None
    doc = {"schema": "unmatched.art004-perf-csv/1", "status": status or "измерено",
           "method": "UE CSV profiler (-csvCaptureFrames, -csvGpuStats); first 150 frames skipped as warm-up",
           "gpuBusyDefinition": "sum of the named GPU/<pass> times per frame (D3D11 timestamp queries), GPU/Unaccounted "
                                "excluded; means are inflated by rare long passes when other processes preempt the GPU, "
                                "p50 is the typical per-frame GPU cost",
           "gpuUnaccountedDefinition": "GPU/Unaccounted = BeginWork..EndWork time not covered by named passes (idle gaps "
                                       "and other processes' work on the shared GPU)",
           "gpuTimeCaveat": "GPUTime (and PERF gpuMs in the trace) is the D3D11 BeginWork..EndWork interval, which spans the "
                            "whole frame period under t.MaxFPS; use GPUBusy for the per-client GPU load",
           "rawOutsideGit": [], "clients": {}}
    for f in sorted(csv_dir.glob("*.csv")):
        role = f.name.split("-", 1)[0]
        doc["clients"][role] = summarize_csv(f)
        doc["rawOutsideGit"].append({"path": rel(f), "bytes": f.stat().st_size, "sha256": sha256_file(f)})
    write_json(run_dir / "perf-csv.json", doc)
    return doc


def cmd_baseline(a) -> int:
    out = Path(a.out).resolve()
    s = Samplers(out)
    start = dt.datetime.now()
    s.start()
    time.sleep(a.seconds)
    s.stop()
    gpu = parse_gpu_csv(s.gpu_csv)
    pmon = parse_pmon(s.pmon_txt)
    by_name: dict[str, list[float]] = {}
    for r in pmon:
        if r["sm"] is not None:
            by_name.setdefault(f"{r['name']}#{r['pid']}", []).append(r["sm"])
    doc = {"schema": "unmatched.art004-gpu-baseline/1", "startedLocal": start.astimezone().isoformat(timespec="seconds"),
           "seconds": a.seconds, "note": "no packaged client running; other GPU users listed per process",
           "gpuUtilizationPct": stats([r["gpu"] for r in gpu]), "memUsedMiB": stats([r["memUsedMiB"] for r in gpu]),
           "powerW": stats([r["powerW"] for r in gpu]),
           "perProcessSmPct": {k: stats(v) for k, v in sorted(by_name.items())}}
    write_json(out / "gpu-baseline.json", doc)
    print(json.dumps({"gpu": doc["gpuUtilizationPct"], "top": sorted(
        ((k, v.get("mean", 0)) for k, v in doc["perProcessSmPct"].items()), key=lambda kv: -kv[1])[:5]},
        ensure_ascii=False))
    return 0


def trace_time(line: str):
    m = TRACE_TS.match(line)
    return dt.datetime(*map(int, m.groups()), tzinfo=dt.timezone.utc) if m else None


def parse_perf(trace: Path) -> dict:
    text = trace.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    out = {"config": None, "windows": [], "summary": {}}
    num = r"(-?\d+(?:\.\d+)?)"
    for ln in text:
        if "PERF config" in ln:
            out["config"] = dict(re.findall(r"(\w+)=([^\s]+)", ln.split("PERF config", 1)[1]))
        elif "PERF window" in ln or "PERF summary" in ln:
            body = ln.split("PERF ", 1)[1]
            d = {}
            for key, grp in (("frameMs", "frameMs"), ("gpuMs", "gpuMs"), ("gameMs", "gameMs"), ("renderMs", "renderMs")):
                m = re.search(grp + r" ((?:\w+=" + num + r"\s*)+)", body)
                if m:
                    d[key] = {k: float(v) for k, v in re.findall(r"(\w+)=" + num, m.group(1))}
            for k in ("frames", "fps", "hitches50"):
                m = re.search(r"\b" + k + "=" + num, body)
                if m:
                    d[k] = float(m.group(1))
            if body.startswith("window"):
                m = re.search(r"t=" + num + "-" + num, body)
                d["t"] = [float(m.group(1)), float(m.group(2))] if m else None
                out["windows"].append(d)
            else:
                scope = re.search(r"scope=(\w+)", body).group(1)
                out["summary"][scope] = d
    return out


def parse_timing(trace: Path) -> dict:
    lines = trace.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    t0 = next((trace_time(x) for x in lines if "S08 trace open" in x), None)

    def first(pat):
        for x in lines:
            if re.search(pat, x):
                t = trace_time(x)
                return (t - t0).total_seconds() if (t and t0) else None
        return None
    settled = next((x for x in lines if "CAMERA settled" in x), None)
    d = {"traceOpenUtc": t0.isoformat() if t0 else None,
         "startGameS": first(r"startGame -> "), "board5x6S": first(r"BOARD 5x6"),
         "selectionS": first(r"ARTPREVIEW selection ownHero=1"), "focusRequestedS": first(r"camera focus requested"),
         "cameraSettledS": first(r"CAMERA settled"), "shotS": first(r"SHOT requested"),
         "traceCloseS": first(r"S08 trace close"),
         "cameraSettledElapsed": float(re.search(r"elapsed=([\d.]+)", settled).group(1)) if settled else None}
    shot_cam = next((x for x in lines if "SHOT camera " in x), None)
    if shot_cam:
        d["shotCamera"] = dict(re.findall(r"(\w+)=([^\s]+)", shot_cam.split("SHOT camera", 1)[1]))
    heads = [x for x in lines if "SHOT head fighter=" in x]
    d["shotHeads"] = [dict(re.findall(r"(\w+)=(\([^)]*\)|[^\s]+)", x.split("SHOT head", 1)[1])) for x in heads]
    return d


def perf02_evaluate(summary: dict, threshold_set: dict, registered: dict | None = None) -> dict:
    """PERF-02 per client of a perf-summary.json (trace PERF summary scope=started is the source; the CSV
    FrameTime p95 is a control) against the registered limit and the revised cap-relative limit."""
    reg = registered or threshold_set
    reg_limit = next(s for s in reg["perf"]["setups"] if s["id"] == "PERF-02")["threshold"]["p95FrameTimeMsEach"]
    tol = float(((threshold_set.get("params") or {}).get("perf02") or {}).get("toleranceMs", 0.0))
    clients = []
    for run in summary["runs"]:
        perf = load_json(REPO / run["run"] / "perf.json")
        for role, c in run["clients"].items():
            cap = float(((perf["clients"].get(role) or {}).get("config") or {}).get("tMaxFPS") or 0.0)
            period = 1000.0 / cap if cap else None
            trace_p95 = c["traceStarted"]["frameMsP95"]
            csv_p95 = (c.get("csv") or {}).get("frameTimeP95")
            clients.append({"run": run["run"], "role": role, "tMaxFPS": cap, "periodMs": round(period, 4) if period else None,
                            "traceP95Ms": trace_p95, "csvP95Ms": csv_p95})
    out = {"thresholdSet": threshold_set.get("id"), "source": "trace PERF summary scope=started frameMs p95",
           "control": "CSV FrameTime p95 (first 1200 frames incl. pre-Started; only recorded)", "clients": clients}
    for c in clients:
        per = c["periodMs"]
        c["limits"] = {"registered": float(reg_limit), "t11_33p4": 33.4,
                       "t11_periodPlus1pct": round(per * 1.01, 4) if per else None,
                       "revisedPeriodPlusTol": round(per + tol, 4) if (per and tol) else None}
        c["pass"] = {k: {"trace": (c["traceP95Ms"] <= v) if (v is not None and c["traceP95Ms"] is not None) else None,
                         "csv": (c["csvP95Ms"] <= v) if (v is not None and c["csvP95Ms"] is not None) else None}
                     for k, v in c["limits"].items()}
    agg = {}
    for k in ("registered", "t11_33p4", "t11_periodPlus1pct", "revisedPeriodPlusTol"):
        agg[k] = {src: sum(1 for c in clients if c["pass"][k][src]) for src in ("trace", "csv")}
        agg[k]["n"] = len(clients)
    tr = [c["traceP95Ms"] for c in clients if c["traceP95Ms"] is not None]
    cs = [c["csvP95Ms"] for c in clients if c["csvP95Ms"] is not None]
    out["passCounts"] = agg
    out["ranges"] = {"traceP95Ms": [min(tr), max(tr)] if tr else None,
                     "csvP95Ms": [round(min(cs), 3), round(max(cs), 3)] if cs else None,
                     "periodMs": sorted({c["periodMs"] for c in clients})}
    out["toleranceMs"] = tol
    out["revisedPass"] = bool(clients) and all(c["pass"]["revisedPeriodPlusTol"]["trace"] for c in clients)
    return out


def cmd_perf02(a) -> int:
    rev = load_threshold_set(a.threshold_set, Path(a.thresholds) if a.thresholds else None)
    reg = load_threshold_set(THRESHOLD_SET_REGISTERED, Path(a.thresholds) if a.thresholds else None)
    doc = perf02_evaluate(load_json(Path(a.summary)), rev, reg)
    if a.out:
        write_json(Path(a.out).resolve(), doc)
    print(json.dumps({k: doc[k] for k in ("thresholdSet", "passCounts", "ranges", "toleranceMs", "revisedPass")},
                     ensure_ascii=False, indent=1))
    return 0


def cmd_csvsummary(a) -> int:
    for d in a.run_dirs:
        rd = Path(d).resolve()
        doc = write_csv_summary(rd)
        if doc is None:
            print(rd.name, "no client-csv")
            continue
        man = rd / "manifest.json"
        if man.is_file():
            m = load_json(man)
            p = rd / "perf-csv.json"
            m["files"] = [e for e in m["files"] if e["name"] != "perf-csv.json"]
            m["files"].append({"name": "perf-csv.json", "bytes": p.stat().st_size, "sha256": sha256_file(p)})
            write_json(man, m)
        for role, c in doc["clients"].items():
            print(rd.name, role, "fps", c["effectiveFps"], "frame p95", c["FrameTime"].get("p95"),
                  "gpuBusy mean", c["GPUBusy"].get("mean"), "p95", c["GPUBusy"].get("p95"))
    return 0


def cmd_perfsummary(a) -> int:
    """Aggregate perf.json / perf-csv.json / timing.json of several run dirs into one table."""
    base = load_json(Path(a.baseline)) if a.baseline else None
    rows = []
    for d in a.run_dirs:
        rd = Path(d).resolve()
        perf = load_json(rd / "perf.json")
        pcsv = load_json(rd / "perf-csv.json") if (rd / "perf-csv.json").is_file() else {}
        timing = load_json(rd / "timing.json")
        status = load_json(rd / "art-preview-status.json")
        row = {"run": rel(rd), "variant": status.get("medusaVariant"), "explicit": status.get("medusaVariantExplicit"),
               "zoom": status.get("hostFocusZoom"), "gpuTotalUtilPct": perf["gpuTotal"]["utilizationPct"],
               "gpuTotalPowerW": perf["gpuTotal"]["powerW"], "gpuMemUsedMiB": perf["gpuTotal"]["memUsedMiB"],
               "startGameS": (timing.get("host") or {}).get("startGameS"),
               "cameraSettledS": (timing.get("host") or {}).get("cameraSettledElapsed"),
               "clients": {}}
        for role in ("host", "joiner"):
            tr = ((perf["clients"].get(role) or {}).get("summary") or {}).get("started") or {}
            cs = (pcsv.get("clients") or {}).get(role) or {}
            row["clients"][role] = {
                "traceStarted": {"fps": tr.get("fps"), "frameMsP95": (tr.get("frameMs") or {}).get("p95"),
                                 "frameMsMax": (tr.get("frameMs") or {}).get("max"), "hitches50": tr.get("hitches50"),
                                 "gameMsAvg": (tr.get("gameMs") or {}).get("avg"),
                                 "renderMsAvg": (tr.get("renderMs") or {}).get("avg"),
                                 "gpuFrameIntervalMsAvg": (tr.get("gpuMs") or {}).get("avg")},
                "csv": {"effectiveFps": cs.get("effectiveFps"), "frameTimeP95": (cs.get("FrameTime") or {}).get("p95"),
                        "gpuBusyMsP50": (cs.get("GPUBusy") or {}).get("p50"),
                        "gpuBusyMsP95": (cs.get("GPUBusy") or {}).get("p95"),
                        "gpuBusyMsMean": (cs.get("GPUBusy") or {}).get("mean")} if cs else None}
        rows.append(row)
    allc = [c for r in rows for c in r["clients"].values()]
    agg = {
        "fpsMin": min(c["traceStarted"]["fps"] for c in allc if c["traceStarted"]["fps"] is not None),
        "fpsMax": max(c["traceStarted"]["fps"] for c in allc if c["traceStarted"]["fps"] is not None),
        "frameMsP95Max": max(c["traceStarted"]["frameMsP95"] for c in allc if c["traceStarted"]["frameMsP95"] is not None),
        "gpuBusyMsP50Range": [min(c["csv"]["gpuBusyMsP50"] for c in allc if c["csv"]),
                              max(c["csv"]["gpuBusyMsP50"] for c in allc if c["csv"])] if any(c["csv"] for c in allc) else None,
        "gpuTotalUtilMeanRange": [min(r["gpuTotalUtilPct"].get("mean", 0) for r in rows),
                                  max(r["gpuTotalUtilPct"].get("mean", 0) for r in rows)],
        "gpuTotalUtilP95Max": max(r["gpuTotalUtilPct"].get("p95", 0) for r in rows),
        "baselineGpuUtil": base["gpuUtilizationPct"] if base else None,
        "baselinePowerW": base["powerW"] if base else None}
    doc = {"schema": "unmatched.art004-perf-summary/1", "status": "измерено",
           "scope": "текущий ПК разработки (RTX 4090, i9-13900F), Development packaged, два offscreen-клиента по 30 FPS "
                    "(-ClientFps 30 -> t.MaxFPS 30); не целевой ПК D-07; ACC-022 и perf-gate GD-058 не заявляются",
           "thresholdsRef": "thresholds.json perf.PERF-02 (p95FrameTimeMsEach <= 33.3; GPU utilization only recorded)",
           "aggregate": agg, "runs": rows}
    write_json(Path(a.out).resolve(), doc)
    print(json.dumps(agg, ensure_ascii=False, indent=1))
    return 0

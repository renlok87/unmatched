"""Recapture previous tabletop ArtView passes with a temporary scaled registry."""

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from apply_preview_scale import CELL_FRACTION, CELL_RADII_UU, TABLETOP_STAGE, engine_scale, indexed_rows, positive_number


REPO = Path(__file__).resolve().parents[3]
EVIDENCE = Path("docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27")
REGISTRY = Path("unreal/Unmatched/Config/Heroes/S08HeroesV2.json")
PROJECT = Path("unreal/Unmatched/Unmatched.uproject")
LIVE_TUNE = "tools/art/render/live_tune.py"
DEVEXEC = "tools/dev/devexec.py"
BATCHES = ("pilot", *(f"batch-{number:02}" for number in range(2, 9)))
MAPS = ("marmoreal", "sarpedon")
K2_VIEW = re.compile(r"ARTVIEW view=K2x2\.5 hero=(\S+)")
ART_MODEL = re.compile(
    r"ARTPREVIEW heroesV2 fighter=(\S+) mesh=/Game/PipelineCandidates/"
    r"([^/]+)/TabletopMetal/Meshes/\S+ .*? scale=([\d.]+) "
    r".*? hero=([01]) look=(P[12]) "
)


def json_read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def json_write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def run(args, cwd, **kwargs):
    return subprocess.run(args, cwd=cwd, check=True, **kwargs)


def check_worktree(worktree):
    def git_path(argument):
        return Path(run(
            ["git", "rev-parse", "--path-format=absolute", argument],
            worktree, capture_output=True, text=True,
        ).stdout.strip()).resolve()

    if (worktree != REPO or git_path("--show-toplevel") != worktree
            or git_path("--git-dir") == git_path("--git-common-dir")):
        raise ValueError("Use this script from its own linked worktree checkout")


def evidence_file(root, relative):
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"Invalid prior evidence path: {relative}")
    return path


def published_registry(worktree, baseline):
    root = worktree / EVIDENCE / "scale-80"
    rows = indexed_rows(baseline["fighters"])
    published = indexed_rows(json_read(root / "scaled-preview-rows.json"))
    proof = json_read(root / "scale-proof.json")
    checked = proof["fighters"]
    limit = CELL_FRACTION * min(CELL_RADII_UU.values())
    if (baseline.get("schemaVersion") != 1 or proof["maxFootprintRadiusUU"] != limit
            or set(checked) != {row["key"] for row in published.values()}):
        raise ValueError("The published preview rows and footprint proof must have matching keys")
    for lookup, row in published.items():
        key = row["key"]
        measured = checked[key]
        previous = rows.get(lookup)
        identity = ("key", "fighterName", "isHero")
        if previous and any(previous[field] != row[field] for field in identity):
            raise ValueError(f"Published row changes the identity of {key}")
        scale = engine_scale(row["budgetUU"], row["figureTopUU"])
        body = positive_number(measured["bodyRadiusUU"], f"{key}.bodyRadiusUU")
        pedestal = positive_number(measured["pedestalRadiusUU"], f"{key}.pedestalRadiusUU")
        animated = positive_number(measured.get("animatedBodyRadiusUU", body), f"{key}.animatedBodyRadiusUU")
        source_radius = max(body, pedestal, animated)
        radius = source_radius * scale
        if (row["stage"] != TABLETOP_STAGE or row["fighterName"] != measured["fighterName"]
                or scale != measured["engineScale"] or scale > measured.get("maxReviewedEngineScale", 2.0)
                or radius != measured["footprintRadiusUU"] or radius > limit):
            raise ValueError(f"Published row disagrees with its footprint proof for {key}")
        rows[lookup] = row
    indexed_rows(list(rows.values()))
    return {**baseline, "fighters": list(rows.values())}


def make_plan(worktree, registry, batches, maps):
    if registry.get("schemaVersion") != 1:
        raise ValueError("The scaled registry must use schemaVersion 1")
    keys = {row["key"]: row for row in registry["fighters"]}
    if len(keys) != len(registry["fighters"]):
        raise ValueError("Duplicate keys in the scaled registry")
    root = worktree / EVIDENCE
    desired = {(batch, board) for batch in batches for board in maps}
    plans = {}
    for previous in json_read(root / "artview-runs.json")["runs"]:
        pair = previous["batch"], previous["map"].lower()
        if previous["result"] != "pass" or pair not in desired:
            continue
        if pair in plans:
            raise ValueError(f"Duplicate previous pass for {pair}")
        fixture = evidence_file(root, previous["fixtures"])
        prior_trace = evidence_file(root, previous["trace"])
        trace = prior_trace.read_text(encoding="utf-8-sig")
        ids = K2_VIEW.findall(trace)
        models = {match[0]: match[1:] for match in ART_MODEL.findall(trace)}
        data = json_read(fixture)
        state = json.loads(data["raw"]["data"]["gameState"]["state"])
        fighters = {fighter["id"]: fighter for fighter in state["fighters"]}
        if len(ids) != len(previous["fighters"]) or set(ids) != set(fighters) or len(ids) != len(fighters):
            raise ValueError(f"Prior K2 sequence disagrees with fixture {fixture.name}")

        targets = []
        for fighter_id, capture in zip(ids, previous["fighters"]):
            fighter = fighters[fighter_id]
            x, y = fighter["position"]["x"], fighter["position"]["y"]
            space = state["boardState"]["cells"][y][x]["spaceId"]
            key, old_scale, role, look = models[fighter_id]
            row = keys.get(key)
            if (space != capture["spaceId"] or not row or row["stage"] != "TabletopMetal"
                    or row["fighterName"] != fighter["name"] or row["isHero"] != (role == "1")):
                raise ValueError(f"{fixture.name}: fixture, prior evidence and scaled row disagree for {fighter_id}/{key}")
            budget, top = float(row["budgetUU"]), float(row["figureTopUU"])
            if not all(math.isfinite(value) and value > 0 for value in (budget, top)):
                raise ValueError(f"Nonpositive or invalid scale input for {key}")
            targets.append({
                "id": fighter_id, "key": key, "figureId": capture["figure_id"], "spaceId": space,
                "role": role, "look": look, "previousScale": float(old_scale),
                "expectedScale": engine_scale(budget, top),
                "file": evidence_file(root, capture["k2"]).name,
            })
        k1 = evidence_file(root, previous["k1"]).name
        filenames = [k1, *(target["file"] for target in targets)]
        if len(set(filenames)) != len(filenames) or any(not name.endswith(".png") for name in filenames):
            raise ValueError(f"Invalid prior screenshot names in {fixture.name}")
        plans[pair] = {
            "batch": pair[0], "map": pair[1], "profile": previous["profile"], "fixture": fixture.as_posix(),
            "fixtureSha256": sha256(fixture.read_bytes()), "priorTrace": previous["trace"],
            "K1": k1, "targets": targets,
        }
    if desired != plans.keys():
        raise ValueError(f"Missing previous passes for {sorted(desired - plans.keys())}")
    return [plans[batch, board] for batch in batches for board in maps]


def editor_processes(worktree):
    command = (
        "Get-CimInstance Win32_Process -Filter \"Name = 'UnrealEditor.exe' OR Name = 'UnrealEditor-Cmd.exe'\" | "
        "Select-Object ProcessId,ParentProcessId,ExecutablePath,CommandLine,CreationDate | "
        "ConvertTo-Json -AsArray -Compress"
    )
    output = run(["pwsh", "-NoProfile", "-NonInteractive", "-Command", command], worktree,
                 capture_output=True, text=True, encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW).stdout
    return json.loads(output) if output.strip() else []


def process_command(process):
    return (process.get("CommandLine") or "").replace("\\", "/").casefold()


def owned_process(worktree, session, board, dev_dir, client_dir):
    for process in editor_processes(worktree):
        if process["ProcessId"] != session["pid"]:
            continue
        command = process_command(process)
        markers = [(worktree / PROJECT).as_posix(), f"-ArtView={board}",
                   f"-DevExec={dev_dir.as_posix()}", f"-ArtLiveTune={client_dir.as_posix()}"]
        if not all(marker.casefold() in command for marker in markers):
            raise ValueError(f"Session PID {session['pid']} does not own this capture")
        return process
    return None


def png_info(path):
    raw = path.read_bytes()
    if raw[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR" or struct.unpack(">II", raw[16:24]) != (1920, 1080):
        raise ValueError(f"{path.name} must contain a 1920x1080 PNG")
    return {"sha256": sha256(raw), "bytes": len(raw)}


def capture(worktree, output, plan):
    batch, board = plan["batch"], plan["map"]
    if sha256(Path(plan["fixture"]).read_bytes()) != plan["fixtureSha256"]:
        raise ValueError(f"The original fixture changed after preflight for {batch}/{board}")
    shots = output / batch / board
    shots.mkdir(parents=True)
    protocol = output / "_sessions" / batch / board
    client, dev = protocol / "client", protocol / "devexec"
    dev.mkdir(parents=True)
    pointer = protocol / "session.json"
    env = dict(os.environ, DEVEXEC_DIR=dev.as_posix(), UE_SKIP_UBT_SDK_SETUP="1")
    driver = [sys.executable, LIVE_TUNE, "--root", protocol.as_posix()]
    receipt = {**plan, "status": "failed"}
    owner = None
    try:
        run([
            *driver, "start", "--map", board, "--art-view", "--fixture", plan["fixture"],
            "--session", client.as_posix(), "--warmup", "8", "--timeout", "105", "--lock-timeout", "180",
            f"--extra=-DevExec={dev.as_posix()}", "--extra=-NoLiveCoding",
        ], worktree, env=env)
        session = json_read(pointer)
        owner = owned_process(worktree, session, board, dev, client)
        if not owner:
            raise ValueError("Expected ArtView process disappeared")
        receipt["pid"] = session["pid"]
        ready = json_read(client / "ready.json")
        if (ready.get("renderReference") is not True or ready["board"]["profile"] != plan["profile"]
                or ready["board"]["fighters"] != len(plan["targets"]) or not ready["board"]["mapImage"]
                or ready["cooked"] or ready["pid"] != session["pid"]):
            raise ValueError("ArtView ready receipt disagrees with the render reference or fixture")
        if not (dev / "ready.json").is_file():
            raise ValueError("DevExec did not attach")
        json_write(dev / "session.json", {"pid": session["pid"]})
        commands = ["key One", "wait 1.5", f"shot {(shots / plan['K1']).as_posix()}"]
        for target in plan["targets"]:
            commands.extend(("key Tab", "wait 0.8", "key Four", "wait 1.5",
                             f"shot {(shots / target['file']).as_posix()}"))
        run([sys.executable, DEVEXEC, "run", "--timeout", "46", *commands], worktree, env=env)
        trace = (client / "session.trace.log").read_text(encoding="utf-8-sig", errors="replace")
        ids = K2_VIEW.findall(trace)
        receipt["capturedTargetIds"] = ids
        if ids != [target["id"] for target in plan["targets"]] or "ARTVIEW view=K1 " not in trace:
            raise ValueError(f"Unexpected camera sequence: {ids}")
        if not re.search(r"BOARD topology .* radius=42\.0uu", trace) or "RENDER preset applied=High" not in trace:
            raise ValueError("Trace lacks the topology radius or High render preset")
        observed = {match[0]: match[1:] for match in ART_MODEL.findall(trace)}
        for target in plan["targets"]:
            key, scale, role, look = observed.get(target["id"], (None, "0", None, None))
            if ((key, role, look) != (target["key"], target["role"], target["look"])
                    or abs(float(scale) - target["expectedScale"]) > 0.00006):
                raise ValueError(f"Unexpected tabletop mesh, team or scale for {target['id']}: {observed.get(target['id'])}")
            target["observedScale"] = float(scale)
        receipt["screenshots"] = {
            filename: png_info(shots / filename) for filename in
            [plan["K1"], *(target["file"] for target in plan["targets"])]
        }
        receipt["status"] = "captured"
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as error:
        receipt["error"] = str(error)
        raise
    finally:
        try:
            stopped = False
            if pointer.is_file():
                session = json_read(pointer)
                current = owned_process(worktree, session, board, dev, client)
                if current and owner and current != owner:
                    raise ValueError("Preview PID identity changed during capture")
                if current:
                    stop = run([*driver, "stop", "--timeout", "15"], worktree, env=env,
                               capture_output=True, text=True, encoding="utf-8")
                    receipt["shutdown"] = json.loads(stop.stdout)
                    stopped = receipt["shutdown"].get("quit") is True and not receipt["shutdown"].get("killed")
                    if not stopped:
                        raise ValueError("ArtView did not shut down gracefully")
            if receipt["status"] == "captured" and not stopped:
                raise ValueError("ArtView exited without a graceful shutdown receipt")
        except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as error:
            receipt["status"] = "failed"
            receipt["shutdownError"] = str(error)
            raise
        finally:
            if (client / "ready.json").is_file():
                shutil.copyfile(client / "ready.json", shots / "ready.json")
            if (client / "session.trace.log").is_file():
                lines = (client / "session.trace.log").read_text(encoding="utf-8-sig", errors="replace").splitlines()
                selected = ("BOARD topology", "RENDER ", "ARTVIEW ", "ARTPREVIEW heroesV2 ", "ARTPREVIEW team ring ")
                (shots / "trace.txt").write_text(
                    "".join(f"{line}\n" for line in lines if any(marker in line for marker in selected)),
                    encoding="utf-8",
                )
            json_write(shots / "capture.json", receipt)
    return receipt


def atomic_replace(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        temporary.write_bytes(data)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def replay(worktree, output, plans, baseline, overlay):
    import msvcrt

    registry = worktree / REGISTRY
    baseline_sha, overlay_sha = sha256(baseline), sha256(overlay)
    root_key = sha256(worktree.as_posix().casefold().encode("utf-8"))[:16]
    lock_path = Path(tempfile.gettempdir()) / f"tabletop-scale-{root_key}.lock"
    with lock_path.open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        if sha256(registry.read_bytes()) != baseline_sha:
            raise ValueError("The worktree registry changed after preflight")
        project = (worktree / PROJECT).as_posix().casefold()
        if any(project in process_command(process) for process in editor_processes(worktree)):
            raise ValueError("Close this worktree's active editor before ArtView replay")
        output.mkdir(parents=True, exist_ok=False)
        (output / "registry-baseline.json").write_bytes(baseline)
        (output / "registry-scaled.json").write_bytes(overlay)
        summary = {"status": "failed", "baselineSha256": baseline_sha, "scaledSha256": overlay_sha, "runs": []}
        try:
            atomic_replace(registry, overlay)
            for plan in plans:
                if sha256(registry.read_bytes()) != overlay_sha:
                    raise ValueError("The temporary registry changed during capture")
                summary["runs"].append(capture(worktree, output, plan))
            summary["status"] = "captured"
        except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as error:
            summary["error"] = str(error)
            raise
        finally:
            try:
                current = sha256(registry.read_bytes())
                if current == overlay_sha:
                    atomic_replace(registry, baseline)
                summary["restoredSha256"] = sha256(registry.read_bytes())
                if summary["restoredSha256"] != baseline_sha:
                    summary["status"] = "failed"
                    raise ValueError(f"Registry changed externally. Original saved in {output / 'registry-baseline.json'}")
            finally:
                json_write(output / "recapture.json", summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--baseline-sha", required=True, help="SHA-256 of the unchanged worktree registry")
    registry_source = parser.add_mutually_exclusive_group(required=True)
    registry_source.add_argument("--registry", type=Path, help="Complete, separately staged scaled registry")
    registry_source.add_argument("--published", action="store_true", help="Use the verified rows in the series evidence")
    parser.add_argument("--batch", action="append", help="Repeat to select batches. Default: all verified batches")
    parser.add_argument("--map", action="append", choices=MAPS, help="Repeat to select maps. Default: both")
    parser.add_argument("--output", type=Path, required=True, help="New directory for recapture evidence")
    parser.add_argument("--dry-run", action="store_true", help="Print resolved fixtures and camera targets using read-only checks")
    args = parser.parse_args()
    try:
        worktree, output = args.worktree.resolve(), args.output.resolve()
        check_worktree(worktree)
        registry = worktree / REGISTRY
        if output.exists():
            raise ValueError("Supply a new output directory")
        baseline = registry.read_bytes()
        if sha256(baseline) != args.baseline_sha.lower():
            raise ValueError("Worktree registry SHA-256 does not match the supplied baseline")
        if args.published:
            scaled = published_registry(worktree, json.loads(baseline.decode("utf-8-sig")))
            overlay = (json.dumps(scaled, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
            runs = json_read(worktree / EVIDENCE / "artview-runs.json")["runs"]
            defaults = dict.fromkeys(run["batch"] for run in runs if run["result"] == "pass")
        else:
            source = args.registry.resolve()
            if registry.samefile(source):
                raise ValueError("Supply a separate scaled registry")
            overlay = source.read_bytes()
            scaled = json.loads(overlay.decode("utf-8-sig"))
            defaults = BATCHES
        batches = list(dict.fromkeys(args.batch or defaults))
        maps = list(dict.fromkeys(args.map or MAPS))
        plans = make_plan(worktree, scaled, batches, maps)
        if args.dry_run:
            print(json.dumps({"dryRun": True, "output": output.as_posix(), "runs": plans},
                             indent=2, ensure_ascii=False))
        else:
            replay(worktree, output, plans, baseline, overlay)
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()

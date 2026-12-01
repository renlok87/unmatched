"""Prepare anonymous copies of complete tabletop video pairs."""

import argparse
import hashlib
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

_COMMON_TOOLS_DIR = Path(__file__).resolve().parents[1]
if str(_COMMON_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_COMMON_TOOLS_DIR))
from _common.io import sha256_file as _common_sha256_file, load_json as _common_load_json, write_json_atomic as _common_write_json_atomic  # noqa: E402


REPO = Path(__file__).resolve().parents[2]
PLAN = REPO / "docs/art-pipeline/animation-refs/tabletop-metal/video-plan.json"
PACKET_SCHEMA = "unmatched.tabletop-motion-review-packet/1"
PACKET_PAYLOAD = ("X.mp4", "Y.mp4", "figure.png", "profile.png", "X-frames.jpg", "Y-frames.jpg", "brief.md")
BRIEF = """## Задание для рецензентов

Откройте оба MP4 и просмотрите движение целиком. В файле figure.png показана
исходная фигурка, в profile.png вид сбоку. На листах кадров показаны начало,
30%, 60% и конец ролика. Укажите собственные таймкоды ключевых поз, если акцент
между этими кадрами.

Первый рецензент выбирает X, Y или retake. Сверьте узнаваемость фигурки,
характер движения, читаемость силуэта и реквизита, контакт с подставкой
и возможность поставить те же позы на риге. Укажите момент акцента,
замечания с таймкодами и опорные точки для аниматора.

Второй рецензент сначала независимо проверяет оба ролика по тем же критериям.
Затем проверяет выбор первого рецензента и указывает, какие кадры его
подтверждают или опровергают. Основания для отклонения варианта включают
подмену анатомии или реквизита, потерю хвата или опоры, скрытую решающую
позу и движение камеры. Если оба варианта отклонены, выберите retake.
"""
ACTION = {
    "Idle": "Один цикл покоя с коротким акцентом и возвратом в исходную стойку.",
    "LungeAttack": "Один читаемый акцент атаки с подготовкой и возвратом в исходную стойку.",
    "HitReact": "Одна краткая реакция на попадание и восстановление исходной стойки.",
    "DeathSettle": "Отчётливое снижение корпуса и устойчивая конечная поза.",
}


def read_json(path):
    return _common_load_json(path)


def sha256(path):
    return _common_sha256_file(path)


def json_digest(data):
    canonical = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def packet_manifest_entry(clip_id, mapping, folder):
    payload = PACKET_PAYLOAD
    if (folder / "end.png").is_file():
        payload += ("end.png",)
    entry = {
        "clipId": clip_id,
        "variantMapSha256": json_digest(mapping),
        "payloadSha256": {name: sha256(folder / name) for name in payload},
    }
    return {"packetId": json_digest(entry), **entry}


def checked_file(path, expected):
    if sha256(path) != expected:
        raise ValueError(f"Checksum mismatch: {path}")
    return path


def copy_media(source, destination):
    subprocess.run(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(source),
            "-map", "0:v:0", "-map", "0:a?", "-map_metadata", "-1", "-map_chapters", "-1",
            "-c", "copy", "-metadata:s:v:0", "handler_name=VideoHandler",
            "-metadata:s:a:0", "handler_name=SoundHandler", str(destination),
        ],
        check=True,
    )


def write_json(path, data):
    _common_write_json_atomic(path, data, indent=2, ensure_ascii=False)


def verified_pairs(plan, selected):
    known = set()
    for figure in plan["figures"]:
        superseded_by = figure.get("input", {}).get("supersededForProductionBy")
        if isinstance(superseded_by, str) and superseded_by.strip():
            reason = (f"{figure['key']} is superseded for production by {superseded_by.strip()}; "
                      "excluded from blind comparison")
            if selected.intersection(clip["id"] for clip in figure["clips"]):
                raise ValueError(reason)
            if not selected:
                print(reason, file=sys.stderr)
            continue
        for clip in figure["clips"]:
            key = clip["id"]
            known.add(key)
            if selected and key not in selected:
                continue
            paths = [REPO / variant["meta"] for variant in clip["variants"]]
            receipts = [read_json(path) for path in paths if path.is_file()]
            finished = [run for run in receipts if run.get("status") == "verified" and run.get("visualCheck")]
            if {run["variant"] for run in finished} != {"A", "B"}:
                continue
            if len(finished) != 2 or any(run["clip"] != key for run in finished):
                raise ValueError(f"Invalid run receipts for {key}")
            if finished[0]["input"] != finished[1]["input"]:
                raise ValueError(f"Different input in {key}")
            provider = finished[0].get("provider")
            if (
                not isinstance(provider, str)
                or not provider.strip()
                or provider != finished[1].get("provider")
                or finished[0]["settings"] != finished[1]["settings"]
            ):
                message = f"Missing or different providers or generation settings in {key}; excluded from blind comparison"
                if selected:
                    raise ValueError(message)
                print(message, file=sys.stderr)
                continue
            if finished[0]["output"]["sha256"] == finished[1]["output"]["sha256"]:
                raise ValueError(f"Identical output in {key}")
            yield figure, clip, finished
    if selected - known:
        raise ValueError(f"Unknown clip IDs: {', '.join(sorted(selected - known))}")


def make_packet(figure, clip, runs, destination):
    destination.mkdir()
    shared_input = runs[0]["input"]
    shutil.copyfile(checked_file(REPO / shared_input["path"], shared_input["sha256"]), destination / "figure.png")
    brief = f"# {clip['id']}\n\n{ACTION[clip['type']]}\n\n{BRIEF}"
    if end_frame := shared_input.get("endFrame"):
        shutil.copyfile(checked_file(REPO / end_frame["path"], end_frame["sha256"]), destination / "end.png")
        brief += "\nВ end.png показана общая целевая конечная поза. Сверьте с ней финальные кадры и переходы обоих роликов.\n"
    profile = REPO / figure["input"]["sideCheck"]
    geometry = read_json(profile.with_name("geometry.json"))
    shutil.copyfile(checked_file(profile, geometry["renderedFrames"][profile.name]), destination / "profile.png")
    (destination / "brief.md").write_text(brief, encoding="utf-8", newline="\n")
    random.SystemRandom().shuffle(runs)
    mapping = {}
    for label, run in zip(("X", "Y"), runs):
        source = run["output"]
        video = checked_file(REPO / source["path"], source["sha256"])
        copy_media(video, destination / f"{label}.mp4")
        shutil.copyfile(REPO / source["contactSheet"], destination / f"{label}-frames.jpg")
        mapping[label] = {"variant": run["variant"], "video": source["path"], "sha256": source["sha256"]}
    manifest_entry = packet_manifest_entry(clip["id"], mapping, destination)
    write_json(destination / "review-form.json", {
        "packetId": manifest_entry["packetId"],
        "choice": None,
        "accentSeconds": None,
        "evidence": [],
        "rigNotes": [],
    })
    return mapping, manifest_entry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="A new directory for the review package")
    parser.add_argument("--plan", type=Path, default=PLAN, help="Review plan path relative to the project root, or an absolute path")
    parser.add_argument("--clip", action="append", default=[], help="Only include this clip ID. Repeat to select more.")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        parser.error(f"Output already exists: {output}")
    pairs = list(verified_pairs(read_json(REPO / args.plan), set(args.clip)))
    if not pairs:
        parser.error("No complete, visually checked pairs selected")
    if args.clip and {clip["id"] for _, clip, _ in pairs} != set(args.clip):
        parser.error("At least one selected pair is still incomplete")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".tabletop-motion-review-") as temp:
        staging = Path(temp) / "package"
        packets = staging / "review"
        packets.mkdir(parents=True)
        variant_map, packet_entries = {}, {}
        for figure, clip, runs in pairs:
            clip_id = clip["id"]
            mapping, manifest_entry = make_packet(figure, clip, runs, packets / clip_id)
            variant_map[clip_id] = mapping
            packet_entries[clip_id] = manifest_entry
        write_json(staging / "variant-map.json", variant_map)
        write_json(staging / "packet-manifest.json", {"schema": PACKET_SCHEMA, "packets": packet_entries})
        staging.rename(output)
    print(f"{len(pairs)} anonymous review packets at {output / 'review'}")


if __name__ == "__main__":
    main()

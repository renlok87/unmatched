"""Record Gemini runs and validate their original downloads."""

import argparse
from datetime import datetime
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

cli = argparse.ArgumentParser()
cli.add_argument("action", choices=("queue", "prepare", "prepare-all", "submitted", "ready", "block", "ingest"), help="Use from the project root")
cli.add_argument("variant", nargs="?")
cli.add_argument("--plan", type=Path, default=Path("docs/art-pipeline/animation-refs/tabletop-metal/video-plan.json"),
                 help="Plan relative to the project root or absolute. Progress is stored alongside it.")
cli.add_argument("--url")
cli.add_argument("--reason")
cli.add_argument("--file", type=Path)
cli.add_argument("--check-note")
cli.add_argument("--retry", help="Record why the previous Gemini attempt is being retried")
cli.add_argument("--client", choices=("chrome", "desktop"), help="Record which Gemini client submitted the variant")
cli.add_argument("--mode-label", help="Gemini mode label shown when the variant was submitted")
opts = cli.parse_args()
if opts.mode_label is not None and (opts.action != "submitted" or not opts.mode_label.strip()):
    cli.error("--mode-label requires submitted and a nonempty label")
if opts.client and opts.action != "submitted":
    cli.error("--client is only used with submitted")
plan = json.loads(opts.plan.read_text(encoding="utf-8"))
progress_name = "gemini-progress.json" if opts.plan.name == "video-plan.json" else f"{opts.plan.stem}-gemini-progress.json"
catalog = {fig["key"]: fig for fig in plan["figures"]}
pilot = plan["comparison"]["pilotKeys"]
generation = plan["generation"]
settings = generation["pilotSettings"]
client = generation.get("client")
queue_origin = {
    "provider": generation.get("provider", "Google Gemini"),
    "browser": generation.get("browser", None if client else "Google Chrome"),
}
if client:
    queue_origin["client"] = client
figures = [catalog[key] for key in pilot] + [fig for fig in plan["figures"] if fig["key"] not in pilot]
items = [(fig, clip, variant) for fig in figures for clip in fig["clips"] for variant in clip["variants"]]
now = datetime.now().astimezone().isoformat(timespec="seconds")

def read(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}

def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".pending.json")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    tmp.replace(path)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def input_files(fig):
    neutral = Path(fig["input"]["image"])
    profile = Path(fig["input"]["sideCheck"])
    landscape = neutral.with_name("gemini-landscape.png")
    return {
        neutral.with_name("geometry.json"): (neutral, profile),
        landscape.with_suffix(".json"): (landscape,),
    }

def inputs_exist(files):
    return all(receipt.is_file() and all(frame.is_file() for frame in frames)
               for receipt, frames in files.items())

def checked_start_image(fig):
    files = input_files(fig)
    if not inputs_exist(files):
        return None
    geometry = fig["figure"]["offlineGeometry"]
    for receipt, frames in files.items():
        info = read(receipt)
        if (info["key"] != fig["key"]
                or info["bodySha256"] != geometry["body"]["sha256"]
                or info["baseSha256"] != geometry["base"]["sha256"]
                or info["renderedFrames"] != {frame.name: digest(frame) for frame in frames}):
            raise RuntimeError(f"Gemini input hash mismatch: {receipt}")
    return Path(fig["input"]["image"]).with_name("gemini-landscape.png")

def make_prompt(fig, clip, v):
    prompt = (f"Create a {settings['durationSeconds']}-second silent image-to-video animation reference. Use the uploaded image as the exact first frame. "
              "Keep the same satin silver tabletop sculpture, anatomy, equipment, proportions, and round pedestal. "
              "One continuous locked landscape 16:9 shot, full figure and pedestal visible, flat grey studio background and identical lighting. "
              "The pedestal stays still. No camera motion, cuts, music, speech, sound effects, particles, or added objects. ")
    motions = {
        "Medusa-Idle-A": ("Medusa holds the bow in her left hand throughout, with both feet planted. Show a weighted, very subtle inhale, "
                         "then a small coordinated turn of her head and the bow around the fixed left grip. Keep the bow rigid and the "
                         "same sculpted snake crown. Complete one continuous idle cycle by returning exactly to the initial stance. Hold the final rest pose."),
        "Medusa-Idle-B": ("Medusa holds the bow in her left hand throughout, with both feet planted. Hold a brief alert pause first, then "
                         "rotate her shoulders a little as if sensing something off screen. Her head follows after a short delay while "
                         "the left grip remains stable. Keep the bow rigid and the same sculpted snake crown. Return exactly to the initial "
                         "stance to complete one idle cycle, then hold the final rest pose."),
    }
    if v["id"] in motions:
        return prompt + motions[v["id"]]

    appearance = fig["input"]
    ending = {
        "rest": "Return to the exact starting pose, then hold that pose through the last frame.",
        "terminal": "Settle into the specified stable low pose and hold it through the last frame.",
    }[clip["gameTiming"]["lastPose"]]
    anchors = appearance["appearanceAnchors"].rstrip(".") + "."
    if appearance.get("geminiConstraints"):
        anchors += " " + appearance["geminiConstraints"]
    direction = v["direction"].rstrip(".") + "."
    return (
        prompt
        + "Show one continuous action by this single tabletop miniature. Do not mirror it. "
        + "Keep the original grip and attachments, the support on the pedestal, and the exact number of limbs and props. "
        + f"{anchors} {direction} {ending}"
    )


def prepare_variant(fig, clip, variant, image, image_hash):
    meta = Path(variant["meta"])
    data = read(meta)
    if data:
        if data["input"]["path"] != image.as_posix() or data["input"]["sha256"] != image_hash:
            raise RuntimeError(f"Prepared variant uses a different first frame: {variant['id']}")
        return data

    data = {
        "id": variant["id"], "clip": clip["id"], "variant": variant["letter"], "status": "prepared",
        **queue_origin, "preparedAt": now,
        "input": {"path": image.as_posix(), "sha256": image_hash, "profileCheck": fig["input"]["sideCheck"]},
        "settings": settings,
        "prompt": make_prompt(fig, clip, variant),
    }
    write(meta, data)
    return data

def refresh():
    states = []
    by_pair = {}
    for fig, clip, v in items:
        metadata = read(Path(v["meta"]))
        if metadata:
            row = {"id": v["id"], "status": metadata["status"], "meta": v["meta"]}
            if "client" in metadata:
                row["client"] = metadata["client"]
            if metadata["status"] in ("downloaded", "verified"):
                row["video"] = v["video"]
            elif metadata.get("generationReadyAt"):
                row["generationReadyAt"] = metadata["generationReadyAt"]
                row["conversationUrl"] = metadata["conversationUrl"]
            states.append(row)
            by_pair.setdefault(clip["id"], []).append((v["letter"], metadata))
    prepared_inputs = [f["key"] for f in figures if inputs_exist(input_files(f))]
    complete = [(pair, max(x[1]["verifiedAt"] for x in results))
                for pair, results in by_pair.items() if {x[0] for x in results if x[1]["status"] == "verified"} == {"A","B"}]
    status_by_id = {x["id"]: x["status"] for x in states}
    next_item = next(((f,c,v) for f,c,v in items if status_by_id.get(v["id"]) != "verified"), None)
    next_variant = next_item[2]["id"] if next_item else None
    awaiting_download = [row["id"] for row in states if "generationReadyAt" in row]
    generated_ids = {row["id"] for row in states if "video" in row} | set(awaiting_download)
    next_generation = next((v["id"] for _, _, v in items if v["id"] not in generated_ids), None)
    blocked = [(v["id"], read(Path(v["meta"])).get("blocker"))
               for f,c,v in items if status_by_id.get(v["id"]) == "blocked"]
    progress = {
        **queue_origin,
        "updatedAt": now, "pilotOrder": pilot, "preparedInputs": prepared_inputs,
        "verifiedVariants": sum(s["status"] == "verified" for s in states),
        "verifiedPairs": len(complete), "lastCompletePair": max(complete, key=lambda x: x[1])[0] if complete else None,
        "nextVariant": next_variant, "nextGenerationVariant": next_generation,
        "awaitingDownload": awaiting_download,
        "blockers": [{"id": k, "message": reason} for k, reason in blocked],
        "attempts": states,
    }
    write(opts.plan.with_name(progress_name), progress)
    print(json.dumps(progress, ensure_ascii=False))

if opts.action in ("queue", "prepare-all"):
    if opts.action == "prepare-all":
        start_images = {}
        for figure in figures:
            image = checked_start_image(figure)
            if image is not None:
                start_images[figure["key"]] = (image, digest(image))
        for figure, clip, variant in items:
            if figure["key"] in start_images:
                prepare_variant(figure, clip, variant, *start_images[figure["key"]])
    refresh()
    raise SystemExit

fig, clip, v = next(it for it in items if it[2]["id"] == opts.variant)
if opts.action == "prepare":
    image = checked_start_image(fig)
    if image is None:
        raise RuntimeError(f"Missing an input frame or geometry receipt for {fig['key']}")
    print(prepare_variant(fig, clip, v, image, digest(image))["prompt"])
    refresh()
    raise SystemExit

meta, video = Path(v["meta"]), Path(v["video"])
data = read(meta)
if opts.action == "submitted":
    if data.get("status") not in ("prepared", "submitted", "blocked"):
        raise RuntimeError(opts.variant)
    if opts.retry:
        generation_ready = data.pop("generationReadyAt", None)
        history = data.setdefault("previousAttempts", [])
        history.append({
            "submittedAt": data.pop("submittedAt", None),
            "conversationUrl": data.pop("conversationUrl", None),
            "client": data.get("client", data.get("browser")),
            "settings": data["settings"],
            "reason": opts.retry,
            "status": data["status"],
            "blocker": data.get("blocker"),
        })
        if generation_ready:
            history[-1]["generationReadyAt"] = generation_ready
    else:
        url = data.get("conversationUrl")
        if data.get("submittedAt") and url and opts.url and opts.url != url:
            raise RuntimeError("Changing the submitted conversation requires --retry")
        if data.get("generationReadyAt"):
            requested_client = {"desktop": "Gemini desktop app", "chrome": "Google Chrome"}.get(opts.client)
            if (requested_client not in (None, data.get("client"))
                    or opts.mode_label not in (None, data["settings"].get("modeLabel"))):
                raise RuntimeError("Changing ready video settings requires --retry")
            refresh()
            raise SystemExit
    data.pop("blockedAt", None)
    data.pop("blocker", None)
    if opts.client == "desktop":
        data.update(client="Gemini desktop app", browser=None)
    elif opts.client == "chrome":
        data.update(client="Google Chrome", browser="Google Chrome")
    if opts.mode_label is not None:
        data["settings"] = {**data["settings"], "modeLabel": opts.mode_label.strip()}
    write(meta, {**data, "status": "submitted", "submittedAt": data.get("submittedAt", now),
                 "conversationUrl": opts.url or data.get("conversationUrl")})
elif opts.action == "ready":
    if data.get("status") not in ("submitted", "blocked") or not data.get("submittedAt"):
        raise RuntimeError(f"Expected a submitted variant: {opts.variant}")
    url = data.get("conversationUrl")
    if not url or (opts.url is not None and opts.url != url):
        raise RuntimeError(f"The ready video must match the recorded conversation: {opts.variant}")
    write(meta, {**data, "generationReadyAt": data.get("generationReadyAt", now)})
elif opts.action == "block":
    if data.get("status") not in ("prepared", "submitted", "blocked") or not opts.reason:
        raise RuntimeError(opts.variant)
    url = data.get("conversationUrl")
    if data.get("submittedAt") and url and opts.url and opts.url != url:
        raise RuntimeError(f"Block must refer to the submitted conversation: {opts.variant}")
    write(meta, {**data, "status": "blocked", "blockedAt": now, "blocker": opts.reason,
                 "conversationUrl": opts.url or data.get("conversationUrl")})
elif opts.action == "ingest":
    can_ingest = data.get("status") in ("submitted", "prepared", "downloaded", "verified")
    if not can_ingest and not (data.get("status") == "blocked" and data.get("generationReadyAt")):
        raise RuntimeError(opts.variant)
    if data.get("generationReadyAt") and opts.url and opts.url != data["conversationUrl"]:
        raise RuntimeError(f"Download URL does not match the ready video: {opts.variant}")
    source = (opts.file or video).resolve()
    if not source.is_file():
        raise RuntimeError(f"Missing downloaded MP4 for {opts.variant}: {source}")
    if video.is_file() and source != video.resolve() and digest(source) != digest(video):
        raise RuntimeError(f"Refusing to replace existing result {video}")
    download = video
    if not video.is_file():
        download = video.with_name("ref.pending.mp4")
        shutil.copyfile(source, download)
    actual = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration,size,format_name:stream=codec_type,codec_name,width,height,avg_frame_rate,nb_frames",
        "-of", "json", str(download)
    ], text=True))
    vid = [s for s in actual["streams"] if s["codec_type"] == "video"]
    if len(vid) != 1 or vid[0]["width"] < 400 or float(actual["format"]["duration"]) <= 0 or "mp4" not in actual["format"]["format_name"]:
        raise RuntimeError(f"Unexpected source video: {actual}")
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(download),
                    "-map","0:v:0","-map","0:a?","-f","null","-"], check=True)
    frame_count = int(vid[0]["nb_frames"])
    fps = Fraction(vid[0]["avg_frame_rate"])
    if frame_count < 4 or fps <= 0:
        raise RuntimeError(f"Invalid MP4 frame count or frame rate: {vid[0]}")
    last_frame = frame_count - 1
    indices = [0, round(last_frame * 0.3), round(last_frame * 0.6), last_frame]
    keyframes = [{"frame": n, "seconds": round(float(n / fps), 3)} for n in indices]
    if download != video:
        download.replace(video)
    output = video.with_name("keyframes.jpg")
    if not output.is_file():
        pending_sheet = output.with_suffix(".pending.jpg")
        sample = "+".join(fr"eq(n\,{n})" for n in indices)
        filters = f"select={sample},scale=480:-1,tile=2x2:padding=6:margin=6"
        subprocess.run([
            "ffmpeg", "-nostdin", "-y", "-v", "error", "-xerror", "-i", str(video),
            "-vf", filters, "-frames:v", "1", "-q:v", "3", str(pending_sheet)
        ], check=True)
        if not pending_sheet.is_file():
            raise RuntimeError(f"Missing contact sheet: {pending_sheet}")
        pending_sheet.replace(output)
    data.update({
        "status": "downloaded",
        "downloadedAt": data.get("downloadedAt", data.get("verifiedAt", now)),
        "conversationUrl": opts.url or data.get("conversationUrl"),
        "output": {"path": video.as_posix(), "sha256": digest(video), "format": actual["format"],
                   "streams": actual["streams"], "decode": "pass", "contactSheet": output.as_posix(),
                   "keyframes": keyframes},
    })
    visual_note = (opts.check_note or data.get("visualCheck") or "").strip()
    if visual_note:
        data.update(status="verified", verifiedAt=data.get("verifiedAt", now), visualCheck=visual_note)
    write(meta, data)
refresh()

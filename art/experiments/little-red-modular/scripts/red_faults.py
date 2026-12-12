"""Exercise failure paths against private copies of successful Development runs.

Run after the editor, board, live mix and paired dialogue checks. Never rewrite the evidence images,
traces, model or submix while checking whether a deliberately broken input fails.
"""

import argparse
import json
from pathlib import Path
import re
import shutil
import tempfile
from unittest.mock import patch

import numpy as np
from scipy.io import wavfile

import red_automation as automation
import red_board_qa as board
import red_live_mix as live
import red_partner as partner
import red_voice_qa as vo
from red_output import write_text
from red_registry import ROOT, WORK, load


def run(inputs, target):
    rejected = {}

    def reject(label, expected, fn, *args):
        try:
            fn(*args)
        except ValueError as error:
            if expected not in str(error):
                raise AssertionError((label, expected, str(error)[:130])) from error
            rejected[label] = expected
        else:
            raise AssertionError("Missed fault: " + label)

    audio = load("runtime_audio_qa.json")
    client = load("board_qa.json")
    editor = load("automation_qa.json")
    if audio["build"] != client["build"]:
        raise ValueError("Mismatched evidence")

    def confirm(path, fingerprint):
        if board.sha(path) != fingerprint:
            raise ValueError("Choose the latest run for " + str(path))

    confirm(inputs.focus / "report/index.json", editor["runs"]["focus"]["report_sha256"])
    confirm(inputs.mix / "board-mix.wav", audio["recording_sha256"])
    confirm(inputs.mix / "bench.trace.log", audio["trace_sha256"])
    confirm(inputs.classic / "bench.trace.log", client["cases"]["classic"]["trace_sha256"])
    confirm(inputs.travel / "bench.trace.log", client["cases"]["travel"]["trace_sha256"])
    for name, h in client["evidence"].items():
        confirm(ROOT / "review" / name, h)

    listing = inputs.classic / "container.csv"
    confirm(listing, client["cooked"]["listing_sha256"])
    csv_text = listing.read_text(encoding="utf-8-sig")
    # Check real paired IoStore records. Swap only filenames to leave the
    # inventory counts intact, then swap content digests independently.
    one, two = [s for s in csv_text.splitlines() if "/VO/LittleRed/" in s and ".ubulk," in s][:2]

    def field(line, index):
        return line.split(",")[index].strip()

    n1, n2 = field(one, 4), field(two, 4)
    swapped = csv_text.replace(one, one.replace(n1, n2)).replace(two, two.replace(n2, n1))
    duplicated = csv_text.replace(one, one.replace(field(one, 10), field(two, 10)))
    bad_list = target / "audio.csv"
    for label, bad, expected in (
        ("missing_bulk", csv_text.replace(one, ""), "Missing audio export or stream"),
        ("swapped_package", swapped, "Unpaired audio package ids"),
        ("same_bulk", duplicated, "Duplicate cooked voice or Foley audio"),
    ):
        if bad == csv_text:
            raise ValueError(label)
        bad_list.write_text(bad, encoding="utf-8")
        reject(label, expected, board.inventory, bad_list)

    # Distinct target folders prevent even an unexpected pass from publishing a faulty sample.
    mix = target / "Mix"
    for file in ("mixreport/index.json", "staged.json", "client.log", "bench.trace.log", "board-mix.wav"):
        (mix / file).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(inputs.mix / file, mix / file)
    (target / "export").mkdir()
    trace = mix / "bench.trace.log"
    raw = trace.read_text(encoding="utf-8-sig")
    basket = next(s for s in raw.splitlines() if "bank=FX-LITTLERED-BASKET" in s)
    impact = next(s for s in raw.splitlines() if "bank=CMB-HIT-LITTLERED " in s)
    timing = re.sub(r"due=\d+", "due=0", impact, count=1)
    with patch.object(live, "ROOT", target):
        for label, bad, expected in [
            ("repeated_basket", raw.replace(basket, basket + "\n" + basket), "Missing or repeated events"),
            ("missed_basket", raw.replace(basket, ""), "Missing or repeated events"),
            ("late_contact", raw.replace(impact, timing), "Late or early dispatch"),
            (
                "wrong_target",
                raw.replace(impact, impact.replace("f-0-hero", "f-1-hero")),
                "Damage did not target",
            ),
            ("wrong_trigger", raw.replace("CUE-014", "CUE-011"), "Wrong trigger"),
            ("missing_dissolve", raw.replace("bank=DTH-DISSOLVE ", "bank=NONE ", 1), "Missing ash sound"),
        ]:
            if raw == bad:
                raise ValueError(label)
            trace.write_text(bad, encoding="utf8")
            reject(label, expected, live.check, mix)
        trace.write_text(raw, encoding="utf8")
        rate, source = wavfile.read(inputs.mix / "board-mix.wav")
        take = audio["matches"][0]
        first = int(round(rate * take["seconds"]))
        length = round(rate * 0.223)
        for label, expected in (
            ("missing_channel", "Lost or over-amplified"),
            ("attenuated_step", "Lost or over-amplified"),
            ("hard_clip", "Full-scale samples"),
            ("missing_step", "Missing or mismatched take"),
            ("extra_take", "Duplicate take"),
        ):
            samples = np.copy(source)
            if label == "missing_channel":
                samples[:, 1] = 0
            elif label == "attenuated_step":
                samples[first : first + length] //= 12
            elif label == "hard_clip":
                samples[first, 0] = 32767
            elif label == "missing_step":
                samples[first : first + length] = 0
            elif label == "extra_take":
                samples[:length] = source[first : first + length]
            wavfile.write(mix / "board-mix.wav", rate, samples)
            reject(label, expected, live.check, mix)

    voice = load("dialogue_qa.json")
    if voice["build"] != client["build"]:
        raise ValueError("Mismatched dialogue evidence")
    # Test both the event timeline and the actual recorded voice independently.
    for lang in ("ru", "en"):
        original = getattr(inputs, lang)
        event = voice["locales"][lang]
        folder = target / lang
        for name, field in [
            ("bench.trace.log", "trace_sha256"),
            ("voice/index.json", "report_sha256"),
            ("dialogue.wav", "recording_sha256"),
            ("client.log", None),
            ("staged.json", None),
        ]:
            if field:
                confirm(original / name, event[field])
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original / name, folder / name)
        trace = folder / "bench.trace.log"
        raw = trace.read_text(encoding="utf-8-sig")
        line = next(t for t in raw.splitlines() if "HUNTSMAN-VO take=" + partner.CALL in t)
        reply = next(t for t in raw.splitlines() if "HUNTSMAN-VO take=" + partner.ANSWER in t)
        early = re.sub(r"start=[\d.]+", "start=0.501", reply, count=1)
        for label, bad, expected in [
            (
                "missing_caption",
                raw.replace(line, line.replace("subtitle=1", "subtitle=0")),
                "Missing partner call",
            ),
            ("early_reply", raw.replace(reply, early), "Overlapping lines"),
        ]:
            if raw == bad:
                raise ValueError(label)
            trace.write_text(bad, encoding="utf-8")
            reject(label + "_" + lang, expected, partner.inspect, folder, lang, client["build"])
        trace.write_text(raw, encoding="utf-8")
        sr, good_pcm = wavfile.read(original / "dialogue.wav")
        call, answer = event["pair"]
        start = call["measured_start"]
        end = start + call["measured_samples"]
        old = answer["measured_start"]
        size = answer["measured_samples"]
        for label, expected in [
            ("weak_voice_left", "Wrong dialogue channel level"),
            ("duplicated_voice", "Duplicate take"),
            ("overlapping_voice", "Overlapping or missing line"),
        ]:
            copy = good_pcm.copy()
            if label == "weak_voice_left":
                copy[start:end, 0] //= 12
            elif label == "duplicated_voice":
                # A complete duplicate well after the opening exchange.
                copy[10 * sr : 10 * sr + end - start] = good_pcm[start:end]
            else:
                copy[old : old + size] = 0
                shifted = end - sr // 50
                copy[shifted : shifted + size] = good_pcm[old : old + size]
            wavfile.write(folder / "dialogue.wav", sr, copy)
            reject(label + "_" + lang, expected, partner.inspect, folder, lang, client["build"])

    # Test motion faults even if the automation wrapper claimed success.
    # Corrupt each locale independently. A successful automation log alone must
    # not allow a muted, swapped or clipped take to pass the waveform check.
    red = load("voice_qa.json")
    if red["build"] != client["build"]:
        raise ValueError("Mismatched Little Red evidence")
    proof = load("performance_import.json")
    rows = vo.check_lines()
    for lang in ("ru", "en"):
        original = getattr(inputs, "red_" + lang)
        event = red["locales"][lang]
        folder = target / ("red-" + lang)
        for name, field in [
            ("bench.trace.log", "trace_sha256"),
            ("voice/index.json", "report_sha256"),
            ("little-red.wav", "recording_sha256"),
            ("client.log", None),
            ("staged.json", None),
        ]:
            if field:
                confirm(original / name, event[field])
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original / name, folder / name)
        case = (vo.inspect, folder, lang, proof, client["build"], rows, ROOT / "scratch/voice-reference")
        trace = folder / "bench.trace.log"
        raw = trace.read_text(encoding="utf-8-sig")
        entry = next(t for t in raw.splitlines() if "LITTLERED-VO take=" in t and "subtitle=1" in t)
        silent = next(t for t in raw.splitlines() if "LITTLERED-VO take=" in t and "subtitle=0" in t)
        route = next(t for t in raw.splitlines() if " VO event=" in t and "speaker=LITTLERED " in t)
        caption = next(t for t in raw.splitlines() if " VO subtitle line=LITTLERED-" in t)
        for label, old, new, expected in (
            (
                "red_wrong_route",
                route,
                route.replace("result=played", "result=skipped"),
                "Unexpected VO dispatch",
            ),
            ("red_missing_caption_dispatch", caption, "", "Unexpected subtitle dispatch"),
            ("red_caption_lost", entry, entry.replace("subtitle=1", "subtitle=0"), "Caption mismatch"),
            ("red_stale_caption", silent, silent.replace("subtitle=0", "subtitle=1"), "Caption mismatch"),
            ("red_missing_event", entry, "", "Missing line"),
            ("red_wrong_language", entry, entry.replace("lang=" + lang, "lang=xx"), "incorrect language"),
        ):
            if old == new:
                raise ValueError(label)
            trace.write_text(raw.replace(old, new), encoding="utf8")
            reject(label + "_" + lang, expected, *case)
        trace.write_text(raw, encoding="utf8")
        sr, source = wavfile.read(original / "little-red.wav")
        first, second = list(event["takes"].values())[:2]
        a, n, b = first["sample"], first["samples"], second["sample"]
        for label, expected in (
            ("red_silent", "Missing, overlapping or incorrect"),
            ("red_weak_left", "Weak or unbalanced voice"),
            ("red_swapped", "Missing, overlapping or incorrect"),
            ("red_clipped", "Clipped or empty voice"),
        ):
            damaged = source.copy()
            if label == "red_silent":
                damaged[a : a + n] = 0
            elif label == "red_weak_left":
                damaged[a : a + n, 0] //= 16
            elif label == "red_swapped":
                damaged[a : a + n] = source[b : b + n]
            else:
                damaged[a, 1] = -32768
            wavfile.write(folder / "little-red.wav", sr, damaged)
            reject(label + "_" + lang, expected, *case)

    run_folder = target / "Editor"
    file = run_folder / "report/index.json"
    file.parent.mkdir(parents=True)
    good = (inputs.focus / "report/index.json").read_text(encoding="utf-8-sig")
    for label, expr, replacement, expected in [
        (
            "sole_below_slate",
            r"LittleRed travel samples=112 min_mm=-?[\d.]+",
            "LittleRed travel samples=112 min_mm=-50.919",
            "Invalid moving support",
        ),
        (
            "missing_contact_graphic",
            r"LittleRed contact arc samples=23",
            "LittleRed contact arc samples=0",
            "Missing measurements",
        ),
        (
            "lost_cloth_samples",
            r"LittleRed apron samples=839",
            "LittleRed apron samples=838",
            "Incomplete cloth readback",
        ),
        (
            "import_lost_faces",
            r"mesh=Boots triangles=\d+",
            "mesh=Boots triangles=1",
            "Unexpected imported topology",
        ),
    ]:
        bad, n = re.subn(expr, replacement, good, count=1)
        if n != 1:
            raise ValueError(label)
        file.write_text(bad, encoding="utf8")
        reject(label, expected, automation.automate, run_folder, automation.TESTS)
    travel = target / "Travel"
    travel.mkdir()
    shutil.copyfile(inputs.travel / "client.log", travel / "client.log")
    raw = (inputs.travel / "bench.trace.log").read_text(encoding="utf-8-sig")
    bad = re.sub(r"(MS-ANIM bench-pose hero=f-1-hero [^\n]*?leanDeg=)0\.0", r"\g<1>10.0", raw)
    if raw == bad:
        raise ValueError("Travel pose missing")
    (travel / "bench.trace.log").write_text(bad, encoding="utf8")
    with patch.object(board, "ROOT", target):
        reject("restored_board_tilt", "Travel height or rotation", board.check_case, "travel", travel)
        review = target / "review"
        shutil.copytree(ROOT / "review", review)
        for tag, src in (("contact", "reduced"), ("ash", "classic"), ("hover", "classic"), ("hit", None)):
            baseline = (
                review / (src + ".png") if src else inputs.classic / "bench-K2x5-HitReact-f06-1920x1080.png"
            )
            dst = review / (tag + ".png")
            shutil.copyfile(baseline, dst)
            reject("missing_" + tag, "No clear image change", board.visual_effects, inputs.classic)
            shutil.copyfile(ROOT / "review" / dst.name, dst)
    proof = dict(
        status="PASS",
        method="Negative controls on disposable copies only. No injected case is a defect in live evidence.",
        build=audio["build"],
        source_audio=audio["recording_sha256"],
        source_voice={lang: d["recording_sha256"] for lang, d in red["locales"].items()},
        source_focus=editor["runs"]["focus"]["report_sha256"],
        source_dialogue={lang: d["recording_sha256"] for lang, d in voice["locales"].items()},
        rejected=rejected,
    )
    write_text(
        WORK / "fault_checks.json", json.dumps(proof, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print("Rejected", len(rejected), "deliberately damaged copies")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for role in ("focus", "classic", "travel", "mix", "ru", "en", "red_ru", "red_en"):
        ap.add_argument(role, type=Path)
    args = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="fault-", dir=ROOT / "scratch") as private:
        run(args, Path(private))

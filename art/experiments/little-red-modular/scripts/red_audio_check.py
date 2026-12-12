"""Offline sound audit. Validate the exact master set, production tables, UE readback and client results."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import wave
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[2]
AUDIO = ROOT / "audio"
CONTENT = REPO / "unreal/Unmatched/Content"
SRC = REPO / "unreal/Unmatched/Source/Unmatched/S08"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(name):
    return json.loads((ROOT / "work" / (name + ".json")).read_bytes())


def pcm(path):
    with wave.open(str(path), "rb") as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 48000), path
        return w.readframes(w.getnframes())


def check_lines():
    # Use the production tables, not a name or duration inferred from an audio file.
    src = REPO / "unreal/Unmatched/Source/Unmatched/S08"
    rows = {}
    for line in (src / "S08VoLinesData.inl").read_text(encoding="utf-8-sig").splitlines():
        if not line.startswith('S08_VO_LINE(TEXT("LITTLERED-'):
            continue
        values = re.findall(r'TEXT\(("(?:[^"\\]|\\.)*")\)', line)
        key, speaker, event, en, ru, obj = [json.loads(q) for q in values]
        pkg, name = obj.rsplit(".", 1)
        if (
            key in rows
            or speaker != "LITTLERED"
            or not key.startswith(f"{speaker}-{event}-")
            or bool(en) != bool(ru)
            or name != "SW_VO_" + key.replace("-", "_")
            or pkg != "/Game/Audio/VO/LittleRed/" + name
        ):
            raise ValueError(("Invalid voice line", key))
        rows[key] = dict(event=event, name=name, package=pkg, en=en, ru=ru)
    if len(rows) != 75 or sum(int(bool(t["en"])) for t in rows.values()) != 67:
        raise ValueError("Expected 67 bilingual lines and 8 wordless reactions")
    return rows


def masters():
    if not __debug__:
        raise SystemExit("Audio audit requires Python assertions.")
    info = json.loads((AUDIO / "performance.json").read_bytes())
    credits = json.loads((AUDIO / "credits.json").read_bytes())
    items = info["takes"]
    assert len(items) == 66 and Counter(t["kind"] for t in items) == {"VO": 33, "SFX": 33}
    assert {t["file"] for t in items} == {f.relative_to(AUDIO).as_posix() for f in AUDIO.rglob("*.wav")}
    for key in ("sha256", "pcm_sha256", "package", "name", "chosen", "source_sha256", "id"):
        assert len({t[key] for t in items}) == 66, key
    requests = credits["requests"]
    original = json.loads(
        (REPO / "art/audio-candidates/little-red-elevenlabs-2026-12-12/manifest.json").read_bytes()
    )
    assert original["schema"] == "unmatched.audio-source-manifest/1" and original["card"] == info["asset"]
    assert original["terms_url"] == credits["terms"] and len(original["files"]) == len(requests)
    masters_by_source = {item["chosen"]: item for item in items}
    for record, r in zip(original["files"], requests, strict=True):
        assert record["file"] == r["source"] + ".wav" and record["sha256"] == r["wav_sha256"]
        assert record["credits"] == r["credits"] and record["selected"] == r["selected"]
        assert record["model_id"] == r["payload"]["model_id"] and record["voice_id"] == r["voice_id"]
        assert record["prompt"] == r["payload"]["text"]
        assert record["settings"] == {
            k: v for k, v in r["payload"].items() if k not in ("model_id", "text")
        }
        assert record["channels"] == r["channels"] and record["sample_rate"] == 48000
        assert record["duration_s"] > 0 and -70 < record["integrated_lufs"] < 0
        source = masters_by_source.get(r["source"], {})
        assert record["master"] == source.get("file") and record["game_package"] == source.get("package")
    selected = {r["source"]: r for r in requests if r["selected"]}
    assert len(requests) == 81 and len({r["pcm_sha256"] for r in requests}) == 81
    assert set(selected) == {t["chosen"] for t in items} and len(selected) == sum(
        r["selected"] for r in requests
    )
    cost = Counter()
    for r in requests:
        assert r["credits"] > 0 and r["output"] == "pcm_48000" and r["payload"]["text"]
        cost[r["payload"]["model_id"]] += r["credits"]
    assert dict(cost) == credits["model_totals"]
    assert sum(cost.values()) == credits["debited"] == credits["after"] - credits["before"] == 971
    with (AUDIO / "voice-script.tsv").open(encoding="utf8", newline="") as f:
        text = list(csv.DictReader(f, delimiter="\t"))
    new = {f"{r['speaker']}-{r['event']}-{r['take']}": r for r in text}
    lines = check_lines()
    assert len(text) == len(new) == 33 and set(new) <= lines.keys()
    assert {v["event"] for v in lines.values()} == {v["event"] for v in text}
    sheet = (REPO / "docs/game-design/audio/04-vo-script.md").read_text(encoding="utf8")
    assert len(re.findall(r"^\| LITTLERED-", sheet, re.M)) == 75
    registry = (SRC / "S08AudioBankData.inl").read_text(encoding="utf8")
    registry += "\n" + (SRC / "S08LittleRedAudioBankData.inl").read_text(encoding="utf8")
    pairs = re.findall(r'S08_AUDIO_BANK\(TEXT\("([^"]+)"\), TEXT\("([^"]+)"\)\)', registry)
    banks = {key: group.split("|") for key, group in pairs}
    ids = Counter(k for k, _ in pairs)
    with (REPO / "docs/game-design/audio/03-sound-registry.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        csv_rows = list(csv.DictReader(f))
    tables = {k: [r for r in csv_rows if r["id"] == k] for k in {o["bank"] for o in items}}
    assert len(tables) == 36
    for key, entries in tables.items():
        assert ids[key] == 1 and len(entries) == 1 and entries[0]["status"] == "in-game", key
        assert len(banks[key]) == int(entries[0]["variations"]) == len(set(banks[key])), key
    for event in {line["event"] for line in lines.values()}:
        expected = [r["package"] + "." + r["name"] for r in lines.values() if r["event"] == event]
        assert sorted(banks["VO-LITTLERED-" + event]) == sorted(expected), event
    groups = {t["bank"]: t for t in info["sfx_groups"]}
    assert len(groups) == 13
    for item in items:
        source = selected[item["chosen"]]
        assert source["wav_sha256"] == item["source_sha256"]
        path = AUDIO / item["file"]
        raw = pcm(path)
        assert sha(path) == item["sha256"] and len(raw) == 2 * item["samples"]
        assert hashlib.sha256(raw).hexdigest() == item["pcm_sha256"]
        assert item["package"] + "." + item["name"] in banks[item["bank"]]
        if item["kind"] == "SFX":
            assert source["channels"] == 2 and source["payload"]["model_id"] == "eleven_text_to_sound_v3"
            g = groups[item["bank"]]
            assert item["name"] == "SW_" + item["id"].replace("-", "_")
            assert item["key"] == g["key"] and item["samples"] == round(g["seconds"] * 48000)
            assert abs(item["m_max_lufs"] - g["target"]) <= 0.6 and item["true_peak_dbtp"] <= -2
            assert 0 <= item["onset_ms"] < 70 and 0 < item["near_peak_percent"] <= 1
        else:
            assert source["channels"] == 1 and source["payload"]["model_id"] == "eleven_v4"
            assert source["voice_id"] == "i4CzbCVWoqvD0P1QJCUL"
            r = new[item["id"]]
            actual = lines[item["id"]]
            assert actual["package"] == item["package"] and r["speaker"] == "LITTLERED"
            assert actual["event"] == item["key"] == r["event"]
            assert source["payload"]["text"] == (r["direction"] + " " + r["en"]).strip()
            for lang in ("ru", "en"):
                assert r[lang] == actual[lang] == item[lang]
            assert f"| {item['id']} | {r['en'] or '—'} | {r['ru'] or '—'} |" in sheet
            assert abs(item["lufs_i"] + 19) <= 1 and item["true_peak_dbtp"] <= -3
            assert item["samples"] <= 96000 and item["effort"] == (not item["en"])
            if not item["effort"]:
                assert item["similarity"] >= 0.90
    for event, sfx in {
        "IDLE": "idle",
        "MOVE": "step",
        "LUNGE": "swing",
        "IMPACT": "impact",
        "BLOCK": "parry",
        "HURT": "reaction",
        "DEATH": "settle",
        "VICTORY": "victory",
        "DEFEAT": "defeat",
        "ABILITY": "basket",
        "CARD-EYES": "card_eyes",
        "CARD-BASKET": "card_basket",
        "SCHEME": "scheme",
    }.items():
        assert any(t["key"] == event and t["kind"] == "VO" for t in items)
        assert any(t["key"] == sfx and t["kind"] == "SFX" for t in items)
    return info, lines


def imported():
    info, lines = masters()
    proof = load("performance_import")
    assert proof["status"] == "PASS" and proof["rate"] == 48000
    assert (
        proof["manifest_sha256"]
        == hashlib.sha256((AUDIO / "performance.json").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    )
    assert set(proof["updated"]) == {t["package"] for t in info["takes"]}
    assert len(proof["preserved"]) == 42 and proof["preserved"] == load("pre_performance")["voice"]
    assert {n["package"] for n in lines.values()} == set(proof["preserved"]) | {
        t["package"] for t in info["takes"] if t["kind"] == "VO"
    }
    # The registry describes the measured span of the whole game bank, including legacy readings.
    with (REPO / "docs/game-design/audio/03-sound-registry.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        catalog = {r["id"]: r for r in csv.DictReader(stream)}
    for event in {line["event"] for line in lines.values()}:
        sizes = [
            proof["voice_reference"][t["name"]]["samples"] for t in lines.values() if t["event"] == event
        ]
        limits = f"{min(sizes) // 48}-{(max(sizes) + 47) // 48}"
        assert catalog["VO-LITTLERED-" + event]["duration_ms"] == limits, event
    for fx in info["sfx_groups"]:
        assert int(catalog[fx["bank"]]["duration_ms"]) == round(fx["seconds"] * 1000), fx["key"]
    packages = {**proof["updated"], **proof["preserved"]}
    assert len(packages) == 108
    for path, h in packages.items():
        assert sha(CONTENT / (path.removeprefix("/Game/") + ".uasset")) == h, path
    readback = load("ue5_qa_audit")["audio"]
    assert readback == load("ue5_import_audit")["audio"] and readback["new_voice_count"] == 33
    assert len(readback["quantization"]) == len(readback["roundtrip_pcm_sha256"]) == 66
    for take in info["takes"]:
        q = readback["quantization"][take["name"]]
        assert q["sample_count"] == take["samples"] and q["max_error_lsb"] <= 1
        if take["kind"] == "VO":
            assert (
                proof["voice_reference"][take["name"]]["pcm_sha256"]
                == readback["roundtrip_pcm_sha256"][take["name"]]
            )
    return packages, lines, proof


def client():
    packages, lines, proof = imported()
    board = load("board_qa")
    streams = board["cooked"]["soundwaves"]
    assert set(streams) == set(packages)
    assert len({v["BulkData"]["sha"] for v in streams.values()}) == 108
    assert len({v["BulkData"]["package_id"] for v in streams.values()}) == 108
    assert all(v["BulkData"]["package_id"] == v["ExportBundleData"]["package_id"] for v in streams.values())
    assert all(
        set(x) == {"ExportBundleData", "BulkData"} and min(c["bytes"] for c in x.values()) > 0
        for x in streams.values()
    )
    recordings = load("voice_qa")
    assert recordings["build"] == board["build"] == load("runtime_audio_qa")["build"]
    assert recordings["status"] == "PASS" and set(recordings["locales"]) == {"ru", "en"}
    assert recordings["channels"] == 2 and recordings["rate"] == 48000
    with (REPO / "docs/game-design/audio/03-sound-registry.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        priorities = {
            r["id"]: int(r["priority"])
            for r in csv.DictReader(stream)
            if r["id"].startswith("VO-LITTLERED-")
        }
    for lang, details in recordings["locales"].items():
        assert details["board"] == {"ru": "Marmoreal", "en": "Sarpedon"}[lang]
        assert details["lang"] == lang and details["events"] == 75 and details["captioned"] == 67
        assert details["peak_dbfs"] < 0 and set(details["takes"]) == set(lines)
        last = 0
        for key, item in details["takes"].items():
            r = lines[key]
            assert item["subtitle"] == bool(r[lang]) and item["sample"] >= last
            assert item["gap_samples"] == item["sample"] - last
            assert item["priority"] == priorities["VO-LITTLERED-" + r["event"]]
            if r[lang]:
                assert item["caption_until_ms"] - item["dispatch_ms"] >= item["samples"] / 48
            else:
                assert item["caption_until_ms"] is None
            assert item["samples"] == proof["voice_reference"][r["name"]]["samples"]
            assert 0.90 <= item["correlation"] <= 1.000001 and 0 <= item["secondary_peak"] < 0.90
            assert len(item["channel_correlation"]) == 2 and min(item["channel_correlation"]) >= 0.90
            a, b = item["gains"]
            assert 0.10 <= min(a, b) <= max(a, b) <= 1.25 and max(a, b) <= min(a, b) * 10**0.1
            last = item["sample"] + item["samples"]
    continuity = load("audio_continuity")
    assert continuity["build"] == board["build"] and continuity["status"] == "PASS"
    assert (continuity["block_samples"], continuity["hop_samples"], continuity["rate"]) == (240, 120, 48000)
    assert (continuity["reference_above_dbfs"], continuity["minimum_gain_relative_db"]) == (-45, -18)
    for kind in ("ru", "en", "sfx"):
        run = continuity["runs"][kind]
        source = load("runtime_audio_qa") if kind == "sfx" else recordings["locales"][kind]
        assert run["recording_sha256"] == source["recording_sha256"]
        keys = {Path(m["file"]).stem for m in source["matches"]} if kind == "sfx" else set(lines)
        assert set(run["takes"]) == keys and run["negative_controls"] == 2 * len(keys)
        assert run["active_windows"] == sum(t["active"] for t in run["takes"].values())
        assert all(
            t["active"] > 0 and len(t["min_relative_db"]) == 2 and min(t["min_relative_db"]) >= -18
            for t in run["takes"].values()
        )
    reel = load("reel_qa")
    assert len(reel["stems"]) == 2 and set(reel["stems"]) == {"SFX", "VO"}
    for chapter, start, stop in reel["chapters"]:
        clips = [t for t in reel["events"] if t["clip"] == chapter]
        assert {t["bus"] for t in clips} == {"VO", "SFX"}
        (say,) = [t for t in clips if t["bus"] == "VO"]
        assert say["source"] in lines
        assert start * 2000 <= say["sample"] < say["sample"] + say["samples"] <= stop * 2000
        assert sha(AUDIO / "VO" / (lines[say["source"]]["name"] + ".wav")) == say["sha256"]
    print("PASS 33 SFX + 33 new lines, 42 old lines preserved, 108 streamed waves, 150 voice playbacks")


if __name__ == "__main__":
    client()

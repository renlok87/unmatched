"""Offline checks of the recorded Huntsman voice, bilingual text and game audio banks."""

from __future__ import annotations

import csv
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
import wave

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[2]
UE = ROOT / "unreal/Unmatched"
SOURCE = UE / "Source/Unmatched/S08"
VOICE = "Audio/VO/Huntsman/"
DELIVERY = ROOT / "docs/game-design/evidence/2026-12-12-huntsman-vo"
BANKS = {
    "ATTACK": 4,
    "DEFEND": 3,
    "HURT": 3,
    "DEATH": 2,
    "ENEMY-DOWN": 2,
    "ALLY-LOW": 2,
    "CARD-TALE": 2,
    "CARD-TRAIL": 2,
    "CARD-PELT": 2,
    "REPLY": 2,
}
sys.path.insert(0, str(ROOT / "tools/audio"))
import sync_audio_docs as audio_docs


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def inventory(game):
    expected = {
        f"{VOICE}SW_VO_HUNTSMAN_{event.replace('-', '_')}_{num:02d}.uasset"
        for event, count in BANKS.items()
        for num in range(1, count + 1)
    }
    content = game / "Content"
    found = {p.relative_to(content).as_posix() for p in (content / VOICE).rglob("*.uasset")}
    require(expected == found, "Missing or surplus Huntsman voice packages")
    return expected


def verify_receipts(report, ledger, voice):
    clips = report["clips"]
    costs = ledger["requests"]
    used = {r["requestId"]: r for r in costs if r["used"]}
    require(
        len({r["requestId"] for r in costs}) == len(costs)
        and len(used) == len(clips) == report["totalClips"] == sum(BANKS.values())
        and set(used) == {c["requestId"] for c in clips}
        and all(r["requestId"] and r["characterCost"] > 0 and r["modelId"] == "eleven_v4" for r in costs)
        and sum(r["characterCost"] for r in costs)
        == ledger["characterCost"]
        == ledger["finalCharacters"] - ledger["initialCharacters"]
        and report["retakes"] == sum(c["attempt"] - 1 for c in clips),
        "Inconsistent ElevenLabs takes or spend",
    )
    for field in ("id", "soundWave", "source", "sourceSha256", "pcmSha256", "ueAssetSha256", "uePcmSha256"):
        require(len({c[field] for c in clips}) == len(clips), f"Duplicate Huntsman {field}")
    for c in clips:
        request = used[c["requestId"]]
        require(
            c["fighter"] == "HUNTSMAN"
            and c["voiceId"] == request["voiceId"] == voice["voice_id"]
            and c["modelId"] == request["modelId"]
            and c["characterCost"] == request["characterCost"]
            and c["id"] == request["line"]
            and all(
                re.fullmatch(r"[0-9a-f]{64}", c[k])
                for k in ("sourceSha256", "pcmSha256", "ueAssetSha256", "uePcmSha256")
            )
            and 0.2 <= c["seconds"] <= 2.0
            and abs(c["seconds"] - c["importedSeconds"]) < 1 / 48000
            and -20.0 <= c["lufs"] <= -18.0
            and c["truePeakDb"] <= -3.0
            and c["maxPauseSeconds"] <= 0.35,
            f"Invalid Huntsman delivery for {c['id']}",
        )


def verify_wave(folder, c, key):
    path = folder / c["source"]
    if key == "pcmSha256":
        require(sha(path.read_bytes()) == c["sourceSha256"], f"Changed WAV: {path.name}")
    with wave.open(str(path), "rb") as f:
        require(
            (f.getnchannels(), f.getsampwidth(), f.getframerate()) == (1, 2, 48000)
            and f.getnframes() == round(c["seconds"] * 48000)
            and sha(f.readframes(f.getnframes())) == c[key],
            f"Changed voice samples: {path.name}",
        )


def verify():
    report = load(DELIVERY / "voice-production.json")
    ledger = load(DELIVERY / "credits.json")
    cast = load(ROOT / "tools/audio/elevenlabs_cast.json")["voices"]
    voice = cast["HUNTSMAN"]
    require(voice["voice_id"] != cast["LITTLERED"]["voice_id"], "Huntsman must have his own voice")
    verify_receipts(report, ledger, voice)
    inventory(UE)
    with (DELIVERY / "voice-script.tsv").open(encoding="utf8", newline="") as f:
        script = list(csv.DictReader(f, delimiter="\t"))
    require(Counter(r["event"] for r in script) == BANKS, "Incomplete Huntsman event coverage")
    clips = {c["id"]: c for c in report["clips"]}
    guide = (ROOT / "docs/game-design/audio/04-vo-script.md").read_text("utf-8-sig")
    listed = [line for line in guide.splitlines() if line.startswith("| HUNTSMAN-")]
    require(len(listed) == len(clips), "Unexpected Huntsman voice script rows")
    seen = set()
    runtime = [
        row
        for row in audio_docs.VO_LINE_INL_RE.findall((SOURCE / "S08VoLinesData.inl").read_text("utf-8-sig"))
        if row[1] == "HUNTSMAN" or row[0].startswith("HUNTSMAN-")
    ]
    banks = [
        (k, v)
        for k, v in audio_docs.BANK_INL_RE.findall((SOURCE / "S08AudioBankData.inl").read_text("utf-8-sig"))
        if k.startswith("VO-HUNTSMAN-")
    ]
    with (ROOT / "docs/game-design/audio/03-sound-registry.csv").open(encoding="utf-8-sig", newline="") as f:
        registry = [r for r in csv.DictReader(f) if r["id"].startswith("VO-HUNTSMAN-")]
    require(len(runtime) == len(clips) and len(registry) == len(banks) == len(BANKS), "Unexpected VO tables")
    lines = {
        name: (sp, event, audio_docs.decode_cpp_str(en), audio_docs.decode_cpp_str(ru), path)
        for name, sp, event, en, ru, path in runtime
    }
    expected = defaultdict(list)
    spoken = 0
    for r in script:
        key = f"HUNTSMAN-{r['event']}-{r['take']}"
        row = f"| {key} | {r['en'] or '—'} | {r['ru'] or '—'} | {r['direction']} |"
        require(key not in seen and listed.count(row) == 1, f"Script mismatch for {key}")
        seen.add(key)
        name = "SW_VO_" + key.replace("-", "_")
        obj = f"/Game/{VOICE}{name}.{name}"
        c = clips[key]
        require(
            r["speaker"] == "HUNTSMAN"
            and lines.get(key) == (r["speaker"], r["event"], r["en"], r["ru"], obj)
            and c["soundWave"] == obj
            and c["source"] == name + ".wav"
            and sha((UE / "Content" / VOICE / (name + ".uasset")).read_bytes()) == c["ueAssetSha256"],
            f"Wrong line, subtitle or package: {key}",
        )
        effort = r["event"] in ("DEATH", "HURT") or key == "HUNTSMAN-ATTACK-04"
        require(bool(r["en"]) == bool(r["ru"]) == (not effort), f"Subtitle state: {key}")
        if effort:
            require(c["scriptSimilarity"] is None, f"Expected a wordless effort: {key}")
        else:
            require(c["scriptSimilarity"] >= 0.88 and len(r["en"].split()) <= 5, f"Speech mismatch: {key}")
            spoken += 1
        if r["event"] == "DEATH":
            require(c["seconds"] < 1.4, "Death audio would mask Little Red's reaction")
        for directory, checksum in (("final", "pcmSha256"), ("readback", "uePcmSha256")):
            folder = BASE / "export/audio/vo" / directory
            if folder.exists():
                verify_wave(folder, c, checksum)
        expected["VO-HUNTSMAN-" + r["event"]].append(obj)
    require(
        report["spoken"] == spoken == 18 and report["wordless"] == len(script) - spoken == 6,
        "Wrong speech/effort totals",
    )
    require(dict(banks) == {k: "|".join(v) for k, v in expected.items()}, "Variant order or voice bank mismatch")
    require({r["id"] for r in registry} == set(expected), "Missing voice bank in registry")
    for row in registry:
        paths = expected[row["id"]]
        require(
            row["source_plan"] == "elevenlabs-v4"
            and row["status"] == "in-game"
            and row["bus"] == "VO"
            and int(row["variations"]) == len(paths)
            and all(v.startswith(row["file"].rstrip("*")) for v in paths),
            row["id"],
        )


if __name__ == "__main__":
    verify()
    print("Huntsman: 24 voices and efforts, 10 banks, 18 EN/RU subtitle pairs verified")

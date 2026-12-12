"""Export 72 individual project WAVs with a bilingual cue sheet and optional offline audition page."""

from pathlib import Path
import argparse
import csv
import hashlib
import io
import json
import wave
from zipfile import ZipFile, ZIP_DEFLATED

from listening_index import update
from match_manifest import ROOT, CONTENT, get, require, sha
from verify_match import PACK, dialogue_script, retained_audio, read

THEMES = {"SELECT": "Выбор героя", "WIN": "Победа", "LOSE": "Поражение"}


def originals(folder):
    manifest = read(folder / "reference.json")
    paths = set.union(*retained_audio())
    selected = {}
    for p in sorted(paths):
        name = Path(p).name
        entry = manifest[name]
        source = folder / (name + ".wav")
        require(
            entry["path"] == p
            and entry["source"] == sha(CONTENT / (p[6:] + ".uasset"))
            and entry["wave"] == sha(source),
            "Stale PCM reference " + name,
        )
        selected[name] = source.read_bytes()
    require(len(selected) == 45, "Voice and music sources")
    return selected


def encoded(samples, channels=1):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as f:
        f.setparams((channels, 2, 48000, 0, "NONE", "not compressed"))
        f.writeframes(samples)
    return buffer.getvalue()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def stings(folder):
    waves = originals(folder)
    manifest = read(folder / "reference.json")
    data = bytearray()
    clips = []
    for k, label in THEMES.items():
        name = "SW_STG_" + k + "_BRUCELEE"
        with wave.open(io.BytesIO(waves[name]), "rb") as f:
            require(f.getparams()[:3] == (2, 2, 48000), name)
            frames = f.getnframes()
            pcm = f.readframes(frames)
        info = manifest[name]
        clips.append(
            dict(
                key=k,
                name=name,
                label=label,
                start=len(data) // 4,
                frames=frames,
                pcm_sha256=digest(pcm),
                source=info["source"],
                wave=info["wave"],
            )
        )
        data.extend(pcm)
        data.extend(bytes(4 * 16800))
    output = encoded(data, 2)
    (PACK / "stings.wav").write_bytes(output)
    report = dict(
        hero="BruceLee",
        source="Google Flow Music",
        sample_rate=48000,
        channels=2,
        preview_sha256=digest(output),
        clips=clips,
    )
    (PACK / "stings.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n"
    )


def assemble(folder, destination):
    require(not destination.exists(), "Choose an unused ZIP filename")
    update(check=True)
    voice_music = originals(folder)
    rows = io.StringIO(newline="")
    sheet = csv.writer(rows)
    sheet.writerow(
        [
            "file",
            "id",
            "event",
            "source",
            "channels",
            "sample_rate",
            "seconds",
            "English",
            "Русский",
            "sha256",
        ]
    )
    items = {}

    def put(section, key, event, name, source, content, en="", ru=""):
        path = section + "/" + name + ".wav"
        with wave.open(io.BytesIO(content), "rb") as f:
            rate = f.getframerate()
            frames = f.getnframes()
            require(rate == 48000 and frames > 0 and f.getsampwidth() == 2, path)
            channels = f.getnchannels()
            payload = f.readframes(frames)
        require(path not in items and len(payload) == 2 * channels * frames, path)
        keys.add(digest(payload))
        items[path] = content
        sheet.writerow(
            [path, key, event, source, channels, rate, f"{frames / rate:.6f}", en, ru, digest(content)]
        )

    keys = set()
    for code, line in dialogue_script().items():
        k = line["wave"]
        put(
            "VO",
            code,
            line["event"],
            k,
            "ElevenLabs eleven_v4 · Louis",
            voice_music[k],
            line["en"],
            line["ru"],
        )
    book = get("foley.json")
    index = {item["name"]: item["start_sample"] for item in book["preview"]["sequence"]}
    with wave.open(str(PACK / book["preview"]["file"]), "rb") as f:
        for bank, group in book["banks"].items():
            for v in group["waves"]:
                name = v["name"]
                f.setpos(index[name])
                content = encoded(f.readframes(v["samples"]))
                require(digest(content) == v["wav_sha256"], "Different effect " + name)
                put("SFX", bank, group["event"], name, "Original local synthesis", content)
    for rec in read(PACK / "stings.json")["clips"]:
        k = rec["name"]
        require(digest(voice_music[k]) == rec["wave"], k)
        put(
            "Stings",
            "STG-" + rec["key"] + "-BRUCELEE",
            rec["key"],
            k,
            "Google Flow Music",
            voice_music[k],
            ru=rec["label"],
        )
    require(len(items) == len(keys) == 72, "Audio catalog")
    items["cue-sheet.csv"] = rows.getvalue().encode("utf-8-sig")
    items["README.txt"] = (
        "Брюс Ли · Unmatched\r\n\r\n"
        "Откройте gameplay/listen.html для прослушивания. Интернет не нужен.\r\n"
        "В архиве 72 отдельных WAV с частотой 48 кГц. Подписи и контрольные суммы находятся в cue-sheet.csv.\r\n"
        "VO — 38 английских реплик и четыре реакции без слов. ElevenLabs, голос Louis.\r\n"
        "SFX — 27 индивидуальных эффектов. Синтез выполнен локально.\r\n"
        "Stings — выбор героя, победа и поражение. Google Flow Music.\r\n"
        "В gameplay также лежат записи теста из игры. Для проекта действуют условия исходных материалов.\r\n"
    ).encode("utf-8-sig")
    for name in (
        "gameplay/listen.html",
        "gameplay/board_mix.wav",
        "gameplay/dialogue.wav",
        "gameplay/bruce_lee_foley.wav",
        "gameplay/stings.wav",
        "renders/01_turnaround_4views.png",
    ):
        items[name] = (ROOT / name).read_bytes()
    destination.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(destination, "x", compression=ZIP_DEFLATED, compresslevel=6) as output:
        for path, data in items.items():
            output.writestr(path, data)
    with ZipFile(destination) as check:
        require(set(check.namelist()) == set(items) and check.testzip() is None, "ZIP structure")
        for path, data in items.items():
            require(check.read(path) == data, path + " CRC")
    print("Verified 72 individual WAVs and player", destination, sha(destination))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("references", type=Path)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--music", action="store_true", help="Rebuild the stereo music sampler")
    mode.add_argument("--zip", type=Path, help="Write a new local review archive")
    args = p.parse_args()
    if args.music:
        stings(args.references)
    else:
        assemble(args.references, args.zip)

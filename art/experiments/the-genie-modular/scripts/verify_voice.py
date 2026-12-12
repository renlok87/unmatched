"""Validate The Genie's existing ElevenLabs cuts against the game bank and decoded audio."""

from pathlib import Path
import hashlib
import json
import re
import sys
import wave

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[2]
GAME = ROOT / "unreal/Unmatched"
DOC = ROOT / "docs/game-design/evidence/2026-11-30-elevenlabs-vo/houdini-genie-wukong-production.json"
BANK = GAME / "Source/Unmatched/S08/S08VoLinesData.inl"
DEST = BASE / "scratch/vo"
REPORT = BASE / "work/voice_readback.json"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def validate(editor=None):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    manifest = json.loads(DOC.read_text(encoding="utf-8-sig"))
    clips = [c for c in manifest["clips"] if c["fighter"] == "THEGENIE"]
    lines = [
        row
        for row in BANK.read_text(encoding="utf-8-sig").splitlines()
        if row.startswith('S08_VO_LINE(TEXT("THEGENIE-')
    ]
    records = [re.findall(r'TEXT\("([^"]*)"\)', row) for row in lines]
    assert len(lines) == len(clips) == len({c["id"] for c in clips}) == 42
    assert all(len(x) == 6 and x[1] == "THEGENIE" and bool(x[3]) == bool(x[4]) for x in records)
    assert {r[0] for r in records if not r[3]} == {
        "THEGENIE-" + s for s in ("ATTACK-05", "HURT-03", "HURT-BIG-02", "DEATH-01")
    }
    assert {r[0]: r[5] for r in records} == {c["id"]: c["soundWave"] for c in clips}
    assert len(set(c["pcmSha256"] for c in clips)) == len(clips)
    packages = {p.stem: p for p in (GAME / "Content/Audio/VO/TheGenie").glob("*.uasset")}
    assert set(packages) == {c["soundWave"].split(".")[-1] for c in clips}
    cast = json.loads((ROOT / "tools/audio/elevenlabs_cast.json").read_bytes())
    voice = cast["voices"]["THEGENIE"]
    if editor:
        DEST.mkdir(parents=True, exist_ok=True)
    else:
        seal = json.loads(REPORT.read_bytes())
    verified = {}
    for c in clips:
        assert (
            c["modelId"] == ("eleven_multilingual_v2" if c["id"] == "THEGENIE-ABILITY-01" else "eleven_v4")
            and c["voiceId"] == voice["voice_id"]
        )
        obj = c["soundWave"]
        package, name = obj.split(".")
        assert package == "/Game/Audio/VO/TheGenie/" + name
        digest = sha(packages[name].read_bytes())
        if editor:
            snd = editor.EditorAssetLibrary.load_asset(package)
            assert isinstance(snd, editor.SoundWave) and snd.get_path_name() == obj
            assert not snd.get_editor_property("looping")
            assert (
                snd.get_editor_property("imported_sample_rate") == 48000
                and snd.get_editor_property("num_channels") == 1
            )
            assert abs(snd.get_editor_property("duration") - c["seconds"]) < 1 / 48000
            path = DEST / (name + ".wav")
            task = editor.AssetExportTask()
            task.object = snd
            task.filename = str(path)
            task.automated = task.replace_identical = True
            task.prompt = task.write_empty_files = False
            assert editor.Exporter.run_asset_export_task(task), task.errors
            with wave.open(str(path), "rb") as sound:
                assert (sound.getnchannels(), sound.getframerate(), sound.getsampwidth()) == (1, 48000, 2)
                frames = sound.getnframes()
                raw = sound.readframes(frames)
                assert any(raw)
                decoded = sha(raw)
                assert abs(frames / 48000 - c["seconds"]) < 1 / 48000
            assert digest == sha(packages[name].read_bytes())
        else:
            decoded = seal["clips"][c["id"]]["ue_pcm_sha256"]
        verified[c["id"]] = dict(
            model=c["modelId"],
            package_sha256=digest,
            source_pcm_sha256=c["pcmSha256"],
            ue_pcm_sha256=decoded,
            frames=round(c["seconds"] * 48000),
        )
    assert len({item["ue_pcm_sha256"] for item in verified.values()}) == len(clips)
    data = dict(
        status="PASS",
        engine=editor.SystemLibrary.get_engine_version() if editor else seal["engine"],
        voice=voice["voice_name"],
        sample_rate=48000,
        channels=1,
        clips=verified,
    )
    if editor:
        REPORT.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    else:
        assert data == seal
    print("PASS", len(verified), "The Genie lines", data["voice"])


if __name__ == "__main__":
    if "--check" in sys.argv:
        validate()
    else:
        import unreal

        validate(unreal)

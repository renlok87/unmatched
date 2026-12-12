"""Measure exported 48k mono SoundWaves independently from the ElevenLabs source WAVs."""

from concurrent.futures import ThreadPoolExecutor
import json
import re
import subprocess
import wave

from verify_voice import DEST, DOC, REPORT, sha, validate


def measure(clip):
    path = DEST / clip["source"]
    with wave.open(str(path), "rb") as w:
        samples = w.readframes(w.getnframes())
    result = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-i",
            str(path),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        check=True,
        stderr=subprocess.PIPE,
        text=True,
    )
    out = result.stderr.split("Summary:")[-1]
    lufs = float(re.search(r"I:\s+([-\d.]+) LUFS", out)[1])
    peak = float(re.search(r"Peak:\s+([-\d.]+) dBFS", out)[1])
    return clip["id"], dict(
        ue_pcm_sha256=sha(samples), lufs=lufs, peak_db=peak, delta_lufs=round(lufs - clip["lufs"], 2)
    )


def main():
    validate()
    sealed = json.loads(REPORT.read_bytes())["clips"]
    clips = json.loads(DOC.read_text(encoding="utf-8-sig"))["clips"]
    with ThreadPoolExecutor(3) as pool:
        levels = dict(pool.map(measure, [c for c in clips if c["fighter"] == "THEGENIE"]))
    assert set(levels) == set(sealed)
    for key, row in levels.items():
        assert row["ue_pcm_sha256"] == sealed[key]["ue_pcm_sha256"], key
    for field in ("lufs", "peak_db", "delta_lufs"):
        values = [row[field] for row in levels.values()]
        print(field, min(values), max(values))
    assert all(
        -21 <= x["lufs"] <= -17 and x["peak_db"] < 0 and abs(x["delta_lufs"]) <= 1 for x in levels.values()
    )
    (REPORT.parent / "voice_levels.json").write_text(json.dumps(levels, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()

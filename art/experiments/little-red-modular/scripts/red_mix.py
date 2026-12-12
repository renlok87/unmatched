"""One centered audio mix with separate, sample-aligned SFX and voice stems for the three outfits."""

from red_output import write_text
import hashlib
import json
import subprocess
import sys
import re

import numpy as np
from scipy import signal
from scipy.io import wavfile

from red_audio import DEST, REPORT, ROOT, SOUNDS, SR, Sound, amplitude, rate
from red_reel import timeline, FPS, HOLD

SPF = SR // FPS
PCM = DEST / "motion.wav"
PROOF = DEST / "motion.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def meter(audio):
    result = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "info",
            "-nostats",
            "-f",
            "f32le",
            "-ar",
            str(SR),
            "-ac",
            "1",
            "-i",
            "-",
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        input=audio.astype("<f4").tobytes(),
        capture_output=True,
        check=True,
    )
    summary = result.stderr.decode(errors="replace").split("Summary:")[-1]
    return [float(re.search(token + r":\s*(-?[0-9.]+)", summary).group(1)) for token in ("I", "Peak")]


def mix():
    frames, chapters = timeline()
    offset = {name: i for name, i, _ in chapters}
    report = json.loads(REPORT.read_bytes())
    mix = np.zeros(len(frames) * SPF)
    speech = np.zeros_like(mix)
    masters = json.loads((ROOT / "audio/performance.json").read_bytes())
    takes = {x["id"]: x for x in masters["takes"] if x["kind"] == "VO"}
    stops = {name: b for name, _, b in chapters}
    events = []

    def add(clip, frame, sample, x, db):
        start = (offset[clip] + frame) * SPF
        if start < 0 or start + len(x) > len(mix):
            raise ValueError(sample)
        mix[start : start + len(x)] += x * 10 ** (db / 20.0)
        events.append(dict(clip=clip, frame=frame, source=sample, sample=start, bus="SFX", db=db))

    def play(clip, frame, kind, take, db):
        bank = SOUNDS[kind][0]
        p = DEST / f"{bank}_{take:02d}.wav"
        if report["banks"][bank][take - 1]["sha256"] != digest(p):
            raise ValueError("Stale sound: " + str(p))
        sr, x = wavfile.read(p)
        if sr != SR:
            raise ValueError(sr)
        add(clip, frame, p.stem, x.astype(float) / 32768, db)

    # Only the editorial bed is added locally. Game movement stays one event per board edge.
    def foley(clip, frame, seconds, gain, kind="linen"):
        s = Sound(seconds, f"{clip}/{frame}/{kind}")
        if kind == "ashes":
            s.air(0, seconds, 0.1e3, 1704, 0.19, 0.16)
            s.air(0.013, 0.93 * seconds, 2210, 10800, 0.12, 0.3, 0.61)
            for _ in range(45):
                s.air(s.r(0.004, seconds - 0.04), s.r(0.004, 0.025), 1103, 11902, s.r(0.11, 0.48), 0.1)
        elif kind == "relief":
            s.cloth(0, seconds * 0.6, 0.21)
            s.clasp(0.114, 0.34, 0.172)
            s.ring(0.22, 765, 0.055, 0.13, [1, 1.501, 3.047])
        else:
            s.cloth(0, seconds, 0.38)
            s.wicker(0.18, 0.132, 3)
        x = s.mix
        x[-650:] *= np.linspace(1, 0, 650) ** 2
        add(clip, frame, kind, x / amplitude(x), gain)

    def say(clip, frame, take, db):
        item = takes["LITTLERED-" + take]
        src = ROOT / "audio" / item["file"]
        if digest(src) != item["sha256"]:
            raise ValueError(take)
        sr, x = wavfile.read(src)
        if sr != SR or x.ndim != 1:
            raise ValueError(take)
        start = (offset[clip] + frame) * SPF
        room = stops[clip] * SPF - start
        tempo = 1.0
        y = x.astype(float) / 32768
        if len(y) > room:
            # Match this short edit only. The game and the delivered takes keep
            # their original duration. No sample-rate or pitch shift.
            tempo = round(len(y) / (room - 1300), 5)
            if not 1 < tempo <= 1.22:
                raise ValueError(take)
            y = np.frombuffer(
                subprocess.check_output(
                    ["ffmpeg", "-v", "error", "-i", str(src), "-af", f"atempo={tempo}", "-f", "f32le", "-"]
                ),
                "<f4",
            ).astype(float)
        if len(y) > room or np.any(speech[start : start + len(y)]):
            raise ValueError(("Voices overlap", take, len(y), room))
        speech[start : start + len(y)] = y * 10 ** (db / 20)
        events.append(
            dict(
                clip=clip,
                frame=frame,
                source=item["id"],
                sample=start,
                samples=len(y),
                bus="VO",
                db=db,
                tempo=tempo,
                sha256=item["sha256"],
            )
        )

    play("Idle", 1, "idle", 2, -1)
    play("Idle", 43, "basket", 1, -10)
    say("Idle", 6, "IDLE-03", 0)
    foley("WalkCycle", 1, 1.79, -27)
    for frame, n in zip([0, 12, 24, 36], [2, 4, 1, 3], strict=True):
        play("WalkCycle", frame, "step", n, 0)
    say("WalkCycle", 5, "MOVE-03", 0)
    play("LungeAttack", 0, "swing", 1, -5.5)
    play("LungeAttack", 7, "impact", 2, -5.7)
    say("LungeAttack", 0, "LUNGE-02", -1)
    play("HitReact", 0, "reaction", 1, -1)
    play("HitReact", 0, "impact", 1, -9.5)
    say("HitReact", 0, "HURT-05", -1.5)
    foley("DefenseBlock", 0, 0.56, -23)
    play("DefenseBlock", 7, "parry", 2, -6.5)
    say("DefenseBlock", 0, "BLOCK-01", 0)
    play("DeathSettle", 0, "settle", 1, -6)
    say("DeathSettle", 1, "DEATH-03", -0.5)
    foley("DeathSettle", 39, 0.535, -12, "ashes")
    play("Victory", 1, "victory", 1, -6.5)
    say("Victory", 0, "VICTORY-03", 0)
    effects = mix
    mix = effects + speech
    peak = amplitude(rate(mix))
    lufs, _ = meter(mix)
    correction = min(-20 - lufs, -3 - 20 * np.log10(peak))
    mix *= 10 ** (correction / 20)
    pcm = np.rint(mix * 32767).astype("<i2")
    wavfile.write(PCM, SR, pcm)
    stems = {}
    for label, bus in (("VO", speech), ("SFX", effects)):
        dest = DEST / f"motion_{label}.wav"
        scaled = bus * 10 ** (correction / 20)
        if np.max(abs(scaled)) >= 1:
            raise ValueError("Overloaded stem")
        wavfile.write(dest, SR, np.rint(scaled * 32767).astype("<i2"))
        stems[label] = digest(dest)
    vol, pk = meter(pcm.astype(float) / 32768)
    if pk > -2.6 or not -23 <= vol <= -18:
        raise ValueError((vol, pk))
    proof = dict(
        rate_hz=SR,
        samples=len(mix),
        sha256=digest(PCM),
        chapters=chapters,
        frame_count=len(frames),
        lufs_i=vol,
        true_peak_dbtp=pk,
        master_gain_db=round(correction, 2),
        stems=stems,
        events=events,
    )
    write_text(PROOF, json.dumps(proof, indent=2) + "\n", encoding="utf-8")
    print("Mix", len(frames), len(mix), vol, pk)


def video_activity(path, chapters):
    # The camera and plinths remain locked. Check each third of the frame independently.
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-i",
            str(path),
            "-map",
            "0:v:0",
            "-vf",
            "scale=768:432:flags=area,format=gray",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    length = chapters[-1][2]
    luma = np.frombuffer(raw, dtype=np.uint8).reshape(length, 432, 768)
    data = {}
    for i, skin in enumerate(("classic", "wolf_hunter", "village_hoodless")):
        # Leave a small guard at the borders. Only the character area, no pedestal.
        x = i * 256
        col = luma[:, 30:360, x + 22 : x + 234].astype(np.int16)
        clips = {}
        for name, start, end in chapters:
            active = col[start : end - HOLD.get(name, 0)]
            changes = np.abs(np.diff(active, axis=0))
            by_frame = changes.mean(axis=(1, 2))
            progress = (changes > 10).sum(axis=(1, 2))
            item = dict(
                active_frames=len(active),
                mean_delta=round(float(by_frame.mean()), 5),
                peak_delta=round(float(by_frame.max()), 5),
                peak_frame=int(np.argmax(by_frame)) + 1,
                unchanged_pairs=int((by_frame == 0).sum()),
                max_changed_pixels=int(progress.max()),
            )
            if name == "WalkCycle":
                n = len(active) // 2
                error = np.abs(active[n:] - active[:n]).mean(axis=(1, 2))
                item["phase_mae_max"] = round(float(error.max()), 5)
                item["adjacent_mae_min"] = round(float(by_frame.min()), 5)
                item["loop_join_mae"] = round(float(by_frame[n - 1]), 5)
                # Corresponding phases should match better than even the closest adjacent frames.
                # The loop join must stay within the normal range for this walk.
                other = np.delete(by_frame, n - 1)
                item["non_join_peak_mae"] = round(float(other.max()), 5)
                if error.max() >= by_frame.min() or by_frame[n - 1] > other.max() * 1.1:
                    raise ValueError(("Walk loop phase or join", skin, item))
            if item["unchanged_pairs"] or item["max_changed_pixels"] < 200:
                raise ValueError(("Possible frozen demonstration", skin, name, item))
            clips[name] = item
        data[skin] = clips
    return data


def verify():
    path = ROOT / "export/little_red_motion.mp4"
    summary = json.loads(path.with_suffix(".json").read_bytes())
    frames, chapters = timeline()
    proof = json.loads(PROOF.read_bytes())
    if (
        summary["status"] != "OK"
        or digest(path) != summary["mp4_sha256"]
        or summary["audio_sha256"] != digest(PCM)
        or proof["sha256"] != digest(PCM)
    ):
        raise ValueError("Reel metadata mismatch")
    probe = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-show_chapters", "-of", "json", str(path)]
        )
    )
    (picture,) = [s for s in probe["streams"] if s["codec_type"] == "video"]
    (track,) = [s for s in probe["streams"] if s["codec_type"] == "audio"]
    if (picture["width"], picture["height"], int(picture["nb_frames"]), picture["avg_frame_rate"]) != (
        1920,
        1080,
        len(frames),
        "24/1",
    ):
        raise ValueError("Video stream")
    if track["codec_name"] != "aac" or int(track["sample_rate"]) != SR or track["channels"] != 1:
        raise ValueError("Audio stream")
    actual = [
        (c["tags"]["title"], round(float(c["start_time"]) * FPS), round(float(c["end_time"]) * FPS))
        for c in probe["chapters"]
    ]
    if actual != chapters:
        raise ValueError("Wrong chapters")
    activity = video_activity(path, chapters)
    decoded = np.frombuffer(
        subprocess.check_output(
            ["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-map", "0:a:0", "-f", "f32le", "-"]
        ),
        "<f4",
    )
    sr, x = wavfile.read(PCM)
    if (
        sr != SR
        or abs(len(decoded) - len(x)) > 1024
        or abs(float(track["duration"]) - len(frames) / FPS) > 0.001
    ):
        raise ValueError((len(decoded), len(x), track["duration"]))
    reference = x.astype(float) / 32768
    delta = {}
    for name, a, b in chapters:
        lo, hi = a * SPF, b * SPF
        ref = reference[lo:hi]
        got = decoded[lo:hi]
        match = signal.correlate(got, ref, mode="full", method="fft")
        lag = int(np.argmax(match)) - len(ref) + 1
        corr = float(match.max() / (np.linalg.norm(ref) * np.linalg.norm(got)))
        if abs(lag) > 48 or not 0.94 < corr <= 1.001:
            raise ValueError((name, lag, corr))
        delta[name] = dict(lag_samples=lag, correlation=round(corr, 5))
    level, peak = meter(decoded)
    if peak > -1 or not -23 <= level <= -18:
        raise ValueError((level, peak))
    (shot,) = [
        e for e in proof["events"] if e["clip"] == "LungeAttack" and e["source"].startswith("CMB-HIT-")
    ]
    if shot["frame"] != 7 or shot["sample"] != 111 * SPF:
        raise ValueError("Impact timing")
    proof.update(
        dict(
            aac_decoded_lufs_i=level,
            aac_decoded_peak_dbtp=peak,
            chapter_audio=delta,
            chapter_video=activity,
            source_sha256=summary["master_sha256"],
            mp4_sha256=digest(path),
            contact_frame=111,
            status="PASS",
        )
    )
    write_text((ROOT / "work/reel_qa.json"), json.dumps(proof, indent=2) + "\n", encoding="utf-8")
    print("Decoded and time-aligned", level, peak, delta)


if __name__ == "__main__":
    {"mix": mix, "verify": verify}[sys.argv[1]]()

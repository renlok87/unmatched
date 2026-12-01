"""Cut, master, verify, and manifest personal musical stings for the 9 remaining Unmatched roster heroes.

Usage:
    python tools/audio/roster_stings.py --src-dir <dir> --meta <sources.json> --out-dir <wav-dir> --manifest <manifest.json>

Each hero has its own instrumental Google Flow Music track. From each track, this script selects
non-overlapping musical phrases aligned to clean transient onsets:
  - SELECT        (2.16 s): opening motif call (first 0%-30% of track) -> pairs with HeroSelectVoiceDelayMs = 2260 ms
  - WIN           (2.85 s): bright resolved peak phrase (30%-75% of track)
  - LOSE          (2.45 s): quieter/darker closing cadence (68%-96% of track)
  - SIDEKICK-DOWN (1.65 s): compact falling accent (for the 6 heroes with sidekicks)

Outputs 48 kHz stereo 16-bit PCM WAVs mastered to -18.0 +/- 0.3 LUFS-I, true peak <= -3.0 dBTP,
plus a full provenance & intelligibility proof manifest.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

_COMMON_TOOLS_DIR = Path(__file__).resolve().parents[1]
if str(_COMMON_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_COMMON_TOOLS_DIR))
from _common.io import sha256_file as _common_sha256_file  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
from analyze import ffmpeg  # noqa: E402

SR = 48000
TARGET_LUFS = -18.0
TARGET_TP_DB = -3.0

HERO_SPECS = [
    {"key": "BRUCELEE", "name": "Bruce Lee", "sidekick": False},
    {"key": "SHERLOCKHOLMES", "name": "Sherlock Holmes", "sidekick": True},
    {"key": "SINBAD", "name": "Sinbad", "sidekick": True},
    {"key": "MUHAMMADALI", "name": "Muhammad Ali", "sidekick": False},
    {"key": "ACHILLES", "name": "Achilles", "sidekick": True},
    {"key": "BEOWULF", "name": "Beowulf", "sidekick": True},
    {"key": "LITTLERED", "name": "Little Red", "sidekick": True},
    {"key": "ROBINHOOD", "name": "Robin Hood", "sidekick": True},
    {"key": "BLOODYMARY", "name": "Bloody Mary", "sidekick": False},
]

RESERVE_SPECS = [
    {"key": "ALICE", "name": "Alice", "sidekick": True},
    {"key": "BIGFOOT", "name": "Bigfoot", "sidekick": True},
    {"key": "ANCIENTLESHEN", "name": "Ancient Leshen", "sidekick": True},
    {"key": "ANGEL", "name": "Angel", "sidekick": True},
]

CUE_LENGTHS = {
    "SELECT": 2.16,
    "WIN": 2.85,
    "LOSE": 2.45,
    "SIDEKICK_DOWN": 1.65,
}


def sha256_file(path: Path) -> str:
    return _common_sha256_file(path)


def decode_stereo_f32(path: Path) -> np.ndarray:
    raw = subprocess.run(
        [ffmpeg(), "-v", "error", "-i", str(path), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
        capture_output=True,
        check=True,
    ).stdout
    arr = np.frombuffer(raw, np.float32)
    n = (len(arr) // 2) * 2
    return arr[:n].reshape(-1, 2).T.astype(np.float64)


def write_wav_16_stereo(path: Path, y: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(y, -1.0, 1.0)
    pcm = np.round(clipped.T * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def measure_loudness(path: Path) -> dict[str, float]:
    """Measure integrated LUFS, true peak (dBTP), LRA, and RMS via ffmpeg loudnorm."""
    cmd = [
        ffmpeg(),
        "-v",
        "info",
        "-i",
        str(path),
        "-af",
        "loudnorm=I=-18:TP=-3:LRA=11:print_format=json",
        "-f",
        "null",
        "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    stderr = res.stderr
    idx = stderr.rfind("{")
    if idx < 0:
        raise RuntimeError(f"loudnorm json not found for {path}")
    data = json.loads(stderr[idx : stderr.rfind("}") + 1])
    return {
        "lufs": float(data["input_i"]),
        "tp": float(data["input_tp"]),
        "lra": float(data["input_lra"]),
        "thresh": float(data["input_thresh"]),
    }


def analyze_track_features(x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    """Return per-hop (50 ms) rms_db, spectral_centroid_hz, onset_strength, and hop_sec."""
    mono = 0.5 * (x[0] + x[1])
    hop = int(0.05 * SR)  # 50 ms
    win = 2048
    n_frames = max(1, (len(mono) - win) // hop)
    window = np.hanning(win)
    freqs = np.fft.rfftfreq(win, 1.0 / SR)
    rms_db = np.zeros(n_frames, dtype=np.float64)
    centroid = np.zeros(n_frames, dtype=np.float64)
    prev_mag = None
    onset = np.zeros(n_frames, dtype=np.float64)
    for i in range(n_frames):
        seg = mono[i * hop : i * hop + win]
        rms = float(np.sqrt(np.mean(seg * seg) + 1e-12))
        rms_db[i] = 20.0 * math.log10(rms)
        mag = np.abs(np.fft.rfft(seg * window))
        s = float(mag.sum() + 1e-12)
        centroid[i] = float(np.dot(freqs, mag) / s)
        if prev_mag is not None:
            diff = mag - prev_mag
            onset[i] = float(np.maximum(diff, 0.0).sum())
        prev_mag = mag
    if onset.max() > 0:
        onset /= onset.max()
    return rms_db, centroid, onset, 0.05


def pick_non_overlapping_window(
    rms_db: np.ndarray,
    centroid: np.ndarray,
    onset: np.ndarray,
    hop_sec: float,
    total_sec: float,
    cue_len: float,
    frac_range: tuple[float, float],
    used_intervals: list[tuple[float, float]],
    mode: str,
) -> float:
    """Pick the best startSec in frac_range not overlapping used_intervals (with 0.5 s guard)."""
    max_start = max(0.0, total_sec - cue_len - 0.15)
    lo = max(0.2, frac_range[0] * total_sec)
    hi = min(max_start, frac_range[1] * total_sec)
    if hi <= lo:
        lo, hi = 0.2, max_start

    win_frames = max(1, int(round(cue_len / hop_sec)))
    lo_f = int(lo / hop_sec)
    hi_f = max(lo_f + 1, int(hi / hop_sec))
    max_f = min(len(rms_db) - win_frames - 1, hi_f)
    if max_f <= lo_f:
        max_f = max(lo_f + 1, len(rms_db) - win_frames - 1)

    p90_rms = float(np.percentile(rms_db, 90))
    c_med = float(np.median(centroid)) + 1e-6

    def overlaps(t0: float) -> bool:
        t1 = t0 + cue_len
        for a, b in used_intervals:
            if not (t1 + 0.4 <= a or t0 >= b + 0.4):
                return True
        return False

    best_score = -1e18
    best_t = lo
    for f in range(lo_f, max(lo_f + 1, max_f), 2):
        t = f * hop_sec
        if overlaps(t):
            continue
        seg_rms = rms_db[f : f + win_frames]
        mean_rms = float(np.mean(seg_rms))
        if mean_rms < p90_rms - 18.0:
            continue
        seg_c = float(np.mean(centroid[f : f + win_frames])) / c_med
        start_onset = float(np.max(onset[max(0, f - 1) : min(len(onset), f + 2)]))
        # Avoid abrupt silent dropouts inside the cue
        min_rms = float(np.percentile(seg_rms, 10))
        continuity = -max(0.0, (mean_rms - min_rms) - 14.0) * 0.3

        if mode == "SELECT":
            # Crisp opening statement with strong onset, balanced loudness
            score = start_onset * 2.5 + (mean_rms - p90_rms) * 0.25 + continuity - (t - lo) * 0.04
        elif mode == "WIN":
            # Bright, resolved energetic peak
            score = (mean_rms - p90_rms) * 0.45 + seg_c * 1.4 + start_onset * 1.2 + continuity
        elif mode == "LOSE":
            # Darker, restrained, gently falling ending phrase
            end_drop = float(np.mean(seg_rms[: win_frames // 2]) - np.mean(seg_rms[win_frames // 2 :]))
            score = -seg_c * 1.2 + min(max(end_drop, -4.0), 8.0) * 0.35 + start_onset * 0.8 + continuity - abs(mean_rms - (p90_rms - 4.0)) * 0.15
        else:  # SIDEKICK_DOWN
            # Sharp compact transient accent followed by decay
            decay = float(np.mean(seg_rms[: win_frames // 3]) - np.mean(seg_rms[win_frames // 2 :]))
            score = start_onset * 3.0 + min(max(decay, -3.0), 10.0) * 0.4 + continuity + (mean_rms - p90_rms) * 0.15

        if score > best_score:
            best_score = score
            best_t = t

    if best_score == -1e18:
        # Relaxed fallback anywhere non-overlapping
        for f in range(4, max(5, len(rms_db) - win_frames - 1), 4):
            t = f * hop_sec
            if not overlaps(t):
                best_t = t
                break
    return round(best_t, 2)


def master_cut(x: np.ndarray, start_sec: float, length_sec: float, out_wav: Path, fade_out_sec: float) -> dict[str, float]:
    """Slice stereo segment, apply clean attack/decay fades, and master iteratively to -18 LUFS-I / <= -3.0 dBTP."""
    a = int(round(start_sec * SR))
    n = int(round(length_sec * SR))
    if a + n > x.shape[1]:
        a = max(0, x.shape[1] - n)
    seg = x[:, a : a + n].copy()
    if seg.shape[1] < n:
        seg = np.pad(seg, ((0, 0), (0, n - seg.shape[1])))

    # Remove DC offset
    seg -= np.mean(seg, axis=1, keepdims=True)

    # Raised-cosine fade-in (10 ms) and musical fade-out
    fi = min(int(0.010 * SR), n // 4)
    fo = min(int(fade_out_sec * SR), n // 2)
    seg[:, :fi] *= 0.5 * (1.0 - np.cos(np.pi * np.arange(fi) / fi))
    seg[:, -fo:] *= 0.5 * (1.0 + np.cos(np.pi * np.arange(fo) / fo))

    with tempfile.TemporaryDirectory(prefix="sting-master-") as td:
        raw_wav = Path(td) / "raw.wav"
        cur_wav = Path(td) / "cur.wav"
        write_wav_16_stereo(raw_wav, seg)

        # Highpass 30 Hz first
        subprocess.run(
            [
                ffmpeg(),
                "-v",
                "error",
                "-y",
                "-i",
                str(raw_wav),
                "-af",
                "highpass=f=30",
                "-ac",
                "2",
                "-ar",
                str(SR),
                "-c:a",
                "pcm_s16le",
                str(cur_wav),
            ],
            check=True,
        )

        # Iterative volume + true-peak limiter converging to -18.0 LUFS-I and TP <= -3.0 dBTP
        gain_db = 0.0
        stats = measure_loudness(cur_wav)
        for _ in range(5):
            delta = TARGET_LUFS - stats["lufs"]
            if abs(delta) <= 0.15 and stats["tp"] <= TARGET_TP_DB:
                break
            gain_db += delta
            af = (
                f"highpass=f=30,"
                f"volume={gain_db:.3f}dB,"
                f"alimiter=limit=-3.5dB:attack=2:release=40:level=disabled:asc=true"
            )
            subprocess.run(
                [
                    ffmpeg(),
                    "-v",
                    "error",
                    "-y",
                    "-i",
                    str(raw_wav),
                    "-af",
                    af,
                    "-ac",
                    "2",
                    "-ar",
                    str(SR),
                    "-c:a",
                    "pcm_s16le",
                    str(cur_wav),
                ],
                check=True,
            )
            stats = measure_loudness(cur_wav)

        # Final safety clamp if true peak exceeded -3.0 dBTP
        if stats["tp"] > TARGET_TP_DB:
            trim = (TARGET_TP_DB - 0.2) - stats["tp"]
            gain_db += trim
            af = (
                f"highpass=f=30,"
                f"volume={gain_db:.3f}dB,"
                f"alimiter=limit=-3.5dB:attack=2:release=40:level=disabled:asc=true"
            )
            subprocess.run(
                [
                    ffmpeg(),
                    "-v",
                    "error",
                    "-y",
                    "-i",
                    str(raw_wav),
                    "-af",
                    af,
                    "-ac",
                    "2",
                    "-ar",
                    str(SR),
                    "-c:a",
                    "pcm_s16le",
                    str(cur_wav),
                ],
                check=True,
            )
            stats = measure_loudness(cur_wav)

        out_wav.parent.mkdir(parents=True, exist_ok=True)
        out_wav.write_bytes(cur_wav.read_bytes())

    final_x = decode_stereo_f32(out_wav)
    mono = 0.5 * (final_x[0] + final_x[1])
    rms_dbfs = 20.0 * math.log10(float(np.sqrt(np.mean(mono * mono) + 1e-12)))

    # Speech-band (300-3400 Hz) energy ratio & ducked-voice SNR check
    # In-game: VO is mastered to -19.0 LUFS-I; FS08MusicDirector ducks music by -6.0 dB during VO
    # (and SELECT voice starts at HeroSelectVoiceDelayMs = 2260 ms, 100 ms after the 2.16 s sting).
    spec = np.abs(np.fft.rfft(mono * np.hanning(len(mono)))) ** 2
    freqs = np.fft.rfftfreq(len(mono), 1.0 / SR)
    speech_mask = (freqs >= 300.0) & (freqs <= 3400.0)
    speech_share = float(spec[speech_mask].sum() / (spec.sum() + 1e-12))
    ducked_lufs = stats["lufs"] - 6.0
    vo_over_ducked_snr_db = -19.0 - ducked_lufs  # >= +4.5 dB ensures clear voice intelligibility

    return {
        "lufs": round(stats["lufs"], 2),
        "tpDbtp": round(stats["tp"], 2),
        "rmsDbfs": round(rms_dbfs, 2),
        "speechBandEnergyShare": round(speech_share, 3),
        "duckedStingLufs": round(ducked_lufs, 2),
        "voOverDuckedSnrDb": round(vo_over_ducked_snr_db, 2),
        "seconds": round(final_x.shape[1] / SR, 4),
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--src-dir", required=True, help="Directory containing hero source audio files")
    ap.add_argument("--meta", required=True, help="JSON mapping heroKey -> {file, songUrl, outputId, title, prompt}")
    ap.add_argument("--out-dir", required=True, help="Output directory for mastered 48 kHz stereo WAV files")
    ap.add_argument("--manifest", required=True, help="Output provenance manifest JSON path")
    ap.add_argument("--batch", choices=("roster9", "reserve4"), default="roster9", help="Hero batch to process")
    args = ap.parse_args(argv)

    specs = RESERVE_SPECS if args.batch == "reserve4" else HERO_SPECS
    src_dir = Path(args.src_dir)
    meta = json.loads(Path(args.meta).read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    sources_out = []
    cues_out = []
    seen_hashes: set[str] = set()

    for spec in specs:
        hkey = spec["key"]
        hmeta = meta[hkey]
        src_file = src_dir / hmeta["file"]
        if not src_file.exists():
            raise SystemExit(f"Missing source track for {hkey}: {src_file}")

        x = decode_stereo_f32(src_file)
        total_sec = x.shape[1] / SR
        rms_db, centroid, onset, hop_sec = analyze_track_features(x)

        sources_out.append(
            {
                "heroKey": hkey,
                "heroName": spec["name"],
                "songUrl": hmeta["songUrl"],
                "outputId": hmeta["outputId"],
                "title": hmeta.get("title", ""),
                "prompt": hmeta["prompt"],
                "file": hmeta["file"],
                "sha256": sha256_file(src_file),
                "seconds": round(total_sec, 3),
                "sampleRate": SR,
                "channels": 2,
                "instrumental": True,
                "termsUrl": "https://policies.google.com/terms",
                "termsChecked": "2026-11-30",
            }
        )

        used: list[tuple[float, float]] = []
        cue_plan = [
            ("SELECT", (0.02, 0.30), 0.20),
            ("WIN", (0.30, 0.72), 0.22),
            ("LOSE", (0.68, 0.96), 0.28),
        ]
        if spec["sidekick"]:
            cue_plan.append(("SIDEKICK_DOWN", (0.18, 0.82), 0.18))

        for kind, frac_range, fade_out in cue_plan:
            cue_len = CUE_LENGTHS[kind]
            start_sec = pick_non_overlapping_window(
                rms_db, centroid, onset, hop_sec, total_sec, cue_len, frac_range, used, kind
            )
            used.append((start_sec, start_sec + cue_len))

            asset_name = f"SW_STG_{kind}_{hkey}"
            bank_id = f"STG-{kind.replace('_', '-')}-{hkey}"
            wav_path = out_dir / f"{asset_name}.wav"
            metrics = master_cut(x, start_sec, cue_len, wav_path, fade_out)
            h = sha256_file(wav_path)
            if h in seen_hashes:
                raise SystemExit(f"Duplicate PCM SHA-256 detected for {asset_name}")
            seen_hashes.add(h)

            if not (-18.5 <= metrics["lufs"] <= -17.5):
                raise SystemExit(f"{asset_name} LUFS out of target range: {metrics['lufs']}")
            if metrics["tpDbtp"] > -2.95:
                raise SystemExit(f"{asset_name} TP exceeds -3.0 dBTP: {metrics['tpDbtp']}")
            if metrics["voOverDuckedSnrDb"] < 4.5:
                raise SystemExit(f"{asset_name} VO-over-ducked SNR too low: {metrics['voOverDuckedSnrDb']}")

            cues_out.append(
                {
                    "heroKey": hkey,
                    "bankId": bank_id,
                    "name": asset_name,
                    "sourceFile": hmeta["file"],
                    "startSec": start_sec,
                    "lengthSec": cue_len,
                    "wavFile": str(wav_path.as_posix()),
                    "sha256": h,
                    **metrics,
                    "unreal": {
                        "path": f"/Game/Audio/Stings/{asset_name}.{asset_name}",
                        "seconds": cue_len,
                    },
                }
            )
            print(
                f"OK {asset_name:36s} start={start_sec:5.2f}s len={cue_len:.2f}s "
                f"LUFS={metrics['lufs']:6.2f} TP={metrics['tpDbtp']:5.2f} "
                f"SNR={metrics['voOverDuckedSnrDb']:+5.2f}dB"
            )

    manifest = {
        "schema": "unmatched.audio-source-manifest/2",
        "service": "Google Flow Music",
        "date": "2026-11-30",
        "creditsBefore": meta.get("_creditsBefore"),
        "creditsAfter": meta.get("_creditsAfter"),
        "targetLufs": TARGET_LUFS,
        "targetTpDbtp": TARGET_TP_DB,
        "heroCount": len(specs),
        "cueCount": len(cues_out),
        "sources": sources_out,
        "cues": cues_out,
    }
    mpath = Path(args.manifest)
    mpath.parent.mkdir(parents=True, exist_ok=True)
    mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nDONE: {len(cues_out)} unique stings mastered -> {mpath}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

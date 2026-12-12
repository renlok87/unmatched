"""ElevenLabs VO batch generator, processor, Wav2Vec2 verifier, and UE manifest builder.

Usage:
  # 1) Generate, finish (-19 LUFS-I, <= -3 dBTP, 48 kHz 16-bit mono), verify with Wav2Vec2, and write manifest + evidence:
  python tools/audio/elevenlabs_vo.py generate \\
      --script docs/game-design/evidence/2026-11-29-blackbeard-pandora/voice-script.tsv \\
      --cast tools/audio/elevenlabs_cast.json \\
      --work-dir C:/tmp/vo-work/b1 \\
      --evidence docs/game-design/evidence/2026-11-29-blackbeard-pandora/voice-production.json \\
      --manifest C:/tmp/vo-work/b1/import-manifest.json

  # 2) After Unreal ue_import_audio.py + ue_verify_audio.py, sync importedSeconds into voice-production.json:
  python tools/audio/elevenlabs_vo.py sync-imported \\
      --verify C:/tmp/vo-work/b1/import-manifest-verify.json \\
      --evidence docs/game-design/evidence/2026-11-29-blackbeard-pandora/voice-production.json

  # 3) Generate S08AudioBankData.inl and S08VoLinesData.inl snippets from a TSV script:
  python tools/audio/elevenlabs_vo.py gen-inl \\
      --script docs/game-design/evidence/.../voice-script.tsv \\
      --cast tools/audio/elevenlabs_cast.json \\
      --out-bank C:/tmp/vo-work/b2/bank.inl \\
      --out-lines C:/tmp/vo-work/b2/lines.inl

API key is read from ELEVENLABS_API_KEY env var or ~/.elevenlabs_api_key. Never printed or logged.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import csv
import difflib
import hashlib
import json
import os
import re
import statistics
import sys
import time
import wave
from pathlib import Path

import numpy as np
import requests
from scipy.signal import resample_poly

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sfx_build as sb  # noqa: E402
import vo_process as vp  # noqa: E402
import voice_metrics as vm  # noqa: E402

SR = 48000
DEFAULT_KEY_FILE = Path.home() / ".elevenlabs_api_key"
API_BASE = "https://api.elevenlabs.io/v1"
LONG_EVENTS = vp.LONG_EVENTS

# Common spoken English words that must NEVER appear in a wordless effort's ASR output.
FORBIDDEN_EFFORT_WORDS = {
    "SILENCE", "GRUNT", "GRUNTS", "PAIN", "EXHALE", "INHALE", "GROAN", "GROANS",
    "SHARP", "HEAVY", "BRIEF", "SHORT", "QUIET", "COLLAPSE", "COLLAPSES", "SIGH",
    "BREATH", "HELLO", "STOP", "HELP", "WAIT", "YEAH", "WHAT", "THE", "AND", "FOR",
    "YOU", "THAT", "THIS", "WITH", "FROM", "HAVE", "NOT", "ARE", "BUT", "ALL",
}


def load_api_key() -> str:
    env = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if env:
        return env
    if DEFAULT_KEY_FILE.is_file():
        key = DEFAULT_KEY_FILE.read_text(encoding="utf-8").strip()
        if key:
            return key
    raise SystemExit(f"ElevenLabs API key not found in ELEVENLABS_API_KEY or {DEFAULT_KEY_FILE}")


def read_script_tsv(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        for row in reader:
            speaker = (row.get("speaker") or "").strip()
            event = (row.get("event") or "").strip()
            take = (row.get("take") or "").strip()
            en = (row.get("en") or "").strip()
            ru = (row.get("ru") or "").strip()
            direction = (row.get("direction") or "").strip()
            if not speaker or not event or not take:
                continue
            line_id = f"{speaker}-{event}-{take}"
            sw_name = "SW_VO_" + line_id.replace("-", "_")
            rows.append({
                "id": line_id,
                "speaker": speaker,
                "event": event,
                "take": take,
                "en": en,
                "ru": ru,
                "direction": direction,
                "sw_name": sw_name,
                "wordless": not bool(en),
            })
    return rows


def normalize_asr(text: str) -> str:
    t = text.upper()
    t = t.replace("\u2019", "'").replace("\u2018", "'").replace("`", "'")
    # Expand common contractions symmetrically so Wav2Vec2 minor apostrophe differences don't skew similarity
    t = re.sub(r"[^A-Z0-9' ]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def script_similarity(expected_en: str, recognized: str) -> float:
    a = normalize_asr(expected_en)
    b = normalize_asr(recognized)
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    # Compare both with apostrophes and without apostrophes, take the higher clean match
    r1 = difflib.SequenceMatcher(None, a, b).ratio()
    r2 = difflib.SequenceMatcher(None, a.replace("'", ""), b.replace("'", "")).ratio()
    return round(max(r1, r2), 4)


def effort_is_clean(recognized: str) -> tuple[bool, str]:
    norm = normalize_asr(recognized)
    if not norm:
        return True, "empty"
    tokens = norm.split()
    for tok in tokens:
        if tok in FORBIDDEN_EFFORT_WORDS:
            return False, f"forbidden_word:{tok}"
    alpha_only = re.sub(r"[^A-Z]", "", norm)
    # Allow brief non-lexical vocalizations like "AH", "H AH", "UH", "OH", "HA", "GAH", "GRH", "H", "NGH"
    if len(tokens) > 3 or len(alpha_only) > 7:
        return False, f"too_verbal:{norm}"
    return True, "vocal_only"


def write_pcm48k_wav(path: Path, pcm_bytes: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm_bytes)


def read_wav_float64(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        assert wf.getnchannels() == 1 and wf.getsampwidth() == 2 and wf.getframerate() == SR
        raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
    return raw.astype(np.float64) / 32768.0


def file_and_pcm_sha256(wav_path: Path) -> tuple[str, str, float]:
    file_hash = hashlib.sha256(wav_path.read_bytes()).hexdigest()
    with wave.open(str(wav_path), "rb") as wf:
        frames = wf.readframes(wf.getnframes())
        seconds = wf.getnframes() / float(wf.getframerate())
    pcm_hash = hashlib.sha256(frames).hexdigest()
    return file_hash, pcm_hash, seconds


def call_elevenlabs_tts(
    api_key: str,
    voice_id: str,
    text: str,
    model_id: str,
    voice_settings: dict | None,
    output_format: str = "pcm_48000",
) -> tuple[bytes, dict]:
    url = f"{API_BASE}/text-to-speech/{voice_id}?output_format={output_format}"
    headers = {"xi-api-key": api_key, "Content-Type": "application/json"}
    payload: dict = {"text": text, "model_id": model_id}
    if voice_settings:
        payload["voice_settings"] = voice_settings
    backoff = 2.0
    for attempt in range(1, 7):
        resp = requests.post(url, headers=headers, json=payload, timeout=60)
        if resp.status_code == 200:
            meta = {
                "request_id": resp.headers.get("request-id", ""),
                "character_cost": int(resp.headers.get("character-cost") or 0),
                "model_id": model_id,
                "voice_id": voice_id,
                "prompt_text": text,
            }
            return resp.content, meta
        if resp.status_code in (409, 429, 500, 502, 503, 504) and attempt < 6:
            time.sleep(backoff)
            backoff = min(backoff * 2.0, 20.0)
            continue
        raise RuntimeError(f"ElevenLabs HTTP {resp.status_code}: {resp.text[:300]}")
    raise RuntimeError("ElevenLabs TTS retries exhausted")


def finish_and_measure(raw_wav: Path, final_wav: Path, limit_s: float) -> dict:
    import subprocess
    import tempfile

    x = read_wav_float64(raw_wav)
    if len(x) < int(0.05 * SR):
        raise ValueError("raw audio too short (< 50 ms)")
    # Trim silence, shorten long inner pauses, fit duration limit, high-pass, gentle voice compression, fade
    a, b = sb.trim(x, 45), vp.trim_rms(x, 45)
    x = b if len(a) - len(b) > 0.1 * SR else a
    x = vp.shorten_pauses(x)
    if limit_s and len(x) / SR > limit_s:
        x = vp.tempo(x, min(1.2, (len(x) / SR) / limit_s))
    x = sb.filt(x, "highpass", 80)
    x = vp.compress(x, thresh_db=-18, ratio=3.5)
    x = sb.fade(x, 0.005, 0.025)
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.5

    final_wav.parent.mkdir(parents=True, exist_ok=True)
    # Converge cleanly to -19.0 LUFS-I with lookahead true-peak limiter at -3.5 dBTP (<= -3.0 dBTP guaranteed)
    with tempfile.TemporaryDirectory() as td:
        tmp_in = Path(td) / "in.wav"
        sb.write_wav16(final_wav, x)
        m = vm.metrics(final_wav)
        for _ in range(4):
            lufs_i = float(m["I"])
            tp = float(m["TP"])
            if abs(lufs_i - (-19.0)) <= 0.15 and tp <= -3.05:
                break
            gain_db = -19.0 - lufs_i if lufs_i > -60.0 else 0.0
            gain_db = max(-18.0, min(18.0, gain_db))
            tmp_in.write_bytes(final_wav.read_bytes())
            af = f"volume={gain_db:.3f}dB,alimiter=limit=-3.5dB:attack=2:release=40:level=disabled:asc=true"
            subprocess.run(
                [sb.ffmpeg(), "-v", "error", "-y", "-i", str(tmp_in),
                 "-af", af, "-ac", "1", "-ar", str(SR), "-sample_fmt", "s16", str(final_wav)],
                check=True,
            )
            m = vm.metrics(final_wav)
        if float(m["TP"]) > -3.0:
            y = read_wav_float64(final_wav) * (10.0 ** ((-3.2 - float(m["TP"])) / 20.0))
            sb.write_wav16(final_wav, y)
            m = vm.metrics(final_wav)
    return m


def get_subscription_count(api_key: str) -> dict:
    r = requests.get(f"{API_BASE}/user/subscription", headers={"xi-api-key": api_key}, timeout=20)
    if r.ok:
        d = r.json()
        return {"character_count": d.get("character_count"), "character_limit": d.get("character_limit"), "tier": d.get("tier")}
    return {}


def build_prompt(row: dict, vcfg: dict, attempt: int, default_model: str, fallback_model: str) -> tuple[str, str]:
    # Opt in per speaker. Older sheets use the direction column for notes.
    # For efforts it contains the full vocalization, never a subtitle.
    if attempt == 1 and vcfg.get("use_script_directions"):
        direction = row["direction"].strip()
        tags = r"(?:\[[^\s\[\]][^\[\]\r\n]*\] *)+"
        effort = r"[^\[\]\r\n]+" if row["wordless"] else ""
        if not re.fullmatch(tags + effort, direction):
            raise ValueError(f"Invalid ElevenLabs direction for {row['id']}")
        prompt = direction if row["wordless"] else f"{direction} {row['en']}"
        return prompt, vcfg.get("model_id", default_model)
    if row["wordless"]:
        prompts = (vcfg.get("effort_prompts") or {}).get(row["event"]) or ["[sharp grunt] Hah!", "Ngh!", "Agh!"]
        prompt = prompts[(attempt - 1) % len(prompts)]
        # On final attempt try fallback_model without bracket tags if v4 struggled
        if attempt >= 4:
            bare = re.sub(r"\[[^\]]*\]\s*", "", prompt).strip() or "Agh!"
            return bare, fallback_model
        return prompt, vcfg.get("model_id", default_model)
    else:
        tag = (vcfg.get("style_tag") or "").strip()
        if attempt == 1 and tag:
            return f"{tag} {row['en']}", vcfg.get("model_id", default_model)
        elif attempt == 2:
            return row["en"], vcfg.get("model_id", default_model)
        elif attempt == 3:
            return row["en"], fallback_model
        else:
            # Slight pacing hint without altering words
            return row["en"], default_model


def cmd_generate(args: argparse.Namespace) -> int:
    api_key = load_api_key()
    cast_data = json.loads(Path(args.cast).read_text(encoding="utf-8"))
    default_model = cast_data.get("default_model", "eleven_v4")
    fallback_model = cast_data.get("fallback_model", "eleven_multilingual_v2")
    output_format = cast_data.get("output_format", "pcm_48000")
    voices = cast_data["voices"]

    rows = read_script_tsv(Path(args.script))
    if args.speakers:
        wanted = {s.strip().upper() for s in args.speakers.split(",") if s.strip()}
        rows = [r for r in rows if r["speaker"] in wanted]
    if not rows:
        raise SystemExit("No script rows found")

    for r in rows:
        if r["speaker"] not in voices:
            raise SystemExit(f"Speaker {r['speaker']} missing from {args.cast}")

    work_dir = Path(args.work_dir)
    raw_dir = work_dir / "raw"
    final_dir = work_dir / "final"
    meta_dir = work_dir / "meta"
    for d in (raw_dir, final_dir, meta_dir):
        d.mkdir(parents=True, exist_ok=True)

    sub_before = get_subscription_count(api_key)
    print(f"Loaded {len(rows)} script lines. Subscription before: {sub_before}", flush=True)

    # Load Wav2Vec2 once on main thread (quiet progress bars)
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    os.environ.setdefault("TQDM_DISABLE", "1")
    from transformers import pipeline as hf_pipeline
    from transformers.utils import logging as hf_logging
    hf_logging.set_verbosity_error()
    asr = hf_pipeline("automatic-speech-recognition", model="facebook/wav2vec2-base-960h")

    def run_asr(wav_path: Path) -> str:
        x = read_wav_float64(wav_path).astype(np.float32)
        x16 = resample_poly(x, 1, 3).astype(np.float32)
        return asr({"array": x16, "sampling_rate": 16000})["text"].strip()

    def limit_for(row: dict) -> float:
        return 3.0 if any(row["event"].startswith(e) for e in LONG_EVENTS) else 2.0

    # Phase 1: Generate missing takes concurrently
    def gen_one(row: dict, attempt: int) -> dict:
        vcfg = voices[row["speaker"]]
        prompt, model_id = build_prompt(row, vcfg, attempt, default_model, fallback_model)
        raw_wav = raw_dir / f"{row['sw_name']}_t{attempt}.wav"
        meta_path = meta_dir / f"{row['sw_name']}.json"
        pcm, meta = call_elevenlabs_tts(
            api_key=api_key,
            voice_id=vcfg["voice_id"],
            text=prompt,
            model_id=model_id,
            voice_settings=vcfg.get("voice_settings"),
            output_format=output_format,
        )
        write_pcm48k_wav(raw_wav, pcm)
        final_wav = final_dir / f"{row['sw_name']}.wav"
        metrics = finish_and_measure(raw_wav, final_wav, limit_for(row))
        info = {
            "attempt": attempt,
            "raw_wav": str(raw_wav),
            "final_wav": str(final_wav),
            "meta": meta,
            "metrics": metrics,
        }
        meta_path.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
        return info

    pending = []
    for r in rows:
        final_wav = final_dir / f"{r['sw_name']}.wav"
        meta_path = meta_dir / f"{r['sw_name']}.json"
        if args.reprocess and meta_path.is_file():
            info = json.loads(meta_path.read_text(encoding="utf-8"))
            raw_wav = Path(info["raw_wav"])
            if raw_wav.is_file():
                info["metrics"] = finish_and_measure(raw_wav, final_wav, limit_for(r))
                meta_path.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
                continue
        if args.force or not (final_wav.is_file() and meta_path.is_file()):
            pending.append(r)

    if pending:
        # Warm up first line of each speaker sequentially so ElevenLabs auto-adds shared voices without 409 conflict
        warmed: set[str] = set()
        warmup_rows, rest_rows = [], []
        for r in pending:
            if r["speaker"] not in warmed:
                warmed.add(r["speaker"])
                warmup_rows.append(r)
            else:
                rest_rows.append(r)
        print(f"Warming up {len(warmup_rows)} voice(s), then generating {len(rest_rows)} takes with {args.workers} workers...", flush=True)
        for r in warmup_rows:
            info = gen_one(r, 1)
            print(f"  warmed {r['speaker']} ({r['id']}, dur={info['metrics']['seconds']}s, I={info['metrics']['I']}, TP={info['metrics']['TP']})", flush=True)
        if rest_rows:
            with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
                futs = {pool.submit(gen_one, r, 1): r for r in rest_rows}
                done = len(warmup_rows)
                for fut in concurrent.futures.as_completed(futs):
                    r = futs[fut]
                    info = fut.result()
                    done += 1
                    if done % 10 == 0 or done == len(pending):
                        print(f"  generated {done}/{len(pending)} (last={r['id']}, dur={info['metrics']['seconds']}s, I={info['metrics']['I']}, TP={info['metrics']['TP']})", flush=True)

    # Phase 2: Verify every clip with Wav2Vec2 + voice_metrics, auto-retake defects up to max_retries
    results: dict[str, dict] = {}
    total_retakes = 0

    for idx, r in enumerate(rows, 1):
        meta_path = meta_dir / f"{r['sw_name']}.json"
        info = json.loads(meta_path.read_text(encoding="utf-8"))
        final_wav = Path(info["final_wav"])
        best_candidate = None  # (score_tuple, info_dict, recognized, sim)

        attempt = info["attempt"]
        while True:
            m = info["metrics"]
            rec = run_asr(final_wav)
            lim = limit_for(r)
            dur_ok = m["seconds"] >= 0.20 and m["speech_s"] <= lim + 0.65
            pause_ok = not m["long_pause"]
            tp_ok = float(m["TP"]) <= -2.95 and not m["clipped"]
            lufs_ok = -20.5 <= float(m["I"]) <= -17.5

            if r["wordless"]:
                clean, reason = effort_is_clean(rec)
                sim = None
                passed = clean and dur_ok and pause_ok and tp_ok and lufs_ok
                rank = (int(passed), int(clean), int(dur_ok and tp_ok), -abs(float(m["I"]) + 19.0))
            else:
                sim = script_similarity(r["en"], rec)
                passed = sim >= args.min_similarity and dur_ok and pause_ok and tp_ok and lufs_ok
                rank = (int(passed), sim, int(dur_ok and tp_ok), -abs(float(m["I"]) + 19.0))

            if best_candidate is None or rank > best_candidate[0]:
                # Snapshot best final wav bytes in case a retry is worse
                best_candidate = (rank, info, rec, sim, final_wav.read_bytes())

            if passed or args.no_retake or attempt >= args.max_retries:
                # Restore best candidate if last retry wasn't best
                if best_candidate[1]["attempt"] != info["attempt"]:
                    final_wav.write_bytes(best_candidate[4])
                    info = best_candidate[1]
                    rec = best_candidate[2]
                    sim = best_candidate[3]
                    meta_path.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
                if not passed:
                    print(f"  WARN {r['id']} after {attempt} tries: sim={sim} rec={rec!r} m={info['metrics']}", flush=True)
                break

            attempt += 1
            total_retakes += 1
            print(f"  RETAKE {r['id']} (try {attempt}): prev sim={sim} rec={rec!r} dur={m['seconds']}s TP={m['TP']}", flush=True)
            info = gen_one(r, attempt)

        src_sha, pcm_sha, exact_s = file_and_pcm_sha256(final_wav)
        vcfg = voices[r["speaker"]]
        folder = vcfg["folder"]
        sw_obj = f"/Game/Audio/VO/{folder}/{r['sw_name']}.{r['sw_name']}"
        results[r["id"]] = {
            "id": r["id"],
            "soundWave": sw_obj,
            "source": f"{r['sw_name']}.wav",
            "seconds": exact_s,
            "sourceSha256": src_sha,
            "pcmSha256": pcm_sha,
            "importedSeconds": None,
            "fighter": r["speaker"],
            "voice": vcfg["voice_name"],
            "voiceId": vcfg["voice_id"],
            "modelId": info["meta"]["model_id"],
            "requestId": info["meta"]["request_id"],
            "characterCost": info["meta"].get("character_cost", 0),
            "attempt": info["attempt"],
            "lufs": info["metrics"]["I"],
            "truePeakDb": info["metrics"]["TP"],
            "speechSeconds": info["metrics"]["speech_s"],
            "maxPauseSeconds": info["metrics"]["max_pause_s"],
            "f0Median": info["metrics"]["f0_median"],
            "recognition": "" if r["wordless"] else rec,
            "rawEffortRecognition": rec if r["wordless"] else None,
            "scriptSimilarity": None if r["wordless"] else sim,
            "verification": "Wav2Vec2 on the final WAV",
        }

    # Verify unique PCM SHA-256 across all clips
    pcm_hashes = [c["pcmSha256"] for c in results.values()]
    if len(set(pcm_hashes)) != len(pcm_hashes):
        raise SystemExit(f"DUPLICATE PCM SHA-256 detected! unique={len(set(pcm_hashes))} total={len(pcm_hashes)}")

    # Write UE import manifest
    manifest = []
    for r in rows:
        vcfg = voices[r["speaker"]]
        manifest.append({
            "src": str((final_dir / f"{r['sw_name']}.wav").resolve()).replace("\\", "/"),
            "dest": f"/Game/Audio/VO/{vcfg['folder']}",
            "name": r["sw_name"],
            "loop": False,
        })
    manifest_path = Path(args.manifest)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Write voice-production.json
    sub_after = get_subscription_count(api_key)
    clips = [results[r["id"]] for r in rows]
    for c in clips:
        if c["rawEffortRecognition"] is None:
            del c["rawEffortRecognition"]
    used_voices = {}
    for r in rows:
        if r["speaker"] not in used_voices:
            used_voices[r["speaker"]] = f"{voices[r['speaker']]['voice_name']} ({voices[r['speaker']]['voice_id']})"
    spoken_clips = [c for c in clips if c["scriptSimilarity"] is not None]
    wordless_clips = [c for c in clips if c["scriptSimilarity"] is None]
    sims = [c["scriptSimilarity"] for c in spoken_clips]
    lufs_vals = [c["lufs"] for c in clips]
    tp_vals = [c["truePeakDb"] for c in clips]

    evidence = {
        "service": f"ElevenLabs API ({default_model})",
        "terms": cast_data.get("terms_url", "https://elevenlabs.io/terms-of-use"),
        "voices": used_voices,
        "pcmFormat": "48000 Hz, mono, signed 16-bit PCM",
        "spoken": len(spoken_clips),
        "wordless": len(wordless_clips),
        "totalClips": len(clips),
        "uniquePcmSha256": len(set(pcm_hashes)),
        "retakes": total_retakes,
        "subscriptionBefore": sub_before,
        "subscriptionAfter": sub_after,
        "summary": {
            "similarityMin": min(sims) if sims else None,
            "similarityMedian": round(statistics.median(sims), 4) if sims else None,
            "lufsMin": min(lufs_vals),
            "lufsMax": max(lufs_vals),
            "truePeakMaxDb": max(tp_vals),
        },
        "clips": clips,
    }
    ev_path = Path(args.evidence)
    ev_path.parent.mkdir(parents=True, exist_ok=True)
    ev_path.write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("\n=== GENERATION SUMMARY ===", flush=True)
    print(json.dumps({
        "total": len(clips),
        "spoken": len(spoken_clips),
        "wordless": len(wordless_clips),
        "uniquePcmSha256": len(set(pcm_hashes)),
        "retakes": total_retakes,
        **evidence["summary"],
        "subscriptionAfter": sub_after,
    }, indent=2), flush=True)
    low_sim = [c for c in spoken_clips if c["scriptSimilarity"] < args.min_similarity]
    if low_sim:
        print(f"\nLOW SIMILARITY ({len(low_sim)}):")
        for c in low_sim:
            print(f"  {c['id']}: sim={c['scriptSimilarity']} rec={c['recognition']!r}")
    return 0


def cmd_sync_imported(args: argparse.Namespace) -> int:
    ver = json.loads(Path(args.verify).read_text(encoding="utf-8"))
    if ver.get("problems", 1) != 0:
        raise SystemExit(f"UE verify reported {ver.get('problems')} problems: {ver.get('details')}")
    durations = ver.get("durations") or {}
    ev_path = Path(args.evidence)
    ev = json.loads(ev_path.read_text(encoding="utf-8"))
    missing = 0
    mismatches = 0
    for c in ev["clips"]:
        obj_no_dot = c["soundWave"].split(".")[0]
        dur = durations.get(obj_no_dot)
        if dur is None:
            missing += 1
            print(f"  MISSING duration for {obj_no_dot}")
            continue
        c["importedSeconds"] = dur
        if abs(dur - c["seconds"]) > 0.05:
            mismatches += 1
            print(f"  DURATION MISMATCH {c['id']}: wav={c['seconds']:.4f} ue={dur:.4f}")
    ev_path.write_text(json.dumps(ev, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Synced {len(ev['clips']) - missing}/{len(ev['clips'])} importedSeconds (missing={missing}, mismatches={mismatches})")
    return 1 if (missing or mismatches) else 0


def cpp_escape_ascii(text: str) -> str:
    return json.dumps(text, ensure_ascii=True)[1:-1]


def cmd_gen_inl(args: argparse.Namespace) -> int:
    cast_data = json.loads(Path(args.cast).read_text(encoding="utf-8"))
    voices = cast_data["voices"]
    rows = read_script_tsv(Path(args.script))
    if args.speakers:
        wanted = {s.strip().upper() for s in args.speakers.split(",") if s.strip()}
        rows = [r for r in rows if r["speaker"] in wanted]

    bank_order: list[tuple[str, str]] = []
    bank_map: dict[tuple[str, str], list[str]] = {}
    line_strs: list[str] = []

    for r in rows:
        folder = voices[r["speaker"]]["folder"]
        sw = r["sw_name"]
        obj = f"/Game/Audio/VO/{folder}/{sw}.{sw}"
        key = (r["speaker"], r["event"])
        if key not in bank_map:
            bank_order.append(key)
            bank_map[key] = []
        bank_map[key].append(obj)
        en_esc = cpp_escape_ascii(r["en"])
        ru_esc = cpp_escape_ascii(r["ru"])
        line_strs.append(
            f'S08_VO_LINE(TEXT("{r["id"]}"), TEXT("{r["speaker"]}"), TEXT("{r["event"]}"), '
            f'TEXT("{en_esc}"), TEXT("{ru_esc}"), TEXT("{obj}"))'
        )

    bank_strs = []
    for spk, ev in bank_order:
        joined = "|".join(bank_map[(spk, ev)])
        bank_strs.append(f'S08_AUDIO_BANK(TEXT("VO-{spk}-{ev}"), TEXT("{joined}"))')

    Path(args.out_bank).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_bank).write_text("\n".join(bank_strs) + "\n", encoding="utf-8")
    Path(args.out_lines).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_lines).write_text("\n".join(line_strs) + "\n", encoding="utf-8")
    print(f"Generated {len(bank_strs)} bank rows -> {args.out_bank}, {len(line_strs)} VO lines -> {args.out_lines}")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate")
    g.add_argument("--script", required=True)
    g.add_argument("--cast", default="tools/audio/elevenlabs_cast.json")
    g.add_argument("--work-dir", required=True)
    g.add_argument("--evidence", required=True)
    g.add_argument("--manifest", required=True)
    g.add_argument("--speakers", help="Comma-separated speaker keys to include")
    g.add_argument("--workers", type=int, default=3)
    g.add_argument("--max-retries", type=int, default=4)
    g.add_argument("--min-similarity", type=float, default=0.88)
    g.add_argument("--force", action="store_true")
    g.add_argument("--reprocess", action="store_true", help="Re-run DSP mastering on existing raw WAVs without new API calls")
    g.add_argument("--no-retake", action="store_true", help="Skip API retakes during verification")
    g.set_defaults(func=cmd_generate)

    s = sub.add_parser("sync-imported")
    s.add_argument("--verify", required=True)
    s.add_argument("--evidence", required=True)
    s.set_defaults(func=cmd_sync_imported)

    i = sub.add_parser("gen-inl")
    i.add_argument("--script", required=True)
    i.add_argument("--cast", default="tools/audio/elevenlabs_cast.json")
    i.add_argument("--speakers")
    i.add_argument("--out-bank", required=True)
    i.add_argument("--out-lines", required=True)
    i.set_defaults(func=cmd_gen_inl)

    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

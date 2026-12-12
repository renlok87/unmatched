"""Shared 24 Hz editorial clock. Source clips are never retimed."""

from red_design import CLIPS

STEPS = ("Idle", "WalkCycle", "LungeAttack", "HitReact", "DefenseBlock", "DeathSettle", "Victory")
FPS = 24
HOLD = {"DeathSettle": 21, "Victory": 3}


def timeline():
    frames, chapters = [], []
    for name in STEPS:
        n = CLIPS[name]["frames"]
        start = len(frames)
        for _ in range(2 if name == "WalkCycle" else 1):
            frames.extend((name, f) for f in range(n))
        frames.extend((name, n + f) for f in range(HOLD.get(name, 0)))
        chapters.append((name, start, len(frames)))
    return frames, chapters


def effects(name, f):
    t = f / FPS
    pulse = (1.0 if t < 0.07 else 0.65 * max(0, 1 - (t - 0.07) / 0.43)) if name == "HitReact" else 0
    ash = max(0, min(1, (t - CLIPS[name]["frames"] / FPS - 0.3) / 0.5)) if name == "DeathSettle" else 0
    arc = {5: 0.29, 6: 0.72, 7: 1, 8: 0.61, 9: 0.23}.get(f, 0) if name == "LungeAttack" else 0
    return pulse, ash, arc

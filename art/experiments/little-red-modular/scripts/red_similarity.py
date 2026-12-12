"""Compare each new recording with all other Little Red takes, including legacy voice.

Use energy-normalized full cross-correlation so moving a single take or reversing
its polarity cannot turn it into a nominally different one. Different readings
of the same words may be similar, this check only rejects near-identical waves.
"""

from collections import Counter
import hashlib
import json
import numpy as np
from scipy.fft import rfft, irfft, next_fast_len

from red_audio_check import AUDIO, ROOT, imported, pcm
from red_output import write_text


def compare():
    _, lines, proof = imported()
    takes = json.loads((AUDIO / "performance.json").read_bytes())["takes"]
    samples = {}
    kinds = {}

    def read(key, path, kind, expected):
        data = pcm(path)
        assert hashlib.sha256(data).hexdigest() == expected
        x = np.frombuffer(data, dtype="<i2").astype(np.float64)
        power = np.sqrt(np.sum(x * x))
        if power <= 0 or not np.isfinite(power) or key in samples:
            raise ValueError(key)
        samples[key] = x / power
        kinds[key] = kind

    for take in takes:
        read(take["name"], AUDIO / take["file"], take["kind"], take["pcm_sha256"])
    for row in lines.values():
        if row["package"] in proof["preserved"]:
            name = row["name"]
            read(
                name,
                ROOT / "scratch/voice-reference" / (name + ".wav"),
                "legacy",
                proof["voice_reference"][name]["pcm_sha256"],
            )
    assert Counter(kinds.values()) == {"legacy": 42, "VO": 33, "SFX": 33}
    length = next_fast_len(2 * max(map(len, samples.values())) - 1, real=True)
    freq = {k: rfft(x, n=length) for k, x in samples.items()}
    counts = Counter()
    worst = {}
    maxima = {}
    for a, first in freq.items():
        if kinds[a] == "legacy":
            continue
        for b, second in freq.items():
            if a == b:
                continue
            group = "/".join(sorted((kinds[a], kinds[b])))
            if kinds[b] != "legacy" and b < a:
                continue
            corr = irfft(first * second.conj(), n=length)
            i = int(np.argmax(np.abs(corr)))
            peak = round(float(abs(corr[i])), 6)
            entry = dict(a=a, b=b, max_abs=peak, lag_samples=(i if i <= length // 2 else i - length))
            if peak >= 0.88:
                raise ValueError(("Repeated take", entry))
            counts[group] += 1
            if group not in worst or peak > worst[group]["max_abs"]:
                worst[group] = entry
            for k, other in ((a, b), (b, a)):
                if kinds[k] != "legacy" and (k not in maxima or peak > maxima[k]["max_abs"]):
                    maxima[k] = dict(nearest=other, max_abs=peak)
    assert sum(counts.values()) == 66 * 65 // 2 + 66 * 42 and len(maxima) == 66
    result = dict(
        status="PASS",
        method="Full 48000 Hz mono PCM, absolute cross-correlation at all shifts divided by the two L2 norms. Unique pairs touching a new master only.",
        limit=0.88,
        manifest_sha256=proof["manifest_sha256"],
        pairs=sum(counts.values()),
        counts=dict(counts),
        maxima=worst,
        nearest=maxima,
    )
    write_text(
        ROOT / "work/take_similarity.json",
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print("Compared", result["pairs"], "pairs", {k: v["max_abs"] for k, v in worst.items()})


if __name__ == "__main__":
    compare()

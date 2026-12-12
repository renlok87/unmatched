"""Update the offline sound browser from the two client recordings and the source reel."""

import argparse
import json
import wave
from match_manifest import get, ROOT, require, sha

FOLDER = ROOT / "gameplay"
HTML = FOLDER / "listen.html"
LABELS = {
    "SELECT": "Выбор героя",
    "MATCH-START": "Начало партии",
    "MATCHUP-MUHAMMADALI": "Встреча с Мухаммедом Али",
    "TURN-START": "Начало хода",
    "ABILITY": "Способность",
    "CARD-JKD": "Jeet Kune Do",
    "CARD-WATER": "Карта",
    "SCHEME": "Приём",
    "ATTACK": "Атака",
    "DEFEND": "Защита",
    "HURT": "Получен урон",
    "HURT-BIG": "Сильный удар",
    "LOW-HP": "Мало здоровья",
    "ENEMY-DOWN": "Противник побеждён",
    "IDLE": "Ожидание",
    "VICTORY": "Победа",
    "DEFEAT": "Поражение",
    "DEATH": "Последний выдох",
    "step": "Шаг и поворот",
    "lunge": "Выпад",
    "hit": "Контакт",
    "block": "Блок",
    "death": "Падение",
    "jkd": "Jeet Kune Do",
    "water": "Be Like Water",
    "inch": "One-Inch Punch",
}
START = '<script id="tracks" type="application/json">'
END = "</script>"


def source():
    dialog = json.loads((FOLDER / "dialogue.json").read_bytes())
    effects = get("foley.json")
    mix = json.loads((FOLDER / "mixer.json").read_bytes())

    def track(name, digest):
        file = FOLDER / name
        require(sha(file) == digest, name)
        with wave.open(str(file), "rb") as wav:
            return {"file": name, "seconds": round(wav.getnframes() / wav.getframerate(), 6), "clips": []}

    lines = track("dialogue.wav", dialog["preview_sha256"])
    direct = track("bruce_lee_foley.wav", effects["preview"]["sha256"])
    master = track("board_mix.wav", mix["mix_sha256"])

    def insert(data, label, start, duration, en, ru, rate=48000):
        require(0 <= start < start + duration <= data["seconds"] * rate + 1, label)
        data["clips"].append([round(start / rate, 6), round(duration / rate, 6), label, en, ru])

    for code, d in dialog["lines"].items():
        title = LABELS[d["event"]]
        if d["event"] == "CARD-WATER":
            title = "Be Like Water" if code.endswith("-01") else "One-Inch Punch"
        insert(lines, title, d["start"], d["frames"], d["en"] or "Без слов", d["ru"])
    items = {
        wave["name"]: (g["event"], wave["samples"]) for g in effects["banks"].values() for wave in g["waves"]
    }
    for rec in effects["preview"]["sequence"]:
        name = rec["name"]
        event, samples = items[name]
        insert(direct, "Исходник " + name[-2:], rec["start_sample"], samples, LABELS[event], "")
    # Keep the game timing, including the common layers and the delay on scheme cards.
    starts = [round(c["offset_samples"] / mix["onsets_rate"] * 48000) for c in mix["events"]]
    for i, c in enumerate(mix["events"]):
        event = c["event"]
        if event == "inch":
            starts[i] -= round(0.53 * 48000)
        else:
            starts[i] = min(starts[i], c.get("overlap", {}).get("offset_samples", starts[i])) - int(
                0.045 * 48000
            )
    for i, c in enumerate(mix["events"]):
        end = starts[i + 1] if i + 1 < len(starts) else int(master["seconds"] * 48000)
        insert(master, "В игре " + c["name"][-2:], starts[i], end - starts[i], LABELS[c["event"]], "")
    score = json.loads((FOLDER / "stings.json").read_bytes())
    music = track("stings.wav", score["preview_sha256"])
    for cue in score["clips"]:
        insert(music, "Google Flow Music", cue["start"], cue["frames"], cue["label"], "")
    return [lines, direct, master, music]


def update(check=True):
    text = HTML.read_text(encoding="utf8")
    prefix, rest = text.split(START)
    _, suffix = rest.split(END, 1)
    data = json.dumps(source(), ensure_ascii=False, indent=None, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    revised = prefix + START + data + END + suffix
    if check:
        require(text == revised, "Stale listening index")
    elif text != revised:
        HTML.write_text(revised, encoding="utf8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    update(parser.parse_args().check)

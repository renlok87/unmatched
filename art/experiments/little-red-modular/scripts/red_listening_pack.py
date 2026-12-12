"""Assemble an offline, searchable review copy of the separate new recordings and synced stems."""

from collections import defaultdict
from pathlib import Path
from array import array
import base64
import csv
import hashlib
import io
import json
import shutil
import sys
import wave
import zipfile

R = Path(__file__).resolve().parents[1]
B = R / "audio"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def copyfilechecked(p, q):
    if q == p:
        return
    q.parent.mkdir(parents=True, exist_ok=True)
    if not q.exists() or sha(p) != sha(q):
        shutil.copyfile(p, q)
    assert sha(p) == sha(q)


def plot(f):
    with wave.open(str(f), "rb") as w:
        assert (w.getnchannels(), w.getframerate(), w.getsampwidth()) == (1, 48000, 2)
        pcm = array("h", w.readframes(w.getnframes()))
        if sys.byteorder == "big":
            pcm.byteswap()
    full = max(map(abs, pcm))
    return [
        max(1, round(27 * max(map(abs, pcm[i * len(pcm) // 120 : (i + 1) * len(pcm) // 120])) / full))
        for i in range(120)
    ]


DESCRIPTIONS = {
    "step": [
        "Мягкий шаг по дереву",
        "Приглушённый шаг и шорох льна",
        "Мягкий стук по доске",
        "Короткий шаг со скрипом ремешка",
        "Шорох подошвы",
    ],
    "swing": ["Свист и взмах рукава", "Рывок тяжёлого плаща", "Быстрый свист воздуха"],
    "impact": ["Резкий треск дуба", "Низкий удар и хруст", "Треск с металлическим отзвуком"],
    "parry": ["Звонкий лязг", "Короткий звон металла"],
    "settle": ["Тяжёлый плащ и опрокинутая корзинка", "Шорох ткани и глухой стук"],
    "basket": ["Открывается плетёная крышка", "Деревянный жетон в корзинке", "Сухой щелчок замочка"],
    "idle": ["Шорох хлопкового рукава", "Скрип кожаного ремешка"],
    "reaction": ["Бронзовая застёжка на вороте", "Шнуровка и шерсть", "Рывок рукава и стук ручки"],
    "victory": ["Взмах плаща и перезвон", "Два восходящих колокольчика"],
    "defeat": ["Скрип закрывающейся крышки", "Застёжка на осевшем плаще"],
    "card_basket": ["Полый хлопок и звон дерева", "Падает деревянный жетон"],
    "card_eyes": ["Стеклянный звон и ветер в хвое", "Шорох листвы и хрустальный звон"],
    "scheme": ["Шелест страницы и печать", "Взмах карты и треск веточки"],
}

EVENTS = {
    "Idle": "Ожидание",
    "WalkCycle": "Шаги",
    "LungeAttack": "Выпад",
    "Impact": "Попадание",
    "DefenseBlock": "Блок",
    "HitReact": "Ранение",
    "HitReactHeavy": "Сильное ранение",
    "DeathSettle": "Падение",
    "Victory": "Победа",
    "Defeat": "Поражение",
    "Ability": "Корзинка",
    "Scheme": "Уловка",
    "CardEyes": "Карта «Глаза»",
    "CardBasket": "Карта «Корзинка»",
    "Attack": "Атака",
    "Defend": "Защита",
    "TurnStart": "Начало хода",
    "MatchStart": "Начало матча",
    "Select": "Выбор героя",
    "MatchupBeowulf": "Встреча с Беовульфом",
    "LowHP": "Мало здоровья",
    "AllyDown": "Потеря союзника",
    "EnemyDown": "Враг повержен",
}


def assemble():
    d = R / "export"
    m = json.loads((B / "performance.json").read_bytes())
    bykey = defaultdict(list)
    short = {
        "step": "WalkCycle",
        "swing": "LungeAttack",
        "impact": "Impact",
        "parry": "DefenseBlock",
        "settle": "DeathSettle",
        "basket": "Ability",
        "idle": "Idle",
        "reaction": "HitReact",
        "victory": "Victory",
        "defeat": "Defeat",
        "card_basket": "CardBasket",
        "card_eyes": "CardEyes",
        "scheme": "Scheme",
    }
    voice = {
        "MOVE": "WalkCycle",
        "LUNGE": "LungeAttack",
        "BLOCK": "DefenseBlock",
        "DEATH": "DeathSettle",
        "HURT": "HitReact",
        "HURT-BIG": "HitReactHeavy",
        "IMPACT": "Impact",
        "ABILITY": "Ability",
        "IDLE": "Idle",
        "VICTORY": "Victory",
        "DEFEAT": "Defeat",
        "SCHEME": "Scheme",
        "CARD-BASKET": "CardBasket",
        "CARD-EYES": "CardEyes",
        "MATCH-START": "MatchStart",
        "MATCHUP-BEOWULF": "MatchupBeowulf",
        "ALLY-DOWN": "AllyDown",
        "ENEMY-DOWN": "EnemyDown",
        "TURN-START": "TurnStart",
        "SELECT": "Select",
        "LOW-HP": "LowHP",
        "DEFEND": "Defend",
        "ATTACK": "Attack",
    }
    assembly = d / "LittleRed_ElevenLabs"
    assembly.mkdir(exist_ok=True, parents=True)
    rows = io.StringIO()
    idx = csv.writer(rows, delimiter=";", lineterminator="\r\n")
    idx.writerow(
        [
            "Группа",
            "Событие",
            "Дубль",
            "Файл",
            "Длительность, с",
            "Озвучка EN",
            "Субтитр RU",
            "Громкость LUFS",
            "Метрика",
            "Пик dBTP",
            "SHA-256",
        ]
    )
    files = {}
    tracks = []
    for t in m["takes"]:
        sub = t["kind"]
        key = (short if sub == "SFX" else voice)[t["key"]]
        rel = sub + "/" + key + "/" + Path(t["file"]).name
        master = B / t["file"]
        assert sha(master) == t["sha256"]
        idx.writerow(
            [
                sub,
                key,
                t["id"],
                rel,
                format(t["samples"] / 48000, ".4f").replace(".", ","),
                t.get("en", ""),
                t.get("ru", ""),
                t.get("m_max_lufs", t.get("lufs_i")),
                "Momentary max" if sub == "SFX" else "Integrated",
                t["true_peak_dbtp"],
                t["sha256"],
            ]
        )
        assert rel not in files
        files[rel] = master
        number = int(t["id"][-2:])
        tracks.append(
            dict(
                no=len(tracks),
                kind=sub,
                key=key,
                title=EVENTS[key] + " · " + str(number).zfill(2),
                detail=(
                    t["en"] + "  /  " + t["ru"]
                    if t.get("en")
                    else "Голос без слов"
                    if sub == "VO"
                    else DESCRIPTIONS[t["key"]][number - 1]
                ),
                duration=t["samples"] / 48000,
                id=t["id"],
                path=rel,
                peaks=plot(master),
                source="data:audio/wav;base64," + base64.b64encode(master.read_bytes()).decode("ascii"),
            )
        )
        bykey[(key, sub)].append(master)
    assert len(files) == 66
    for key in (
        "WalkCycle",
        "LungeAttack",
        "Impact",
        "DefenseBlock",
        "DeathSettle",
        "Idle",
        "HitReact",
        "Victory",
        "Ability",
        "Defeat",
        "Scheme",
        "CardEyes",
        "CardBasket",
    ):
        assert (key, "SFX") in bykey and (key, "VO") in bykey
    (assembly / "Треки.csv").write_bytes(rows.getvalue().encode("utf-8-sig"))
    files["Треки.csv"] = assembly / "Треки.csv"
    for entry in ["voice-script.tsv", "credits.json", "performance.json"]:
        files["Manifest/" + entry] = B / entry
    for part in ("VO", "SFX"):
        f = R / f"export/audio/motion_{part}.wav"
        files[f"Demo/{part}.wav"] = f
    files["Demo/Mix.wav"] = R / "export/audio/motion.wav"
    story = R / "export/little_red_motion.mp4"
    copyfilechecked(story, d / "little_red_elevenlabs.mp4")
    files["Demo/LittleRed.mp4"] = story
    for sub in ("VO", "SFX"):
        data = []
        for t in m["takes"]:
            if t["kind"] != sub:
                continue
            with wave.open(str(B / t["file"]), "rb") as w:
                data.append(w.readframes(w.getnframes()))
        output = assembly / "Demo" / ("Listen_" + sub + ".wav")
        output.parent.mkdir(exist_ok=True)
        with wave.open(str(output), "wb") as w:
            w.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
            w.writeframes(b"".join(chunk + b"\x00\x00" * 14400 for chunk in data))
        files["Demo/" + output.name] = output
    note = """Красная Шапочка • 12 декабря 2026
Распакуйте весь архив и откройте index.html в браузере. Плеер и поиск работают без интернета. Стрелка справа от записи скачивает отдельный WAV.
В папках SFX и VO по 33 отдельных игровых файла. События и реплики перечислены в Треки.csv в порядке прослушивания. Все WAV моно, 48 000 Гц, 16 бит.
В Demo находятся две подборки Listen, а также ролик LittleRed.mp4 и его синхронные дорожки VO.wav и SFX.wav. Выровняйте их по началу без дополнительной нормализации. Mix.wav содержит сумму.
Видеоряд показывает три комплекта. В ролике собраны примеры всех семи действий. В матче действуют интервалы между репликами и приоритеты. В папку VO вошли только новые дубли, 42 прежние записи сохранены в игре.
Озвучка английская, субтитры в игре русские и английские. У четырёх бессловесных реакций субтитров нет. Отчёт о генерации и контрольные суммы лежат в Manifest.
"""
    (assembly / "Прочти меня.txt").write_text(note, encoding="utf8", newline="\n")
    files["Прочти меня.txt"] = assembly / "Прочти меня.txt"
    files["Demo/Portrait.png"] = R / "renders/02_closeup_head_hands.png"
    for name, file in files.items():
        copyfilechecked(file, assembly / name)
    template = Path(__file__).with_name("little_red_listen.html").read_text(encoding="utf8")
    assert template.count("__RECORDS__") == 1
    tracks.sort(key=lambda t: (list(EVENTS).index(t["key"]), t["kind"] != "VO", t["no"]))
    data = json.dumps(tracks, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    (assembly / "index.html").write_text(
        template.replace("__RECORDS__", data), encoding="utf8", newline="\n"
    )
    files["index.html"] = assembly / "index.html"
    out = d / "LittleRed_ElevenLabs.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, file in files.items():
            z.write(file, name)
    with zipfile.ZipFile(out) as z:
        assert not z.testzip() and set(z.namelist()) == set(files)
        for name, file in files.items():
            assert hashlib.sha256(z.read(name)).hexdigest() == sha(file)
    print(len(files), out.stat().st_size, sha(out), sha(story))


if __name__ == "__main__":
    assemble()

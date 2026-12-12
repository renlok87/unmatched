"""Assemble an offline, searchable review copy of the separate new recordings and synced stems."""

from collections import defaultdict
from pathlib import Path
from array import array
import argparse
import base64
import csv
import hashlib
import io
import json
import shutil
import sys
import wave
import zipfile

from red_output import pending_output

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


def full_collection(takes, recording, assembly, files):
    # Preserve the original 42 assets. Their reference PCM comes from UE's
    # exported SoundWave rather than a second pass through the mastering chain.
    from red_audio_check import check_lines, load, pcm

    rows = check_lines()
    imported = load("performance_import")
    credits = json.loads(
        (
            R.parents[2]
            / "docs/game-design/evidence/2026-11-30-elevenlabs-vo/achilles-beowulf-red-robin-production.json"
        ).read_bytes()
    )
    old = {t["id"]: t for t in credits["clips"] if t["fighter"] == "LITTLERED"}
    assert len(old) == 42
    refs = R / "scratch/voice-reference"
    for key, entry in rows.items():
        if entry["package"] not in imported["preserved"]:
            continue
        source = old[key]
        assert (
            source["voiceId"] == "i4CzbCVWoqvD0P1QJCUL"
            and source["soundWave"] == entry["package"] + "." + entry["name"]
        )
        f = refs / (entry["name"] + ".wav")
        sample = pcm(f)
        ref = imported["voice_reference"][entry["name"]]
        assert hashlib.sha256(sample).hexdigest() == ref["pcm_sha256"] and len(sample) == ref["samples"] * 2
        takes.append(
            dict(
                kind="VO",
                id=key,
                key=entry["event"],
                en=entry["en"],
                ru=entry["ru"],
                samples=ref["samples"],
                file=f,
                sha256=sha(f),
                legacy=source["modelId"],
            )
        )
    # The bilingual tracks share the exact clock of the measured English run.
    measurement = load("voice_qa")
    metadata = next(v for v in measurement["locales"].values() if v["recording_sha256"] == sha(recording))
    assert {t["id"] for t in takes if t["kind"] == "VO"} == set(rows) == set(metadata["takes"])
    files["Demo/Board-VO.wav"] = recording
    files["Demo/Board-SFX.wav"] = R / "review/little_red_live_foley.wav"
    assert sha(files["Demo/Board-SFX.wav"]) == load("runtime_audio_qa")["recording_sha256"]

    def timecode(sample):
        ms = (sample + 24) // 48
        sec, ms = divmod(ms, 1000)
        minute, sec = divmod(sec, 60)
        hour, minute = divmod(minute, 60)
        return f"{hour:02}:{minute:02}:{sec:02},{ms:03}"

    for language in ("ru", "en"):
        cues = []
        for key, t in sorted(metadata["takes"].items(), key=lambda pair: pair[1]["sample"]):
            text = rows[key][language]
            if not text:
                continue
            start = t["sample"]
            stop = start + t["samples"]
            cues.append(f"{len(cues) + 1}\n{timecode(start)} --> {timecode(stop)}\n{text}")
        assert len(cues) == 67
        name = f"Demo/Board-VO.{language}.srt"
        destination = assembly / name
        destination.parent.mkdir(exist_ok=True, parents=True)
        destination.write_text("\n\n".join(cues) + "\n", encoding="utf-8-sig", newline="\r\n")
        files[name] = destination


def assemble(recording=None):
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
    assembly = d / ("LittleRed_AllAudio" if recording else "LittleRed_ElevenLabs")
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
    if recording:
        full_collection(m["takes"], recording, assembly, files)
        assert len(m["takes"]) == 108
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
                "UE · " + t["legacy"]
                if t.get("legacy")
                else "Momentary max"
                if sub == "SFX"
                else "Integrated",
                t.get("true_peak_dbtp"),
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
                title=EVENTS[key] + " · " + str(number).zfill(2) + (" · 30.11" if t.get("legacy") else ""),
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
    assert len(tracks) == len({v["path"] for v in tracks}) == (108 if recording else 66)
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
        dest = assembly / "Manifest" / entry
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes((B / entry).read_bytes().replace(b"\r\n", b"\n"))
        files["Manifest/" + entry] = dest
    reel = json.loads((R / "work/reel_qa.json").read_bytes())
    for part, expected in {**reel["stems"], "Mix": reel["sha256"]}.items():
        f = R / "review/stems" / (part + ".wav")
        assert sha(f) == expected
        files[f"Demo/{part}.wav"] = f
    story = R / "review/little_red_elevenlabs.mp4"
    assert sha(story) == reel["mp4_sha256"]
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
    if recording:
        note = """Красная Шапочка • Полный звуковой банк
В папке VO лежат 75 голосовых записей Ivy, в SFX ещё 33 эффекта. Все 108 игровых WAV моно, 48 кГц, 16 бит. Откройте index.html после распаковки. В списке сначала идут новые записи каждой группы. Пометка «30.11» относится к 42 прежним репликам из UE. У них в таблице указан исходный голосовой движок. Уровни мастеринга приведены для новых файлов.
В Demo также лежат две стереозаписи из игры. В Board-VO.wav звучат все 75 реплик. Board-VO.ru.srt и Board-VO.en.srt размечены по измеренному началу и концу каждого произнесённого текста. У восьми бессловесных реакций текста нет. В Board-SFX.wav слышны 33 варианта эффектов и два дополнительных звука растворения.
Для ролика LittleRed.mp4 сложите SFX.wav и VO.wav от начала без нормализации. Результат можно сравнить с Mix.wav. Остальные дорожки воспроизводятся отдельно.
Списки новых генераций и сценарий новых реплик находятся в Manifest. Полный список с контрольными суммами лежит в Треки.csv.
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
    out = assembly.with_suffix(".zip")
    # Stable metadata makes rebuilding independent of checkout timestamps.
    with pending_output(out) as staging:
        with zipfile.ZipFile(staging, "w") as z:
            for name, file in sorted(files.items()):
                entry = zipfile.ZipInfo(name, (2026, 12, 12, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                z.writestr(entry, file.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
        with zipfile.ZipFile(staging) as z:
            assert not z.testzip() and set(z.namelist()) == set(files)
            for name, file in files.items():
                assert hashlib.sha256(z.read(name)).hexdigest() == sha(file)
    print(len(files), out.stat().st_size, sha(out), sha(story))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--game-voices",
        type=Path,
        help="Verified game submix WAV with 75 lines. Include original UE exports and RU/EN timecodes in a separate full collection.",
    )
    assemble(parser.parse_args().game_voices)

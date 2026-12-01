"""Манифест библиотеки анимаций: сборка (build) и проверка (check).

python tools/tripo-pipeline/anim/clip_manifest.py build   # пересобрать clip-manifest.json
python tools/tripo-pipeline/anim/clip_manifest.py check   # схема + файлы + sha256 + правила статусов + регистрация
                                                          # H2ANIM: 4 записи H2Anim на героя (спека, FBX, отчёт)

build собирает записи функциями slot()/medusa_draft()/tripo_test()/bvh_fixture()/glb_fixture() ниже
(32 слота: 4 клипа D-11 x 8 персонажей — 4 брифа 18 §4, Angel, Ancient Leshen, Achilles и Beowulf; 31 безусловный, HAR-HitReact условен до
AD-CNF-30 — бриф 18, стр. 10) и тестовые файлы, подставляет измеренные fps/длительности и результаты
из docs/art-pipeline/animation-library/validation/*.validation.json и считает sha256.

Волна 5c (H2Anim, 2026-09-29): production-слоты переведены на UM_HUMANOID_17_v2 и заполняются кандидатами
H2Anim функцией h2anim() — клип <run>/export/AM_<UEHero>_<Clip>.fbx спеки героя (build-profiles/*-h2anim.json,
anim/clip_author.py), отчёт validate_clip v2 (validation-h2anim/), контакты (reports/contact-<Clip>.json) и
UE-импорт (reports/ue-import-clips.json). Статус technically_imported ставится только кодом h2anim() и только если
все три свидетельства есть и сходятся (validate PASS, контакты PASS, импорт legacy FbxFactory + bForceRootLock с тем же
sha256 FBX); иначе measured (validate PASS) или draft_test. artistically_accepted сборка не пишет никогда.
Для уже готового клипа `clips.<Clip>.manifest` может ссылаться на версионные FBX, валидацию и игровой отчёт.
Контакты и импорт в таком отчёте принимаются при совпадении `clip_sha256` с версионным FBX.
v1-черновики AM_Medusa_* остаются тестовыми записями.

Происхождение движения в notes (C53, 2026-10-14): у спеки с паттерном библиотеки — ключ `pattern` (путь спеки образца
или {"spec", "key"}) или `history.pattern_spec` — или с MOTION_SOURCE «library: …» / «tripo-preset: …» (ключ спеки
`motion_source`, иначе строка `MOTION_SOURCE:` заявки <ASSET_DIR>/asset-card.yaml) заметка называет образец, а не
«видео-референс» папки clips.*.reference (Beowulf: паттерн Angel r2, а не видео ARTH; F50). Спеки без этих ключей —
прежний текст.
"""
import hashlib
import json
import os
import re
import sys

from pathlib import Path
_COMMON_TOOLS_DIR = Path(__file__).resolve().parents[2]
if str(_COMMON_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_COMMON_TOOLS_DIR))
from _common.io import load_json as _common_load_json  # noqa: E402

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
LIB = os.path.join(REPO, "docs/art-pipeline/animation-library")
MANIFEST = os.path.join(LIB, "clip-manifest.json")
SCHEMA = os.path.join(LIB, "clip-manifest.schema.json")
VAL = os.path.join(LIB, "validation")
RUN = "art/pipeline-candidates/ASSET-MEDUSA-001/tripo-rig-20260928-p16"
FIX = RUN + "/fixtures"
# Слоты, обязательность которых условна (бриф 18, стр. 10: «HAR-HitReact (JOB-07) условен до решения AD-CNF-30»).
CONDITIONAL = {"HAR-HitReact": "условно до AD-CNF-30 (бриф 18, стр. 10; Т2№7): при HP 1 HitReact почти недостижим, автор может сократить набор Harpy до смерть+idle"}

# Целевые длительности — ПРЕДЛОЖЕНИЕ брифа 18 (Таблица 4) / 04 §111; CUE — 07-animation-vfx-audio.csv.
TARGETS = {
    "Idle": {"cue": ["state:Idle", "CUE-017"], "duration": "2-3 (loop)", "status": "proposal", "loop": True},
    "LungeAttack": {"cue": ["CUE-008"], "duration": 0.6, "status": "proposal", "loop": False},
    "HitReact": {"cue": ["CUE-011"], "duration": "0.4 (04) vs 0.9 (CUE-011)", "status": "open", "loop": False},
    "DeathSettle": {"cue": ["CUE-013"], "duration": "0.9 (04), <=0.95 (CUE-013)", "status": "open", "loop": False},
}
CHARS = {"Medusa": ("MED", "ASSET-MEDUSA-001"), "Harpy": ("HAR", "ASSET-HARPY-001"),
         "Arthur": ("ARTH", "ASSET-KING-ARTHUR-001"), "Merlin": ("MER", "ASSET-MERLIN-001"),
         "Angel": ("ANG", "ASSET-ANGEL-001")}
# волна 5c: спека H2Anim героя (ue_hero = имя героя в путях UE и в файлах клипов)
H2ANIM = {"Medusa": "art/pipeline-candidates/ASSET-MEDUSA-001/build-profiles/medusa-h2anim.json",
          "Arthur": "art/pipeline-candidates/ASSET-KING-ARTHUR-001/build-profiles/king-arthur-h2anim.json",
          "Merlin": "art/pipeline-candidates/ASSET-MERLIN-001/build-profiles/merlin-h2anim.json",
          "Harpy": "art/pipeline-candidates/ASSET-HARPY-001/build-profiles/harpy-h2anim.json",
          "Angel": "art/pipeline-candidates/ASSET-ANGEL-001/build-profiles/angel-h2anim-r2.json"}
# пилот 2026-10-14, этап 6 Ancient Leshen (регистрация Р6-1 отдельными строками)
CHARS["AncientLeshen"] = ("LESH", "ASSET-ANCIENT-LESHEN-001")
H2ANIM["AncientLeshen"] = "art/pipeline-candidates/ASSET-ANCIENT-LESHEN-001/build-profiles/ancient-leshen-h2anim-r3.json"
# пилот 2026-10-14, этап 6 Achilles (регистрация Р6-1 отдельными строками)
CHARS["Achilles"] = ("ACH", "ASSET-ACHILLES-001")
H2ANIM["Achilles"] = "art/pipeline-candidates/ASSET-ACHILLES-001/build-profiles/achilles-h2anim-r3.json"
# фигура-проверка доработанного скилла 2026-10-14, этап 6 Beowulf (регистрация Р6-1 отдельными строками)
CHARS["Beowulf"] = ("BEO", "ASSET-BEOWULF-001")
H2ANIM["Beowulf"] = "art/pipeline-candidates/ASSET-BEOWULF-001/build-profiles/beowulf-h2anim.json"
# мини-пачка 2026-10-20 (волна A), этап 6 Bruce Lee (регистрация Р6-1 отдельными строками)
CHARS["BruceLee"] = ("BRUC", "ASSET-BRUCE-LEE-001")
H2ANIM["BruceLee"] = "art/pipeline-candidates/ASSET-BRUCE-LEE-001/build-profiles/bruce-lee-h2anim.json"
# мини-пачка 2026-10-20 (волна A), этап 6 Dr. Watson (регистрация Р6-1 отдельными строками)
CHARS["Watson"] = ("WAT", "ASSET-DR-WATSON-001")
H2ANIM["Watson"] = "art/pipeline-candidates/ASSET-DR-WATSON-001/build-profiles/dr-watson-h2anim.json"
CHARS["MuhammadAli"] = ("ALI", "ASSET-MUHAMMAD-ALI-001")
H2ANIM["MuhammadAli"] = "art/pipeline-candidates/ASSET-MUHAMMAD-ALI-001/build-profiles/muhammad-ali-h2anim.json"
# Переопределение спеки на клип (F103): доработка одного клипа новым прогоном — одна строка
#   H2ANIM_CLIP["<Character>", "<Clip>"] = "art/pipeline-candidates/<ASSET_ID>/build-profiles/<content-key>-h2anim-rN.json"
# остальные клипы героя берут спеку из H2ANIM. Пусто — у всех героев одна спека на 4 клипа (как раньше).
H2ANIM_CLIP = {("Medusa", "HitReact"): "art/pipeline-candidates/ASSET-MEDUSA-001/build-profiles/medusa-hitreact-b.json"}
VAL2 = os.path.join(LIB, "validation-h2anim")
V2_KEY = "UM_HUMANOID_17_v2"
NO_LICENSE = {"terms": "нет файла", "commercial_use": "n/a"}
OWN = {"holder": "проект Unmatched", "terms": "собственная работа (Blender-скрипт репозитория)",
       "commercial_use": "yes"}
TRIPO_LIC = {"holder": "пользователь (платный план Tripo Studio)",
             "terms": "Tripo Studio, приватность «Приватный»; права на результат по платному плану — по docs/research/2026-09-27-animation-audit/services.md, не перепроверено юристом",
             "commercial_use": "unverified",
             "evidence": "docs/research/2026-09-27-animation-audit/services.md"}


def sha(path):
    h = hashlib.sha256()
    with open(os.path.join(REPO, path), "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def file_entry(path, fmt):
    ex = os.path.exists(os.path.join(REPO, path))
    e = {"path": path, "exists": ex, "format": fmt}
    if ex:
        e["sha256"] = sha(path)
    return e


def val(name):
    p = os.path.join(VAL, name + ".validation.json")
    if not os.path.exists(p):
        return None, {"result": "not_run"}
    with open(p, encoding="utf-8") as f:
        r = json.load(f)
    return r, {"result": r["result"], "report": os.path.relpath(p, REPO).replace("\\", "/"),
               "fails": r["fails"], "warnings": r.get("warnings", []), "date": "2026-09-28"}


def load_json(rel):
    p = os.path.join(REPO, rel)
    if not os.path.exists(p):
        return None
    return _common_load_json(p)


def contract_revision():
    return load_json("docs/art-pipeline/rig/rig-contract.json")["revision"]


def spec_for(char, clip):
    """Спека H2Anim клипа: переопределение H2ANIM_CLIP[(char, clip)], иначе H2ANIM[char]."""
    return H2ANIM_CLIP.get((char, clip), H2ANIM[char])


MOTION_RE = re.compile(r"""^MOTION_SOURCE:\s*(?:"([^"]*)"|'([^']*)'|([^#\s][^#]*?))\s*(?:#.*)?$""")


def pattern_of(spec):
    """Спека образца библиотеки (ДС-6): `pattern` — путь или {"spec", "key", …}; иначе `history.pattern_spec` (так
    записан Beowulf). Нет — None."""
    p = spec.get("pattern")
    if isinstance(p, str) and p.strip():
        return {"spec": p.strip()}
    if isinstance(p, dict) and p.get("spec"):
        return dict(p)
    hist = spec.get("history") if isinstance(spec.get("history"), dict) else {}
    if hist.get("pattern_spec"):
        return {"spec": hist["pattern_spec"], "sha256": hist.get("pattern_sha256")}
    return None


def motion_source(spec, spec_rel):
    """MOTION_SOURCE героя (SKILL.md §7.2): ключ спеки `motion_source` / `MOTION_SOURCE`, иначе строка верхнего уровня
    `MOTION_SOURCE: "…"` заявки <ASSET_DIR>/asset-card.yaml (спека — <ASSET_DIR>/build-profiles/*.json). Нет — None."""
    ms = spec.get("motion_source") or spec.get("MOTION_SOURCE")
    if isinstance(ms, str) and ms.strip():
        return ms.strip()
    card = os.path.join(REPO, os.path.dirname(os.path.dirname(spec_rel)), "asset-card.yaml")
    if not os.path.isfile(card):
        return None
    with open(card, encoding="utf-8") as f:
        for line in f:
            m = MOTION_RE.match(line.rstrip("\r\n"))
            if m:
                return next(g for g in m.groups() if g is not None).strip() or None
    return None


def provenance(spec, spec_rel, clip):
    """(текст происхождения движения для notes, вид: pattern | video). Паттерн библиотеки или пресет Tripo (C53) —
    образец и MOTION_SOURCE; иначе прежнее «шаблон дельт … + авторский слой по видео-референсу …»."""
    c = spec["clips"][clip]
    tmpl = (c.get("template") or {}).get("file", "нет")
    pat = pattern_of(spec)
    ms = motion_source(spec, spec_rel)
    kind = (ms or "").split(":", 1)[0].strip().lower()
    if pat is None and kind not in ("library", "tripo-preset"):
        return ("шаблон дельт %s + авторский слой по видео-референсу %s" % (tmpl, c.get("reference")), "video")
    if pat is not None:
        head = "ключи паттерна библиотеки %s%s" % (pat["spec"], (" (%s)" % pat["key"]) if pat.get("key") else "")
    elif kind == "tripo-preset":
        head = "авторский слой по образцу пресета Tripo (тайминг и ключевые позы, не клип)"
    else:
        head = "авторский слой по паттерну библиотеки"
    extra = (["MOTION_SOURCE «%s»" % ms] if ms else []) + \
        (["reference_kind: %s" % c["reference_kind"]] if c.get("reference_kind") else []) + \
        (["папка образца %s" % c["reference"]] if c.get("reference") else [])
    return ("шаблон дельт %s + %s%s" % (tmpl, head, (" (%s)" % "; ".join(extra)) if extra else ""), "pattern")


def h2anim_paths(spec, clip):
    """(FBX клипа, отчёт validate_clip v2) по спеке — пути от корня репозитория."""
    hero = spec["ue_hero"]
    paths = spec["clips"][clip].get("manifest", {})
    return (paths.get("fbx") or "%s/export/AM_%s_%s.fbx" % (spec["run_dir"], hero, clip),
            paths.get("validation") or "docs/art-pipeline/animation-library/validation-h2anim/AM_%s_%s.validation.json" % (hero, clip))


def readback_gates(path, fbx_sha, skeleton, target_path):
    report = load_json(path)
    if not isinstance(report, dict) or report.get("status") != "pass" or report.get("clip_sha256") != fbx_sha:
        return None, False
    imported = report.get("import")
    import_ok = isinstance(imported, dict) and imported.get("legacy_fbx_import") is True and \
        imported.get("force_root_lock_ok") is True and imported.get("skeleton") == skeleton and \
        imported.get("target_path") == target_path
    contact = report.get("contact")
    return contact if isinstance(contact, dict) else None, import_ok


def h2anim(char, clip):
    """Production-слот, заполненный кандидатом H2Anim (волна 5c), или None, если спеки/клипа нет."""
    spec_rel = spec_for(char, clip)
    spec = load_json(spec_rel)
    if not spec or clip not in spec["clips"]:
        return None
    pre, asset = CHARS[char]
    t = TARGETS[clip]
    hero = spec["ue_hero"]
    manifest = spec["clips"][clip].get("manifest", {})
    fbx, vrel = h2anim_paths(spec, clip)
    if not os.path.exists(os.path.join(REPO, fbx)):
        return None
    cid = f"{pre}-{clip}"
    rep_v = load_json(vrel)
    fbx_sha = sha(fbx)
    if rep_v is None:
        v = {"result": "not_run"}
    else:
        v = {"result": rep_v["result"], "report": vrel, "fails": rep_v["fails"],
             "warnings": rep_v.get("warnings", []), "date": manifest.get("validation_date", "2026-09-29")}
        if rep_v.get("clip_sha256") != fbx_sha:
            v = {"result": "not_run"}  # отчёт от другой версии файла
    name = "AM_%s_%s" % (hero, clip)
    target_path = "%s/%s" % (spec["ue"]["clips_folder"], name)
    gameplay = manifest.get("gameplay_readback")
    if gameplay:
        ue_evidence = gameplay
        contact, imported = readback_gates(gameplay, fbx_sha, spec["ue"]["skeleton"], target_path)
    else:
        ue_evidence = "%s/reports/ue-import-clips.json" % spec["run_dir"]
        contact = load_json("%s/reports/contact-%s.json" % (spec["run_dir"], clip))
        imp = load_json(ue_evidence) or {}
        rec = next((x for x in imp.get("clips", []) if x.get("name") == name), None)
        imported = bool(rec) and rec.get("legacy_fbx_import") and rec.get("force_root_lock_ok") and \
            (imp.get("fbx_sha256") or {}).get(name) == fbx_sha and rec.get("skeleton") == spec["ue"]["skeleton"]
    contact_ok = bool(contact) and contact.get("result") == "pass"
    contact_warn = sorted(k["check"] for k in (contact or {}).get("checks", []) if k["status"] == "warn")
    if v["result"] == "pass" and contact_ok and imported:
        status = "technically_imported"
    elif v["result"] == "pass":
        status = "measured"
    else:
        status = "draft_test"
    contact_result = "PASS" if contact_ok else ("FAIL" if contact else "не проверены")
    contact_warnings = (" (WARN: %s)" % ", ".join(contact_warn)) if contact_warn else ""
    ue_result = "импортирован" if imported else "не импортирован"
    if "provenance" in manifest:
        note = (f"{manifest['provenance']}. Контакты по игровому отчёту {contact_result}{contact_warnings}. "
                f"UE {ue_result} на канонический скелет {spec['ue']['skeleton']}.")
    else:
        note = ("кандидат H2Anim волны 5c на rest %s (%s): %s; "
                "контакты (clip_contact_check): %s%s; UE: %s на канонический скелет %s; художественно не принят"
                % (spec["target"].get("rest_generation"), spec["target"]["sk_fbx"], provenance(spec, spec_rel, clip)[0],
                   contact_result, contact_warnings, ue_result, spec["ue"]["skeleton"]))
    if spec["target"].get("rebake_on"):
        note += "; ПЕРЕЗАПЕЧЬ НА %s" % spec["target"]["rebake_on"]
    if cid in CONDITIONAL:
        note += "; " + CONDITIONAL[cid]
    dur = {"target": t["duration"], "target_status": t["status"], "measured": rep_v and rep_v.get("duration_s")}
    if clip in ("HitReact", "DeathSettle"):
        dur["target"] = {"HitReact": "0.4 (предложение волны 5c, 04) vs 0.9 (CUE-011)",
                         "DeathSettle": "0.875-0.9 (предложение волны 5c, 04), <=0.95 (CUE-013)"}[clip]
        dur["target_status"] = "open"
    return {
        "id": cid, "character": char, "asset_id": asset, "clip": clip, "role": "production",
        "required_mvp": cid not in CONDITIONAL, "cue": t["cue"],
        "source": {"type": "blender_keyframed",
                   "tool": manifest.get("source_tool", "Blender 5.2.2, tools/tripo-pipeline/anim/clip_author.py (дельты в осях арматуры, IK стоп)"),
                   "reference": spec_rel, "files": [file_entry(fbx, "fbx")]},
        "license": OWN,
        "fps": {"target": 24, "measured": rep_v and rep_v.get("fps")},
        "duration_s": dur,
        "loop": t["loop"], "root_motion": "in_place",
        "skeleton": {"contract_key": V2_KEY, "version": contract_revision()},
        "ue": {"target_path": target_path, "status": "technically_imported" if imported else "proposed",
               "evidence": ue_evidence},
        "status": status, "validation": v, "notes": note,
    }


def slot(char, clip):
    pre, asset = CHARS[char]
    t = TARGETS[clip]
    cid = f"{pre}-{clip}"
    note = "слот брифа 18; производственного клипа нет"
    if cid in CONDITIONAL:
        note += "; " + CONDITIONAL[cid]
    return {
        "id": cid, "character": char, "asset_id": asset, "clip": clip, "role": "production",
        "required_mvp": cid not in CONDITIONAL, "cue": t["cue"], "source": {"type": "none"}, "license": NO_LICENSE,
        "fps": {"target": 24, "measured": None},
        "duration_s": {"target": t["duration"], "target_status": t["status"], "measured": None},
        "loop": t["loop"], "root_motion": "in_place",
        "skeleton": {"contract_key": V2_KEY, "version": contract_revision()},
        "ue": {"target_path": f"/Game/PipelineCandidates/{asset}/Animation/AM_{char}_{clip}", "status": "proposed"},
        "status": "proposed", "validation": {"result": "not_run"},
        "notes": note,
    }


def medusa_draft(clip):
    rep, v = val(f"AM_Medusa_{clip}")
    t = TARGETS[clip]
    fbx = f"blender/ASSET-MEDUSA-001/export/AM_Medusa_{clip}.fbx"
    return {
        "id": f"MED-{clip}-draft", "character": "Medusa", "asset_id": "ASSET-MEDUSA-001", "clip": clip,
        "role": "test", "required_mvp": False, "cue": t["cue"],
        "source": {"type": "blender_keyframed", "tool": "Blender 5.2.2",
                   "reference": "blender/ASSET-MEDUSA-001/build_segmented_medusa.py#actions_for",
                   "files": [file_entry(fbx, "fbx")]},
        "license": OWN,
        "fps": {"target": 24, "measured": rep and rep.get("fps")},
        "duration_s": {"target": t["duration"], "target_status": t["status"],
                       "measured": rep and rep.get("duration_s")},
        "loop": t["loop"], "root_motion": "in_place",
        "skeleton": {"contract_key": "UM_HUMANOID_17_v1", "version": "p16-2026-09-28"},
        "ue": {"target_path": f"/Game/ART004/Medusa/Animation/AM_Medusa_{clip}", "status": "technically_imported",
               "evidence": "blender/ASSET-MEDUSA-001/ue-import-result.json"},
        "status": "draft_test", "validation": v,
        "notes": "черновой клип ART-004 (2-3 кости); только тестовый файл пайплайна, художественно не принят; работа над анимациями остановлена до пайплайна с видео-референсами",
    }


def tripo_test():
    rep, v = val("tripo-preset-stoya-otdyh-d562")
    return {
        "id": "MED-Idle-tripo-preset-test", "character": "Medusa", "asset_id": "ASSET-MEDUSA-001", "clip": "Idle",
        "role": "test", "required_mvp": False, "cue": ["state:Idle"],
        "source": {"type": "tripo_preset", "tool": "Tripo Studio, пресет «стоя_отдых», Animate in place",
                   "task_id": "d562f057-1455-4663-8cd8-bb738175111d",
                   "reference": RUN + "/README.md",
                   "files": [file_entry(RUN + "/source/d562f057-ue5-forced-anim-preset-stoya-otdyh-inplace-fbx-blender.zip", "fbx"),
                             file_entry(FIX + "/tripo-preset-stoya-otdyh-d562/tripo_convert_93b4445d-b871-4057-a0d7-1317f45a1548.fbx", "fbx")]},
        "license": TRIPO_LIC,
        "fps": {"target": 24, "measured": rep and rep.get("fps")},
        "duration_s": {"target": "2-3 (loop)", "target_status": "proposal", "measured": rep and rep.get("duration_s")},
        "loop": True, "root_motion": "in_place",
        "skeleton": {"contract_key": "UM_HUMANOID_17_v1", "version": "p16-2026-09-28",
                     "retarget_map": "tripo_ue5_mannequin_to_um17"},
        "ue": {"status": "proposed"},
        "status": "rejected", "validation": v,
        "notes": "технические проверки валидатора проходят, но риг под клипом сломан (принудительный авториг Tripo на позе миниатюры): голова, лук и плащ разрываются; длительность 17,6 с вместо 2-3 с",
    }


def bvh_fixture():
    rep, v = val("bvh-roundtrip-AM_Medusa_LungeAttack")
    return {
        "id": "MED-LungeAttack-bvh-fixture", "character": "Medusa", "asset_id": "ASSET-MEDUSA-001",
        "clip": "LungeAttack", "role": "test", "required_mvp": False, "cue": ["CUE-008"],
        "source": {"type": "blender_keyframed", "tool": "Blender 5.2.2 export_anim.bvh (Z-up)",
                   "reference": "docs/art-pipeline/animation-library/VALIDATION.md",
                   "files": [file_entry(FIX + "/AM_Medusa_LungeAttack.bvh", "bvh")]},
        "license": OWN,
        "fps": {"target": 24, "measured": rep and rep.get("fps")},
        "duration_s": {"target": 0.6, "target_status": "proposal", "measured": rep and rep.get("duration_s")},
        "loop": False, "root_motion": "in_place",
        "skeleton": {"contract_key": "UM_HUMANOID_17_v1", "version": "p16-2026-09-28"},
        "ue": {"status": "proposed"},
        "status": "draft_test", "validation": v,
        "notes": "BVH-фикстура для проверки ветки BVH валидатора (round-trip из FBX, make_fixtures.py bvh); не клип для игры",
    }


def glb_fixture():
    rep, v = val("glb-roundtrip-AM_Medusa_LungeAttack")
    return {
        "id": "MED-LungeAttack-glb-fixture", "character": "Medusa", "asset_id": "ASSET-MEDUSA-001",
        "clip": "LungeAttack", "role": "test", "required_mvp": False, "cue": ["CUE-008"],
        "source": {"type": "blender_keyframed", "tool": "Blender 5.2.2 export_scene.gltf (GLB, без картинок и материалов)",
                   "reference": "tools/tripo-pipeline/anim/make_fixtures.py",
                   "files": [file_entry(FIX + "/AM_Medusa_LungeAttack.glb", "glb")]},
        "license": OWN,
        "fps": {"target": 24, "measured": rep and rep.get("fps")},
        "duration_s": {"target": 0.6, "target_status": "proposal", "measured": rep and rep.get("duration_s")},
        "loop": False, "root_motion": "in_place",
        "skeleton": {"contract_key": "UM_HUMANOID_17_v1", "version": "p16-2026-09-28"},
        "ue": {"status": "proposed"},
        "status": "draft_test", "validation": v,
        "notes": "GLB-фикстура ветки GLB валидатора (round-trip из FBX, make_fixtures.py glb); run_p16_validation.py сверяет рост и пик сдвига с FBX; не клип для игры",
    }


def build():
    clips = [h2anim(c, k) or slot(c, k) for c in CHARS for k in TARGETS]
    clips += [medusa_draft(k) for k in TARGETS] + [tripo_test(), bvh_fixture(), glb_fixture()]
    filled = sum(1 for c in clips if c["role"] == "production" and c["source"]["type"] != "none")
    m = {"schema": "unmatched.animation-clip-manifest/1", "revision": "h2anim-2026-09-29",
         "rig_contract": "docs/art-pipeline/rig/rig-contract.json",
         "notes": ["32 production-слота = 4 клипа D-11 x 8 персонажей (бриф 18 §4, Angel, Ancient Leshen, Achilles и Beowulf): 31 безусловный, HAR-HitReact условен до AD-CNF-30 (required_mvp=false); заполнено кандидатами H2Anim (волна 5c, UM_HUMANOID_17_v2): %d" % filled,
                   "production-слоты — контракт v2 (v1 закрыт для новых клипов, RIG-CONTRACT §0 п.2); черновики AM_Medusa_* v1 — тестовые записи",
                   "длительности — ПРЕДЛОЖЕНИЕ/ОТКРЫТО (AD-OPEN-46); FPS 24 измерен на S05/ART004",
                   "test-записи не могут стать artistically_accepted (правило схемы)"],
         "clips": clips}
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("MANIFEST_BUILT", len(clips), "clips")


def registration_errors(m):
    """RB-07: у каждого героя H2ANIM 4 production-записи H2Anim — спека есть и содержит клип, FBX и отчёт validate_clip v2
    (того же FBX) есть, и запись манифеста <PRE>-<Clip> собрана из этой спеки. Иначе ошибка с именем героя: опечатка в
    пути спеки больше не превращается в пустой слот slot() с MANIFEST_CHECK PASS."""
    errors = []
    by_id = {c["id"]: c for c in m["clips"] if c.get("role") == "production"}
    for char, clip in H2ANIM_CLIP:
        if char not in H2ANIM or clip not in TARGETS:
            errors.append(f"H2ANIM_CLIP[{char!r}, {clip!r}]: нет героя в H2ANIM или клипа в {', '.join(TARGETS)}")
    for char in H2ANIM:
        if char not in CHARS:
            errors.append(f"{char}: есть в H2ANIM, нет в CHARS")
            continue
        pre = CHARS[char][0]
        for clip in TARGETS:
            spec_rel = spec_for(char, clip)
            where = f"{char} {clip}"
            spec = load_json(spec_rel)
            if spec is None:
                errors.append(f"{where}: нет спеки H2Anim {spec_rel} (H2ANIM / H2ANIM_CLIP)")
                continue
            if clip not in spec.get("clips", {}):
                errors.append(f"{where}: в спеке {spec_rel} нет клипа {clip}")
                continue
            fbx, vrel = h2anim_paths(spec, clip)
            if not os.path.exists(os.path.join(REPO, fbx)):
                errors.append(f"{where}: нет FBX {fbx} (спека {spec_rel})")
                continue
            fbx_sha = sha(fbx)
            rep_v = load_json(vrel)
            if rep_v is None:
                errors.append(f"{where}: нет отчёта validate_clip {vrel}")
            elif rep_v.get("clip_sha256") != fbx_sha:
                errors.append(f"{where}: отчёт {vrel} снят с другого FBX (clip_sha256 != sha256 {fbx})")
            rec = by_id.get(f"{pre}-{clip}")
            if rec is None:
                errors.append(f"{where}: в манифесте нет записи {pre}-{clip} (clip_manifest.py build)")
                continue
            files = rec["source"].get("files") or [{}]
            if (rec["source"].get("type") != "blender_keyframed" or rec["source"].get("reference") != spec_rel
                    or files[0].get("path") != fbx or rec["validation"].get("report") != vrel):
                errors.append(f"{where}: запись {pre}-{clip} собрана не из {spec_rel} (источник "
                              f"{rec['source'].get('reference') or rec['source'].get('type')}) — clip_manifest.py build")
            gameplay = spec["clips"][clip].get("manifest", {}).get("gameplay_readback")
            if gameplay:
                target_path = f"{spec['ue']['clips_folder']}/AM_{spec['ue_hero']}_{clip}"
                contact, imported = readback_gates(gameplay, fbx_sha, spec["ue"]["skeleton"], target_path)
                if not contact or contact.get("result") != "pass" or not imported:
                    errors.append(f"{where}: {gameplay} не подтверждает контакты и канонический импорт для SHA-256 {fbx_sha}")
                ue = rec.get("ue", {})
                if ue.get("evidence") != gameplay or ue.get("target_path") != target_path:
                    errors.append(f"{where}: запись UE указывает на другой отчёт или объект — clip_manifest.py build")
    return errors


def check():
    import jsonschema  # pip-пакет; есть в системном Python
    with open(SCHEMA, encoding="utf-8") as f:
        schema = json.load(f)
    with open(MANIFEST, encoding="utf-8") as f:
        m = json.load(f)
    errors = [e.message for e in jsonschema.Draft202012Validator(schema).iter_errors(m)]
    errors += registration_errors(m)
    ids = [c["id"] for c in m["clips"]]
    if len(ids) != len(set(ids)):
        errors.append("duplicate ids")
    for c in m["clips"]:
        for fe in c["source"].get("files", []):
            p = os.path.join(REPO, fe["path"])
            if fe["exists"] != os.path.exists(p):
                errors.append(f"{c['id']}: exists mismatch {fe['path']}")
            elif fe["exists"] and fe.get("sha256") != sha(fe["path"]):
                errors.append(f"{c['id']}: sha256 mismatch {fe['path']}")
        rep = c["validation"].get("report")
        if rep and not os.path.exists(os.path.join(REPO, rep)):
            errors.append(f"{c['id']}: missing report {rep}")
        if c["status"] in ("measured", "technically_imported", "artistically_accepted") and c["validation"]["result"] != "pass":
            errors.append(f"{c['id']}: status {c['status']} requires validation pass")
    prod = [c for c in m["clips"] if c["role"] == "production"]
    print("MANIFEST_CHECK", "PASS" if not errors else "FAIL", "clips", len(m["clips"]), "production", len(prod))
    for e in errors:
        print("  -", e)
    return 0 if not errors else 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # кириллица в трубе Bash агента (cp1251), RB-11
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "build":
        build()
        sys.exit(check())
    sys.exit(check())

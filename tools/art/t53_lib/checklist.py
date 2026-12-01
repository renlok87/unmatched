"""QA-010 checklist generation for W5b-R board readability analysis."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from .config import L, QA010, REPO, load_json


def _vr(d: dict | None) -> str:
    if not d:
        return "нет данных"
    return " / ".join(f"{d.get(vn)}" for vn in ("color", "gray", "deuteranopia"))


def write_checklist(out: Path, key: str, spec: dict, frames: dict, sm: dict, th: dict) -> dict:
    prov = ("packaged-live strict + render-reference + SHOT captured (tools/art/classify_evidence.py --strict "
            "--render-reference --require-captured)")
    rings, zones, tags, icon = sm["rings"], sm["zones"], sm["tags"], sm["icon"]
    mz = sm["multizone"]["K1_joiner"]
    teams = rings.get("teams", {})
    manual = {
        "K1.cells_all": {"note": "клетки целиком в кадре — project-k1-host.json; различимость — глазами (агент)"},
        "K1.multizone": {"note": (f"t53 zones rev 2 (кромка + заливка слота каждой зоны, K1 присоединившегося): "
                                  f"{mz['pass']}/{mz['cells']} мультизонных клеток — все зоны проходят кромка/плитка и "
                                  f"заливка/кромка ≥ 3 : 1 в цвете, сером и deuteranopia"
                                  + (f"; не проходят: {mz['failing']}" if mz['failing'] else ""))
                         if mz["cells"] else "мультизонных клеток на доске нет"},
        "K1.hero_helper": {"note": (f"экранные теги (UMG, подложка tag.background): {tags['tags']} тегов на кадрах, "
                                    f"мин. контраст текста {tags['minText']} : 1, провалов {len(tags['fail'])} "
                                    "(tags-damage-r2.json); фигуры: Medusa-кандидат + серые блок-ауты"
                                    + (f"; привязка тега к владельцу (t53 revision 1, все поздние секции SHOT): "
                                       f"{sm['tagBinding']['paintedTags'] - len(sm['tagBinding']['bindingFail'])}/"
                                       f"{sm['tagBinding']['paintedTags']} тегов, режим владельца плашки — "
                                       f"{'pass' if not sm['tagBinding']['plateOwnerModeFail'] else 'FAIL'} "
                                       "(tag-binding.json)" if sm.get("tagBinding") else ""))},
        "K1.teams_gray": {"note": ("кольца команды rev 2 (team-rings-r2.json): доля заливки "
                                   f"{rings['fractionRange']}, ниже порога {len(rings['fractionFail'])}; форма "
                                   f"(круг P1 / шестигранник P2) не распознана у {len(rings['shapeFail'])}; кромка/плитка "
                                   f"< 3 : 1 у {len(rings['keylineVsTileFail'])} (эталон плитки < 50 px у "
                                   f"{len(rings.get('keylineVsTileThinReference') or [])}: светлая плитка ≈ цвет зоны "
                                   f"light-gray исключается методом; диагностика после съёмки, не гейт: "
                                   f"{rings.get('keylineVsTileDiagRange')}); команды в сером |ΔY′| "
                                   + ", ".join(f"{k} {v['absDeltaY']}" for k, v in teams.items()))},
        "K1.selected": {"note": (f"плашка vs фигуры: {sm['plateVsFigures'].get('pass')} (перекрытий 0 px²), привязка к "
                                 f"владельцу (не гейт): {(sm['plateVsFigures'].get('binding') or {}).get('bound')}; "
                                 f"плашка vs достижимые: {sm['plateVsReachable']['result']}")},
        "K1.zones_deut": {"note": "t53 zones rev 2 по зонам (цвет / серый / deuteranopia, кромка/плитка): " + "; ".join(
            f"{z}: {_vr({vn: v[vn]['keylineVsTile'] for vn in ('color', 'gray', 'deuteranopia')})}"
            for z, v in zones.items()) + "; буквы зон — отложено"},
        "K3.attack_result": {"note": ("рамка/дуги цели и итог — кольцо атакующего, дуги цели, панель HUD; иконка — строка "
                                      f"K3.icon_sizes; HUD-панели K3 (D-10) против клеток атакующего/цели/достижимых: "
                                      f"{'pass' if sm['k3Panels']['pass'] else 'FAIL'}; числа урона: "
                                      + "; ".join(f"{d['frame']} {d['name']} текст {_vr(d['contrast'])} привязка "
                                                  f"{d['bindingPass']}" for d in sm["damage"]))},
        "K3.icon_sizes": {"note": "иконка rev 3 (жетон): " + "; ".join(
            f"{k} {v.get('size')} px: глиф/тело {_vr(v['glyphVsBody'])}, край {_vr(v['edge'])}, guard "
            f"{(v.get('guard') or {}).get('present')}" for k, v in icon.items())},
    }
    results = [{"k": "K1..K3", "path": "derive-manifest.json"}, {"k": "K1..K3", "path": "luma-frames.json"},
               {"k": "K1", "path": "c9-K1_host-all.json"}, {"k": "K3", "path": "icon-K3.json"},
               {"k": "K1", "path": "project-k1-host.json"}, {"k": "K1", "path": "plate-k1-host.json"},
               {"k": "K1", "path": "render-K1_host.json"}, {"k": "K3", "path": "render-K3.json"}]
    cfg = {"title": f"QA-010 чек-лист W5b-R — {key}: K1 + K3 (K2 — задача T5.1). Не приёмка",
           "run": {"задача": "W5b-R «Исправление читаемости доски»", "доска": f"{key} boardId={spec['boardId']}",
                   "K1_хост": L.rel(frames["K1_host"][0]), "K1_присоединившийся": L.rel(frames["K1_joiner"][0]),
                   "K3": L.rel(frames["K3"][0]), "пороги": "t53-thresholds.json (зарегистрированы до съёмки)"},
           "frames": {"K1": {"path": L.rel(frames["K1_host"][0]), "provenance": prov},
                      "K3": {"path": L.rel(frames["K3"][0]), "provenance": prov}},
           "results": [r for r in results if (out / r["path"]).is_file()],
           "manual": manual,
           "viewer": {"kind": "agent", "note": "самоприёмка агента W5b-R, требует взгляда пользователя"},
           "elements": [
               {"frame": "K1", "id": "facade", "status": "отложено", "reason": "фасадов в сцене нет"},
               {"frame": "K1", "id": "lantern", "status": "отложено", "reason": "фонаря в сцене нет"},
               {"frame": "K1", "id": "tray_darkness", "status": "есть", "reason": "рама и тёмный фон профиля доски"},
               {"frame": "K1", "id": "fog", "status": "отложено", "reason": "туман не задан"},
               {"frame": "K1", "id": "vignette", "status": "отложено", "reason": "виньетка не задана"},
               {"frame": "K1", "id": "zone_pictograms", "status": "отложено", "reason": "буквы/пиктограммы зон — отдельная волна (D-9)"},
               {"frame": "K1", "id": "hud", "status": "есть", "reason": "UMG-гибрид + экранные теги W5b-R"},
               {"frame": "K1", "id": "shadow_casters_1", "status": "есть", "reason": "RENDER shadowCasters=1"},
               {"frame": "K1", "id": "six_fighters", "status": "есть", "reason": "Medusa v2 + блок-ауты, кольца команды"},
               {"frame": "K2", "id": "facade_hidden", "status": "отложено", "reason": "K2 — T5.1"},
               {"frame": "K2", "id": "plate", "status": "отложено", "reason": "K2 — T5.1; плашка измерена на K1 хоста"},
               {"frame": "K2", "id": "base_profile", "status": "отложено", "reason": "K2 — T5.1"},
               {"frame": "K3", "id": "poses", "status": "отложено", "reason": "клипы боя не подключены"},
               {"frame": "K3", "id": "inspector_2d", "status": "отложено", "reason": "инспектор 2D не реализован (D-09)"},
               {"frame": "K3", "id": "target_frame_icon", "status": "есть", "reason": "дуги цели + жетон атаки (icon rev 3)"},
               {"frame": "K3", "id": "damage_result", "status": "есть",
                "reason": "экранное число урона (UMG-капсула) + панель итога"}]}
    L.write_json(out / "checklist-config.json", cfg)
    ck = subprocess.run([sys.executable, str(QA010), "checklist", "--config", L.rel(out / "checklist-config.json"),
                         "--out-md", L.rel(out / "qa010-checklist.md"), "--out-json", L.rel(out / "qa010-checklist.json")],
                        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(REPO),
                        creationflags=L.NO_WINDOW)
    counts = (load_json(out / "qa010-checklist.json").get("status_counts")
              if (out / "qa010-checklist.json").is_file() else None)
    return {"exit": ck.returncode, "md": L.rel(out / "qa010-checklist.md"), "statusCounts": counts,
            "stderr": ck.stderr[-400:] if ck.returncode not in (0, 1) else None}

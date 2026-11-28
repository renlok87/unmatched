"""Приёмка листов 1c пачкой (приёмщик «Opus xhigh», второй — «Opus high», через Workflow): предпроверка пакета, промпт по рубрике §11, аргументы workflow, приём карточки validate_card.

С 2026-10-20 Sol и Codex отключены (пользователь отменил подписку ChatGPT; AGENTS.md «AI tools and side models»):
`codex exec` больше не запускается. Команды прежней полосы Sol (accept, all, probe) и `--acceptor sol` падают с кодом 2
и причиной; `--acceptor zcode` («Z-Code GLM-5.3-Flash») — тоже код 2: снят с приёмки 2026-10-21, калибровка не
пройдена (tools/art/acceptance/side_models.py, ZCODE_GONE). По умолчанию — Opus-путь.
Явный --acceptor codex готовит промпт и константы для отдельной внешней сессии Codex; скрипт её не запускает.
Передай --acceptor-session-id и --executor-session-id при prepare и prepare-second. Запиши ответ рецензента
в объект {asset, evidence, card}, затем вызови finish --acceptor codex или finish-second --acceptor codex. Обе карточки
одного профиля требуют разных сессий и проверку пары с --same-profile-ok.

concept-sheet.md §11 (рубрика 1c), acceptance-and-blender.md §8.3 (вызов Opus). На фигуру из списка «своих»
(--owned, по умолчанию <work>/sheet-acceptance-owned.json: JSON-список [{"asset_id": "ASSET-BEOWULF-001", "key":
"beowulf", "package": "art/imagegen/concept-beowulf-codex", "status": "claimed"}, …]; берутся только строки
status "claimed"; без файла prepare/prepare-second одной фигуры строят такую строку из <key> сами, C8) в
каталоге <asset-dir>/evidence/acceptance-concept/<YYYYMMDD>-sheet-r<N>/ (нет — создаётся, C8):
  1. preflight — выбранные записи 1c и их копии, ссылки, полный manifest-sha256, UTF-8 без BOM/«????», повтор
     check_concept_views.py --sheet совпадает с checks-report.json пакета, G-CHECKS без FAIL;
  2. prepare — константы карточки (acceptor «Opus xhigh», session_id workflow:acceptor-<ASSET_ID>-r<N>), рубрика §11
     дословно, список изображений (агент открывает их инструментом Read), acceptor-prompt.md; ASCII-аргументы
     workflow second-acceptor для первого приёмщика: <каталог приёмки>/acceptor-args.json и сводный
     <work>/acceptor-args-<YYYYMMDD>.json;
  3. Workflow({name: "second-acceptor", args: <содержимое acceptor-args>}) запускает оркестратор (Claude Code);
  4. finish <вывод workflow> — card.json без строк "null" (finish_second.second_card), validate_card.py --check-files
     (0 или 3 = нужен второй приёмщик), сверка acceptor, G-CHECKS, accepted_object/frames с константами и хэшей пакета
     с prepare, запись в журнал --log. Невалидная карточка уходит в card-invalid-<k>.json: повтор — новый запуск
     workflow по тем же аргументам;
  5. prepare-second (код 3, C10) — промпт второго приёмщика «Opus high» acceptor-prompt-2.md (те же константы и
     файлы, свежий контекст; профиль «Opus high», session_id workflow:acceptor2-<ASSET_ID>-r<N>), ASCII-аргументы
     workflow second-acceptor с effort high: <каталог приёмки>/second-acceptor-args.json и сводный
     <work>/second-acceptor-args-<YYYYMMDD>.json (C34); пакет не изменился с первой приёмки. Вывод workflow →
     finish_second.py (пара «Opus xhigh» + «Opus high» — два профиля, решение пользователя 2026-10-21).
Пакет во время приёмки не меняется (хэши prepare и finish). Был C:/tmp/concept-wave/sheet_acceptance.py.
`verification.json#draft` при наличии задаёт путь от корня репозитория к `<ASSET_ID>/<draft>/reports/tripo-run.json`.
`verification.json#design_front` задаёт принятый версионный анфас 1a: `path`, `sha256`, `acceptance_final`.
Выбранные записи 1c должны ссылаться на орто из соседнего `orthos/` этого запуска. Без `draft` допустим один каталог орто.

    python tools/art/pipeline_batch/sheet_acceptance.py prepare <key> <cycle> --work <dir> --date YYYY-MM-DD
    python tools/art/pipeline_batch/sheet_acceptance.py finish <workflow-output.json> --work <dir>
    python tools/art/pipeline_batch/sheet_acceptance.py prepare-second <key> <cycle> --work <dir> --date YYYY-MM-DD
    python tools/art/pipeline_batch/sheet_acceptance.py finish-second <result.json> --work <dir> --acceptor codex
    общие: [--owned <json>] [--log <jsonl>] [--acceptor opus] [--executor-session-id <id запускающего>]
           [--user-quote "дословная цитата задачи"]…

--executor-session-id — фактическая сессия запускающего (concept-sheet.md §11, F40, C9: субагент —
claude-code:<uuid>/agent:<name>); без флага — прежнее launcher:stage-1c-sheet-<YYYYMMDD> и предупреждение.
Траты: нет — приёмщики «Opus xhigh» и «Opus high» не тратят квот сервисов, строки журнала трат нет
(07-prompt-templates.md §3.4).
Код выхода: 0 — команда выполнена (итог каждой фигуры — в журнале), 1 — finish: хотя бы одна карточка не принята,
2 — ошибка входа или отключённый приёмщик (Sol 2026-10-20, Z-Code 2026-10-21).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _batch as b  # noqa: E402
from finish_second import results_of, second_card  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "concept"))

DELEGATION = ("Делегирование пользователя (2026-10-06, дословно): «Не знаю. Делай сам, меня это не касается. Все решения "
              "принимай».")
SCHEMA = "tools/art/acceptance/asset-acceptance-2.output-concept.schema.json"
LOCK = threading.Lock()
SOL_COMMANDS = ("accept", "all", "probe")  # полоса Sol (codex exec), отключена 2026-10-20


def default_row(key: str) -> dict:
    """Строка «своей» фигуры без файла --owned (C8): ASSET_ID и пакет — по правилу этапа 0 из content-key."""
    return {"asset_id": b.asset_id(key), "key": key, "package": f"art/imagegen/concept-{key}-codex", "status": "claimed"}


def first_label(aid: str, cycle: int) -> str:
    """label workflow первого приёмщика (acceptance-and-blender.md §8.3): acceptor-<ASSET_ID>-r<N>."""
    return f"acceptor-{aid}-r{cycle}"


def second_label(aid: str, cycle: int) -> str:
    """label workflow второго приёмщика (acceptance-and-blender.md §8.3): acceptor2-<ASSET_ID>-r<N>."""
    return f"acceptor2-{aid}-r{cycle}"


def limit_line(limit) -> str:
    """Строка промпта о `verification.json#limit_reached` (concept-sheet.md §5.5 п.5) — только когда список не пуст
    (C13); «<вид>: <пункты>; …»."""
    if not limit:
        return ""
    parts = []
    for x in limit if isinstance(limit, list) else [limit]:
        if isinstance(x, dict):
            items = x.get("failed_items", x.get("items", []))
            items = ", ".join(str(i) for i in items) if isinstance(items, list) else str(items)
            parts.append(f"{x.get('view', '?')}: {items}")
        else:
            parts.append(str(x))
    return ("Генератор исчерпал генерации запуска; проваленные пункты CHECKLIST: " + "; ".join(parts)
            + "; оцени их по рубрике, без автоматического снижения из-за записи исполнителя.\n")


def workflow_args(items: list, kind: str = "concept", first: bool = False) -> dict:
    """Аргументы workflow second-acceptor: items + строгая выходная схема вида без description/title (ASCII, C34)."""
    b.side_models()  # кладёт tools/art/acceptance в sys.path
    import _output_schema  # noqa: E402

    return _output_schema.workflow_args(kind, items, first)


def write_ascii_json(p, obj) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=True, indent=2) + "\n", encoding="ascii")


def read(p) -> str:
    return Path(p).read_text(encoding="utf-8-sig")


def data(p):
    return json.loads(read(p))


def write(p, x) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def merge_batch_args(batch: Path, item: dict, first: bool) -> None:
    """Сводный файл аргументов пачки: элемент того же каталога приёмки заменяется (C34)."""
    with LOCK:
        items = json.loads(batch.read_text(encoding="ascii"))["items"] if batch.is_file() else []
        items = [i for i in items if i.get("evidence") != item["evidence"]] + [item]
        write_ascii_json(batch, workflow_args(items, first=first))


class Sheet:
    def __init__(self, a):
        self.a = a
        self.repo = Path(a.repo)
        self.work = Path(a.work)
        self.date = a.date
        self.codex = getattr(a, "acceptor", "opus") == "codex"
        self.d8 = a.date.replace("-", "")
        self.log = Path(a.log) if a.log else self.work / "acceptance-log-1c.jsonl"
        # C9: фактический id запускающего (§11, F40); без флага — прежняя строка (обратная совместимость)
        self.executor_session_id = getattr(a, "executor_session_id", None) or f"launcher:stage-1c-sheet-{self.d8}"

    def view(self, package: Path, key: str, name: str) -> Path:
        from check_concept_views import InputError, view_input

        try:
            return view_input(package, key, name)
        except InputError as error:
            raise RuntimeError(str(error)) from error

    def rel(self, p) -> str:
        return b.rel(p, self.repo)

    def ev_dir(self, aid: str, cycle: int) -> Path:
        return self.repo / "art/pipeline-candidates" / aid / "evidence/acceptance-concept" / f"{self.d8}-sheet-r{cycle}"

    def package_hashes(self, p: Path) -> dict:
        return {self.rel(f): b.sha256(f) for f in p.rglob("*") if f.is_file()}

    def checked_refs(self, generation: dict) -> list[dict]:
        refs = generation["references"]
        for ref in refs:
            if b.sha256(self.repo / ref["path"]) != ref["sha256"]:
                raise RuntimeError(f"{generation['view']}: изменилась ссылка {ref['path']}")
        return refs

    def approved_design(self, asset: Path, p: Path, key: str, verification: dict) -> tuple[Path, list[Path]]:
        if "design_front" not in verification:
            return (p / "design" / f"{key}-front.png").resolve(), []

        approved = verification["design_front"]
        if not isinstance(approved, dict):
            raise RuntimeError("verification.json#design_front: нужна ссылка на принятый 1a")

        def repo_file(value, field):
            if not isinstance(value, str) or not value.strip() or Path(value).anchor or ".." in Path(value).parts:
                raise RuntimeError(f"{field}: нужен путь файла от корня репозитория")
            return (self.repo / value).resolve()

        design = repo_file(approved.get("path"), "design_front.path")
        digest = approved.get("sha256")
        canonical_package = self.repo / default_row(key)["package"]
        allowed_roots = (p.resolve(), canonical_package.resolve())
        if not any(design.is_relative_to(root) for root in allowed_roots) or design.suffix != ".png" \
                or not design.is_file() or approved["path"] != self.rel(design):
            raise RuntimeError("design_front.path: нужен точный путь PNG текущего или канонического пакета ассета")
        if b.sha256(design) != digest:
            raise RuntimeError("design_front.sha256: версия утверждённого анфаса изменилась")

        final = repo_file(approved.get("acceptance_final"), "design_front.acceptance_final")
        acceptance = (asset / "evidence" / "acceptance-concept").resolve()
        if final.name != "final.json" or final.parent.parent != acceptance or not final.is_file():
            raise RuntimeError("design_front.acceptance_final: нужен final.json приёмки этого ассета")
        result = data(final)
        if not isinstance(result, dict) or result.get("schema") != "unmatched.acceptance-final/1" \
                or result.get("asset_id") != asset.name or result.get("verdict") != "pass":
            raise RuntimeError("design_front.acceptance_final: нужен итог pass для этого ассета")

        cards = result.get("cards")
        if not isinstance(cards, list) or len(cards) != 2 or not all(isinstance(c, dict) for c in cards):
            raise RuntimeError("design_front.acceptance_final: нужны две карточки")
        evidence, sessions = [final], set()
        accepted = [{"path": self.rel(design), "sha256": digest}]
        for entry, name in zip(cards, ("card.json", "card-2.json")):
            card_path = repo_file(entry.get("path"), "design_front.acceptance_final.cards")
            if card_path != final.parent / name or not card_path.is_file():
                raise RuntimeError("design_front.acceptance_final: нет карточки этого цикла")
            card = data(card_path)
            session = entry.get("session_id")
            profile = entry.get("profile")
            score = entry.get("score")
            if not isinstance(card, dict) or card.get("schema") != "unmatched.concept-acceptance/1" \
                    or card.get("kind") != "concept" or card.get("asset_id") != asset.name \
                    or card.get("cycle") != result.get("cycle") or card.get("accepted_object") != accepted:
                raise RuntimeError("design_front.acceptance_final: карточка должна принимать точный анфас 1a")
            if card.get("verdict") != "pass" or entry.get("verdict") != "pass" \
                    or not isinstance(score, (int, float)) or not 8 <= score <= 10 or card.get("score") != score:
                raise RuntimeError("design_front.acceptance_final: обе карточки должны иметь pass от 8")
            if not isinstance(session, str) or not session.strip() or session in sessions \
                    or session == card.get("executor_session_id") or not isinstance(profile, str) \
                    or not profile.strip() or card.get("acceptor") != {"session_id": session, "profile": profile}:
                raise RuntimeError("design_front.acceptance_final: нужны независимые сессии приёмки")
            sessions.add(session)
            evidence.append(card_path)
        if result.get("score") != min(c["score"] for c in cards):
            raise RuntimeError("design_front.acceptance_final: итоговый балл не совпадает с карточками")
        return design, evidence

    def parent_refs(self, generation: dict, generations: list[dict]) -> set[Path]:
        view = generation["view"]
        parent_id = generation["parent_generation_id"]
        candidates = [g for g in generations if g.get("id") == parent_id]
        if not isinstance(parent_id, str) or not parent_id.strip() or len(candidates) != 1:
            raise RuntimeError(f"{view}: parent_generation_id не указывает на одну генерацию")
        parent = candidates[0]
        if parent["stage"] != "1c" or parent["view"] != view or parent is generation \
                or "parent_generation_id" in parent or parent.get("side_view") != generation.get("side_view"):
            raise RuntimeError(f"{view}: parent_generation_id должен указывать на прямую генерацию того же вида 1c")
        if not any(ref["path"] == parent["saved_path"] and ref["sha256"] == parent["sha256"]
                   for ref in generation["references"]):
            raise RuntimeError(f"{view}: нет вложения с точными путём и SHA-256 результата parent_generation_id")
        return {(self.repo / ref["path"]).resolve() for ref in self.checked_refs(parent)}

    def draft_orthos(self, asset: Path, p: Path, key: str, cardtext: str, verification: dict, selected: dict,
                     design: Path, generations: list[dict]) -> tuple[Path, Path | None]:
        if "draft" not in verification:
            if "design_front" in verification:
                raise RuntimeError("для версионного анфаса нужен verification.json#draft")
            orthos = [d for d in asset.glob("*-draft-tripo*/orthos")
                      if d.is_dir() and re.fullmatch(r".+-draft-tripo(?:-r\d+)?", d.parent.name)]
            if len(orthos) != 1:
                raise RuntimeError(f"каталогов орто черновика {len(orthos)}, нужен один или verification.json#draft")
            return orthos[0], None

        draft = verification["draft"]
        if not isinstance(draft, str) or not draft.strip() or Path(draft).anchor or ".." in Path(draft).parts:
            raise RuntimeError("verification.json#draft: нужен путь отчёта от корня репозитория")
        report = (self.repo / draft).resolve()
        asset = asset.resolve()
        if report.parent.parent.parent != asset or report.parent.name != "reports" or report.suffix != ".json":
            raise RuntimeError(f"verification.json#draft: отчёт должен быть в {self.rel(asset)}/<draft>/reports/")
        orthos = report.parent.parent / "orthos"
        if not report.is_file() or orthos.resolve() != orthos or not (orthos / "ortho-framing.json").is_file():
            raise RuntimeError(f"verification.json#draft: нужен отчёт и соседний orthos/ortho-framing.json: {draft}")

        versioned_path = self.rel(design) if "design_front" in verification else None
        if versioned_path:
            draft_record = data(report)
            if not isinstance(draft_record, dict) or draft_record.get("asset_id") != asset.name \
                    or draft_record.get("stage") != "1b draft" \
                    or draft_record.get("front_input") != {"path": versioned_path, "sha256": b.sha256(design)}:
                raise RuntimeError("verification.json#draft: черновик должен быть сделан из утверждённого анфаса")
            inventory = draft_record.get("orthos")
            if not isinstance(inventory, dict) or inventory.get("exit") != 0 \
                    or inventory.get("dir") != self.rel(orthos) or not isinstance(inventory.get("views"), dict):
                raise RuntimeError("verification.json#draft: нужен отчёт об успешном рендере ортопроекций")
            for view in ("front", "left", "back", "right"):
                image = orthos / f"ortho_{view}.png"
                expected = {"path": self.rel(image), "sha256": b.sha256(image)}
                if inventory["views"].get(view) != expected:
                    raise RuntimeError(f"verification.json#draft: не совпадает путь или SHA-256 ortho_{view}.png")

        side = b.scalar(cardtext, "SIDE_VIEW")
        if side not in ("left", "right") or selected["side"].get("side_view") != side:
            raise RuntimeError("side: выбранная запись 1c должна совпадать с SIDE_VIEW заявки")
        selected_side = {self.view(p, key, "side").resolve(), (self.repo / selected["side"]["saved_path"]).resolve()}
        for view, ortho_view in (("front", "front"), ("side", side), ("back", "back")):
            generation = selected[view]
            records = generation["references"]
            refs = {(self.repo / ref["path"]).resolve() for ref in records}
            expected = orthos / f"ortho_{ortho_view}.png"
            ortho_refs = refs
            if versioned_path and "parent_generation_id" in generation:
                parent_refs = self.parent_refs(generation, generations)
                if expected not in parent_refs:
                    raise RuntimeError(f"{view}: parent_generation_id должен ссылаться на {self.rel(expected)} из draft")
                ortho_refs = refs | parent_refs
            if expected not in ortho_refs or any(r.parent.name == "orthos" and r.parent != orthos for r in ortho_refs):
                raise RuntimeError(f"{view}: выбранная запись 1c должна ссылаться на {self.rel(expected)} из draft")
            if design not in refs or (versioned_path and not any(ref["path"] == versioned_path for ref in records)):
                raise RuntimeError(f"{view}: в выбранной записи 1c нет ссылки на утверждённый дизайн")
            if view == "back" and not refs & selected_side:
                raise RuntimeError("back: в выбранной записи 1c нет ссылки на выбранный side для материала")
        return orthos, report if versioned_path else None

    # ---------------------------------------------------------------------------------------------- 1. preflight
    def preflight(self, row: dict, cycle: int, tag: str = ""):
        aid, key = row["asset_id"], row["key"]
        p, e = self.repo / row["package"], self.ev_dir(aid, cycle)
        if not (self.repo / "art/pipeline-candidates" / aid).is_dir():
            raise RuntimeError(f"нет каталога ассета art/pipeline-candidates/{aid}")
        e.mkdir(parents=True, exist_ok=True)  # C8: каталог цикла создаётся здесь, заранее его заводить не нужно
        card = self.repo / "art/pipeline-candidates" / aid / "asset-card.yaml"
        cardtext = read(card)
        gens, prompts = data(p / "generation-records.json"), data(p / "prompts/concept-prompts.json")
        selected = {}
        for view in ("front", "side", "back"):
            sel = [g for g in gens if g.get("stage") == "1c" and g.get("view") == view and g.get("selected")]
            if len(sel) != 1:
                raise RuntimeError(f"{view}: выбранных записей 1c {len(sel)}")
            g = sel[0]
            if not prompts.get(g["prompt_key"]):
                raise RuntimeError(f"{view}: нет точного промпта {g['prompt_key']}")
            if not (b.sha256(self.repo / g["saved_path"]) == g["sha256"] == b.sha256(self.view(p, key, view))):
                raise RuntimeError(f"{view}: копия выбранного вида не совпадает")
            self.checked_refs(g)
            selected[view] = g
        for g in (g for g in gens if g.get("stage") == "1c"):
            if not (p / "checks" / f"{g['view']}-g{g['attempt']}" / "checks-report.json").is_file():
                raise RuntimeError(f"нет отчёта проверки кандидата {g['view']}-g{g['attempt']}")
        m = data(p / "manifest-sha256.json")
        m = m.get("files", m)
        if isinstance(m, list):
            m = {x["path"]: x for x in m}
        listed = set()
        for name, item in m.items():
            if not isinstance(item, dict) or "sha256" not in item:
                continue
            f = self.repo / name if name.startswith("art/") else p / name
            if not (f.is_file() and b.sha256(f) == item["sha256"] and f.stat().st_size == item["bytes"]):
                raise RuntimeError("manifest mismatch " + name)
            listed.add(f.resolve())
        actual = {f.resolve() for f in p.rglob("*") if f.is_file() and f != p / "manifest-sha256.json"}
        if listed != actual:
            raise RuntimeError("manifest coverage mismatch")
        bad = [self.rel(f) for f in p.rglob("*") if f.suffix in (".md", ".json") and (
            f.read_bytes()[:3] == b"\xef\xbb\xbf" or "????" in read(f) or "\ufffd" in read(f))]
        if bad:
            raise RuntimeError("invalid UTF-8 " + str(bad))
        verification = data(p / "verification.json")
        design, design_evidence = self.approved_design(card.parent, p, key, verification)
        orthos, draft_report = self.draft_orthos(card.parent, p, key, cardtext, verification, selected, design, gens)
        role = b.scalar(cardtext, "ROLE").strip("'")
        if not role:
            raise RuntimeError("в заявке нет ROLE")
        dest = self.work / "sheet-rechecks" / aid / f"r{cycle}"
        old = data(p / "checks-report.json")
        command = [sys.executable, "-X", "utf8", "tools/art/concept/check_concept_views.py", "--set", self.rel(p), "--key",
                   key, "--views", "front,side,back", "--role", role, "--palette", self.rel(p / "palette.json"),
                   "--sheet", "--out", str(dest)]
        if design_evidence:
            min_top_pct = (old.get("frame") or {}).get("min_top_pct")
            if min_top_pct is not None:
                if type(min_top_pct) not in (int, float) or not 0 <= min_top_pct < 50:
                    raise RuntimeError("checks-report.json#frame.min_top_pct должен быть от 0 до 50 (не включая 50)")
                command.extend(["--min-top-pct", str(min_top_pct)])
        if design_evidence and "facing" in old:
            facing = old["facing"]
            side_ortho = facing.get("ortho") if isinstance(facing, dict) else None
            expected = orthos / f"ortho_{b.scalar(cardtext, 'SIDE_VIEW')}.png"
            if not isinstance(side_ortho, str) or (self.repo / side_ortho).resolve() != expected \
                    or facing.get("ortho_sha256") != b.sha256(expected):
                raise RuntimeError("checks-report.json#facing: ссылка должна совпадать с SIDE_VIEW выбранного draft")
            command.extend(["--side-ortho", side_ortho])
        chk = b.run(command, self.repo)
        write(dest / "launcher-check.txt", chk.stdout + chk.stderr)
        if chk.returncode not in (0, 1):
            raise RuntimeError(f"не выполнен check_concept_views: {chk.stderr.strip() or chk.returncode}")
        new = data(dest / "checks-report.json")

        def comparable(x):
            return [i["sha256"] for i in x["inputs"]], x["checks"], x["summary"], x["verdict"], x.get("frame")

        if comparable(old) != comparable(new) or (design_evidence and old.get("facing") != new.get("facing")):
            raise RuntimeError("повтор check_concept_views расходится с checks-report.json пакета")
        if chk.returncode != 0:
            raise RuntimeError("G-CHECKS FAIL до приёмки")
        hashes = self.package_hashes(p)
        if tag and (e / "launcher-preflight.json").is_file() \
                and data(e / "launcher-preflight.json").get("package_hashes") != hashes:
            raise RuntimeError("пакет изменился после первой приёмки: второй приёмщик судил бы другие файлы")
        write(e / f"launcher-preflight{tag}.json", dict(selected_records=True, manifest=True, utf8=True, recheck_exit=0,
                                                        recheck_same=True, package_hashes=hashes))
        review_evidence = design_evidence + ([draft_report] if draft_report else [])
        return p, e, card, cardtext, orthos, verification, design, review_evidence, old

    # ------------------------------------------------------------------------------------------------- 2. prompt
    def prepare(self, row: dict, cycle: int, second: bool = False):
        """Промпт и константы для независимой приёмки листа.
        second=False — первый приёмщик «Opus xhigh» (acceptor-prompt.md, acceptor-args.json, effort xhigh);
        second=True — второй «Opus high», после первой карточки (acceptor-prompt-2.md, second-acceptor-args.json,
        effort high; C10)."""
        sm = b.side_models()
        profile = sm.CODEX_INDEPENDENT if self.codex else (sm.SECOND if second else sm.FIRST)
        label = second_label(row["asset_id"], cycle) if second else first_label(row["asset_id"], cycle)
        session = self.a.acceptor_session_id if self.codex else "workflow:" + label
        if self.codex:
            if not self.a.executor_session_id or not session or min(len(self.executor_session_id), len(session)) < 3:
                raise RuntimeError("Codex: нужны явные --executor-session-id и --acceptor-session-id")
            if self.executor_session_id == session:
                raise RuntimeError("Codex: сессия приёмщика совпадает с сессией исполнителя")
        if second:
            e0 = self.ev_dir(row["asset_id"], cycle)
            if not (e0 / "card.json").is_file():
                raise RuntimeError(f"нет первой карточки {self.rel(e0 / 'card.json')}: второй приёмщик — после неё")
            if (e0 / "card-2.json").exists():
                raise RuntimeError(f"карточка второго приёмщика уже есть: {self.rel(e0 / 'card-2.json')}")
            if self.codex:
                first = data(e0 / "card.json")
                if first["acceptor"]["profile"] != profile or first["executor_session_id"] != self.executor_session_id:
                    raise RuntimeError("Codex: профиль или сессия исполнителя отличаются от первой карточки")
                if first["acceptor"]["session_id"] == session:
                    raise RuntimeError("Codex: сессии двух приёмщиков должны различаться")
        p, e, card, cardtext, orthodir, verification, design, review_evidence, checks = self.preflight(
            row, cycle, "-2" if second else "")
        aid, key = row["asset_id"], row["key"]
        orthos = sorted(orthodir.glob("*.png"))
        qref_match = re.search(r"""^QUALITY_REFERENCE:[^\r\n]*\n[ \t]+-[ \t]+(["']?)(art/[^"'\r\n]+\.png)\1[ \t]*(?:#[^\r\n]*)?$""",
                               cardtext, re.M)
        if not qref_match or ".." in Path(qref_match[2]).parts:
            raise RuntimeError("в QUALITY_REFERENCE заявки нужен путь PNG от корня репозитория")
        qref = qref_match[2]
        views = [self.view(p, key, v) for v in ("front", "side", "back")]
        images = views + [p / f"sheet-{key}.png", design] + orthos + [self.repo / qref]
        missing = [str(f) for f in images if not f.is_file()]
        if missing:
            raise RuntimeError(f"нет изображений {missing}")
        prev = (self.rel(e.parent / f"{self.d8}-sheet-r{cycle - 1}" / "card.json") if cycle > 1 else None)
        if second:
            who = (f"Ты — второй независимый приёмщик «{profile}», не исполнитель; первую карточку (card.json) ты не "
                   "видишь и не открываешь.")
        else:
            who = f"Ты — отдельный приёмщик «{profile}», не исполнитель."
        how_images = ("Открой каждый файл как картинку инструментом Read, каждый целиком: к этому промпту "
                      "изображения не приложены. Список изображений:")
        text_tool = "Read"
        style_note = ""
        if self.codex:
            text_tool = "чтения файлов"
            how_images = ("Открой каждый файл как изображение целиком инструментом просмотра картинок. "
                          "Текстовые отчёты прочитай в UTF-8. Список изображений:")
            style_note = ("Если пользователь задал стиль сатинового серебра, в Q используй эталон для сравнения "
                          "скульптурной детализации, а в P — заданную одноцветную палитру и якоря. "
                          "Оцени сохранность формы и деталей в металле.\n")
        session_line = (f"acceptor.session_id — ровно {session}. Пункт item в rework_fix_list и known_issues — только "
                        "S, C, Q, P или G-CHECKS; пустое необязательное поле — JSON null, не строка \"null\".")
        constants = dict(schema="unmatched.concept-acceptance/1", kind="concept", asset_id=aid, clip=None,
                         cycle=f"r{cycle}", date=self.date, previous_card=prev,
                         accepted_object=[dict(path=self.rel(f), sha256=b.sha256(f)) for f in views],
                         frames=dict(dir=self.rel(p), files=[f"sheet-{key}.png"] + [f.name for f in views]
                                     + ["checks-report.json"]),
                         reports=[self.rel(p / f) for f in ("checks-report.json", "generation-records.json",
                                                            "verification.json")],
                         acceptor=dict(profile=profile, session_id=session),
                         executor_session_id=self.executor_session_id,
                         decided_by="delegated (ВР-реестр 2026-10-06)")
        rubric = read(self.repo / b.SKILL)
        rubric = rubric[rubric.index("## 11."):rubric.index("## 12.")]
        quotes = "".join(f"Задача пользователя (дословно): «{q}».\n" for q in self.a.user_quote)
        limit = limit_line(verification.get("limit_reached", []))
        prompt = f"""# Приёмка 1c sheet {aid}, цикл r{cycle}
{DELEGATION}
{quotes}Траты на приёмке: нет. {who} Файлы не правишь, ничего не генерируешь, не запускаешь validate_card.py, Blender, git, Unreal, Tripo, SYNTX, Gemini, браузер или других агентов.
Твоя единственная выдача — JSON-карточка (структурный вывод). Её сохраняет запускающий. Текстовые файлы открывай инструментом {text_tool} (UTF-8). Если кириллица всё равно пришла кракозябрами — это сбой окружения: не оценивай по догадкам, верни карточку, где verdict_reason начинается со слов «СБОЙ ОКРУЖЕНИЯ: кириллица не читается» (concept-sheet.md §11, RA-03). Не читай посторонние карточки, чаты или пакеты.
Ты — приёмщик этапа 1 скилла 3d-model-pipeline (концепт-лист). Объект: 1c виды {key} в списке файлов и лист sheet-{key}.png пакета {self.rel(p)}.
{how_images}
{json.dumps([self.rel(f) for f in images], ensure_ascii=False, indent=2)}
Эталон качества: {qref}. Для 1c — утверждённый дизайн {self.rel(design)} и ортопроекции 1b {self.rel(orthodir)}. SIDE_VIEW заявки задаёт сторону принимаемого side.
Прочитай {self.rel(p / 'checks-report.json')}, {self.rel(p / 'generation-records.json')}, {self.rel(p / 'verification.json')}, {self.rel(p / 'palette.json')}, {self.rel(card)} и {self.rel(orthodir / 'ortho-framing.json')}. Предыдущая карточка: {prev}; на r2 проверь закрытие её списка, а баллы ставь заново.
Выдержка карточки ассета (DESCRIPTION_EN, ANCHORS_EN, PALETTE, ANATOMY, WEAPON_HAND, SIDE_VIEW):
{cardtext}
Рубрика: concept-sheet.md §11, полный раздел:
{rubric}
Применяй рубрику 1c, четыре числовых измерения S,C,Q,P. C здесь оценивается по согласованности всех трёх видов; фиксированный C 1.5 относится только к 1a.
{style_note}T- или A-поза = S 0. Балл по якорям, шаг 0.5; обоснование с именами файлов из frames.files. G-CHECKS единственный гейт: checks-report.json#summary.FAIL = {checks['summary']['FAIL']}; source строго {self.rel(p / 'checks-report.json')}. WARN не гейт, учитывай их в C.
rework_fix_list — только измерения <2 и G-CHECKS при FAIL; пункт item, frame (имя вида из frames.files), fix (одна английская строка для CORRECTION), tool (Gemini 1c CORRECTION | Tripo 1b черновик | Gemini 1a). При не-pass список должен покрывать каждое измерение ниже 2 и FAIL гейта. При pass [] и замечания в known_issues. known_issues.item только S,C,Q,P,G-CHECKS.
Причину, уже присутствующую в орто, направляй tool Tripo 1b черновик; ошибку в самом approved design — Gemini 1a. Для поверхностной детали, рамки или ракурса одного вида — Gemini 1c CORRECTION. Укажи конкретный дефектный вид, не назначай слепую перегенерацию.
score half-up: sum(S,C,Q,P)/8*10. Гейт FAIL, любое значение <1 или score <8 => return_to_stage_1, иначе pass; r4 без pass => escalate_user. При не-pass заполни verdict_reason.
Заполни все поля таблицы Карточка §11; обязательные константы (скопировать без изменения):
{json.dumps(constants, ensure_ascii=False, indent=2)}
При pass status_note содержит «художественно принято, по делегированию (docs/game-design/decisions/2026-10-06-visual-delegated-decisions.md)».
В строгой схеме необязательные поля представлены null. {session_line}
{limit}Верни только JSON карточки по {SCHEMA}.
"""
        if "{{" in prompt:
            raise RuntimeError("незаполненный плейсхолдер")
        tag = "-2" if second else ""
        write(e / f"acceptor-prompt{tag}.md", prompt)
        inputs = dict(images=[self.rel(f) for f in images], constants=constants)
        item = dict(asset=aid, evidence=self.rel(e), label=label, prompt=self.rel(e / f"acceptor-prompt{tag}.md"))
        if self.codex or review_evidence:
            references = images + [card, orthodir / "ortho-framing.json"] + review_evidence
            inputs["review_hashes"] = {self.rel(f): b.sha256(f) for f in references}
            if second and data(e / "launcher-inputs.json").get("review_hashes") != inputs["review_hashes"]:
                raise RuntimeError("изображения и исходные отчёты изменились после первой приёмки")
        if self.codex:
            write(e / f"codex-review{tag}.json", dict(item, profile=profile, session_id=session, schema=SCHEMA))
        else:
            name = "second-acceptor-args" if second else "acceptor-args"
            write_ascii_json(e / f"{name}.json", workflow_args([item], first=not second))
            merge_batch_args(self.work / f"{name}-{self.d8}.json", item, first=not second)
        write(e / f"launcher-inputs{tag}.json", inputs)
        return e, p, prompt, images

    # ------------------------------------------------------------------------------------------------- 4. finish
    def append(self, row, cycle, score, verdict, validate_exit, card, notes="") -> dict:
        rec = dict(asset_id=row["asset_id"], cycle=f"r{cycle}", score=score, verdict=verdict, validate_exit=validate_exit,
                   card_path=self.rel(card) if card else None, notes=notes)
        with LOCK:
            self.log.parent.mkdir(parents=True, exist_ok=True)
            with self.log.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return rec

    def finish(self, item: dict, second: bool = False) -> dict:
        """Сверка с подготовленным пакетом, затем валидация карточки или пары."""
        tag = "-2" if second else ""
        e = self.repo / item["evidence"]
        m = re.search(r"-sheet-r(\d+)$", e.name)
        cycle = int(m[1]) if m else 0
        row = {"asset_id": item.get("asset") or e.parents[2].name}  # <aid>/evidence/acceptance-concept/<цикл>
        out = e / f"card{tag}.json"
        try:
            if not m:
                raise RuntimeError(f"каталог приёмки не <YYYYMMDD>-sheet-r<N>: {item['evidence']}")
            if out.exists():
                raise RuntimeError(f"карточка уже есть: {self.rel(out)}")
            if not (e / f"launcher-inputs{tag}.json").is_file() or not (e / f"launcher-preflight{tag}.json").is_file():
                raise RuntimeError(f"нет launcher-inputs{tag}.json / launcher-preflight{tag}.json: сначала prepare")
            inputs = data(e / f"launcher-inputs{tag}.json")
            const = inputs["constants"]
            is_codex = const["acceptor"]["profile"] == b.side_models().CODEX_INDEPENDENT
            if self.codex != is_codex:
                raise RuntimeError("режим --acceptor не совпадает с подготовленной карточкой")
            obj = second_card(item["card"])
            if obj.get("acceptor") != const["acceptor"]:
                raise RuntimeError(f"acceptor {obj.get('acceptor')} ≠ константе {const['acceptor']}")
            if obj.get("accepted_object") != const["accepted_object"] or obj.get("frames") != const["frames"]:
                raise RuntimeError("объект или кадры отличаются от §11")
            if is_codex:
                differing = [field for field, expected in const.items() if obj.get(field) != expected]
                if differing:
                    raise RuntimeError(f"карточка отличается от констант: {', '.join(differing)}")
            p = self.repo / const["frames"]["dir"]
            if data(e / f"launcher-preflight{tag}.json")["package_hashes"] != self.package_hashes(p):
                raise RuntimeError("пакет изменился после prepare: приёмщик судил другие файлы")
            for file, sha in inputs.get("review_hashes", {}).items():
                if b.sha256(self.repo / file) != sha:
                    raise RuntimeError(f"изображение или отчёт изменились после prepare: {file}")
            gate = (obj.get("gates") or {}).get("G-CHECKS")
            if isinstance(gate, dict):
                expected = "PASS" if data(p / "checks-report.json")["summary"]["FAIL"] == 0 else "FAIL"
                if gate.get("status") != expected or (is_codex and gate.get("source") != const["reports"][0]):
                    raise RuntimeError("гейт G-CHECKS противоречит отчёту")
            validator = [sys.executable, "-X", "utf8", "tools/art/acceptance/validate_card.py"]
            if second:
                validator += [self.rel(e / "card.json"), "--second", self.rel(out), "--same-profile-ok",
                              "--final-json", self.rel(e / "final.json")]
            else:
                validator.append(self.rel(out))
            write(out, obj)
            val = b.run(validator + ["--print-verdict", "--check-files"], self.repo)
            write(e / f"validate{tag}.txt", val.stdout + val.stderr)
            if val.returncode not in ((0,) if second else (0, 3)):
                k = 1
                while (e / f"card{tag}-invalid-{k}.json").exists():
                    k += 1
                invalid = e / f"card{tag}-invalid-{k}.json"
                out.rename(invalid)
                rec = self.append(row, cycle, obj.get("score"), "card_invalid", val.returncode, invalid,
                                  "карточка невалидна: " + ((val.stdout + val.stderr).strip().splitlines() or [""])[-1])
                print("INVALID", json.dumps(rec, ensure_ascii=False), flush=True)
                return rec
            notes = ""
            if second:
                final = data(e / "final.json")
                obj = dict(obj, score=final["score"], verdict=final["verdict"])
            if val.returncode == 3:
                if is_codex:
                    notes = ("нужен второй приёмщик: prepare-second --acceptor codex → отдельная сессия Codex → "
                             "finish-second --acceptor codex")
                else:
                    notes = ("нужен второй приёмщик: prepare-second → Workflow second-acceptor (Opus high, effort high, "
                             "свежий контекст) → finish_second.py")
                write(e / "note.md", notes + "\n")
            elif obj["verdict"] == "return_to_stage_1" and (p / "README.md").is_file() \
                    and "unstability.ai" in read(p / "README.md").lower():
                notes = "нужна доработка — виды лицензированной фигуры делаются вне Gemini (unstability.ai)"
                write(e / "note.md", notes + "\n\n" + json.dumps(obj["rework_fix_list"], ensure_ascii=False,
                                                                 indent=2) + "\n")
            rec = self.append(row, cycle, obj["score"], obj["verdict"], val.returncode, out, notes)
            print("DONE", json.dumps(rec, ensure_ascii=False), flush=True)
            return rec
        except Exception as exc:  # noqa: BLE001 - фигура блокируется, пачка идёт дальше
            if e.is_dir():
                write(e / "launcher-error.txt", str(exc) + "\n")
            rec = self.append(row, cycle, None, "launcher_blocked", None, None, str(exc))
            print("BLOCKED", json.dumps(rec, ensure_ascii=False), flush=True)
            return rec


def main(argv=None) -> int:
    b.utf8_streams()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("command", choices=("prepare", "finish", "prepare-second", "finish-second") + SOL_COMMANDS)
    ap.add_argument("key", nargs="?", help="content-key (prepare/prepare-second) или вывод workflow (finish)")
    ap.add_argument("cycle", nargs="?", type=int, help="номер цикла N (prepare/prepare-second)")
    ap.add_argument("--work", required=True, help="рабочий каталог пачки (журнал, перепроверки, аргументы workflow)")
    ap.add_argument("--owned", default=None,
                    help="JSON-список своих фигур [{asset_id, key, package, status: \"claimed\"}] (по умолчанию "
                         "<work>/sheet-acceptance-owned.json; для одной фигуры можно без файла)")
    ap.add_argument("--log", default=None, help="журнал приёмок (по умолчанию <work>/acceptance-log-1c.jsonl)")
    ap.add_argument("--date", default=dt.date.today().isoformat(), help="дата цикла YYYY-MM-DD (<YYYYMMDD>-sheet-rN)")
    ap.add_argument("--acceptor", default="opus", choices=("opus", "codex", "zcode", "sol"),
                    help="opus — Workflow (по умолчанию); codex — внешний независимый приёмщик концепта; "
                         "zcode и sol отключены")
    ap.add_argument("--acceptor-session-id", help="фактическая отдельная сессия приёмщика Codex")
    ap.add_argument("--executor-session-id", default=None,
                    help="фактическая сессия запускающего для executor_session_id карточки (§11, F40; "
                         "субагент — claude-code:<uuid>/agent:<name>)")
    ap.add_argument("--user-quote", action="append", default=[], help="дословная цитата задачи пользователя (в промпт)")
    ap.add_argument("--repo", default=str(b.REPO))
    try:
        a = ap.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)
    sm = b.side_models()
    if a.command in SOL_COMMANDS or a.acceptor == "sol":
        print(f"ERROR: {a.command}: {sm.SOL_GONE}. Opus-путь: prepare <key> <N> → Workflow second-acceptor по "
              "<каталог приёмки>/acceptor-args.json → finish <вывод workflow>.", file=sys.stderr)
        return 2
    if a.acceptor == "zcode":
        print(f"ERROR: {a.command}: {sm.ZCODE_GONE}.", file=sys.stderr)
        return 2
    s = Sheet(a)
    if a.command in ("finish", "finish-second"):
        second = a.command == "finish-second"
        if second and not s.codex:
            print("ERROR: finish-second: нужен --acceptor codex", file=sys.stderr)
            return 2
        if not a.key:
            print(f"ERROR: {a.command}: нужен JSON с карточкой приёмщика", file=sys.stderr)
            return 2
        try:
            res = results_of(json.loads(Path(a.key).read_text(encoding="utf-8-sig")))
        except (OSError, ValueError, KeyError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        recs = [s.finish(r, second=second) for r in res]
        return 0 if all(r["verdict"] not in ("card_invalid", "launcher_blocked") for r in recs) else 1
    if not a.executor_session_id and not s.codex:
        print(f"WARN: --executor-session-id не задан: executor_session_id = {s.executor_session_id} (§11 ждёт "
              "фактический id запускающего, F40)", file=sys.stderr)
    owned = Path(a.owned) if a.owned else Path(a.work) / "sheet-acceptance-owned.json"
    try:
        if not owned.is_file() and not a.owned and a.key:
            rows = [default_row(a.key)]  # C8: одна фигура без файла своих
        else:
            rows = [r for r in data(owned) if r.get("status") == "claimed"]
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    row = next((r for r in rows if r["key"] == a.key), None)
    if row is None or not a.cycle:
        print(f"ERROR: {a.command}: нужен ключ из своих фигур и номер цикла ({a.key!r}, {a.cycle!r})", file=sys.stderr)
        return 2
    second = a.command == "prepare-second"
    try:
        e, _p, prompt, images = s.prepare(row, a.cycle, second=second)
    except (RuntimeError, OSError, KeyError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    tag = "-2" if second else ""
    out = {"evidence": s.rel(e), "images": len(images), "prompt_chars": len(prompt),
           "prompt": s.rel(e / f"acceptor-prompt{tag}.md")}
    if s.codex:
        out["review"] = s.rel(e / f"codex-review{tag}.json")
    else:
        name = "second-acceptor-args" if second else "acceptor-args"
        out["args"] = s.rel(e / f"{name}.json")
        out["batch_args"] = (Path(a.work) / f"{name}-{s.d8}.json").as_posix()
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

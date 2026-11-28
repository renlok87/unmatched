"""Этап 1b после одного черновика Tripo Studio: перенос GLB, проверка контейнера, source-spec + register-source, tripo-run.json, ортопроекции draft_orthos.

tripo3d-stages.md §5.2 п.6–9, §6 п.7–8, 10. Переносит GLB в <run>/source/<ck>-draft-tripo-<task8>.glb, проверяет
контейнер glTF 2, пишет source-specs/tripo-<task8>-draft.json и регистрирует его, пишет reports/tripo-run.json,
рендерит орто (tools/art/concept/draft_orthos.py, аспект 4:3 у winged-biped). Строку журнала трат пишет вызывающий
сразу после клика (§6 п.6, tripo_log.py). Был C:/tmp/concept-wave/post_1b.py.

    python tools/art/pipeline_batch/post_1b.py <content-key> <task_uuid> <downloaded.glb> <balance_before> <balance_after> \
        [--quoted 30] [--date YYYYMMDD] [--front <путь от корня репо>] [--dry-run]

Перед первой записью фронт сверяется с запросом из generation-request/manifest.json.
При нескольких запросах для новой задачи выберите --front.
Старые прогоны без подготовленных запросов используют design/<content-key>-front.png.
Повторный запуск проверяет зарегистрированные входы и сохраняет исходный source-spec.
--dry-run: проверить контейнер и напечатать план, ничего не переносить, не писать и не запускать.
Код выхода: 0 — готово, 1 — контейнер FAIL или register/орто с ошибкой, 2 — ошибка входа.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _batch as b  # noqa: E402


def draft_front(repo: Path, generation_dir: Path, manifest: dict, aid: str, key: str,
                requested: str | None) -> tuple[str, str, str | None]:
    requests = manifest.get("generation_requests", [])
    if not requests and requested is None:
        front = f"art/imagegen/concept-{key}-codex/design/{key}-front.png"
        return front, b.sha256(repo / front), None

    matches = []
    for entry in requests:
        request = generation_dir / entry["path"]
        b.rel(request, generation_dir)
        if b.sha256(request) != entry["sha256"]:
            raise ValueError(f"хэш запроса изменился: {request}")
        data = json.loads(request.read_text(encoding="utf-8"))
        if (data["asset_id"], data["service"], data["mode"], data["model_label"], data["request_key"]) != (
                aid, "tripo-studio", "single-image", "H3.1", entry["request_key"]):
            raise ValueError(f"несовместимый запрос Tripo Studio 1b: {request}")
        if set(data["inputs"]) != {"front"} or data.get("input_problems"):
            raise ValueError(f"запрос 1b должен содержать один проверенный слот front: {request}")
        source = data["inputs"]["front"]
        front = b.rel(repo / source["path"], repo)
        if requested is None or requested == front:
            matches.append((front, source["sha256"], b.rel(request, repo)))
    if not matches:
        raise ValueError(f"нет подготовленного запроса 1b для фронта {requested}")
    if len(matches) != 1:
        raise ValueError("несколько подходящих запросов 1b; укажите --front с однозначным путём из манифеста")
    front, digest, request_rel = matches[0]
    if b.sha256(repo / front) != digest:
        raise ValueError(f"хэш фронта изменился после подготовки запроса: {front}")
    return front, digest, request_rel


def existing_spec(path: Path, registered: dict | None, *, aid: str, task: str,
                  glb_rel: str, glb_sha: str, glb_bytes: int) -> dict | None:
    if not path.is_file() and registered is None:
        return None
    spec = json.loads(path.read_text(encoding="utf-8"))
    if registered is not None and spec != registered["spec"]:
        raise ValueError(f"source-spec не совпадает с зарегистрированной записью: {path}")
    if (spec["asset_id"], spec["task_id"], spec["source_id"]) != (aid, task, path.stem):
        raise ValueError(f"source-spec относится к другой задаче: {path}")
    draft = next((item for item in spec["files"] if item["role"] == "draft-glb"), {})
    if (draft.get("path"), draft.get("expected_sha256"), draft.get("expected_bytes")) != (glb_rel, glb_sha, glb_bytes):
        raise ValueError(f"GLB отличается от source-spec задачи: {path}")
    if registered is not None:
        draft = next((item for item in registered["files"] if item["role"] == "draft-glb"), {})
        if (draft.get("path"), draft.get("sha256"), draft.get("bytes")) != (glb_rel, glb_sha, glb_bytes):
            raise ValueError(f"GLB отличается от зарегистрированной записи: {path}")
    return spec


def draft_spec(*, aid: str, k: str, task: str, dst_rel: str, glb_sha: str, glb_bytes: int, g: dict, front_rel: str,
               front_sha: str, date_iso: str, quoted: float, before: float, after: float, report_rel: str,
               request_rel: str | None = None, prompt_rel: str | None = None) -> dict:
    t8 = task[:8]
    concept_dir = f"art/imagegen/concept-{k}-codex"
    if prompt_rel is None and (request_rel is None or front_rel == f"{concept_dir}/design/{k}-front.png"):
        prompt_rel = f"{concept_dir}/prompts.md"
    return {
        "schema": "unmatched.tripo-pipeline.source-spec/1", "source_id": f"tripo-{t8}-draft", "asset_id": aid,
        "service": "tripo-studio", "task_id": task, "parent_task_id": None,
        "task_url": f"https://studio.tripo3d.ai/ru/workspace/generate/{task}", "date": date_iso,
        "iteration": "этап 1b 3d-model-pipeline: черновик для ортопроекций",
        "model_version": {"ui_label": "H3.1 - Макс.кач.", "backend": None, "note": "подпись UI формы"},
        "generation": {
            "mode": "single-image",
            "views": {"front": {"path": front_rel, "sha256": front_sha}, "left": None, "right": None, "back": None},
            "input_manifest": request_rel, "concept_prompts": prompt_rel,
            "slot_note": "черновик: один дизайн-front (tripo3d-stages.md §5.2)",
            "settings": {"output": "Геометрия и текстура (по умолчанию формы)", "generate_parts": False,
                         "parts_mode": None, "ultra_mesh_quality": None, "polygon_count": None, "texture_8k": False,
                         "remove_lighting": None, "pbr": False, "privacy": True, "topology": None,
                         "ai_completion": None, "seed": None,
                         "settings_note": "форма HD модель по умолчанию, по частям выкл., 8K выкл., Приватный"}},
        "operations": [{"op": "generate", "mode": "HD модель, одно изображение, H3.1 Макс.кач.", "history_time": None,
                        "evidence": report_rel,
                        "credits": {"unit": "studio-credits", "quoted": quoted, "observed_debit": before - after,
                                    "balance_before": before, "balance_after": after}}],
        "files": [{"role": "draft-glb", "path": dst_rel, "expected_sha256": glb_sha, "expected_bytes": glb_bytes,
                   "produced_by": "generate", "origin": "Studio GLB export, unmodified", "in_git": False}],
        "git_policy": "черновик не идёт в этап 3, GLB не коммитится (tripo3d-stages.md §5.2 п.10); восстанавливается по task_url",
        "expectations": {"draft-glb": {"glb_mesh_count": g["mesh_count"], "glb_triangles": g["triangles"],
                                       "glb_materials": g["materials"], "glb_images": g["images"], "glb_skins": g["skins"],
                                       "armatures": 0}},
        "evidence": [report_rel, "docs/game-design/visual/credits-ledger.json"],
    }


def main(argv=None) -> int:
    b.utf8_streams()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("key", help="content-key (kebab)")
    ap.add_argument("task", help="task uuid Studio")
    ap.add_argument("glb", help="выгруженный GLB (Downloads)")
    ap.add_argument("before", type=float, help="баланс кредитов до")
    ap.add_argument("after", type=float, help="баланс кредитов после")
    ap.add_argument("--quoted", type=float, default=30)
    ap.add_argument("--date", default=dt.date.today().strftime("%Y%m%d"))
    ap.add_argument("--front", type=Path, help="подготовленный фронт из манифеста, путь от корня репозитория")
    ap.add_argument("--repo", default=str(b.REPO))
    ap.add_argument("--dry-run", action="store_true")
    try:
        a = ap.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)
    repo = Path(a.repo)
    try:
        k, task, t8 = a.key, a.task, a.task[:8]
        aid = b.asset_id(k)
        A = repo / f"art/pipeline-candidates/{aid}"
        card = (A / "asset-card.yaml").read_text(encoding="utf-8")
        aspect = "4:3" if b.scalar(card, "ANATOMY") == "winged-biped" else "3:4"
        run_dir = A / f"{a.date}-draft-tripo"
        generation_dir = run_dir / "generation-request"
        manifest_path = generation_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
        if manifest and manifest["asset_id"] != aid:
            raise ValueError(f"манифест {manifest_path} относится к другому ассету")
        if a.front is not None and a.front.anchor:
            raise ValueError("--front: укажите путь от корня репозитория")
        requested = b.rel(repo / a.front, repo) if a.front is not None else None
        dst = run_dir / "source" / f"{k}-draft-tripo-{t8}.glb"
        dst_rel = b.rel(dst, repo)
        downloaded = Path(a.glb)
        src = dst if dst.exists() else downloaded
        data = src.read_bytes()
        glb_sha = hashlib.sha256(data).hexdigest()
        sid = f"tripo-{t8}-draft"
        sp = A / "source-specs" / f"{sid}.json"
        registered = manifest.get("sources", {}).get(sid)
        spec = existing_spec(sp, registered, aid=aid, task=task, glb_rel=dst_rel, glb_sha=glb_sha, glb_bytes=len(data))
        if spec is None:
            front_rel, front_sha, request_rel = draft_front(repo, generation_dir, manifest, aid, k, requested)
        else:
            input_record = spec["generation"]["views"]["front"]
            front_rel = b.rel(repo / input_record["path"], repo)
            front_sha = b.sha256(repo / front_rel)
            if (requested is not None and requested != front_rel) or front_sha != input_record["sha256"]:
                raise ValueError(f"фронт отличается от source-spec задачи: {sp}")
            request_rel = spec["generation"].get("input_manifest")
        if spec is not None and downloaded.is_file() and downloaded.resolve() != src.resolve():
            if b.sha256(downloaded) != glb_sha:
                raise ValueError(f"выгруженный GLB отличается от сохранённого: {downloaded}")
        front_input = {"path": front_rel, "sha256": front_sha}
        visual_card_id = b.scalar(card, "VISUAL_CARD_ID")
        report_path = run_dir / "reports/tripo-run.json"
        report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.is_file() else {}
        if report.get("task_id", task) != task:
            raise ValueError(f"отчёт прогона относится к другой задаче: {report_path}")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    ok = b.container_ok(data)
    if a.dry_run:
        print(json.dumps({"dry_run": True, "asset_id": aid, "glb": src.as_posix(), "dst": dst_rel,
                          "container": "OK" if ok else "FAIL", "bytes": len(data), "aspect": aspect,
                          "visual_card_id": visual_card_id, "front_input": front_input, "generation_request": request_rel,
                          "source_registered": registered is not None},
                         ensure_ascii=False, indent=1))
        return 0 if ok else 1
    if not ok:
        print(f"ERROR: контейнер GLB не прошёл проверку: {src}", file=sys.stderr)
        return 1

    ortho_dir = run_dir / "orthos"
    ortho_files = ["ortho-framing.json", *(f"ortho_{v}.png" for v in ("front", "left", "back", "right"))]
    complete = (registered is not None and (report.get("orthos") or {}).get("exit") == 0
                and all((ortho_dir / name).is_file() for name in ortho_files))
    if complete and dst.exists():
        print(f"{k} источник {sid} и ортопроекции уже готовы")
        return 0
    g = b.inspect_glb(src)
    report_rel = b.rel(report_path, repo)
    date_iso = f"{a.date[:4]}-{a.date[4:6]}-{a.date[6:]}"
    if spec is None:
        sibling_prompt = (repo / front_rel).with_name("prompt.txt")
        prompt_rel = b.rel(sibling_prompt, repo) if sibling_prompt.is_file() else None
        spec = draft_spec(aid=aid, k=k, task=task, dst_rel=dst_rel, glb_sha=glb_sha, glb_bytes=len(data), g=g,
                          front_rel=front_rel, front_sha=front_sha, date_iso=date_iso, quoted=a.quoted,
                          before=a.before, after=a.after, report_rel=report_rel, request_rel=request_rel,
                          prompt_rel=prompt_rel)
        sp.parent.mkdir(exist_ok=True)
        try:
            with sp.open("x", encoding="utf-8") as out:
                out.write(json.dumps(spec, ensure_ascii=False, indent=2) + "\n")
        except FileExistsError:
            print(f"ERROR: source-spec появился во время обработки: {sp}", file=sys.stderr)
            return 2
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(src, dst)
    if complete:
        print(f"{k} источник {sid} и ортопроекции уже готовы")
        return 0

    report_path.parent.mkdir(exist_ok=True)
    if registered is None:
        if not report_path.exists():
            report_path.write_text("{}", encoding="utf-8")
        reg = b.run([sys.executable, "tools/tripo-pipeline/tripo_pipeline.py", "register-source", "--run-dir",
                     b.rel(generation_dir, repo), "--spec", b.rel(sp, repo)], repo)
        registration = {"exit": reg.returncode, "out": (reg.stdout + reg.stderr).strip()[-400:]}
    else:
        registration = {"exit": 0, "out": f"{sid} уже зарегистрирован"}
    credits = next(op["credits"] for op in spec["operations"] if op["op"] == "generate")
    report = {
        "asset_id": aid, "stage": "1b draft", "task_id": task, "task_url": spec["task_url"], "date": date_iso,
        "visual_card_id": visual_card_id, "front_input": front_input, "generation_request": request_rel,
        "studio_settings_before": {"tab": "Модель → HD модель", "input": "одно изображение",
                                   "general": "Геометрия и текстура", "generate_parts": False, "texture_8k": False,
                                   "privacy": "Приватный", "model": "H3.1 - Макс.кач."},
        "price_on_button": credits.get("quoted"), "balance_before": credits.get("balance_before"),
        "balance_after": credits.get("balance_after"),
        "glb": {"path": dst_rel, "sha256": glb_sha, "bytes": len(data), "container": "OK", **g},
        "findings": [],
        **report,
        "studio_settings_after": None,
        "register_source": registration,
    }
    ortho_rel = b.rel(ortho_dir, repo)
    o = b.run([sys.executable, "tools/art/concept/draft_orthos.py", "--glb", dst_rel, "--out",
               ortho_rel, "--views", "front,left,back,right", "--aspect", aspect], repo)
    report["orthos"] = {"exit": o.returncode, "dir": ortho_rel, "out": (o.stdout + o.stderr).strip()[-400:]}
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(k, "container", "OK", "tris", g["triangles"], "register", registration["exit"], "orthos",
          o.returncode, (o.stdout + o.stderr).strip()[-200:] if o.returncode else "")
    return 0 if registration["exit"] == 0 and o.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

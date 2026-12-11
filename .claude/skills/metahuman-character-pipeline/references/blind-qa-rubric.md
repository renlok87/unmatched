# Blind AAA Visual QA Rubric & Render Spec

## 1. Обязательный комплект из 6 live-рендеров UE 5.9

Все 6 файлов обязаны лежать в `art/experiments/<hero-slug>-modular/renders/` и проверяться в `07_verify_<hero>_live_ue5.py`:

| Файл | Разрешение | Содержание |
|---|---:|---|
| `01_turnaround_4views.png` | `1920x1080` | 4-видовой студийный оборот: Front, Right Side, Back, честный ~42° 3/4 Hero |
| `02_closeup_head_hands.png` | `1920x1920` | 2×2 макро-квад: TL — Front Portrait, TR — 3/4 Macro Portrait, BL — 5-палые кисти / обмотки, BR — основное снаряжение/перчатки/оружие |
| `03_animations_strip.png` | `2048x620` | 7 боевых клипов слева направо: `Idle`, `WalkCycle`, `LungeAttack`, `HitReact`, `DefenseBlock`, `DeathSettle`, `Victory` |
| `04_skins_strip.png` | `1920x1080` | Все `3+` модульных скина парами Front + Back |
| `05_combat_vfx_hittint_dissolve.png` | `1920x1080` | Слева направо: `LungeAttack` VFX, нативный CPD 12 `HitTint`, нативный CPD 13/14 `Ash Dissolve` (пьедестал не растворяется, угли на деке) |
| `06_marmoreal_board_55deg.png` | `1920x1080` | Live-сцена реальной доски `/Game/S08/Maps/S08Arena` (read-only) под 55° рядом с эталонными героями (King Arthur, Medusa) |

---

## 2. Обязательная самопроверка 200%-кропами ДО слепого аудита

Перед запуском слепого субагента обязательно сохрани в `scratch/` и просмотри глазами 200%-кропы следующих зон:
1. `02` Top-Right (лицо 3/4, глаза, ресницы, брови, линия роста волос, висок/бакенбард над ухом — 0 зазоров, 0 седины/ступеньки, 0 проплешин).
2. `02` Bottom-Left (обе 5-палые кисти/обмотки — симметрия, 0 пробоев кожи, 0 висячих петель, 0 дыр).
3. `04` Back и Front скинов с Cloth-Sim (воротник/плащ/полотенце сзади и спереди — 0 пробоев трапеций/плеч, 0 чёрных пятен запекания).
4. `03` крайние позы (`DeathSettle` — зазор колена/перчаток и удержание стопы на деке; `Victory` — деформация подмышек и рта).
5. `06` Marmoreal 55° (масштаб, контраст кожи/волос/тканей рядом с Артуром и Медузой).

---

## 3. Взвешенная AAA-рубрика и ворота `SHIP`

| # | Категория | Вес | Критерии оценки (0.0–10.0) |
|---|---|---:|---|
| 1 | **Face, Likeness & Hair** | 25% | Портретное сходство с концептами, реализм глаз/бликов/век, поры и бесшовный переход лицо–шея, объём и текстура волос, плавный висок/линия роста, 3D-брови и ресницы, 0 зазоров у ушей |
| 2 | **Body Anatomy, Skin Shading & Plinth** | 20% | Анатомия и пропорции по брифу, живой непластиковый SSS/roughness кожи, 0 швов на теле, двухъярусный сланцевый пьедестал |
| 3 | **Gear, Fabrics & Hands** | 15% | Силуэт и складки одежды, фактуры кожи/ткани/металла, обувь, 5-палые кисти и обмотки/хват (0 висячих петель, 0 пробоев) |
| 4 | **Animations & Silhouette Readability** | 15% | Вес, баланс, аутентичность поз, деформация плеч/подмышек/локтей/коленей, опора стоп на пьедестал и 0 клиппинга во всех 7 клипах |
| 5 | **Modular Skins & Variety** | 10% | Контрастность `3+` скинов (Front + Back), чистота модульных замен, объём и посадка Cloth-Sim элементов |
| 6 | **Combat VFX & Marmoreal 55° Board** | 15% | Читаемость ударного VFX, цельный насыщенный `HitTint`, органичный `Ash Dissolve`, масштаб/свет/контраст на живой 55° доске рядом с King Arthur и Medusa |

**Правило вердикта (строго):**
- **`SHIP`** — ТОЛЬКО при одновременном выполнении **`Weighted Score >= 8.80 / 10.00` И `P0 Blockers == 0`**.
- Иначе — **`REWORK`**.

---

## 4. Шаблон промпта для холодного слепого субагента (`TypeName: "research"`)

Запускай в **свежем контексте** (`invoke_subagent`, `TypeName: "research"`, `Model: "inherit"`), передавая ТОЛЬКО пути к 4 концепт-листам, 6 live-рендерам UE 5.9, подписи панелей и 6-категорийную рубрику — **без единой подсказки об истории правок, прошлых баллах или технологии сборки**:

```text
You are an uncompromising, independent AAA Character Art Director conducting a cold, blind visual QA review of a playable 3D hero miniature (<HeroName>) rendered live inside Unreal Engine 5.9 for Unmatched.

You have zero prior context about how this asset was made. Judge strictly by what you see in the concept sheets and the 6 live UE5 renders.

1. Read ALL 4 concept reference files and ALL 6 live UE5 renders:
   - Concept refs: <paths to sheet, front, side, back>
   - Renders: 01_turnaround_4views.png, 02_closeup_head_hands.png (2x2 macro quad),
     03_animations_strip.png (Idle, WalkCycle, LungeAttack, HitReact, DefenseBlock, DeathSettle, Victory),
     04_skins_strip.png (3 skins front+back), 05_combat_vfx_hittint_dissolve.png, 06_marmoreal_board_55deg.png.
2. Score all 6 categories (0.0-10.0) and compute exact weighted sum:
   Face/Likeness/Hair (25%), Body/Skin/Plinth (20%), Gear/Fabrics/Hands (15%),
   Animations (15%), Modular Skins (10%), Combat VFX & Marmoreal 55° Board (15%).
3. List every P0 Blocker (severe clipping, floating/detached parts, broken anatomy/eyes/hair gaps,
   broken animation, corrupt textures, severe board mismatch) or write "P0 Blockers: NONE (0)".
4. Verdict: SHIP ONLY IF Weighted Score >= 8.80 / 10.00 AND P0 Blockers == 0; otherwise REWORK.
```

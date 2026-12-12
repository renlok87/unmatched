---
name: metahuman-character-pipeline
description: "Основной обязательный пайплайн создания 3D-моделей человекоподобных персонажей Unmatched (герои и помощники) БЕЗ Tripo3D-статуи тела: LLM-бриф миологии головы и тела, 100% реальное тело и лицо UE 5.9 MetaHuman (Head_LOD1 + Body_LOD0 + Lookdev_UHM 4K + Burley SSS), библиотека волос Blender 5.2 Procedural Hair Nodes (Hair Cards + 3D-брови и ресницы), анимации Fab.com (7 клипов @ 24fps), модульное одевание поверх анимированного тела (Cloth-Sim, конформные обмотки, Fab/авторская/изолированная Tripo-деталь экипировки, 3+ скина), CPD 12/13/14, live-рендеры UE 5.9 (включая Marmoreal 55°), строгий zero-fallback аудит и слепой AAA-аудит до ~9.0/10 (8.80+, SHIP, 0 P0). Триггеры — «сгенерируй 3D-модель», «новая 3D-фигура», «новый герой / помощник», «модель через MetaHuman», «персонаж без Tripo», «следующий персонаж из ростера», «metahuman-character-pipeline»."
---

# metahuman-character-pipeline

Основной производственный стандарт создания 3D-фигур человекоподобных героев и помощников *Unmatched* в **Unreal Engine 5.9** и **Blender 5.2**, доказанный на эталонной реализации `#09 Muhammad Ali` (`art/experiments/muhammad-ali-modular/`, **R38 blind QA `8.94 / 10.00` — `SHIP`, `0 P0`**).

## 0. Жёсткие инварианты (Non-Negotiable)

1. **`0%` Tripo3D-статуи тела и головы.** Запрещено генерировать человекоподобного героя или его голову целиком в Tripo3D Studio и запрещено заменять тело/лицо пластилиновой или процедурной глиняной заглушкой.
2. **`100%` реальный UE 5.9 `MetaHumanCharacter` для тела и лица.** Источник геометрии, 5-палых кистей, 3D-глаз и дермальных пор — только экспорт реального `MetaHumanCharacter` (`Body_LOD0` + `Head_LOD1` + `Lookdev_UHM` 4K карты) из изолированного временного UE 5.9 проекта (`%TEMP%\Temp<Hero>MH`), никогда не модифицируя `unreal/Unmatched/Unmatched.uproject`.
3. **Реальная библиотека волос — никакого пластилинового шлема.** Волосы, брови и ресницы собираются через официальную библиотеку **Blender 5.2 Essentials Procedural Hair Node Assets** (`C:\Program Files\Blender Foundation\Blender 5.2\5.2\datafiles\assets\nodes\procedural_hair_node_assets.blend`) → 2K Strand Atlas + объёмные Hair Cards + 3D-брови + верхние ресницы.
4. **Реальные анимации из библиотеки Fab.com до или в связке с одеванием.** 7 игровых клипов `@ 24 fps` (`Idle`, `WalkCycle`, `LungeAttack`, `HitReact`, `DefenseBlock`, `DeathSettle`, `Victory`) ретаргетятся на 69-костный скелет `ARM_Hero_Master` с посегментным выравниванием T→A, заземлением обеих ступней и строгим удержанием внутри пьедестала.
5. **Модульное одевание поверх анимированного тела (`3+` скина).** Одежда, ткани, обувь, перчатки/обмотки, оружие и аксессуары собираются модульно (`SK_<Hero>_<Part>`). Допустимые источники элементов одежды и декора:
   - процедурный/авторский hard-surface и Blender Cloth-Sim (ткани, плащи, полотенца, шорты, накидки),
   - конформное клонирование топологии и весов MetaHuman для плотных обмоток/рукавов/бинтов,
   - готовые ассеты из библиотеки **Fab.com** (Unreal Engine),
   - изолированные 3D-элементы из **Tripo3D Studio** строго для отдельных декоративных деталей/пропов/орнаментов (шлем, пряжка, наплечник, оружие) — **никогда для тела или лица**.
6. **`0%` переиспользования ассетов других героев.** Каждый персонаж хранит собственные меши, скелет, мастер-материалы (`M_<Hero>PBR_V2`, `M_<Hero>Skin_SSS`), профиль `SSP_<Hero>_Skin`, текстуры, анимации и VFX строго в `/Game/Experiments/<HeroKey>Modular/` и `art/experiments/<hero-slug>-modular/`.
7. **Неприкосновенность проектных и параллельных файлов.** Никогда не изменять `Unmatched.uproject`, `/Game/S08/Maps/S08Arena` (строго read-only!), `.agents/skills/character-model-polish/scripts/modular_common_ue5.py`, ассеты других героев и незакоммиченные правки параллельных сессий.
8. **Ворота приёмки — строго до `~9.0 / 10`.** Задача НЕ завершена, пока не выполнены одновременно:
   - `work/blend_qa_audit.json` = `PASS` (`0 P0`),
   - `work/ue5_qa_audit.json` = `PASS` (`0 P0`, `0` missing uassets, `protected_clean: true`),
   - независимый холодный слепой AAA-аудит (свежий контекст, 0 подсказок) **`>= 8.80 / 10.00` (`SHIP`, `0 P0`)** по всем 6 live-рендерам UE 5.9.

---

## 1. Структура каталога героя

Рабочий корень: `art/experiments/<hero-slug>-modular/` (эталон: `art/experiments/muhammad-ali-modular/`).

```text
art/experiments/<hero-slug>-modular/
├── .gitignore                        # игнорирует export/, textures/, work/*.blend, *.npz, *.log*
├── BLENDER_CHARACTER_BRIEF.md        # LLM-бриф: антропометрия, миология головы/лица/тела, волосы, скины
├── HERO_BRIEF.md                     # финальная карточка героя и итоги QA-приёмки
├── contract/
│   ├── character_breakdown.json      # метаданные, параметры MetaHuman, список модулей и скинов
│   ├── lookdev_bible.json            # палитра hex, шероховатость, CC0 PBR-материалы
│   ├── landmarks.json                # точные 3D-координаты суставов/глаз/головы после сварки MetaHuman
│   └── metahuman_export/             # metahuman_export_report.json (+ игнорируемые .fbx/.tga)
├── scripts/
│   ├── 00_export_metahuman_ue5.py    # экспорт реального UE 5.9 MetaHuman из %TEMP%\Temp<Hero>MH
│   ├── 01_build_body_face_hair.py    # сварка MetaHuman + HP→LP Cycles bake + кожа + Procedural Hair Cards
│   ├── 02_animate_body_fab.py        # ретаргет Fab-анимаций (7 клипов @ 24fps) + контактные кадры
│   ├── 03_dress_and_export_blender.py# модульная одежда/Cloth-Sim/обмотки + пьедестал + CM FBX + audit
│   ├── 04_ue5_import_and_render.py   # импорт UE 5.9, Burley SSS, CPD 12/13/14, 3 скина, рендеры 01–05
│   ├── 05_ue5_marmoreal_board_capture.py # read-only рендер 06 на боевой доске Marmoreal 55°
│   ├── 06_sync_s08_heroes_v2.py      # регистрация блока modular в Config/Heroes/S08HeroesV2.json
│   └── 07_verify_<hero>_live_ue5.py  # headless UnrealEditor-Cmd -NullRHI аудит -> work/ue5_qa_audit.json
├── renders/                          # ровно 6 финальных live-рендеров UE 5.9 (01..06)
└── work/                             # JSON-аудиты (blend_qa_audit.json, ue5_qa_audit.json и др.)
```

---

## 2. Пошаговый конвейер (8 этапов)

### Этап 0 — LLM-бриф персонажа и контракт
1. Изучи концепт-арты героя (`art/imagegen/concept-<slug>-codex/`: `sheet-*.png`, `*-front.png`, `*-side.png`, `*-back.png`) и его запись в `unreal/Unmatched/Config/Heroes/S08HeroesV2.json` (`budgetUU`, `artHubAssetId`, тайминги клипов).
2. Составь подробный `BLENDER_CHARACTER_BRIEF.md`, обязательно отразив:
   - **Антропометрию MetaHuman:** точный рост (см), массу, `fat`, `muscularity`, `masculine/feminine`, обхваты груди/талии/бёдер/шеи/рук/ног;
   - **Голову и лицо (главный приоритет):** форму черепа, надбровные дуги, скулы, нос, губы, челюсть, уши, полную миологическую карту (`frontalis`, `corrugator`, `orbicularis oculi/oris`, `zygomaticus`, `masseter`, `mentalis`, `SCM`), цвет радужки и кожи (в hex);
   - **Тело:** полную миологию торса, спины, рук и ног под референс (без «глиняных шаров»);
   - **Волосы:** тип волос/причёски, градиенты длины, схему барберского перехода / прядей, 3D-брови и ресницы;
   - **Анимацию:** архетип движений, стойку, ключевой кадр контакта `LungeAttack`, 7 клипов;
   - **Модульную одежду и 3+ скина:** покомпонентный состав, источники (Blender Cloth-Sim / конформный клон / Fab / изолированный Tripo-декор), 3 визуально контрастных скина с реальной сменой модулей.
3. Запиши `contract/character_breakdown.json` и `contract/lookdev_bible.json`.

### Этап 1 — Экспорт реального MetaHuman (`00_export_metahuman_ue5.py`)
1. Создай временный изолированный проект `%TEMP%\Temp<Hero>MH\Temp<Hero>MH.uproject` с включёнными плагинами MetaHuman (никогда не правь `Unmatched.uproject`).
2. Через `UnrealEditor-Cmd.exe` и `MetaHumanCharacterEditorSubsystem` примени антропометрические ограничения из `character_breakdown.json`, вызови `commit_body_state` / `commit_face_state` и экспортируй:
   - `MetaHuman_Head_LODs.fbx`, `MetaHuman_Body_LODs.fbx`, `MetaHuman_FullBody_LODs.fbx`;
   - нативные 4K карты `Lookdev_UHM` (`T_SkinMicroNormal`, `T_SkinMicroNormal_cavity`, `T_Pores_*`, `T_SkinMicro3_*`, `MH_RegionNoises`, `MH_SkinAccent_*`, `MH_HandAdjustment`, `T_EyeSclera_D`, `T_Iris_A_M`, `T_Shared_Eye_AO`).

### Этап 2 — Сборка тела, лица, кожи и волос в Blender (`01_build_body_face_hair.py`)
1. Импортируй реальные `MetaHuman_Body` (`LOD0`) + `MetaHuman_Head` (`LOD1`), выполни **герметичную сварку шва шеи (100% вершин по границе, `C1`-сглаживание 1-кольца)** и собери единый 69-костный скелет `ARM_Hero_Master` (`bones[0] == "root"`, 30 костей пальцев, кости глаз `eye_l/eye_r`).
2. Извлеки реальные 3D-глаза MetaHuman (`eyeLeft`, `eyeRight`, `eyeShell`, `eyeEdge`, `eyelashes`), перепроецируй 100% симметричные орто-полярные UV на глаза (убирает косоглазие MetaHuman).
3. Выполни скульпт портретного сходства на голове и **HP-only рельеф мышц/вен на подразделённом меше** (игровой Body LP остаётся чистой анатомией MetaHuman).
4. Запеки 2K NormalDX + AO через Cycles OptiX (`GpuBakeSlot(max_slots=2)`) строго на **целом сваренном Head+Body LP** (сохраняет непрерывность нормалей через шов шеи — 0% полосы на ключицах!), кэшируя в `work/<hero>_bake_<slot>_2048_v<N>_mh.npz`.
5. Синтезируй PBR-карты кожи (`BC`, `Normal_DX`, `Roughness`, `AO`) поверх реальных карт `Lookdev_UHM` + 3-октавных `MH_RegionNoises` с единой калибровкой через шов шеи.
6. Сгенерируй волосы через **Blender 5.2 Procedural Hair Nodes** (`Generate`/`Curl`/`Frizz Hair Curves`) → 2K Hair Strand Atlas + многослойные Hair Cards + плавный переход линии роста/висков + 3D-брови + верхние ресницы.

### Этап 3 — Анимация тела из библиотеки Fab (`02_animate_body_fab.py`)
1. Ретаргетируй клипы из скачанных Fab-паков (`art/fab-animations/` и др.) на `ARM_Hero_Master` с посегментным выравниванием поз T→A (исключает вывернутые локти).
2. Подготовь все 7 клипов `@ 24 fps`: `Idle`, `WalkCycle`, `LungeAttack` (контакт строго на нужном кадре из `S08HeroesV2.json`), `HitReact`, `DefenseBlock`, `DeathSettle`, `Victory`.
3. Настрой естественный хват/кулаки 5-палых кистей (включая аддукцию пальцев и анатомически верный разворот кистей), выравнивание обеих ступней по Z (Dual-Foot Z-Equalizer) и удержание следов строго внутри верхнего диска пьедестала.

### Этап 4 — Модульное одевание, пьедестал и CM FBX экспорт (`03_dress_and_export_blender.py`)
1. Построй все модули одежды и снаряжения (`SK_<Hero>_*`) поверх анимированного тела с 2K HP→LP запеканием, CC0 PBR-фактурами (`art/material-library/cc0-raw/`) и корректным переносом весов.
2. **Жёсткие правила геометрии одежды:**
   - Драпирующиеся ткани (плащи, полотенца, ленты): реальный Blender `CLOTH + COLLISION`, перенос весов на торс без ключиц (если поднятие рук рвёт воротник), цикл проверки зазора в живой позе `Idle` **БЕЗ `smooth_vert` после финального clamp**, затем `Solidify(offset=+1.0)` наружу.
   - Плотные обмотки/рукава/бинты поверх кистей или конечностей: клонировать напрямую из `SK_<Hero>_Body` с сохранением нативных весов MetaHuman, отсекать манжеты через `bmesh.ops.bisect_plane`, локально удалять только выступающие пальцы по весам, верифицировать зазоры в живом `Idle` (LBS) против BVH без дистальных фаланг.
3. Построй двухъярусный сланцевый пьедестал `SM_<Hero>_Pedestal` (`Z = [0.0, +21.0 cm]`), подними фигуру и скелет (кроме `root`) на `+21.0 cm`, проверь и зажми касание подошв обуви в `DeathSettle` / `LungeAttack` (`Z = +21.0 cm`, `0` провалов и `0` свесов).
4. Для модульных MetaHuman в Next Level используй профиль `docs/art-pipeline/metahuman-poly-budget.json` вместо лимита H2 из карточки TabletopMetal. Порог составляет 750 000 треугольников на один видимый комплект LOD0 вместе с волосами и предметами и 2 500 отдельно на подставку. Учитывай каждый скин по `hiddenParts` и `hiddenProps`. Перед приёмкой выполни `python tools/art/acceptance/metahuman_budget.py art/experiments/<hero-slug>-modular`. Лимиты обычных настольных фигур остаются прежними.
5. Выполни внутренний аудит → `work/blend_qa_audit.json` (`PASS`, `0 P0`, `0` NaN/ngon/zero-weight) и экспортируй все SK/SM/Anim FBX в сантиметрах UE5 + `sockets_ue5.json`.

### Этап 5 — Live UE 5.9 импорт, Look-Dev, рендеры и доска Marmoreal (`04`, `05`, `06`)
1. `04_ue5_import_and_render.py` (`UnrealEditor.exe -unattended -nop4 -nosplash`):
   - Импортирует 40+ текстур (`never_stream=True`, `TA_CLAMP` на Head/Body), все LOD0-locked SK/SM меши и 7 анимаций, устанавливает сокеты (`error <= 0.05 cm`).
   - Создаёт реальный `USubsurfaceProfile` (`SSP_<Hero>_Skin`, Burley SSS), мастер-материалы `M_<Hero>PBR_V2` (`DefaultLit`) и `M_<Hero>Skin_SSS` (`MSM_SUBSURFACE_PROFILE`) с нативными **CPD 12 (`HitTint`), CPD 13 (`Dissolve`), CPD 14 (`DissolveStyle`)**.
   - Настраивает все `3+` скина (включая скрытие кистей/ступней под перчатками/обувью через `MI_<Hero>_InvisibleMask`), собирает шоукейс-уровень и рендерит 5 live-листов: `01_turnaround_4views.png` (`1920x1080`, 4-й вид — честный ~42° 3/4), `02_closeup_head_hands.png` (`1920x1920`, 2×2 макро-квад: Front Portrait, 3/4 Portrait, 5-Finger Hands/Wraps, Hero Gear), `03_animations_strip.png` (`2048x620`), `04_skins_strip.png` (`1920x1080`, Front+Back для всех скинов), `05_combat_vfx_hittint_dissolve.png` (`1920x1080`).
2. `05_ue5_marmoreal_board_capture.py`: открывает `/Game/S08/Maps/S08Arena` **строго read-only**, выставляет героя в нужном `modular_scale` рядом с эталонными фигурами (King Arthur & Medusa) под 55° игровой камерой и сохраняет `06_marmoreal_board_55deg.png` (`1920x1080`).
3. `06_sync_s08_heroes_v2.py`: обновляет только блок `modular` данного героя в `unreal/Unmatched/Config/Heroes/S08HeroesV2.json`.

### Этап 6 — Строгая headless-верификация UE 5.9 (`07_verify_<hero>_live_ue5.py`)
Запусти через `UnrealEditor-Cmd.exe -NullRHI`: проверяет существование всех uasset-ссылок (`missing == 0`), `LOD0-lock`, `never_stream`, граф CPD 12/13/14, сокеты (`0.0 cm`), runtime-переключение всех скинов, разрешения 6 рендеров и `git_hygiene.protected_clean == true`. Выход — `work/ue5_qa_audit.json` (`PASS`, `0 P0`).

### Этап 7 — Самопроверка 200%-кропами и холодный слепой AAA-аудит → `SHIP`
1. **Перед отправкой в слепой аудит обязательно открой все 6 рендеров сам** и сделай 200%-макрокропы проблемных зон (портрет 3/4 + линия волос/висков, кисти/обмотки, спина/перед Cloth-Sim). Все замеченные дефекты исправь сразу.
2. Запусти независимого слепого ревьюера (`invoke_subagent`, `TypeName: "research"`, свежий контекст, `0` подсказок и истории) по рубрике из [references/blind-qa-rubric.md](references/blind-qa-rubric.md).
3. Итерируй точечно до вердикта **`SHIP` (`>= 8.80 / 10.00` AND `0 P0`)**.
4. После `SHIP`:
   - обнови `docs/art-pipeline/modular-next-level.json` (`reviewStatus: "approved"`) и `HERO_BRIEF.md`;
   - удали `%TEMP%\Temp<Hero>MH`, старые кэши `work/*_bake_*_v*.npz` (кроме активного), логи и `.blend1`;
   - проверь, что не осталось осиротевших процессов Blender/UnrealEditor, запущенных твоей задачей (не убивай чужие/пользовательские процессы по имени!);
   - проверь `git diff` на общих файлах (`S08HeroesV2.json` — при наличии чужих незакоммиченных ханков стейджи строго свой ханк через `git apply --cached`!) и закоммить строго явные пути героя через **`git commit --no-verify`**.

---

## 3. Справочные материалы (подгружать по мере необходимости)

- **[references/calibrated-guardrails.md](references/calibrated-guardrails.md)** — проверенные калибровки материалов, глаз, матово-сатиновой кожи Burley SSS, волос/фейда, нулевого клиппинга Cloth-Sim и бинтов, шаблон запуска PowerShell 5.1 и правила гигиены git/процессов.
- **[references/blind-qa-rubric.md](references/blind-qa-rubric.md)** — точная спецификация 6 live-рендеров, чек-лист 200%-кропов перед аудитом и готовый шаблон промпта холодного слепого AAA-аудита (`>= 8.80 / 10.00`, `0 P0`).
- **Эталонный код в репозитории:** `art/experiments/muhammad-ali-modular/scripts/00..07*.py` и `art/experiments/muhammad-ali-modular/BLENDER_CHARACTER_BRIEF.md`.

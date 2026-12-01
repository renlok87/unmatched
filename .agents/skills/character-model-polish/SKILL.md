---
name: character-model-polish
description: "Доводка сырой 3D-модели персонажа (обычно статуи из Tripo3D Studio и концепт-арта) до продакшен-уровня AAA в Blender 5.x и Unreal Engine 5.9: сохранение 1:1 деталей скульпта без замыливания (Zero-Blur), разделение на независимые модули одежды и тела с 1-клик заменой тканей (Dual-UV) и скинов, перевод в симметричную A-Pose с 5-палыми кистями и 3D-глазами, pure-quad QuadriFlow, изолированное 4K-запекание, 75+ костей рига с 14 ARKit морфами, точный безгимбальный хват пропсов на USkeletalMeshSocket, UE5 Look-Dev и обязательный adversarial-аудит. Триггеры — «довести модель персонажа до ума», «доработай 3D-модель», «сделай модульного персонажа», «раздели одежду на модули / сменные ткани / скины», «исправь хват рук и пропсов», «убери эффект детской фигурки», «character model polish». НЕ для первичной генерации нового героя с нуля в Tripo и регистрации на доске (для этого — 3d-model-pipeline) и НЕ для сцен карт/окружения."
---

# character-model-polish

Сквозной регламент доведения сырой 3D-модели персонажа (`.glb`/`.fbx` из Tripo3D + фронтальный концепт-арт) до модульного AAA-ассета в Blender 5.x и Unreal Engine 5.9 с независимой заменой одежды, тканей, фурнитуры, скинов, точным хватом пропсов в анимации и фотореалистичным Look-Dev.

Эталонная рабочая реализация пайплайна в репозитории: `art/experiments/dr-jekyll-modular/scripts/` (`01_segment_and_reconstruct.py` … `07_ue5_import_and_render.py`, `focus_showcase_camera.py`).

## 1. Изоляция и входы (Этап 0)

1. Определи рабочую папку в `art/experiments/<hero-slug>-modular/` (или указанную пользователем) и целевую папку UE5 `/Game/Experiments/<HeroKey>Modular/` с отдельным витринным уровнем `L_<HeroKey>ModularShowcase`.
2. **Никогда** не изменяй боевые карты (`S08Arena.umap`), `S08HeroesV2.json` и `PipelineCandidates/` без явной команды пользователя.
3. Подготовь входы:
   - сырой высокополигональный меш (`raw.glb` / multi-part Tripo),
   - фронтальный концепт-арт (`concept-front.png`) для калибровки портрета, палитры и пропорций,
   - библиотеку бесшовных PBR-тканей и микропор кожи — сгенерируй за 2 секунды встроенным скриптом:
     ```powershell
     python .agents/skills/character-model-polish/scripts/generate_fabric_library.py `
       --out-dir art/experiments/<hero-slug>-modular/textures/fabrics
     ```
4. Опиши параметрический конфиг (`<hero>_config.py`): `SCALE`, `RAW_CENTER_X/Y`, `RAW_FLOOR_Z`, `FACE_LANDMARKS` (глаза, нос, рот, шея, челюсть) и симметричные функции `apose_arm_chain(±1)`, `apose_leg_chain(±1)`.

## 2. Карта этапов 1–7

| Этап | Цель | Ключевые требования | Справочник |
|---|---|---|---|
| **1. Сегментация и High-Poly** | Разделить статую на независимые модули (`Body`, `Hair`, одежда, обувь, пропсы), перевести в 45° A-Pose | Политика Zero-Blur (2-проходный `core_voxel` + BVH-маскированный `Shrinkwrap` на сырой Tripo), 5-палые pure-quad кисти + `hand_joints.json`, углублённые глазницы под нависающими веками | [geometry-retopo-bake.md](references/geometry-retopo-bake.md) |
| **2. Геройские пропсы и 3D-глаза** | Собрать чистые 3D-глаза, фурнитуру (пуговицы, пряжки, цепочки) и сменные аксессуары | Реальные сферические 3D-глаза с полярной UV0 (`T_Eye_Iris_BC`), оптимизированный бюджет пропсов (~2k tris), выравнивание по A-Pose и `BVHTree.ray_cast` | [geometry-retopo-bake.md](references/geometry-retopo-bake.md) |
| **3. Ретопология, Dual-UV и 4K-запекание** | Pure-quad LOD0 (~85–100k квадов), портновские UV0 + метрический UV1, 4K/2K запекание | QuadriFlow с `10×` масштабом и `use_mesh_symmetry=False`, `polish_iters=0`, 1-петлевой диск лица Tutte (`flipped==0`), 100% изоляция сцены при запекании, `ao_floor=0.14`, проекция концепт-портрета | [geometry-retopo-bake.md](references/geometry-retopo-bake.md) |
| **4. Риг, Скиннинг, Хват и Анимации** | 75+ костей, 14 ARKit морфов, канонические пропсы, 3 клипа (`Idle`, `WalkCycle`, `CombatLunge`) | Арматура ровно `Armature` (`bones[0]=="root"`), 0 фиктивных `Socket_*` костей, авто-твисты, капсульный скиннинг рукавов и пол, пересборка ручек пропсов в канонические оси, безгимбальный `set_bone_world_basis`, расчёт `sockets_ue5.json` из позы `HeroConcept` | [rig-grips-animation.md](references/rig-grips-animation.md) |
| **5. Материалы, Скины и FBX-экспорт** | 3 модульных скина (ткани + фурнитура + съёмная одежда) и нативный cm-экспорт FBX | `scale_length=0.01`, снэпшот edit-костей перед `×100`, `use_mesh_modifiers=False` (сохраняет морфы), 0 N-гонов на всех мешах, 3 клипа с кривыми морфов | [rig-grips-animation.md](references/rig-grips-animation.md) |
| **6. Blender QA и макро-рендеры** | Автоаудит `.blend` + визуальная проверка рук, лица, спины и деформаций | Запуск `scripts/audit_character_blend.py --strict` + 4 макро-рендера кистей (`hand_l/r` в `idle` и `walk`) + проверка глазами | [adversarial-audit-checklist.md](references/adversarial-audit-checklist.md) |
| **7. UE 5.9 Look-Dev, Импорт и Живая Проверка** | Мастер-материалы (`MSM_CLOTH`, `MSM_SUBSURFACE`, `MP_REFRACTION`), сокеты, витрина, Lumen-макро, показ на рабочем столе | Удаление старых ассетов перед импортом, `assert` имени мира, рантайм-компас осей StaticMesh, `ALWAYS_TICK_POSE_AND_REFRESH_BONES`, `scripts/audit_ue5_character.py`, 8 Lumen-рендеров (включая макро рук `06–08`), видимый запуск через `browser-mcp-worker` + Game View (`G`) + 2-кадровый тест `Simulate` (`Alt+S`) | [ue5-lookdev-and-verification.md](references/ue5-lookdev-and-verification.md) |

## 3. Необсуждаемые правила (Hard Guardrails)

1. **Zero-Blur:** никогда не сдавай замыленную «игрушечную» фигурку. Всегда прижимай High-Poly к сырому скульпту Tripo через BVH-маску, отключай пост-сглаживание после QuadriFlow и не задирай `ao_floor` выше `0.14` (`0.24` на светлых сорочках).
2. **Честная модульность:** тело, волосы, верхняя одежда, жилет/средний слой, рубашка, брюки, обувь и пропсы — отдельные ассеты на одном общем `Skeleton` через `LeaderPoseComponent` (одежда) и реальные `USkeletalMeshSocket` (пропсы). Каждый слой обязан быть завершён на 360° и запечён в 100% изоляции сцены (без «призрачных теней» от снятого пальто).
3. **Точность хвата в анимации:**
   - пересобирай обрубленные ручки пропсов в канонические локальные оси с центром `(0, 0, 0)` в точке хвата и триангулируй любые >4-угольники,
   - задавай кисти через мировой базис `set_bone_world_basis`, а не подбором Эйлера,
   - калибруй оси импортированных `StaticMesh` в UE5 рантайм-компасом (защита от 90° бага UE 5.9 Interchange),
   - включай `ALWAYS_TICK_POSE_AND_REFRESH_BONES` на всех `_Body_Leader`.
4. **Безопасность процессов и карт:** перед headless UE5-импортом закрывай **только** свой прежний процесс showcase-редактора (сверив `Win32_Process.CommandLine`); никогда не убивай чужой Unreal Editor. В скрипте импорта всегда проверяй `assert "L_<Key>ModularShowcase" in world.get_name()`.
5. **Видимый запуск только через `browser-mcp-worker`:** `run_command` работает в скрытом десктопе `WinSta0\exebox-*`. Открытие финальной витрины для пользователя и съёмку живой анимации (`G` + `Alt+S`) всегда делегируй `browser-mcp-worker` (`Model: "flash"`) через `windows-mcp`.

## 4. Обязательный цикл Adversarial Review и автопроверок

Не завершай задачу до прохождения **всех трёх** проверок без единого P0-дефекта (полный чек-лист и таблица симптомов — в [adversarial-audit-checklist.md](references/adversarial-audit-checklist.md)):

1. **Blender-аудит (после Этапа 5):**
   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b `
     art/experiments/<hero-slug>-modular/export/<Hero>_Modular_Master.blend `
     --python .agents/skills/character-model-polish/scripts/audit_character_blend.py -- `
     --json art/experiments/<hero-slug>-modular/work/blend_qa_audit.json --strict
   ```
   Обязательно открой глазами (`read_file`) 4 макро-рендера кистей (`hand_l_idle`, `hand_r_idle`, `hand_l_walk`, `hand_r_walk`) — при малейшем клиппинге пальцев в стекло/ручку или зазоре поправь сдвиг в Stage 4 и перегони (~12 с) до 10/10.

2. **UE5-аудит и Lumen-макро (после Этапа 7):**
   ```powershell
   $env:UE_AUDIT_ROOT  = "/Game/Experiments/<HeroKey>Modular"
   $env:UE_AUDIT_LEVEL = "/Game/Experiments/<HeroKey>Modular/L_<HeroKey>ModularShowcase"
   $env:UE_AUDIT_OUT   = "art/experiments/<hero-slug>-modular/work/ue5_qa_audit.json"
   Start-Process "C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe" `
     -ArgumentList @(
       "`"unreal\Unmatched\Unmatched.uproject`"",
       "-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocol.ModelContextProtocolSettings]:bAutoStartServer=False",
       "-ExecCmds=`"py .agents/skills/character-model-polish/scripts/audit_ue5_character.py`"",
       "-RenderOffScreen -unattended -nosplash -NoSound"
     ) -Wait
   ```
   Открой глазами все UE5 Lumen-рендеры (`01`–`08`), особенно портрет `02`, полный рост `05` в сравнении с концептом и три макро-кадра кистей `06–08`.

3. **Живой тест на рабочем столе (через `browser-mcp-worker`):**
   - запусти интерактивный `UnrealEditor.exe` с `focus_showcase_camera.py` на `WinSta0\Default`,
   - переключи вьюпорт в Game View (`G`), запусти `Simulate` (`Alt+S`), сними 2 кадра с паузой `1.2–1.5 с` и убедись глазами, что персонаж анимируется, а пропсы намертво следуют за кистями,
   - останови `Simulate` (`Esc`), проверь, что чистый Game View (`G`) активен (без иконок ламп и окна `Sign in`), и оставь редактор открытым пользователю.

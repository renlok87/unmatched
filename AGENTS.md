# AGENTS

<skills_system priority="1">

## Available Skills

<!-- SKILLS_TABLE_START -->
<usage>
When users ask you to perform tasks, check if any of the available skills below can help complete the task more effectively. Skills provide specialized capabilities and domain knowledge.

How to use skills:
- Invoke: `npx openskills read <skill-name>` (run in your shell)
  - For multiple: `npx openskills read skill-one,skill-two`
- The skill content will load with detailed instructions on how to complete the task
- Base directory provided in output for resolving bundled resources (references/, scripts/, assets/)

Usage notes:
- Only use skills listed in <available_skills> below
- Do not invoke a skill that is already loaded in your context
- Each skill invocation is stateless
</usage>

<available_skills>

<skill>
<name>metahuman-character-pipeline</name>
<description>Основной обязательный пайплайн создания 3D-моделей человекоподобных персонажей Unmatched (герои и помощники) БЕЗ Tripo3D-статуи тела: LLM-бриф миологии головы и тела, 100% реальное тело и лицо UE 5.9 MetaHuman (Head_LOD1 + Body_LOD0 + Lookdev_UHM 4K + Burley SSS), библиотека волос Blender 5.2 Procedural Hair Nodes (Hair Cards + 3D-брови и ресницы), анимации Fab.com (7 клипов @ 24fps), модульное одевание поверх анимированного тела (Cloth-Sim, конформные обмотки, Fab/авторская/изолированная Tripo-деталь экипировки, 3+ скина), CPD 12/13/14, live-рендеры UE 5.9 (включая Marmoreal 55°), строгий zero-fallback аудит и слепой AAA-аудит до ~9.0/10 (8.80+, SHIP, 0 P0). Триггеры — «сгенерируй 3D-модель», «новая 3D-фигура», «новый герой / помощник», «модель через MetaHuman», «персонаж без Tripo», «следующий персонаж из ростера», «metahuman-character-pipeline».</description>
<location>project</location>
</skill>

<skill>
<name>3d-model-pipeline</name>
<description>Сквозной пайплайн новой 3D-фигуры Unmatched (герой, помощник, крылатое существо-бипед, проп). Этапы — концепт-лист в Gemini, генерация в Tripo3D Studio, сборка H2 в Blender, приёмка с коэффициентом и доработкой, анимация с VFX/SFX и упаковка с подключением в Unreal. Триггеры — «сгенерируй 3D-модель», «новый герой / помощник / существо / проп», «новая фигура», «3D model pipeline», «модель через Tripo», «концепт-лист героя». Статический проп (бочка, фонарь, ящик) — да, до импорта в UE; его размещение в раскладке доски — нет. НЕ для окружения, задников и сцен досок и размещения пропов в EnvLayouts (Marmoreal/Sarpedon — трек ENV-MAPS) и НЕ для разовых правок существующих ассетов.</description>
<location>project</location>
</skill>

<skill>
<name>algorithmic-art</name>
<description>Creating algorithmic art using p5.js with seeded randomness and interactive parameter exploration. Use this when users request creating art using code, generative art, algorithmic art, flow fields, or particle systems. Create original algorithmic art rather than copying existing artists' work to avoid copyright violations.</description>
<location>project</location>
</skill>

<skill>
<name>brand-guidelines</name>
<description>Applies Anthropic's official brand colors and typography to any sort of artifact that may benefit from having Anthropic's look-and-feel. Use it when brand colors or style guidelines, visual formatting, or company design standards apply.</description>
<location>project</location>
</skill>

<skill>
<name>canvas-design</name>
<description>Create beautiful visual art in .png and .pdf documents using design philosophy. You should use this skill when the user asks to create a poster, piece of art, design, or other static piece. Create original visual designs, never copying existing artists' work to avoid copyright violations.</description>
<location>project</location>
</skill>

<skill>
<name>character-model-polish</name>
<description>Доводка сырой 3D-модели персонажа (обычно статуи из Tripo3D Studio и концепт-арта) до продакшен-уровня AAA в Blender 5.x и Unreal Engine 5.9: сохранение 1:1 деталей скульпта без замыливания (Zero-Blur), разделение на независимые модули одежды и тела с 1-клик заменой тканей (Dual-UV) и скинов, перевод в симметричную A-Pose с 5-палыми кистями и 3D-глазами, pure-quad QuadriFlow, изолированное 4K-запекание, 75+ костей рига с 14 ARKit морфами, точный безгимбальный хват пропсов на USkeletalMeshSocket, UE5 Look-Dev и обязательный adversarial-аудит. Триггеры — «довести модель персонажа до ума», «доработай 3D-модель», «сделай модульного персонажа», «раздели одежду на модули / сменные ткани / скины», «исправь хват рук и пропсов», «убери эффект детской фигурки», «character model polish». НЕ для первичной генерации нового героя с нуля в Tripo и регистрации на доске (для этого — 3d-model-pipeline) и НЕ для сцен карт/окружения.</description>
<location>project</location>
</skill>

<skill>
<name>doc-coauthoring</name>
<description>Guide users through a structured workflow for co-authoring documentation. Use when user wants to write documentation, proposals, technical specs, decision docs, or similar structured content. This workflow helps users efficiently transfer context, refine content through iteration, and verify the doc works for readers. Trigger when user mentions writing docs, creating proposals, drafting specs, or similar documentation tasks.</description>
<location>project</location>
</skill>

<skill>
<name>docx</name>
<description>"Comprehensive document creation, editing, and analysis with support for tracked changes, comments, formatting preservation, and text extraction. When Claude needs to work with professional documents (.docx files) for: (1) Creating new documents, (2) Modifying or editing content, (3) Working with tracked changes, (4) Adding comments, or any other document tasks"</description>
<location>project</location>
</skill>

<skill>
<name>frontend-design</name>
<description>Create distinctive, production-grade frontend interfaces with high design quality. Use this skill when the user asks to build web components, pages, artifacts, posters, or applications (examples include websites, landing pages, dashboards, React components, HTML/CSS layouts, or when styling/beautifying any web UI). Generates creative, polished code and UI design that avoids generic AI aesthetics.</description>
<location>project</location>
</skill>

<skill>
<name>internal-comms</name>
<description>A set of resources to help me write all kinds of internal communications, using the formats that my company likes to use. Claude should use this skill whenever asked to write some sort of internal communications (status reports, leadership updates, 3P updates, company newsletters, FAQs, incident reports, project updates, etc.).</description>
<location>project</location>
</skill>

<skill>
<name>mcp-builder</name>
<description>Guide for creating high-quality MCP (Model Context Protocol) servers that enable LLMs to interact with external services through well-designed tools. Use when building MCP servers to integrate external APIs or services, whether in Python (FastMCP) or Node/TypeScript (MCP SDK).</description>
<location>project</location>
</skill>

<skill>
<name>pdf</name>
<description>Comprehensive PDF manipulation toolkit for extracting text and tables, creating new PDFs, merging/splitting documents, and handling forms. When Claude needs to fill in a PDF form or programmatically process, generate, or analyze PDF documents at scale.</description>
<location>project</location>
</skill>

<skill>
<name>pptx</name>
<description>"Presentation creation, editing, and analysis. When Claude needs to work with presentations (.pptx files) for: (1) Creating new presentations, (2) Modifying or editing content, (3) Working with layouts, (4) Adding comments or speaker notes, or any other presentation tasks"</description>
<location>project</location>
</skill>

<skill>
<name>skill-creator</name>
<description>Guide for creating effective skills. This skill should be used when users want to create a new skill (or update an existing skill) that extends Claude's capabilities with specialized knowledge, workflows, or tool integrations.</description>
<location>project</location>
</skill>

<skill>
<name>slack-gif-creator</name>
<description>Knowledge and utilities for creating animated GIFs optimized for Slack. Provides constraints, validation tools, and animation concepts. Use when users request animated GIFs for Slack like "make me a GIF of X doing Y for Slack."</description>
<location>project</location>
</skill>

<skill>
<name>template</name>
<description>Replace with description of the skill and when Claude should use it.</description>
<location>project</location>
</skill>

<skill>
<name>theme-factory</name>
<description>Toolkit for styling artifacts with a theme. These artifacts can be slides, docs, reportings, HTML landing pages, etc. There are 10 pre-set themes with colors/fonts that you can apply to any artifact that has been creating, or can generate a new theme on-the-fly.</description>
<location>project</location>
</skill>

<skill>
<name>web-artifacts-builder</name>
<description>Suite of tools for creating elaborate, multi-component claude.ai HTML artifacts using modern frontend web technologies (React, Tailwind CSS, shadcn/ui). Use for complex artifacts requiring state management, routing, or shadcn/ui components - not for simple single-file HTML/JSX artifacts.</description>
<location>project</location>
</skill>

<skill>
<name>webapp-testing</name>
<description>Toolkit for interacting with and testing local web applications using Playwright. Supports verifying frontend functionality, debugging UI behavior, capturing browser screenshots, and viewing browser logs.</description>
<location>project</location>
</skill>

<skill>
<name>xlsx</name>
<description>"Comprehensive spreadsheet creation, editing, and analysis with support for formulas, formatting, data analysis, and visualization. When Claude needs to work with spreadsheets (.xlsx, .xlsm, .csv, .tsv, etc) for: (1) Creating new spreadsheets with formulas and formatting, (2) Reading or analyzing data, (3) Modify existing spreadsheets while preserving formulas, (4) Data analysis and visualization in spreadsheets, or (5) Recalculating formulas"</description>
<location>project</location>
</skill>

</available_skills>
<!-- SKILLS_TABLE_END -->

</skills_system>

## Integration workflow

User instruction (2026-09-18): after completing and verifying each worktree/task,
commit its changes and integrate them into the single target branch `fix/admin-panel`
in the original project checkout. Start follow-up sessions from that updated branch.
Do not leave completed work only on separate `codex/*` branches.

Preserve unrelated working-tree changes. If untracked files overlap incoming files,
compare them and keep verified local backups before integrating; never reset, clean,
blindly stash the entire project, or overwrite unrelated user work.
Local integration is authorized; remote pushes are not implied by this instruction.

Parallel sessions (user request 2026-10-01: «мне нужно чтобы два окна не сломались при мержде в
ветку fix/admin-panel»): one session works in the main checkout on `fix/admin-panel`, others in
worktrees on feature branches. A worktree session integrates ONLY through
`tools/git/safe-integrate.sh <branch> --apply` (run the dry run first): it requires that the
branch already contains the latest `fix/admin-panel` (merge it in, rebuild and test first), that
the main checkout has no git operation in progress and nothing staged, that no incoming file has
uncommitted or untracked work in the main checkout, and that no UnrealEditor/UBT/packaged client
of the main checkout is running when `unreal/` changes; then it fast-forwards. The main-checkout
session commits its own work promptly (never leaves changes staged) and, after an integration
that touched `unreal/`, rebuilds UnmatchedEditor before opening the editor. Neither session
merges the other's branch by hand, stashes, resets or edits the other's uncommitted files.

Commits without hooks (user decision 2026-10-03: «разреши глобально в проекте no verify»):
commit in this repository with `git commit --no-verify`, in every checkout and worktree. The
husky/lint-staged pre-commit hook is broken (no `eslint`/`prettier` in the root `node_modules`),
and when it fails, lint-staged's revert also fails: it resets tracked working-tree files, wiping
other sessions' uncommitted changes (it already erased `.claude/settings.local.json` twice).
Run formatters/linters explicitly when a change needs them instead.

## Agent and process lifecycle

Keep only the sessions needed for the current task. Do not launch a large pool of
parallel subagents, terminals, Unreal clients, or build processes. Prefer one GLM
development session at a time; use another session only when independent parallel
work has a clear benefit, and close it as soon as its task ends. The 3D pipeline's
editor slots (up to 3) and the two board clients of one AN-18 run are not such a pool
(section "3D pipeline parallelism" below). Run background
commands without opening visible console windows when possible.

At the end of each task or test run, check for processes it started and stop any
that are no longer needed. Before stopping a process, verify its command line,
parent, executable path, and relation to this run; never kill processes by name
alone. Do not close the user's Unreal Editor or Codex-owned MCP services. Keep a
shared development service running only while current work needs it.

## Model and effort for new agents (user decision 2026-10-21, binding)

The user's words on 2026-10-21: «Там много параллельных сессий, и лимиты съедаются очень быстро. Возможно, стоит
базовые задачи переключить на Sonnet High, либо Опус Medium. Сам возьми в зависимости от приоритета. Текущие задачи не
трогай, которые в работе, но следующие запускай с подобным правилом.»

This applies to every NEW session (`start_session`: `model`, `effort`), subagent (Agent `model`) and workflow agent
(`agent(..., {model, effort})`). Sessions, workflows and agents already running keep their settings. This section
supersedes the 2026-09-29 rule «all new workflows on Opus high».

| Tier | Use for |
|---|---|
| **Sonnet high** (`model: "sonnet"`, `effort: "high"`) — the default | research and web search, file and code sweeps, docs and evidence READMEs, playtests and checks through `devexec.py`, Computer Use and browser clicking (Gemini, Tripo Studio, Z-Code), Art Hub and prop-list data entry, mechanical edits, status checks, ledger lines |
| **Opus medium** (`effort: "medium"`) | code implementation with real logic (C++, backend, Blender and UE pipeline tools), Blender authoring and rework of a figure (stages 3 and 5), orchestrator sessions that coordinate other agents, integration and merge fixes |
| **Opus high** | the second acceptor and the «Opus high» blind reviewer; architecture or design decisions; a bug that a cheaper tier has already failed to fix |
| **Opus xhigh** | only the first acceptor and the «Opus xhigh» blind reviewer (section "AI tools and side models") |

- The acceptance profiles «Opus xhigh» and «Opus high» stay as they are: the cards and `validate_card.py` depend on them.
- Lower the tier when the step is mechanical. Raise it by one step only after a cheaper agent has visibly failed the
  same step, and write down why.
- Haiku is allowed for trivial lookups (one file or fact).

## AI tools and side models (user decision 2026-10-20, binding)

The user's words on 2026-10-20: «Я отменил подписку на ChatGPT, так что если нужно генерировать ассеты, либо
использовать какой-то побочную модель, переключись на приложение Z-Code, оно использует модель GLM5.3. С F-Max. А для
ассетов можно использовать создание изображений в приложении Gemini. Музыку можно создавать как и в моих существующих
подписках Syntax и вот второй сервис тоже на букву S английскую, забыл название, Steve или как-то так. Вот. Либо
пользоваться сервисами Гугла, которые встроены в Gemini. Запиши это в основные правила проекта.» Then: «Этот код можешь
использовать через Computer Use» (Z-Code is driven through Computer Use).

This section wins over every mention of Codex, the ChatGPT app, `codex exec`, `codex_lane.py`, Sol (`gpt-6.1-sol`) and
GPT Astra (`gpt-6-astra`) in skills, docs, tools and memory, until those are rewritten.

| Need | Use now | No longer available |
|---|---|---|
| Side model: second opinion, text or scope review, prompt drafting, a parallel agent | **Z-Code** desktop app (`C:\Program Files\ZCode\ZCode.exe`, Start menu "ZCode"), model **GLM-5.3**, reasoning **max** (the user's «F-Max»; max is GLM-5.3's default variant), driven through Computer Use | Codex app (`ChatGPT.exe`), `codex exec`, Sol, GPT Astra |
| A side model has to look at images (describing frames, no scores) | Z-Code with **GLM-5.3-Flash**. In the user's Z.AI coding plan GLM-5.3 takes text only; GLM-5.3-Flash takes text, image and video (`~/.zcode/v2/config.json`, checked 2026-10-20). Acceptance scores and blind X/Y pairs: «Opus xhigh» and «Opus high» (below) | Sol / Astra with `-i` frames |
| Images: concept sheets 1a/1c, references, glyph masks, texture sources | Image generation in the **Gemini** app (`com.google.gemini.windows`, `%LOCALAPPDATA%\Google\Gemini\app-*\Gemini.exe`), or the Google services built into Gemini | Codex `image_gen` |
| Music, including hero themes and musical stings | **[Google Flow Music](https://www.flowmusic.app/)** directly in the adjacent pinned Chrome tab in the «Наталья» profile (user decision 2026-11-29) | — |
| Video generation, including animation and VFX references | **[Google Flow](https://flow.google.com/)** directly in the pinned video tab in the same Chrome profile (user decision 2026-11-29) | — |
| SFX, voice | **SYNTX** (existing subscription, MCP `syntx-ai`), **stiva.ai** (including ElevenLabs SFX), or the Google services built into Gemini | — |
| 3D generation | **Primary for humanoid heroes & sidekicks:** `metahuman-character-pipeline` (UE 5.9 MetaHuman body & face + Blender 5.2 Procedural Hair + Fab.com animations + modular Blender/Cloth-Sim/Fab gear, `0%` Tripo full-body statues). **Tripo3D Studio** ONLY for isolated gear/ornaments/props or non-humanoid creatures | Full-body Tripo3D humanoid statues & clay body placeholders |

- Never call Codex or ChatGPT: no `codex exec`, no ChatGPT app, no Sol or Astra acceptor. The tool lanes were ported
  on 2026-10-20: `sheet_acceptance.py` and `ue7a/run_clip_acceptors.py` default to the Opus path (prepare → Workflow
  `second-acceptor` → finish), their Sol path and `codex_lane.py` without an explicit generator command stop with
  "Codex/Sol отключён"; `tools/art/acceptance/side_models.py` holds the profiles and the Z-Code stub (skill §0).
- **Z-Code through Computer Use** (main path). Claude writes the prompt to a file in the repo. Then: open Z-Code, pick
  the project `unmached` (it is in Z-Code's recent projects), start a new task, select GLM-5.3 (or GLM-5.3-Flash for
  images) and paste the prompt; attach images through the composer. Z-Code writes only into the folder that the
  prompt names and never commits; Claude reviews its diff and commits. Do not close Z-Code tasks the user started.
- **Z-Code headless** (spare path, like `codex exec`). The bundled CLI `resources\glm\zcode.cjs` has
  `-p <prompt> --attach <file> --mode plan --json`. It only starts from a copy that has its provider file next to it:
  `<dir>\zcode.cjs` plus `<dir>\provider\zcode-builtin.json`, copied from `resources\config\provider\`. On 2026-10-20 it
  still stopped with «Select a model before sending a message»: the standalone CLI has no Z.AI account until the user
  runs `zcode login zai` once. That is a browser sign-in and the user's step; an agent never signs in. Until a probe
  passes, use the GUI path.
- **Second acceptor and blind reviews "of another profile": «Opus high».** The user's words on 2026-10-21: «Хорошо,
  использую Opus High вместо Z-код для приемщика. Вот, и продолжай без меня, делай все сам.»
  - The first acceptor stays «Opus xhigh»: the `second-acceptor` workflow with effort xhigh.
  - The second acceptor is the same workflow with effort high in a fresh context; the card carries the profile
    «Opus high». Its arguments come from `sheet_acceptance.py prepare-second`, `run_clip_acceptors.py --second` or
    `_output_schema.py --workflow-args <kind>` without `--first` (`"effort": "high"`), then `finish_second.py`.
  - The pair «Opus xhigh» + «Opus high» counts as two profiles: `validate_card.py --second` takes it without
    `--same-profile-ok`. Older pairs where both cards are «Opus xhigh» (2026-10-20 to 2026-10-21) stay valid with
    the flag.
  - Blind X/Y reviews use the same two profiles: one «Opus xhigh» and one «Opus high» agent, each in a fresh context.
  - Write the profile actually used into the card.

  Z-Code GLM-5.3-Flash failed its calibration as a visual acceptor on 2026-10-21
  (`docs/art-pipeline/evidence/skill-batch-2026-10-20/zcode-calibration/RESULT.md`):
  - it scored the Leshen sheet 10.0, while Opus and Sol both gave 8.1;
  - it picked the opposite winner in the blind showcase pair;
  - it did not keep the strict card JSON.
  So Z-Code is no acceptance profile and gives no acceptance scores. `validate_card.py` refuses its cards dated after
  2026-10-21, and `--acceptor zcode` of the acceptance lanes stops with code 2. Use it for text work (prompt review,
  second opinion) and for describing frames without a score. A new calibration that passes is required before it
  scores again.
- **Gemini:** the user's Gemini app through Computer Use, or gemini.google.com in their Chrome through Claude in
  Chrome. Prompts come from files in the repo. Outputs are saved into the folder that the skill or task names. On a
  sign-in screen, stop and ask the user. Look for a visible watermark before an image is used.
- **Google Flow Music:** open **New session** in the music tab, describe the track and select **Instrumental** for
  music without vocals. Audition the result and download the audio from **Songs**. Record Google Flow Music as the
  source in the audio manifest. See the [audio production plan](docs/game-design/audio/05-production-plan.md).
- **Google Flow:** select **Video** in the video project and use the task's prompt and reference media. Review the
  generated clip, download it and record Google Flow and the selected model as its source.
- Music and SFX keep the audio pipeline rules (`docs/game-design/audio`, ledger lines, licence notes). stiva.ai and the
  Gemini services are new to the pipeline. `tools/art/visual/ledger.py` knows them as subscriptions: a `terms` row
  before the first use of a model, then `add --service Gemini|stiva.ai --generations N` (templates T-GEMINI-IMG,
  T-GEMINI-AUDIO, T-STIVA-AUDIO); `add --service Codex` is refused.

## Primary 3D character generation pipeline — MetaHuman Zero-Tripo (user decision 2026-12-11, binding)

The user's words on 2026-12-11: «Напиши отдельный скилл, который закрепляет правила над реализацией модели через MetaHuman и так далее, который ты применил для этой модели. Сделай его основным правилом для проекта для генерации 3D моделей, закрепи в правилах основных, затем commit и push.» Earlier on 2026-12-10/11: «без модели в Трипа ... Используя только силы своей LLM, ты должен по ассетам составить бриф для блендера для создания персонажа ... Используй для этого библиотеку MetaHuman. Для волос тоже должна быть отдельная библиотека ... Тело должно быть из MetaHuman ... Нужно, чтобы оценка была в районе девяти.»

**This rule is the PRIMARY default standard for generating 3D character models in Unmatched** and supersedes full-body Tripo3D statue generation in `3d-model-pipeline` and `character-model-polish` for every human / humanoid hero and sidekick.

- **Canonical skill:** `.agents/skills/metahuman-character-pipeline/SKILL.md` (mirrored in `.claude/skills/metahuman-character-pipeline/SKILL.md`), with calibrated guardrails in `references/calibrated-guardrails.md` and the blind QA rubric in `references/blind-qa-rubric.md`.
- **Gold-standard reference implementation:** `#09 Muhammad Ali` (`art/experiments/muhammad-ali-modular/`, commit `9d86a383d`, strict `blend_qa_audit.json = PASS / 0 P0`, `ue5_qa_audit.json = PASS / 0 P0`, cold blind AAA QA R38 **`8.94 / 10.00` — `SHIP`, `0 P0`**).
- **Mandatory rules for every new humanoid 3D character:**
  1. **`0%` Tripo3D full-body / statue & `0%` clay body placeholder:** never generate a humanoid character's body or head as a Tripo statue, and never substitute procedural clay anatomy.
  2. **LLM-authored anatomical brief first:** author `art/experiments/<hero-slug>-modular/BLENDER_CHARACTER_BRIEF.md` + `contract/character_breakdown.json` + `contract/lookdev_bible.json` detailing head/face myology, exact height/weight/fat/muscularity constraints, body muscle map, hair library spec, animation spec, and 3+ modular skins.
  3. **`100%` REAL UE 5.9 `MetaHumanCharacter` body & face:** export real `MetaHuman_Body_LOD0`, `MetaHuman_Head_LOD1`, 5-finger hands, 3D eyes/eyelids/lashes, and native 4K `Lookdev_UHM` dermal maps from an isolated temporary UE 5.9 project (`%TEMP%\Temp<Hero>MH`, never modifying `Unmatched.uproject`); weld the neck collar 100% watertight and bake 2K HP→LP Normal/AO on the intact welded mesh.
  4. **Real hair library:** build hair, 3D brows, and upper lashes from **Blender 5.2 Essentials Procedural Hair Node Assets** (`procedural_hair_node_assets.blend` → Hair Cards + 2K Strand Atlas + smooth hairline/temple fade) — never plastic/clay hair helmets.
  5. **Real Fab.com humanoid animations:** retarget downloaded Fab.com packs onto the 69-bone `ARM_Hero_Master` rig (7 clips @ 24 fps: `Idle`, `WalkCycle`, `LungeAttack` with exact `US08ContactAnimNotify`, `HitReact`, `DefenseBlock`, `DeathSettle`, `Victory`) with dual-foot grounding strictly inside the two-tier slate pedestal (`Z = [0, +21.0 cm]`).
  6. **Modular dressing & `3+` skins (`0%` cross-hero reuse):** dress the animated body modularly (`SK_<Hero>_<Part>`) using Blender Cloth-Sim (with live `Idle` clearance verification and zero post-clamp smoothing), conformal MetaHuman-cloned tight wraps, custom Blender modeling, downloaded Fab.com gear, or isolated Tripo3D ornaments/props **only for standalone accessories/props — never for body/face**. Each hero keeps isolated `/Game/Experiments/<HeroKey>Modular/` assets, `SSP_<Hero>_Skin` Burley SSS, native CPD 12/13/14, `LOD0-lock`, `never_stream=True`, and `0.0 cm` sockets.
  7. **Strict zero-fallback UE 5.9 audit & cold blind AAA QA (`~9.0 / 10`):** capture all 6 live UE 5.9 renders (including strictly read-only `/Game/S08/Maps/S08Arena` 55° Marmoreal board integration), pass `work/blend_qa_audit.json` (`PASS`, `0 P0`) and `work/ue5_qa_audit.json` (`PASS`, `0 P0`), inspect 200% macro crops before review, and iterate until a fresh zero-hint blind AAA Art Director awards **`>= 8.80 / 10.00` (`SHIP`, `0 P0`)** before approving in `docs/art-pipeline/modular-next-level.json`.
- **When legacy `3d-model-pipeline` / Tripo3D still applies:** static environment/board props (barrels, lanterns, crates), non-humanoid monsters/creatures where MetaHuman anatomy does not apply, or isolated decorative props/weapons attached as standalone modular parts onto a MetaHuman character.

## 3D pipeline parallelism (user complaint 2026-10-21, binding)

The user's words on 2026-10-21: «Мне кажется, ты меня обманываешь по поводу времени и по поводу возможности
параллелизации процессов. … А сборка на 1,5 часа пакета в Unreal, то есть 73 минуты на фигуру, это вообще бред.» and
«И про сборку C++ тоже ответить. Это тоже полный бред. Там же есть лайф режим.» The serial steps were project rules,
not hardware limits. Decision record: `docs/game-design/decisions/2026-10-21-parallel-7a-editor-slots.md` (ДС-3a…ДС-3f);
measurements: `docs/art-pipeline/evidence/parallel-pipeline-2026-10-21/README.md`.
- **7a: one hidden editor per hero.** The rule «7a строго по одному герою» (ДС-3) is lifted. The orchestrator starts a
  slot per hero with `python tools/tripo-pipeline/ue7a/editor_slot.py start <N> --hero <Key> --workdir <W>` and closes it
  with `editor_slot.py stop <N>`. Slot N has MCP port 8123+N, its own lock `C:/tmp/ue-editor-slot<N>.lock`, its own drop
  and PID. The hero's agent works only in its slot (`eval "$(editor_slot.py env <N>)"`). At most 3 slots; slot 0 is the
  old single editor (8123, `C:/tmp/ue-editor.lock`), and without `UE_EDITOR_SLOT` every tool behaves as before.
- **Shared writes stay single.** `um_masters build` and `control_scene.py` refuse while the project has more than one
  editor. The shared registration files of 7a item 4 and `git add -f` go in one registrar step after all slots close.
  Editor captures in slot mode take the GPU token.
- **AN-18:** `clip_review_sheet.py run` shoots both boards at once (`--parallel-maps`, default) without the ProfileGPU
  wait (`--shot-delay 0`, default); a new hero's K1 covers only its own card poses.
- **Packaging:** `package-client.ps1` waits for UAT itself, not its process tree (the ~14 min tail after UAT is gone).
  UAT takes about 3–3.5 min; the "73 min per figure" is 7a editor work (import, look-dev, clip frames), not packaging.
- **Hero registry and Live Coding:** register the figure, audio mapping and showcase mesh in
  `unreal/Unmatched/Config/Heroes/S08HeroesV2.json`. The registry is read once per process. With current game and
  editor binaries, adding a row requires a fresh process and `package-client.ps1 -SkipBuild` for the acceptance
  `-Bench`. Live Coding stays the default for game-code fixes. An active Live Coding session can block standard
  UnmatchedEditor builds in other checkouts.
- Blender stays at most 2 headless runs until a measurement after wave A (`run_h2_bake.py` is part of the `reuse.py`
  code fingerprint, so editing it mid-wave would force recomputation). Tripo API instead of Studio clicks needs the user's
  key, credits and decision (`references/tripo3d-stages.md` §10).

## Unreal GPU load

The live Unreal project is `unreal/Unmatched`. Keep its normal packaged-client
default at 60 FPS (`Config/DefaultGameUserSettings.ini`, `FrameRateLimit=60`)
so ACC-022's 1080p/60 FPS performance target remains testable. Existing saved
GameUserSettings can override this default; inspect the effective FPS.
For the S08 two-client offscreen demo, cap **each** process at 30 FPS using
`tools/s08/run-phase2-demo.ps1` (`-ClientFps 30` by default). `-RenderOffScreen`
only hides the windows; it does not avoid GPU rendering. Check effective FPS
and GPU frame time in a packaged Development build and record GPU utilization
for both clients together before claiming an improvement.

Rendering (user decision 2026-09-28, W4-A): the project runs DX12/SM6 with
Lumen GI and reflections (`DefaultGraphicsRHI_DX12`, PCD3D_SM6 + PCD3D_SM5
cooked); High (`sg.*=2`) is the acceptance reference for K1-K3 and ACC-022,
screen percentage is pinned to 100. Machines without SM6 start on the SM5
fallback without Lumen. Every evidence SHOT carries a `RENDER` fingerprint;
frames off `docs/art-pipeline/render-reference.json` do not count.
Do not use `r.DynamicRes.TargetedGPUHeadRoomPercentage` as a GPU-usage limit.
Dynamic resolution is technically available on DX12, but it is a per-process
frame-time target that changes the screen percentage (and so every acceptance
frame), not a hard cap on the combined GPU percentage of the two clients;
the 60/30 FPS caps above remain the only GPU-load limits. Compare render cost
with `tools/art/render/render_bench.py` (packaged `-Bench`, no FPS cap,
ProfileGPU / CSV per pass), never with capped `gpuMs`.

## Iteration speed (user decision 2026-10-02)

User request: «Конечно, делай и закрепи это в основном пайплайне.» The user asked for this after asking why tasks take so long. Most of the time goes to three things: relaunching the engine for every bench frame (1.5–2 min each), double packaging, and full gates on small edits.
- **Live tune.** Iterate on parameter-only changes in ONE running client, using
  `python tools/art/render/live_tune.py start|reload|shot|cycle|stop`. See
  `tools/art/render/LIVE-TUNE.md`.
  - Parameter-only means the light/board profiles in `S08ArtBoardProfiles.json` and the `EnvLayouts/*.layout.json` files.
  - Relaunch only after C++, mesh, texture or material-instance changes.
  - Measured on 2026-10-02 (`docs/game-design/evidence/ENV-MAPS/live-tune-2026-10-02/`): an edit plus three views takes about 20 s, against about 115 s when relaunching.
  - Live-tune frames are valid for tuning, for before/after pairs taken in one session and for mask or region metrics.
  - Final acceptance frames still come from a fresh `-Bench` run (`live_tune.py bench`). Reason: Cobble K2 live frames differ from it by 0.51–0.72 mean, as uniform noise.
- **Light mode** applies to small visual fixes and parameter tuning that add no new system:
  - at most 3 tuning iterations;
  - before/after frames of the affected views plus only the affected gates;
  - no separate review agent;
  - no `render_bench.py` cost run, unless the change adds lights, meshes, materials or FX;
  - UE tests only when C++ changed, otherwise pytest and the `--check` validators.
- **Full mode** is everything above (review pass, all gates, cost bench). Use it for new systems or architecture changes, or when the user asks for an acceptance round.
- **No cost optimizations within budget.** The user's words on 2026-10-08: «Больше не делай таких оптимизаций, мы
  просрали целых три часа работы». The reason: a VS-6 fix of +0.33 ms GPU took about 1.5 h, three repackages and a self-made
  crash, although the limit was 1 ms.
  - Measure cost only where a card requires it, in one run. Within the threshold → write the number down and move on.
  - Fix only a threshold breach (the card's limit or ACC-022 60 FPS), a crash, visibly broken output or a failed gate.
  - Anything else found "wasteful" goes to the open items of the evidence README, not into the current task.
  - No repackaging and no repeat benches for cost's sake.
- **One package per change.** Package once in the worktree; `package-client.ps1` stamps the staged build with the commit.
  After `safe-integrate.sh --apply`, do two things in the main checkout:
  - rebuild UnmatchedEditor;
  - copy the staged build with `tools/s08/sync-staged-build.ps1 -From <worktree>`. It refuses when the stamp commit differs from the main HEAD; do not repackage.
- **Packaging trap.** A new or renamed `Config/**.json` reaches the pak only after the game makefile is regenerated: touch `unreal/Unmatched/Source/Unmatched/Unmatched.Build.cs`, then build the game target with `-MaxParallelActions=4`.

## Live Coding dev loop for edits and bug fixes (user decision 2026-10-15, binding)

The user's words: «Я не хочу полностью пересобирать игру каждый раз во время фикса. Запусти ее так чтобы ты мог
интерактивно ее фиксить», then «Закрепи дополнительно правила лайфкодинга при правках, изменений, фиксе багов, чтобы можно
было делать вещи быстрее». Tool and details: `tools/dev/devexec.py`, `tools/dev/DEV-LOOP.md` (`S08/S08DevExec.cpp`).

- **Default for every gameplay, HUD or visual bug fix and code change of the client:** one uncooked client
  `python tools/dev/devexec.py start` (`UnrealEditor.exe Unmatched.uproject -game -LiveCoding -DevExec=C:\tmp\devexec`),
  started once and kept for the whole task. No packaging and no packaged client while iterating.
- **Pick the cheapest path for each edit:**

  | Edit | Path | Typical time |
  |---|---|---|
  | function body in a `.cpp` (logic, layout numbers, texts, colours in code) | `devexec.py lc` | 8–20 s |
  | `Config/**/*.json`, layouts, art profiles | re-read in the client (live tune) or `stop`/`start` | ≤ 10 s |
  | code that only runs at startup (BuildUi, widget trees), a new `.cpp`, headers, struct / UCLASS / UPROPERTY fields (also structs declared in a `.cpp`) | `devexec.py stop` → `node tools/s08/build-editor.cjs UnmatchedEditor Win64 Development -Project=<uproject> -WaitMutex` → `start` | ~20 s build + 10 s start |
  | backend | `docker exec unmatched-backend npm run build && docker compose restart backend` | ~40 s |

  A Live Coding patch lives only in memory: before any restart after patches, run the incremental build, or the client
  comes back with the old code. Never patch a struct layout through Live Coding.
- **Verify in the running client, not by reasoning:** reproduce first, then fix, then `devexec.py run "…"` input
  (synthetic Slate clicks, keys, text — the user's mouse is never touched) and `devexec.py shot <name>`; read the PNG.
  The game trace `unreal/Unmatched/Saved/S08/trace-*.log` (INPUT / TOAST / PENDING / MODE / HUD lines) is the first
  diagnostic. Use test accounts from `backend/prisma/seed.ts`, never the account the user plays with (test1).
- **Resolutions:** check HUD changes with `run "res 1920x1080w" … "res 2560x1080w" "res 3840x1080w" "res 1440x1080w"
  "res 1280x720w"` and shots in the same session.
- **Parallel work:** playtests and research go to cheap subagents (Sonnet / Haiku) driving the same client through
  `devexec.py`, while the main session edits code. One client = one input channel: one driving agent at a time, or
  extra clients with their own `DEVEXEC_DIR` and account. Compilation is serial for the whole machine.
- **Locks:** while a `-LiveCoding` client lives, Build.bat of UnmatchedEditor fails in every checkout (Live Coding
  mutex), and `safe-integrate.sh` of other sessions waits on the running UnrealEditor of the main checkout. Stop the
  client before a full build, before packaging and at the end of the task (`devexec.py stop` kills only its own PID).
- **Worktree clients need the ignored art (trap seen 2026-10-20).** `unreal/Unmatched/.gitignore` ignores `Content/`, so a
  fresh git worktree has about 1.9k of the 3.8k Content files (517 MB of 3.5 GB). ART004, EnvKit, EnvMaps, most of
  PipelineCandidates and the Fab packs are missing. A client started there still logs `ARTLOOK art=1 heroes=v2`, but it
  renders the grey fallback: a grey board with white cells and grey blockout figures. The user took it for a broken game.
  Before the first `devexec.py start`, editor or `-game` launch in a worktree, run an add-only copy from the main checkout:
  `robocopy <main>\unreal\Unmatched\Content <worktree>\unreal\Unmatched\Content /E /XC /XN /XO /R:1 /W:1 /NFL /NDL /NJH`.
  It never overwrites a file; exit codes 0–7 mean success. Never `git add` the copied files. Read the first shot and
  check the real map, its backdrop and the v2 figures before going on.
- **Gates stay light:** after the fix, only the UE tests of the touched area
  (`node tools/s08/run-ue-tests.cjs "<filter>" <log>`, client stopped) and the backend specs of the touched files.
  Package once at the end of the task, only when the user's normal launch must get the fix (Iteration speed rules
  above). Frames from this client are for iteration; acceptance frames still come from a fresh packaged `-Bench`.

## Real-UI bot tournament & card verification (user decision 2026-12-08, binding)

The user's words on 2026-12-07: «Мне нужно проверить, что все карты всех персонажей работают должным образом в
реальной партии. Не просто через API проверить, а прямо в UI. Поэтому мне нужно, чтобы ты сыграл турнирную сетку все на
всех и изучил существующие проблемы, составил план фиксов и пофиксил это, пока всё полностью не доделаешь.» Then on
2026-12-08: «Получается, ты написал оркестратор, благодаря которому я могу гонять рекурсивно или итерационно ботами
наборы матчей?» → «Закрепи это в основных правилах проекта при будущих подобных задачах.»

- **Verify cards, abilities, combat/pending UI and board mechanics in real UE5 UI, not API-only.** Whenever a task asks
  to verify hero cards, hero/sidekick abilities, combat or pending modals, board mechanics (doors, secret passages, high
  ground, item tokens), or end-to-end gameplay regressions across heroes/matchups, drive **two real Unreal Engine 5.9
  clients with full UMG HUD active** against the real NestJS + Postgres + Redis backend through the in-repo orchestrator
  instead of API-only/GraphQL-only scripts.
- **In-repo toolchain (ready out of the box):**
  - **Orchestrator:** `tools/s09/run_ui_tournament_36x36.py` — launches two persistent `UnrealEditor.exe -game` clients
    (`-S09Tourney=<dir> -S09TourneyRole=host|joiner`, 30 FPS cap each), schedules Berger all-vs-all round-robin or custom
    matchups, tracks live per-card coverage across all `UE5_READY` heroes via live GraphQL (`catalogHeroes` +
    `catalogCards`), tallies UI invariant violations / server rejections / engine & backend log errors, writes resumable
    checkpoints (`checkpoint.json`, `summary.json`), and captures PNG evidence (`shots/*.png`).
  - **Local QA backend launcher:** `tools/s09/qa_backend_3001.cjs` — runs compiled `backend/dist/src/main.js` on port
    `3001` against real Postgres (`:5433`) and Redis (`:6379`) with only `ThrottlerGuard` / `GqlThrottlerGuard` relaxed
    in-memory (zero edits to production backend code).
  - **UE5 client bot driver (`#if !UE_BUILD_SHIPPING`):** `unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeTourney.cpp`
    — drives real room/lobby/select/combat/pending HUD widgets, prioritizes uncovered cards, asserts UI/HUD invariants
    every tick, and saves first-seen bug & hero-showcase screenshots.
  - **Developer / QA Match Lab (`F9`, `#if !UE_BUILD_SHIPPING` + `UNMATCHED_QA_MENU_ENABLED=1`):**
    - **UE5 UI:** `unreal/Unmatched/Source/Unmatched/S08/UI/UmScreenQaMenu.{h,cpp}` + `S08FlowGameModeUmQa.cpp` — open
      via `F9` (or `-S09QaMenuOpen`) to configure deterministic hand replenishment (`NORMAL`, `CYCLE_ALL_UNIQUE`,
      `ORDERED_DECK`, `SCRIPTED_REFILL_QUEUE`), state presets (`adjacentStart`, `boostHeroHpTo`, `hostDrawPileSize`,
      `flankJoiner`, `targetSidekickAdjacent`, `hostSidekickAdjacent`, `adjacentDifferentZones`,
      `distance2DifferentZone`, `rangedSameZoneNonAdjacent`, `fogOnHostStart`, `hostStartAsHyde`, `hostRage`, HP/hand
      overrides), live in-match hand editing (`qaSetHand`), or export `Single` / `1-vs-All` / `All-vs-All` schedules.
    - **Backend gating:** `backend/src/games/qa/` (`QaEnabledGuard`, `QaMatchService`, `QaMatchResolver`) and
      `backend/src/game-engine/services/qa-hand-refill.helper.ts` are strictly gated by `UNMATCHED_QA_MENU_ENABLED=1`
      (enabled only by `tools/s09/qa_backend_3001.cjs`, off by default in production Docker `:3000`; `qaConfig`,
      `qaTrace`, and `qaStepEffects` are stripped from normal client projections).
    - **Scripted hands & mechanic audit:** `tools/s09/build_qa_hand_matrix.py` → `tools/s09/qa_hand_scenarios.json` (50
      deterministic scenarios covering all 36 `UE5_READY` heroes, 453 unique cards, 62 `EffectType`s, 36 `WhenKind`s) and
      `tools/s09/audit_mechanic_coverage.py` (cross-references runs against live Prisma/runtime resolvers).
  - **Semantic verification prompt & checklist:** `docs/architecture/2026-12-07-semantic-ui-card-verification-prompt.md`,
    `docs/architecture/2026-12-08-qa-menu-and-all-modes-verification-plan.md`, and
    `docs/architecture/2026-12-08-qa-hand-refill-mechanism-and-hands.md`.
- **Standard run patterns (iterative, targeted, or full round-robin):**
  - After backend TS edits, rebuild `backend/dist` (`cd backend; npm run build`) before launching `--start-qa-backend`;
    after UE5 C++ edits, stop running clients and rebuild `UnmatchedEditor` (`node tools/s08/build-editor.cjs ...`).
  - **Multi-match series (use `--start-qa-backend` on `:3001`):**
    - Scripted mechanics verification (50 deterministic scenarios: 18 deck pairs + 32 edge cases):
      `python tools/s09/run_ui_tournament_36x36.py --out-dir <dir> --mode scripted-mechanics --start-qa-backend --resume`
    - 1-vs-All gauntlet (`1 × 35 = 35` matches across 8 boards with `CYCLE_ALL_UNIQUE`):
      `python tools/s09/run_ui_tournament_36x36.py --out-dir <dir> --mode one-vs-all --focal-hero achilles --qa-policy CYCLE_ALL_UNIQUE --start-qa-backend --resume`
    - Full resumable all-vs-all round-robin (`36 × 36 = 630` matches across 8 real authored boards):
      `python tools/s09/run_ui_tournament_36x36.py --out-dir <dir> --mode all-vs-all --qa-policy CYCLE_ALL_UNIQUE --start-qa-backend --resume`
    - Iterative/chunked batch: add `--start-index N --limit K`
    - Targeted matchup set (repro or regression suite): add `--matchups-json <path>` (JSON array of
      `{matchIndex, round, boardId, boardName, host: {id, name, slug}, joiner: {id, name, slug}}`)
    - Interactive visible windows: add `--visible` (default is `-RenderOffScreen`, 30 FPS per client)
    - Mechanic coverage audit across runs:
      `python tools/s09/audit_mechanic_coverage.py <run_dir_1> [<run_dir_2> ...] --out-md <report.md>`
  - **Production smoke on unmodified Docker `:3000`:** reserve `--api http://127.0.0.1:3000/graphql` (without
    `--start-qa-backend`) for 1-match production verification (`--limit 1`) so live `GqlThrottlerGuard` (`429 Too Many
    Requests`) is exercised without blocking multi-match bot blitzes.
- **Binding guardrails:**
  - **Real authored boards only** (default pool: Marmoreal, Sarpedon, Baskerville Manor, Sherwood Forest, Soho, Heorot,
    Hanging Gardens, Sanctum Sanctorum) — never synthetic grids or legacy fallback boards.
  - **Demo accounts only:** credentials come from `backend/.env` (`S09_DEMO_HOST_*`, `S09_DEMO_JOINER_*`); never use the
    user's account (`test1`).
  - **Process & lock hygiene:** keep at most 2 persistent UE5 clients running (30 FPS cap each); stop them before
    `build-editor.cjs`, `run-ue-tests.cjs`, packaging, or `safe-integrate.sh`. Always confirm no orphaned UE5/QA
    processes or active demo DB games remain after a run.
  - **Iterative fix & visual evidence loop:** run → triage `summary.json`, `checkpoint.json`, `ue5-host.log`,
    `ue5-joiner.log`, `backend-qa.log`, and **inspect captured PNGs (`shots/*.png`) yourself** before claiming green →
    fix root causes + add Jest / UE5 Automation regression tests → re-run targeted & batch real-UI bot matches until `0`
    bugs, `0` rejections, and `0` stalls/crashes.

## Board scenes and heroes (user decisions, binding)

The user's words on 2026-10-04: «закрепи это в главных правилах проекта, как собираются сцены с героями». They gave
this order after two mistakes on 2026-10-04: grey blockouts shown instead of the finished hero models, and a
3D-modelled backdrop shown on a map that must be painted. This section wins over older notes, evidence and
memory. A change that contradicts it needs the user's explicit word first.

- **Boards: only the real game maps** (decision record `docs/game-design/decisions/2026-10-04-real-boards-only.md`):
  - Marmoreal · original map — Board `c121b47f8d6eb28daccb76d05`, profile `marmoreal-original`. This is the
    default board for new games, demos and tools.
  - Sarpedon · original map — Board `c7fa64a26c29a0835f2383e63`, profile `sarpedon-original`.

  Synthetic boards do not count as evidence and are never used for new runs or acceptance: Cobble City 5×6,
  the ART FIXTURE grids and the 20×20 fallback. Every live run passes a real map (`-ArtPreviewBoardId` or the
  backend default).
- **Backdrop around the map field.** The board itself is always the painted map field. Around it:
  - **Marmoreal**: a painted backdrop taken from the concept (concept paste). It has a static painted plate plus
    semi-static animated elements: flicker, water, wind and the like. Small details from the concept-paste design
    may be 3D models with animation. The user's answer on 2026-10-04: «Нарисованный задник». The 3D-modelled
    surroundings of P5c (palace, 3D trees, layout props) are a rollback flag only, never the default. The user's
    acceptance of the 3D P5c look on 2026-10-01 is superseded.
  - **Sarpedon**: `lit3d`, path 1 — a 3D island under the de-lit concept paint, with animated waterfall, fire,
    banner and cannons. The user's answer on 2026-10-04: «lit3d — путь 1». Do not switch it to `paste` or to the
    plain 3D scene without the user.
  - Never turn on extra 3D-modelled surroundings by default on top of a painted backdrop. Never take a "look" from
    a bench variant or an older acceptance act without checking it against this section.
- **Heroes: the finished look-dev v2 figures are the default.** That means King Arthur, Merlin, Medusa and the
  three Harpies: `SK_<Hero>_H2LD` / `SK_Harpy_H3LD`, `S08HeroesV2`, team MIs and Idle/Lunge/Hit/Death clips.
  Grey blockouts and the Medusa candidate appear only through the rollback flag `-S08HeroesLegacy`.
- **Accepted art is the default; flags only roll it back.** This holds even for art accepted by delegation.
  - Never hide finished art behind an opt-in review flag.
  - `-ArtPreview` gates review tooling only: shots, probes, focus zoom, input plans.
  - Rollback flags: `-S08GreyBoard`, `-S08HeroesLegacy`, `-S08DioramaLegacy`, `-S08IconLegacy` and
    `-S08LegacyRender`; `-NoConceptPaste` (Marmoreal: the 3D P5c surroundings and the T2b tray).
  - The client writes the look it used in the trace line `ARTLOOK …`.
- **Look before you report.** Before reporting any live run, demo, package or acceptance, open the shot yourself
  (Read the PNG). Check against this section: the board is a real map, the backdrop is right for that map, and
  all six figures are the v2 models. Trace lines alone are not enough.
- **Decided by delegation on 2026-10-06.** The user's words: «Не знаю. Делай сам, меня это не касается. Все решения
  принимай». The record is `docs/game-design/decisions/2026-10-06-visual-delegated-decisions.md`:
  - figure facing (ART-012) is ВР-06: idle three-quarter to the camera, turn to the target for the attack, never back
    to the camera. The old draft `wip/art012-facing-2026-10-04` is not used;
  - HUD name plates over the figures are ВР-07: no permanent name plates, the name only on hover or selection,
    harpies carry the digit 1–3.
- **ENV-U16 fixed (`8ea9c6c9`, EN-13).** Marmoreal shows the painted backdrop by default; the 3D P5c surroundings with
  the T2b tray come back only with the rollback flag `-NoConceptPaste` (ВР-56).

## Hero showcase high-poly (user decision 2026-10-16, binding)

The user's words: «добавь в проект основное правило, что теперь у нас есть витрина, где должна быть проработанная
хайполи модель без косяков для каждого нового героя». Context: `docs/game-design/select-screens/` (05-HIPOLY-COMPARE,
06-HIPOLY-LOOKDEV, blind rounds `blind-s1`…`blind-s3`).

- The select screens (room and VS splash) show each hero as a **high-poly showcase figure** in a 3D niche
  (`AUmHeroShowcase`, S08/UI/UmHeroShowcase.*), not the in-game H2LD. The in-game figure stays on the board.
- **Every new hero needs a finished showcase high-poly as a deliverable of `3d-model-pipeline`**, next to the game
  figure. "Finished" means all of the following:
  - **No generation defects.** No phantom parts, no second face profile, no extra weapon or limb, no holes, no
    reversed feet. A source with such defects is regenerated in Tripo with the correct view slots
    (`references/tripo3d-stages.md` §5.5). Do not patch a broken head or limb in Blender: King Arthur c24eeff0 could not
    be fixed that way and was regenerated (4f059621).
  - **Seated on the game pedestal.** The Tripo base is cut off (`tools/art/showcase/clean_hipoly.py`) and the figure
    stands on the game pedestal with the team ring.
  - **Game colours.** Use the game look-dev maps when the game low-poly shares the source's frame
    (`hp_lookdev_bake.py` → `import_hipoly_lookdev.py`, `/Game/PipelineCandidates/<Key>/HPLD`). Otherwise use the
    source's own clean Tripo 8K materials (`import_hipoly.py`, `/HP2`).
  - **Faced so the face is visible.** The hero's own niche yaw keeps the face clear: the weapon must never cross the
    face (example: King Arthur 85° / 95°).
  - **Accepted blind.** A blind before/after review (unlabeled X/Y with swapped sides) is done before it becomes the
    default. Reviewers: two independent Opus agents in fresh contexts, «Opus xhigh» and «Opus high» (user decision
    2026-10-21). GPT Astra served until 2026-10-20. Z-Code failed calibration on 2026-10-21 ("AI tools and side
    models").
  - **Registered and cooked.** The path is registered in `showcaseMeshPath` in `Config/Heroes/S08HeroesV2.json` and its folder is in
    `DirectoriesToAlwaysCook`.
- A hero without a finished showcase high-poly falls back to its H2LD figure in the niche. Treat that as an open item,
  not as done.
- Rollback: `-S08ShowcaseV2` shows the animated H2LD figures in every niche.

## Rollback flags (phase-3 closing, 2026-10-09)

Accepted art is the default; each flag below only rolls one piece back (client command line; the trace line `ARTLOOK …`
names the look in use). Sources: `docs/game-design/visual/03-asset-registry.csv` (column `rollback_flag`) and
`docs/game-design/evidence/VISUAL/CLOSEOUT-2026-10-09.md`.
- **Whole look / render:** `-S08GreyBoard` (all art off), `-S08LegacyRender` (pre-W4-A render), `-S08DioramaLegacy`
  (no tray and no environment, v2 figures stay), `-S08DpiLegacy` (engine DPI curve), `-S08MixLegacy` (audio mix without limiter).
- **Boards:** Marmoreal `-NoConceptPaste` (3D P5c surroundings + T2b tray instead of the painted backdrop); Sarpedon
  `-EnvLayoutVariant=p5c` or `-ConceptPaste=paste` (instead of lit3d path 1); `-NoHeroLight` (no hero light rig).
- **Figures and animation:** `-S08HeroesLegacy` (grey blockouts + Medusa candidate), `-S08HeroMatFixLegacy` (ignore the
  profile `heroMaterials` block), `-S08FacingLegacy` (no three-quarter idle / turn to target), `-S08FaceCapLegacy`
  (Medusa's rest offset back to 45° instead of 10°, VC C1), `-S08MoveEaseLegacy` (old step ease),
  `-S08BaseDigitLegacy` (old harpy digit placement), `-S08DissolveFade` (fade instead of ash death).
- **Combat and field FX:** `-S08FxLegacy` (combat VFX off), `-S08FigureCueLegacy` (old rim cue), `-S08HitTintLegacy`
  (red hit fill), `-S08ChoiceLegacy`, `-S08MovePlatesLegacy`, `-S08LastMoveLegacy`, `-S08TargetArcLegacy` (field FX of
  FX-07…FX-15 back to the MS-T look).
- **HUD "Стол" (2026-10-16, docs/game-design/hud-redesign):** `-S08HudTableLegacy` brings back the HUD v2 look of
  9360ae41 (HP tags over every fighter, marble panels with laurel medallions, the prompt cartouche at the top, the
  turn strip in the TOP row, square action bezels, the empty journal, «Рука N/7», the connection chip).
- **Select screens "SEL" (2026-10-16, docs/game-design/select-screens):** `-S08SelectLegacy` brings back the room
  SC-14…SC-18 panels and the SC-19 loading panel instead of the fighting-game look (3D v2 figures in niches, roster strip,
  board step with `selectBoard`, VS splash). `-S08ShowcaseV2` puts the animated H2LD figures back into the niches instead
  of the cleaned static Tripo high-poly sources (default since the blind rounds of 2026-10-16,
  docs/game-design/select-screens/05-HIPOLY-COMPARE.md).
- **HUD, icons, cards, screens:** `-S08SlateHud` (whole UMG HUD and screens back to Slate) or `-S08SlateHud=<block,…>`
  (top, panels, hand, combat, slot, actions, log, toast, pending, cursor, boot, login, lobby, room, loading, pause,
  reconnect, gameover, aborted, menubg, turnstrip (HB-50 полоса стадий хода, 2026-10-16), …); `-S08FontLegacy` (шрифт
  заголовков Philosopher → Roboto); `-S08IconLegacy` (v3 icons → old set), `-S08TrackerLegacy`,
  `-S08TurnRingLegacy`, `-S08HeartGlowLegacy`, `-S08CrossLegacy` (turn-portrait details), `-S08CardArtLegacy` (card
  frames and art), `-S08PortraitLegacy` (monogram portraits), `-S09Markers` (debug markers and the old pixel gates).

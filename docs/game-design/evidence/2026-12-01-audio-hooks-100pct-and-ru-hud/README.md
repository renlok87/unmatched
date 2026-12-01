# 100% аудио-хуков в игре, 36/36 VO выбора и RU-статусы/выборы HUD (2026-12-01)

## 1. Аудио-хуки (`997/997` играбельных юнитов `in-game`, `0` в `in-bank`)

- [S08AudioCues.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08AudioCues.cpp): починена задержка `HeroSelectVoiceDelayMs` для 6 героев (`ARTHUR`, `MEDUSA`, `ODANOBUNAGA`, `TOMOEGOZEN`, `HAMLET`, `TITANIA` -> `2000` мс) + безопасный фолбэк `2000` мс при наличии личного `STG-SELECT-*` — теперь все **36/36** героев произносят `VO-*-SELECT` после своего стинга.
- [S09CombatEffectLog.h](../../../../unreal/Unmatched/Source/Unmatched/S09/S09CombatEffectLog.h), [S09CombatEffectLog.cpp](../../../../unreal/Unmatched/Source/Unmatched/S09/S09CombatEffectLog.cpp), [S09CombatStage.h](../../../../unreal/Unmatched/Source/Unmatched/S09/S09CombatStage.h), [S09CombatStage.cpp](../../../../unreal/Unmatched/Source/Unmatched/S09/S09CombatStage.cpp), [S08FlowGameModeAudio.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeAudio.cpp): подключён **`CRD-VALUE-CHANGE`** на строках боевых эффектов, меняющих значение карты (`SET_VALUE`, `MODIFY_VALUE`, `MODIFY_ATTACK`, `MODIFY_DEFENSE`, `VALUE_PER_COUNT`, `DISCARD_FOR_VALUE`, `SET_OPPONENT_CARD_VALUE`, `FIX_TURN_CARD_VALUE`), и **`CRD-SHUFFLE`** на подготовке партии и при возврате/перемешивании карт в колоду.
- [UmScreenRoom.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/UI/UmScreenRoom.cpp), [S08FlowGameModeUmScreens.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeUmScreens.cpp), [S08FlowGameModeUmHud.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeUmHud.cpp): подключены **`UI-BTN-BACK`** (возврат к выбору героя, отказ от возобновления на Boot, шаг назад в окне выбора) и **`UI-TOAST`** (новые информационные и предупреждающие тосты `UUmToastStack`, без дублирования на тостах отказа).
- [03-sound-registry.csv](../../audio/03-sound-registry.csv): все 13 оставшихся записей `in-bank` переведены в `in-game` (`in-game: 997`, `done-source: 3` MIDI-мотива без отдельного проигрывания, `template: 3`, `none-by-design: 3`).

## 2. RU-локализация статусов героев и окон выбора + проверка `soho.scene.layout.json`

- [UmText.h](../../../../unreal/Unmatched/Source/Unmatched/S08/UI/UmText.h), [UmText.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/UI/UmText.cpp), [S08FlowGameMode.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08FlowGameMode.cpp): добавлена `UmText::HeroStatusText` для всех ресурсных и стоечных меток на ховер-плашке (`Ярость`, `Дублоны`, `Катушки`, `Корзина`, `Гипнолучевой бластер`, `Ультрабиотический тоник`, `Большая`/`Маленькая`, `Порхай`/`Жаль`, `Строка`, `Котёл`, `Гламур`).
- [UmHudPending.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/UI/UmHudPending.cpp): локализованы заголовки и опции окон выбора (`Джекил и Хайд` — `Доктор Джекил` / `Мистер Хайд`, `Локи · Возврат трюка`, `Чёрная Борода`, `Ящик Пандоры`, `Вещие сёстры`, `Йенненга`, `Никола Тесла`).
- `soho.scene.layout.json`: проверено по [S08ArtBoardProfiles.json](../../../../unreal/Unmatched/Config/ArtBoards/S08ArtBoardProfiles.json) — `soho-authored` работает в режиме `paste` (как `marmoreal-original`), а не `lit3d`, поэтому `.scene.layout.json` для Сохо не требуется.

## 3. Проверки

- UE5 Automation (`Unmatched.S08.+Unmatched.S09.+Unmatched.S10.`): **575/575 PASSED** (`EXIT CODE: 0`).
- `art-hub:snapshot`: **0 предупреждений**, `in-game: 997`, `in-bank: 0`, `missingInUe: 0`.
- `admin` Vitest: **9/9 файлов, 172/172 PASSED**.
- Упакованный Win64-клиент (`package-client.ps1`, `UAT_EXIT=0`, `AUDIT_PASS=1`): в живом `VS_AI` на `Soho` (`Unmatched.exe`) подтверждены `SFX bank=CRD-SHUFFLE sound=SW_CRD_SHUFFLE_01`, `SFX bank=UI-TOAST sound=SW_UI_TOAST_01` и русское окно выбора `Джекил и Хайд` ([packaged-soho-jekyll-ru-modal.png](packaged-soho-jekyll-ru-modal.png)).

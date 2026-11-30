# Полировка экрана выбора героев, RU-локализация 36/36, 575/575 UE5-тестов и смоук упакованного Win64-клиента (2026-12-01)

## 1. Полировка экрана выбора героев и полная RU-локализация

- [S08FighterNames.json](../../../unreal/Unmatched/Config/Cards/S08FighterNames.json): добавлены русские имена, помощники и описания способностей для всех недостающих 8 героев (`Чёрная Борода`, `Чупакабра`, `Локи`, `Пандора`, `Энни Кристмас`, `Доктор Джилл Трент`, `Никола Тесла`, `Золотая Летучая Мышь`) и RU-описания способностей для `Брюса Ли`, `Шерлока Холмса` и `Синдбада` (**36/36** играбельных героев локализованы).
- [UmScreenRoomSelect.cpp](../../../unreal/Unmatched/Source/Unmatched/S08/UI/UmScreenRoomSelect.cpp) и [UmSelectTile.cpp](../../../unreal/Unmatched/Source/Unmatched/S08/UI/UmSelectTile.cpp): сетка 36 героев + «Случайный» перестроена в **4 ряда × 10 колонок** (`1.06` соотношение сторон, компактные поля/бэйджи, увеличенная двухстрочная полоса подписи, защита от обрезки слева при переполнении и аккуратный отступ медали `VS`).

## 2. Исправление 3 UE5-тестов (`575/575`) и предупреждения Арт-хаба (`0`)

- [S08BoardArtTests.cpp](../../../unreal/Unmatched/Source/Unmatched/S08/S08BoardArtTests.cpp): `MapAssets` проверяет обязательные `BC` / `GameMask` / `MI` + 3D `FieldMesh` / `MarkerTexture` на всех 5 аренах и опциональные не-cooked `/Game/EnvMaps/Data/*` (`SDF`/`SpaceID`) там, где они импортированы.
- [S08DioramaT2Tests.cpp](../../../unreal/Unmatched/Source/Unmatched/S08/S08DioramaT2Tests.cpp): `T2Shipped` проверяет все 5 игровых карт и валидирует расширенный поддон `Soho` (`880×560`, набережная Темзы) по собственным границам поддона и апрона.
- [S08HeroLightTests.cpp](../../../unreal/Unmatched/Source/Unmatched/S08/S08HeroLightTests.cpp): `HeroLight.Shipped` учитывает калибровку бликов `soho-night` из коммита `f5240e687`.
- [art-hub-readback.json](../../art-pipeline/animation-refs/tabletop-metal/wolf-jabberwock-h2/creature-release-preflight/art-hub-readback.json): массив обёрнут в JSON-объект `{"schema": "unmatched.art-hub-readback/1", "entries": [...]}`.
- **Результаты:** UE5 `Unmatched.S08.+S09.+S10.` — **575/575 PASSED** (`EXIT CODE: 0`); `art-hub:snapshot` — **0 предупреждений**; `admin` Vitest — **172/172 PASSED**.

## 3. Живой смоук-прогон упакованного `Unmatched.exe` (без редактора)

Аудит пакета (`audit_packaged_win64.py`): `AUDIT_PASS=1` (`937/937` карт/портретов, `40/40` аудио арен, `63/63` TabletopMetal-фигуры в `.utoc`, `9/9` NonUFS `Movies/Showcases/*.mp4`).

| Прогон (`Unmatched.exe`) | Результат | Скриншот |
|---|---|---|
| Лобби (5 арен) + Выбор героев (`Sinbad.mp4` + `SherlockHolmes.mp4`) | Оба видео декодируются в `720×1080` (`videoReady=1`), 36/36 тайлов на русском без обрезки | [packaged-room-select-36-ru.png](packaged-room-select-36-ru.png) |
| `VS_AI`: `Jekyll & Hyde` на `Soho` | Полный матч до финала (`23` PNG), смена формы `DR. JEKYLL / MR. HYDE`, `MUS-MAP-SOHO` + `AMB map=SOHO` | [packaged-vsai-soho-jekyll.png](packaged-vsai-soho-jekyll.png) |
| `VS_AI`: `Alice` на `Baskerville Manor` | Полный матч до финала (`23` PNG), выбор `Looking Glass` + `Бармаглот`, `MUS-MAP-BASKERVILLEMANOR` + `AMB` | [packaged-vsai-baskerville-alice.png](packaged-vsai-baskerville-alice.png) |
| `VS_AI`: `The Wayward Sisters` на `Sherwood Forest` | Полный матч до финала (`28` PNG), все 3 сестры (`5/5` фигур), `MUS-MAP-SHERWOODFOREST` + `AMB` | [packaged-vsai-sherwood-sisters.png](packaged-vsai-sherwood-sisters.png) |

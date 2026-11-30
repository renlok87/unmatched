# Полировка игровых анимаций по видеореференсам (2026-11-30)

На основе единогласных ориентиров направления и тайминга из [non-audio-triage.json](../flow-continuation/non-audio-triage.json) отполирован **31 игровой клип по 16 фигурам TabletopMetal** (Blender 5.2 → UE 5.9, `replace_mesh=False` — скелеты, меши и материалы не изменялись).

## Что улучшено

- **Перекрывающееся вторичное движение (follow-through & drag):**
  - `Idle` (`6` клипов: `Dracula`, `DrJekyll`, `MrHyde`, `SherlockHolmes`, `ThePorter`, `Sinbad`) — плавная дыхательная фаза с задержкой головы и предплечий на 2–3 кадра, `2.3333 с` (`57` ключей), точный возврат в нейтраль.
  - `LungeAttack` (`8` клипов: `Yennenga`, `MrHyde`, `SherlockHolmes`, `ThePorter`, `LittleRed`, `LittleJohn`, `Wiglaf`, `Sinbad`) — асимметричный замах, пик строго на контактном кадре `7/24` (`S08ContactAnimNotify = 0.29167 с`), 1-кадровый досыл оружия/предплечья на кадре 8 и сглаженный возврат к кадру 14 (`0.5833 с`, `15` ключей).
  - `HitReact` (`7` клипов: `SunWukong`, `SunWukongClone`, `SherlockHolmes`, `ThePorter`, `Patroclus`, `BloodyMary`, `Sinbad`) — резкий импульс корпуса/плеч на кадре 2, 1-кадровый откат головы (head-lag) на кадре 3 и ступенчатое восстановление (`0.4167 с`, `11` ключей).
  - `DeathSettle` (`10` клипов: `SunWukong`, `SunWukongClone`, `Yennenga`, `InvisibleMan`, `SherlockHolmes`, `ThePorter`, `Patroclus`, `Huntsman`, `BloodyMary`, `Sinbad`) — краткая остановка на кадре 3, опережающий наклон головы на кадре 8 (подтверждённый всеми слепыми ревью), оседание груди/плеч к кадру 13 и устойчивая финальная поза к кадрам 19–21 (`0.8750 с`, `22` ключа).

## Замеры и верификация

- **Скрипты:** [polish_video_ref_clips.py](../../../../tools/art/tabletop_metal/polish_video_ref_clips.py) и [import_video_ref_polish_ue.py](../../../../tools/art/tabletop_metal/import_video_ref_polish_ue.py).
- **Blender 5.2 (полукадровая проверка `samples_per_frame=2`):**
  - `31/31` клипов: `supportDriftUU = 0.0000 UU`, `maxBoardRadiusUU <= 33.600 UU`, `edgeRatioP99 <= 1.321` (порог `1.38`), `maxDisplacementUU = 0.80…13.40 UU`.
  - Подробные замеры: [polish-manifest.json](polish-manifest.json).
- **UE 5.9 импорт и автотесты:**
  - `31/31` `AM_*.uasset` импортированы поверх штатных скелетов с проверкой bind-позы, неподвижности корня (`<= 0.001 UU`), возврата в нейтраль и `S08ContactAnimNotify` на `0.29167 с`. Отчёт: [ue-polish-readback.json](ue-polish-readback.json).
  - Автотесты UE (`Unmatched.S08.HeroesV2+Unmatched.S08.Audio+Unmatched.S09+Unmatched.S10`): **`141 passed, 0 failed`**.

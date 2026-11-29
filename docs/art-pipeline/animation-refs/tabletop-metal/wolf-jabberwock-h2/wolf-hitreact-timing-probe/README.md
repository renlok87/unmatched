# Техническая проба HitReact Волка

Из Flow A, кадры 16–28, взяты сжатие плеч и короткое опускание закрытой пасти. Плечи достигают акцента на кадре 4, морда на кадре 5. Нейтраль удерживается с кадра 9 по 10. В клипе 11 ключей при 24 кадрах/с. Полные ролики Flow требуют пересъёмки. [Протокол и хэши](run.json).

После повторного импорта FBX и после открытия пакета Unreal проверена 41 поза с шагом в четверть кадра. При ×1,426 радиусы тела и подставки составили 33,599763 и 29,946000 UU при лимите 33,60. Максимальный сдвиг вершины подошвы — 0,002886 UU. Минимум высоты относительно площадки — −0,002810925 UU при допустимом заглублении до −0,003 UU. В финальном удержании сдвиг поверхности равен нулю. [Проверка Blender](wolf-hitreact-offline.json) · [Повторное открытие Unreal](unreal-readback.json) · [Проверка кожи](unreal-skinned-readback.json).

Оба процесса Unreal вернули код 1 из-за двух сообщений о переменных `fx.GPUSimulationTextureSizeX` и `fx.GPUSimulationTextureSizeY`. Командлет Python в обоих случаях завершился с результатом 0. Точный текст и хэши журналов сохранены. Проверка этой анимации на досках и в матче ещё впереди. [Диагностика командлетов](commandlet-status.json).

## Воспроизведение

Проверьте архив командой `python scripts/verify_archive.py --repo <полный-checkout>`. Скопируйте содержимое `scripts` в отдельную папку с именем `creature-wolf-hitreact-h2`. Задайте `WOLF_HITREACT_REPO` равным полному checkout. Запустите `author_wolf_hitreact.py` в фоновом Blender 5.2 c `--python-exit-code 10`. Включённые вспомогательные модули сохраняют исходные вычисления и получают входы из проверенных путей. [Входы и хэши инструментов](replay-inputs.json).

Для независимого повтора исходных замеров перенесите неизменённый архивный FBX и `wolf-hitreact-offline.json` в `<scratch>/ue`. Три канонических исходных пакета скопируйте из `canonicalUERoot` по путям и хэшам в `canonicalUELocalPackages` в `<scratch>/ue/Content`. В двух отдельных процессах UnrealEditor-Cmd 5.9 запустите `<scratch>/ue/CreatureMotionPreview.uproject` с `-run=pythonscript`, `-script=<scratch>/ue/wolf_hitreact_probe_ue.py`, `-NullRHI -NoSharedDDC -NoCompile -NoLiveCoding`. Для первого процесса задайте `CREATURE_WOLF_HIT_PASS=import`, для второго `CREATURE_WOLF_HIT_PASS=readback`. Используйте отдельный кеш в scratch. Затем в фоновом Blender запустите `<scratch>/ue/audit_wolf_hitreact_ue_skin.py`. Хэши экспортированного диагностического FBX сохранены в двух протоколах.

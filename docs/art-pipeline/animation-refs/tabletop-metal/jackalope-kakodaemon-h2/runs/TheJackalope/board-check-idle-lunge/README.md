# Джекалоп на Marmoreal и Sarpedon

Два прогона в частной копии Unreal 5.9 проверили Idle и LungeAttack одним запуском на каждой доске. Отсняты K1 и K2 для кадров Idle 0, 10, 18, 36, 60 и LungeAttack 0, 3, 7, 11, 14. Все 40 PNG при 1920 × 1080 сверены по BGRA-хэшу из журнала. Игровой масштаб ×1,60.

- Marmoreal · [Idle](marmoreal-jackalope-idle.jpg) · [LungeAttack](marmoreal-jackalope-lungeattack.jpg) · [журнал](traces/marmoreal.txt)
- Sarpedon · [Idle](sarpedon-jackalope-idle.jpg) · [LungeAttack](sarpedon-jackalope-lungeattack.jpg) · [журнал](traces/sarpedon.txt)

[Отчёт](board-verification.json) содержит SHA полных исходных журналов, каждого PNG и его декодированных пикселей. [Контрольные суммы архива](archive-sha256.json) сохраняют SHA исходных и архивных файлов. Текст архива сохранён в UTF‑8 с LF.

Проверка [пакетов под игровыми именами](unreal-readback.json) повторно сравнила 241 позу Idle и 57 поз LungeAttack с архивами по мировым и локальным трансформациям 18 костей. Пакеты из `runtime-packages/` предназначены для частной копии Unreal с тем же ригом и мешем Джекалопа. После съёмки восстановлены исходные пакеты и реестр, временные процессы закрыты. [Восстановление](board-swap-receipt.json) · [Процессы](process-cleanup.json).

Строгий порог радиуса сборки пока открыт. Измеренный радиус штатной подставки **33,60000045884473 UU** при лимите **33,6 UU**.

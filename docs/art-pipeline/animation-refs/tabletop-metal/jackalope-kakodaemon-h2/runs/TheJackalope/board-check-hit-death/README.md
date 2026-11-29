# Джекалоп на Marmoreal и Sarpedon

Два прогона в частной копии Unreal 5.9 проверили HitReact и DeathSettle одним запуском на каждой доске. Отсняты K1 и K2 для кадров HitReact 0, 2, 4, 7, 10 и DeathSettle 0, 4, 10, 16, 21. Все 40 PNG при 1920 × 1080 сверены по BGRA-хэшу движка. Сохранён масштаб ×1,60.

- Marmoreal · [HitReact](marmoreal-jackalope-hitreact.jpg) · [DeathSettle](marmoreal-jackalope-deathsettle.jpg) · [журнал](traces/marmoreal.txt)
- Sarpedon · [HitReact](sarpedon-jackalope-hitreact.jpg) · [DeathSettle](sarpedon-jackalope-deathsettle.jpg) · [журнал](traces/sarpedon.txt)

HitReact возвращается в нейтраль к кадру 7. DeathSettle удерживает финальную позу с кадра 16. Движок зарегистрировал нулевое смещение корня во всех контрольных кадрах. Загружены все четыре клипа, включая ранее проверенные Idle и LungeAttack.

[Отчёт](board-verification.json) содержит SHA полных исходных журналов, каждого PNG и его декодированных пикселей. [Контрольные суммы](archive-sha256.json) включают хэши оригиналов и архива. [Локальный валидатор](validate_archive.py) проверяет архив без обращения к рабочей копии Unreal. Текст сохранён в UTF‑8 с LF.

[Повторная проверка Unreal](unreal-readback.json) подтвердила совпадение 41 позы HitReact и 85 поз DeathSettle с исходными пробами по мировым и локальным трансформациям 18 костей. Пакеты из runtime-packages предназначены для частной копии Unreal с тем же мешем и ригом. После съёмки исходные пакеты и реестр восстановлены, процессы прогона закрыты. [Восстановление](board-swap-receipt.json) · [Процессы](process-cleanup.json).

Строгий порог радиуса сборки остаётся открытым. Измеренный радиус штатной подставки **33,60000045884473 UU** при лимите **33,6 UU**.

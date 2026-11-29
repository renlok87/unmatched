# Какодемон на Marmoreal и Sarpedon

Частная копия Unreal 5.9 загрузила четыре клипа Какодемона за один прогон на каждой доске. Отснято по пять кадров на клип в ракурсах K1 и K2 при 1920 × 1080. Все 80 PNG сверены по BGRA-хэшу движка. Масштаб фигуры 1,5652. Корень сохранил положение во всех контрольных кадрах.

- Marmoreal · [Idle](marmoreal-kakodaemon-idle.jpg) · [LungeAttack](marmoreal-kakodaemon-lungeattack.jpg) · [HitReact](marmoreal-kakodaemon-hitreact.jpg) · [DeathSettle](marmoreal-kakodaemon-deathsettle.jpg) · [журнал](traces/marmoreal.txt)
- Sarpedon · [Idle](sarpedon-kakodaemon-idle.jpg) · [LungeAttack](sarpedon-kakodaemon-lungeattack.jpg) · [HitReact](sarpedon-kakodaemon-hitreact.jpg) · [DeathSettle](sarpedon-kakodaemon-deathsettle.jpg) · [журнал](traces/sarpedon.txt)

[Отчёт](board-verification.json) хранит SHA исходных полных журналов, каждого PNG и его декодированных пикселей. [Контрольные суммы](archive-sha256.json) включают хэши оригиналов и архива. [Валидатор](validate_archive.py) проверяет локальные артефакты. Текст сохранён в UTF‑8 с LF.

[Проверка Unreal](preflight-verified.json) подтвердила 432 позы четырёх проб после сохранения под игровыми именами. Пакеты из runtime-packages предназначены для частной копии Unreal с каноническим мешем и ригом Какодемона. Исходные пакеты и реестр восстановлены по SHA, процессы прогона закрыты. [Восстановление](board-swap-receipt.json) · [Процессы](process-cleanup.json).

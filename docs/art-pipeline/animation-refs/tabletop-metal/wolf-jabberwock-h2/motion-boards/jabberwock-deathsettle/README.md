# Бармаглот · DeathSettle на двух досках

Частная копия Unreal 5.9 загрузила канонический меш и скелет, а также все четыре клипа. На Marmoreal и Sarpedon сняты K1 и K2 для кадров 0, 4, 10, 16, 21 при 1920 × 1080. 20 исходных PNG сверены по BGRA-хэшу движка. Корень сохраняет положение во всех отсчётах Bench. Финальная поза удерживается с кадра 16 по 21.

- [Marmoreal](marmoreal-jabberwock-deathsettle.jpg) · [журнал](traces/marmoreal.txt)
- [Sarpedon](sarpedon-jabberwock-deathsettle.jpg) · [журнал](traces/sarpedon.txt)

[Отчёт](board-verification.json) содержит SHA исходных журналов, каждого PNG и его декодированных пикселей. [Хэши архива](archive-sha256.json) и [валидатор](validate_archive.py) сверяют переносимый комплект.

Сохранены [пакет](runtime-package/AM_TheJabberwock_DeathSettle.uasset), [повторное открытие](unreal-readback.json) и [проверка деформации](unreal-skinned-readback.json). На частной копии исходные пакеты и реестр восстановлены по SHA, процессы прогона закрыты. [Восстановление](board-swap-receipt.json) · [Процессы](process-cleanup.json).

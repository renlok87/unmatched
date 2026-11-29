# Пять основных миниатюр в Win64 Development

Джекалоп, Бармаглот, Волк, Какодемон и парная фигура Розенкранца и Гильденстерна проверены из одного пакета, собранного в worktree из `f1bac76f3`. Пакет использовал проверенный игровой бинарник. Извлечённый из пакета игровой реестр побайтно совпал с исходным. По манифесту и индексу IoStore подтверждены 57 ресурсов пяти фигур, включая меши, подставки, оба набора материалов, скелеты и четыре клипа каждой фигуры. [Сверка пакета](package-proof.json).

| Доска | Групповые кадры K1 | Крупные планы K2 |
| --- | --- | --- |
| Marmoreal | [Idle](marmoreal/bench-K1-Idle-f00-1920x1080.png) · [LungeAttack](marmoreal/bench-K1-LungeAttack-f07-1920x1080.png) · [HitReact](marmoreal/bench-K1-HitReact-f04-1920x1080.png) · [DeathSettle](marmoreal/bench-K1-DeathSettle-f16-1920x1080.png) | [Джекалоп](marmoreal/K2-TheJackalope.png) · [Бармаглот](marmoreal/K2-TheJabberwock.png) · [Волк](marmoreal/K2-Wolf.png) · [Какодемон](marmoreal/K2-Kakodaemon.png) · [Парная фигура](marmoreal/K2-Rosencrantz.png) |
| Sarpedon | [Idle](sarpedon/bench-K1-Idle-f00-1920x1080.png) · [LungeAttack](sarpedon/bench-K1-LungeAttack-f07-1920x1080.png) · [HitReact](sarpedon/bench-K1-HitReact-f04-1920x1080.png) · [DeathSettle](sarpedon/bench-K1-DeathSettle-f16-1920x1080.png) | [Джекалоп](sarpedon/K2-TheJackalope.png) · [Бармаглот](sarpedon/K2-TheJabberwock.png) · [Волк](sarpedon/K2-Wolf.png) · [Какодемон](sarpedon/K2-Kakodaemon.png) · [Парная фигура](sarpedon/K2-Rosencrantz.png) |

В групповых кадрах видны все пять фигур, рисунок клеток и подставки. В K2 различаются металлические силуэты и золотой либо синий командный ободок. Стороны фигур поменяли между досками, чтобы проверить оба материала. Журнал связал каждый K2 с выбранной фигурой и SHA‑256 декодированного кадра. В групповых позах у всех пяти фигур подтверждены исходный кадр клипа и нулевое смещение корня. Фикстуры содержат по одному экземпляру каждой фигуры и Бигфута для камеры. [Протокол досок](board-proof.json) · [Расстановка](fixtures/figures.json).

На каждую доску пришлись один свежий запуск Bench и один запуск ArtView при 1920×1080, High и 30 FPS. В ArtView сняты также общие планы [Marmoreal](marmoreal/K1.png) и [Sarpedon](sarpedon/K1.png). В Marmoreal сценарий съёмки восстановил управление уже запущенным клиентом после ошибки создания каталога. Повторных запусков клиента не потребовалось.

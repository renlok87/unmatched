# Сёстры Дракулы в тестовом Win64

На Marmoreal и Sarpedon все три `The Sisters 1–3` загрузили `SisterWife` при масштабе 1,60. Журнал подтвердил три номера на подставках и материалы P1. Цифровой медальон занимает место внутри радиуса подставки 26,0 UU. Дракула и Invisible Man также загрузили свои серебряные меши. На тех же фикстурах исходный клиент находил две модели из пяти, тестовый находит пять. [Журнал всех фигур, номера и контрольные суммы](readback.json).

Игровой Win64-таргет собран в отдельном worktree из `09b07bc0d` со снимком двух правок из рабочей копии параллельной сессии. Для двух проверок использована локальная копия ресурсов пакета `ad2c41cd5`. SHA-256 каждого из пяти файлов `.pak` и IoStore совпали с исходным пакетом. Пройдены два запуска `-Bench` с проверкой игровых владельцев. На каждой доске сняты K1 и K2 с фокусом на второй сестре. Последующая штатная сборка с исправлением проверена и установлена в основной копии. [Отчёт установленной сборки](../../win64-current/README.md).

| Доска | До правки | После правки | Фикстура |
| --- | --- | --- | --- |
| Marmoreal | [K1](../marmoreal-dracula-packaged-K1.jpg) · [K2](../marmoreal-dracula-packaged-K2.jpg) | [K1](marmoreal-K1.jpg) · [K2](marmoreal-K2.jpg) | [JSON](../S08BenchMarmoreal-TabletopDraculaNumberedSisters.json) |
| Sarpedon | [K1](../sarpedon-dracula-packaged-K1.jpg) · [K2](../sarpedon-dracula-packaged-K2.jpg) | [K1](sarpedon-K1.jpg) · [K2](sarpedon-K2.jpg) | [JSON](../S08BenchSarpedon-TabletopDraculaNumberedSisters.json) |

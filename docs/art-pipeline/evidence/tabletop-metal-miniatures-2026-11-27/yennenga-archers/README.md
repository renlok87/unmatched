# Лучники Йенненги на досках

Два помощника `Archers` используют одну модель `YennengaArcher` с нейтральным Idle и синим командным ободком в этой расстановке. Подставку увеличили в 1,6 раза до 66,56 UU. Диаметр клетки на обеих досках равен 84 UU, поэтому подставка занимает 79,24% клетки. [Размеры](scale-proof.json) · [Повторное чтение модели в Unreal](ue-cast-verify.json)

| Доска | Лучник 1 | Лучник 2 | Кадры |
| --- | --- | --- | --- |
| Marmoreal | M19 | M10 | [K1](marmoreal/K1.png) · [K2, лучник 1](marmoreal/K2-YennengaArcher-1.png) · [K2, лучник 2](marmoreal/K2-YennengaArcher-2.png) |
| Sarpedon | S25 | S36 | [K1](sarpedon/K1.png) · [K2, лучник 1](sarpedon/K2-YennengaArcher-1.png) · [K2, лучник 2](sarpedon/K2-YennengaArcher-2.png) |

Оба лучника различимы по отдельным подставкам, клетки и командный цвет читаются. Дуга лука в этих ракурсах видна сбоку и частично сливается с предплечьем. На каждой доске все кадры сняты за один успешный запуск ArtView. Первый запуск Marmoreal повторили после исправления дубликата аудиоключа. Все 17 тестов `Unmatched.S08.HeroesV2` прошли. [Журнал запусков и тестов](checks.json)

Проверка Win64 Development прошла в свежем игровом процессе для каждой доски. На каждом K1 и K2 подтверждены High, 1920 × 1080, DX12/SM6 и масштаб 1,6000 у обоих экземпляров. Art Hub открывает привязку `Archers` и её K2-превью в рабочей копии. [Marmoreal, Win64](packaged/marmoreal/K2-YennengaArcher-1.png) · [Sarpedon, Win64](packaged/sarpedon/K2-YennengaArcher-1.png) · [Проверка пакета и Art Hub](checks.json)

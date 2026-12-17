# Источники музыки и звуков

Все файлы скачаны 17.12.2026. У всех лицензия CC0 1.0
(https://creativecommons.org/publicdomain/zero/1.0/): использовать можно свободно,
указывать автора не обязательно.

## Музыка (папка Music)

| Файл | Для чего | Название и автор | Источник |
|---|---|---|---|
| SafeSpace.ogg | Главное меню | Safe Space, Tsorthan Grove | https://opengameart.org/content/safe-space-0 |
| Tension.ogg | Исследование | Tension, Tsorthan Grove | https://opengameart.org/content/tension-0 |
| BleakTerminal.mp3 | Бой | Bleak Terminal, Ruskerdax | https://opengameart.org/content/bleak-terminal |
| RealmOfTorment.ogg | Босс | Realm of Torment, vitalezzz | https://opengameart.org/content/realm-of-torment |

Safe Space, Tension и Realm of Torment скачаны в формате FLAC и переведены в OGG.
У Safe Space и Tension взяты версии для зацикливания.

## Звуки (папка Sounds)

| Папка | Набор и автор | Файлов | Источник |
|---|---|---|---|
| Interface | Interface Sounds, Kenney | 100 | https://opengameart.org/content/interface-sounds |
| SciFi | Sci-Fi Sounds, Kenney | 73 | https://opengameart.org/content/sci-fi-sounds |
| Impacts | Impact Sounds, Kenney | 130 | https://kenney.nl/assets/impact-sounds |
| Loops | 30 CC0 SFX loops, rubberduck | 30 | https://opengameart.org/content/30-cc0-sfx-loops |
| Creatures | 80 CC0 creature SFX, rubberduck | 80 | https://opengameart.org/content/80-cc0-creature-sfx |

`Sounds/DoorAlarm.ogg` сделан из `Loops/alarm_03.ogg`: сигнал повторён дважды
и плавно затихает в конце.

## Какие звуки используются в игре

Все звуки назначены в префабе `Assets/Prefabs/Audio/AudioManager.prefab`.

| Событие | Файлы |
|---|---|
| Нажатие кнопки | Interface/select_002 |
| Подбор ресурса | Interface/select_005 |
| Подбор ключ-карты | Interface/confirmation_002 |
| Ремонт корпуса | Interface/maximize_004 |
| Шаги робота | Impacts/footstep_concrete_000–004 |
| Удар по врагу | Impacts/impactPunch_heavy_000–004 |
| Урон роботу | Impacts/impactMetal_medium_000–004 |
| Враг заметил игрока | Creatures/monster_06, roar_02, troll_02 |
| Атака врага | Creatures/grunt_01–03 |
| Смерть врага | Creatures/monster_04, monster_07 |
| Дверь открывается и закрывается | SciFi/doorOpen_000–002, doorClose_000–002 |
| Дверь заперта, отперта | Interface/error_006, confirmation_003 |
| Тревога в начале боя | DoorAlarm |
| Поражение | Impacts/impactBell_heavy_001 |
| Конец пролога | Interface/confirmation_004 |
| Гул станции | Loops/ambient_01 |
| Гул терминалов (пространственный) | Loops/machine_06 |

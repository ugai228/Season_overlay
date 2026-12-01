# 🌨️ Season Overlay

[English](#english) · [Русский](#русский)

<!-- Add a screenshot or GIF here / Добавь сюда скриншот или гифку: ![demo](docs/demo.gif) -->

---

## English

A transparent, click-through overlay for the Windows desktop. Snow piles up on the taskbar and on window edges, spring brings sleet that melts, summer has butterflies and fireflies, autumn has falling leaves, and New Year hangs blinking garlands on your windows.

> This is an idea / demo rather than a finished product. Issues, ideas and pull requests are welcome.

### Seasons

| Season | What happens |
|---|---|
| ❄️ Winter | Snow falls and settles into drifts on the taskbar and on the top edges of windows. Drifts move with the window; parts covered by other windows stay clean |
| 🌧️ Spring | Rain mixed with sleet. Snow melts and drips, raindrops splash on window edges |
| 🦋 Summer | Butterflies fly around and land on windows, fireflies, dandelion fluff. The screen is not tinted |
| 🍂 Autumn | Leaves of two shapes and many colors, wind gusts, bouncing acorns. Leaves rest on windows and get blown off after a few seconds |
| 🎄 New Year | Blinking garlands hang on the top edge of every window and the taskbar, light snow falls (picked automatically from Dec 20 to Jan 10 in auto mode) |

### Features

- Switch the season in the settings window or from the tray menu, or let it follow the date
- Rotate seasons automatically every 1 / 5 / 15 / 30 minutes (nice for demos)
- Effects react to the mouse cursor: snow, fluff and fireflies move out of the way
- Amount of effects, wind strength, frame rate (20-60 fps)
- Settle on windows and the taskbar (can be turned off)
- Multi-monitor support
- Hides itself in games and fullscreen video
- Interface language: Russian / English (follows the Windows language on first launch)
- Closing the window minimizes the app to the tray; effects keep running
- Start with Windows (straight to the tray)
- Settings are stored in `%APPDATA%\SeasonOverlay\settings.json`

### Install and run

No installation required, just run the exe

### How it works

- A frameless, transparent, always-on-top PySide6 window with the "transparent for input" flag, so mouse clicks pass through
- Window positions come from `EnumWindows` and DWM frame bounds, so invisible window shadows are ignored and hidden or minimized windows are skipped
- Every top edge has a height map for the snow drift: a flake that reaches it adds height and the drift spreads sideways a little
- A separate 10 ms timer follows dragged windows so drifts, garlands and resting leaves move with them
- Particles are simulated in plain Python, so on 4K or with many particles lower the frame rate or use only the primary monitor

### Known limitations

- Windows only
- Occlusion by other windows is computed from rectangles, not exact window shapes
- On weak PCs with several 4K monitors the CPU load can be noticeable

### Ideas

- Rainy season with puddles on the taskbar
- Custom seasons from a config file
- Sounds (wind, rain) with their own volume
- Hotkey to toggle the effects

---

## Русский

Прозрачный слой поверх рабочего стола, через который проходят клики мыши. Снег ложится на панель задач и на окна, весной идёт дождь со снегом, летом летают бабочки и светлячки, осенью падают листья, а на Новый год на окнах загораются гирлянды.

> Это идея и демо, а не готовый продукт. Идеи, issues и pull request-ы приветствуются.

### Сезоны

| Сезон | Что происходит |
|---|---|
| ❄️ Зима | Падает снег, оседает сугробами на панели задач и на верхних краях окон. Сугроб двигается вместе с окном, а там, где окно закрыто другим, снег не рисуется |
| 🌧️ Весна | Дождь вперемешку с мокрым снегом. Снег тает и капает, дождь брызгает о края окон |
| 🦋 Лето | Бабочки летают и садятся на окна, светлячки, пух одуванчиков. Экран не затемняется |
| 🍂 Осень | Листья двух форм и разных цветов, порывы ветра, прыгающие желуди. Листья ложатся на окна и через несколько секунд слетают |
| 🎄 Новый год | На верхнем краю каждого окна и панели задач висят мигающие гирлянды, идёт лёгкий снег (в автоматическом режиме включается с 20 декабря по 10 января) |

### Возможности

- Переключение сезона в окне настроек или в меню трея, режим «сезон по дате»
- Автосмена сезонов каждые 1 / 5 / 15 / 30 минут (удобно для демонстрации)
- Эффекты реагируют на курсор мыши: снег, пух и светлячки расступаются
- Количество эффектов, сила ветра, частота кадров (20–60)
- Оседание на окнах и панели задач (можно выключить)
- Несколько мониторов
- Автоматическое скрытие в играх и полноэкранном видео
- Язык интерфейса: русский / английский (при первом запуске берётся язык Windows)
- При закрытии окна программа сворачивается в трей и продолжает работать
- Автозапуск с Windows (сразу в трей)
- Настройки хранятся в `%APPDATA%\SeasonOverlay\settings.json`

### Установка и запуск

Установка не требуется просто запускаем exe

### Как это устроено

- Окно на PySide6 без рамки, прозрачное, всегда сверху, с флагом «пропускать ввод»
- Положение окон берётся через `EnumWindows` и границы окон от DWM, поэтому тени окон не учитываются, а скрытые и свёрнутые окна пропускаются
- Для каждой верхней кромки хранится карта высоты сугроба: снежинка, долетев до неё, добавляет высоту, и сугроб немного растекается в стороны
- Отдельный таймер на 10 мс следит за перетаскиваемыми окнами, поэтому сугробы, гирлянды и лежащие листья двигаются вместе с ними
- Частицы считаются на чистом Python, поэтому на 4K и при большом количестве лучше снизить частоту кадров или показывать только на основном мониторе

### Известные ограничения

- Только Windows
- Окно, закрытое другими окнами, определяется по прямоугольникам, а не по точной форме
- На слабых компьютерах с несколькими 4K-мониторами может быть заметная нагрузка на процессор

### Идеи на будущее

- Сезон дождей с лужами на панели задач
- Свои сезоны через файл настроек
- Звуки (ветер, дождь) с отдельной громкостью
- Горячая клавиша для включения и выключения эффектов

---

MIT License — see [LICENSE](LICENSE) / см. файл [LICENSE](LICENSE).

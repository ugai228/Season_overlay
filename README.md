# 🌨️ Season Overlay

[English](#english) · [Русский](#русский)

<!-- Add a screenshot or GIF here / Добавь сюда скриншот или гифку: ![demo](docs/demo.gif) -->

---

## English

A transparent overlay for the Windows desktop. Snow piles up on the taskbar and on window edges, spring brings sleet that melts, summer has butterflies and fireflies, autumn has falling leaves, and New Year hangs swinging garlands, trees and snowmen on your windows, with fireworks and Santa in the sky.

> This is an idea / demo rather than a finished product. Issues, ideas and pull requests are welcome.

### Seasons

| Season | What happens |
|---|---|
| ❄️ Winter | Snow falls and settles into drifts on the taskbar and the top edges of windows. Drifts move with the window; parts covered by other windows stay clean |
| 🌧️ Spring | Rain mixed with sleet. Snow melts and drips, raindrops splash on window edges |
| 🦋 Summer | Butterflies fly around and land on windows, fireflies, dandelion fluff. The screen is not tinted |
| 🍂 Autumn | Leaves of two shapes and many colors, wind gusts, bouncing acorns. Leaves rest on windows and get blown off after a few seconds |
| 🎄 New Year | Blinking garlands on every window and the taskbar that **swing when you drag a window**, small trees, snowmen and gifts standing on windows, fireworks, Santa's sleigh flying across the sky, light snow. Picked automatically from Dec 20 to Jan 10 in auto mode |

### Features

- **Click to brush off**: click a snow drift (or drag along it) to sweep the snow away; click resting leaves to blow them off; in New Year mode click a garland bulb for a flash of confetti
- Garland modes: twinkle, chasing lights, steady, rainbow
- Switch the season in the settings window or the tray menu, follow the date, or rotate seasons every 1 / 5 / 15 / 30 minutes (nice for demos)
- Effects move away from the mouse cursor
- Sliders: amount, speed, particle size, wind, opacity, drift height; frame rate 20-60 fps
- Settle on windows and the taskbar (can be turned off), "brush off all snow" button
- Multi-monitor support; hides itself in games and fullscreen video
- Hotkey **Ctrl+Alt+S** pauses / resumes the effects
- Interface language: Russian / English (follows the Windows language on first launch)
- Closing the window minimizes the app to the tray; effects keep running
- Start with Windows (straight to the tray)
- Settings are stored in `%APPDATA%\SeasonOverlay\settings.json`

### Install and run

No installation required, just run the exe

### How it works

- A frameless, transparent, always-on-top PySide6 window with the "transparent for input" flag, so mouse clicks pass through to the apps below
- Because the overlay cannot receive clicks itself, a 10 ms timer polls the mouse button and the cursor position (`GetAsyncKeyState`) to implement click-to-brush
- Window positions come from `EnumWindows` and DWM frame bounds, so invisible window shadows are ignored and hidden or minimized windows are skipped
- The same timer follows dragged windows, so drifts, garlands, decorations and resting leaves move with them; garlands get a spring-damper "swing" from the window's movement
- Every top edge has a height map for the snow drift: a flake that reaches it adds height and the drift spreads sideways a little
- Particles are simulated in plain Python, so on 4K or with many particles lower the frame rate or use only the primary monitor

### Known limitations

- Windows only
- Occlusion by other windows is computed from rectangles, not exact window shapes
- Click-to-brush also lets the click through to the app below (by design)
- On weak PCs with several 4K monitors the CPU load can be noticeable

### Ideas

- Rainy season with puddles on the taskbar
- Custom seasons from a config file
- Sounds (wind, rain, bells) with their own volume
- Countdown to midnight on December 31

---

## Русский

Прозрачный слой поверх рабочего стола Windows. Снег ложится на панель задач и на окна, весной идёт дождь со снегом, летом летают бабочки и светлячки, осенью падают листья, а на Новый год на окнах качаются гирлянды, стоят ёлки и снеговики, в небе взрываются салюты и пролетает Санта.

> Это идея и демо, а не готовый продукт. Идеи, issues и pull request-ы приветствуются.

### Сезоны

| Сезон | Что происходит |
|---|---|
| ❄️ Зима | Падает снег, оседает сугробами на панели задач и на верхних краях окон. Сугроб двигается вместе с окном, а там, где окно закрыто другим, снег не рисуется |
| 🌧️ Весна | Дождь вперемешку с мокрым снегом. Снег тает и капает, дождь брызгает о края окон |
| 🦋 Лето | Бабочки летают и садятся на окна, светлячки, пух одуванчиков. Экран не затемняется |
| 🍂 Осень | Листья двух форм и разных цветов, порывы ветра, прыгающие желуди. Листья ложатся на окна и через несколько секунд слетают |
| 🎄 Новый год | Мигающие гирлянды на каждом окне и панели задач, которые **качаются, когда двигаешь окно**, маленькие ёлки, снеговики и подарки на окнах, салюты, Санта с оленями в небе, лёгкий снег. В автоматическом режиме включается с 20 декабря по 10 января |

### Возможности

- **Смахивание кликом**: клик по сугробу (или проведение по нему с зажатой кнопкой) сметает снег; клик по лежащим листьям сдувает их; в режиме «Новый год» клик по лампочке гирлянды даёт вспышку конфетти
- Режимы гирлянды: мигание, бегущие огни, ровный свет, радуга
- Переключение сезона в окне настроек или в меню трея, режим «сезон по дате», автосмена сезонов каждые 1 / 5 / 15 / 30 минут (удобно для демонстрации)
- Эффекты расступаются перед курсором мыши
- Ползунки: количество, скорость, размер частиц, ветер, непрозрачность, высота сугробов; частота кадров 20–60
- Оседание на окнах и панели задач (можно выключить), кнопка «Смахнуть весь снег»
- Несколько мониторов; автоматическое скрытие в играх и полноэкранном видео
- Горячая клавиша **Ctrl+Alt+S** — пауза / продолжить
- Язык интерфейса: русский / английский (при первом запуске берётся язык Windows)
- При закрытии окна программа сворачивается в трей и продолжает работать
- Автозапуск с Windows (сразу в трей)
- Настройки хранятся в `%APPDATA%\SeasonOverlay\settings.json`

### Установка и запуск

Установка не требуется просто запускаем exe

### Как это устроено

- Окно на PySide6 без рамки, прозрачное, всегда сверху, с флагом «пропускать ввод», поэтому клики проходят к программам под ним
- Само окно клики получить не может, поэтому таймер на 10 мс опрашивает кнопку мыши и положение курсора (`GetAsyncKeyState`), так работает смахивание кликом
- Положение окон берётся через `EnumWindows` и границы окон от DWM, поэтому тени окон не учитываются, а скрытые и свёрнутые окна пропускаются
- Тот же таймер следит за перетаскиваемыми окнами, поэтому сугробы, гирлянды, украшения и лежащие листья двигаются вместе с ними, а гирлянды получают «раскачку» (пружина с затуханием) от движения окна
- Для каждой верхней кромки хранится карта высоты сугроба: снежинка, долетев до неё, добавляет высоту, и сугроб немного растекается в стороны
- Частицы считаются на чистом Python, поэтому на 4K и при большом количестве лучше снизить частоту кадров или показывать только на основном мониторе

### Известные ограничения

- Только Windows
- Окно, закрытое другими окнами, определяется по прямоугольникам, а не по точной форме
- Клик для смахивания снега доходит и до программы под ним (так задумано)
- На слабых компьютерах с несколькими 4K-мониторами может быть заметная нагрузка на процессор

### Идеи на будущее

- Сезон дождей с лужами на панели задач
- Свои сезоны через файл настроек
- Звуки (ветер, дождь, бубенцы) с отдельной громкостью
- Обратный отсчёт до полуночи 31 декабря

---

MIT License — see [LICENSE](LICENSE) / см. файл [LICENSE](LICENSE).


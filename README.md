# 🌨️ Season Overlay

**English** · [Русский](README.ru.md)

A transparent, click-through overlay for the Windows desktop. Snow piles up on the taskbar and on window edges, spring brings sleet that melts, summer has butterflies and fireflies, autumn has falling leaves, and New Year hangs blinking garlands on your windows.

> This is an idea / demo rather than a finished product. Issues, ideas and pull requests are welcome.

<!-- Add a screenshot or GIF here: ![demo](docs/demo.gif) -->

## Seasons

| Season | What happens |
|---|---|
| ❄️ Winter | Snow falls and settles into drifts on the taskbar and on the top edges of windows. Drifts move with the window; parts covered by other windows stay clean |
| 🌧️ Spring | Rain mixed with sleet. Snow melts and drips, raindrops splash on window edges |
| 🦋 Summer | Butterflies fly around and land on windows, fireflies, dandelion fluff. The screen is not tinted |
| 🍂 Autumn | Leaves of two shapes and many colors, wind gusts, bouncing acorns. Leaves rest on windows and get blown off after a few seconds |
| 🎄 New Year | Blinking garlands hang on the top edge of every window and the taskbar, light snow falls (selected automatically from Dec 20 to Jan 10 in auto mode) |

## Features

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

## Install and run
No installation required, just run the exe

## How it works

- A frameless, transparent, always-on-top PySide6 window with the "transparent for input" flag, so mouse clicks pass through
- Window positions come from `EnumWindows` and DWM frame bounds, so invisible window shadows are ignored and hidden or minimized windows are skipped
- Every top edge has a height map for the snow drift: a flake that reaches it adds height and the drift spreads sideways a little
- A separate 10 ms timer follows dragged windows so drifts, garlands and resting leaves move with them
- Particles are simulated in plain Python, so on 4K or with many particles lower the frame rate or use only the primary monitor

## Known limitations

- Windows only
- Occlusion by other windows is computed from rectangles, not exact window shapes
- On weak PCs with several 4K monitors the CPU load can be noticeable

## Ideas

- Rainy season with puddles on the taskbar
- Custom seasons from a config file
- Sounds (wind, rain) with their own volume
- Hotkey to toggle the effects

## License

MIT, see `LICENSE`.

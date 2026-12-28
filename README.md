# Colored Conway's Game of Life

Cross-platform implementation of this game in Python in which you can

* create and run any game configuration
* move around the field
* start/pause the game
* save the current field as a snapshot
* create a custom brush pattern and draw with it (also you can save your patterns)
* create a brush pattern by PNG image
* change
    * color of brush (different colors are mixed during the game)
    * the scale
    * game speed
* rollback time
* turn on music by game state (8 possible tonalities, which depends on the colors)
* do something else

## Now about the controls

| control                           | action                                                                                      |
|-----------------------------------|---------------------------------------------------------------------------------------------|
| F1                                | get description of Game of Life and these controls  <br> (you can scroll it by mouse wheel) |  
| LMB                               | add/remove a living cell                                                                    |  
| LMB (holding)                     | draw a line of living ones                                                                  |  
| RMB (holding)                     | movement across the field                                                                   |
| Scrolling the mouse wheel         | increase/decrease the field                                                                 |  
| Space or button on the top left   | start/pause Conway's game                                                                   |  
| Left/right arrow                  | slow down/speed up the game twice                                                           |  
| P or MMB                          | switch pattern mode <br> (point/pattern/art mode)                                           |
| Upper/lower arrow                 | switch between patterns                                                                     |
| R                                 | rotate the pattern 90 degrees clockwise                                                     | 
| E or button on the top right      | toggle eraser mode on/off                                                                   |
| G                                 | toggle grid mode on/off                                                                     |
| T                                 | toggle transparent mode on/off                                                              |
| 1, 2, 3, 4, 5, 0                  | drawing colors <br> (0 is fake: i.e. does not participate in the game)                      |
| 6, 7                              | decrease/increase transparency when drawing point/pattern                                   |
| K / CTRL+K                        | clear living / fake cells                                                                   |
| I or button on the top right      | inventory with your patterns (the last one opened is used)                                  |
| CTRL+S or button on the top right | save the field and patterns                                                                 | 
| CTRL+Z                            | rollback to the last save                                                                   |
| V, B                              | time travel <br> (note: only current state can be saved)                                    |  
| M                                 | toggle music mode on/off                                                                    |
| H                                 | change the hiding mode of icons <br> (only in the field)                                    |  
| ESC                               | exit the current window <br> (in the field: exit the application)                           |

## Notes

The game reads older `__parameters__` files. Saving replaces that file with a compact
HashLife snapshot. Older releases cannot open the new format. Copy the old file first
if you need to use both versions.

The simulation shares identical colored quadrants and caches their evolution.
V and B navigate recorded generations without rerunning the simulation. The latest
nine generations stay ready to draw. Older generations share a compact in-memory
archive. Memory use grows with the length of the session and the number of distinct
blocks. Editing a past generation discards the future of that timeline.

Playback draws each generation in order, including every phase of a glider. The FPS
setting is a target. If the display reports a lower refresh rate, the game shows it
beside the target and paces playback accordingly. Slow frames delay playback without
skipping generations.

You can add/remove PNG images from the gallery folder to update arts (if the width or height of the PNG
is greater than ~50 pixels, the image will be reduced).

### Windows

You can download the executable file from Releases.

#### First touchpad tap ignored after changing colors

If you press a number key to change colors and need to tap twice to place a glider,
Windows may be filtering out the first tap. [Accidental Activation Prevention](https://learn.microsoft.com/en-us/windows-hardware/design/component-guidelines/touchpad-tuning-guidelines#accidental-activation-prevention)
briefly suppresses touchpad input after a keypress.

1. Press **Win + R**, enter `ms-settings:devices-touchpad`, and press **Enter**.
2. Under **Taps**, note your current **Touchpad sensitivity** setting and select **Most sensitive**.
3. In the game, switch colors and immediately tap an empty spot to place a glider.

This setting affects all apps. If you notice accidental taps while typing, return to
the same menu and restore your previous setting.

### All platforms

Download this repository (with `git clone` or directly from GitHub). Also, you need to
install [Python 3.11 or newer](https://www.python.org/downloads/) and (
optional) [PyCharm Community Edition](https://www.jetbrains.com/pycharm/download/). After that open terminal / cmd /
PowerShell.

Create and activate virtual environment:

* macOS / Linux:

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

* Windows:

```bash
python -m venv .venv
```

```bash
.venv\Scripts\activate.bat # works only for Windows from cmd
```

```bash
.venv\Scripts\activate.ps1 # works for all platforms from PS
```

Install the dependencies in the virtual environment. The `pygame-ce` package provides
the `pygame` module. Install only one Pygame distribution in this environment.

```bash
python -m pip install pygame-ce numpy
```

Now you can run main.py and enjoy the game:

```bash
python main.py
```

Run the tests from the repository root with `python -m unittest discover -s tests`.

If you want to build .exe yourself:

```bash
pip install pyinstaller
```

```bash
python -m PyInstaller main.spec
```

When you're done, you can deactivate the virtual environment:

```bash
deactivate
```

### Attributions

Many thanks to:

* [Pygame community](https://www.pygame.org/) for making it so enjoyable and easy to create and run games 
in Python.
* [Purepng](https://purepng.com/) and [iconduck](https://iconduck.com/licenses/cc0) for
  [CC0-licensed](https://creativecommons.org/publicdomain/zero/1.0/) PNGs.
* [Phosphor Icons](https://phosphoricons.com/) for [MIT-licensed](https://opensource.org/license/mit/) icons
  (in my repo it resources/eraser.png).
* [AlgoMotion](https://www.youtube.com/@AlgoMotion) for YouTube video
  ['Conway's Game of Life as a Musical Instrument'](https://www.youtube.com/watch?v=b2SjVwYNr54),
  which helped me add music to this app.


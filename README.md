EA has not endorsed and does not support this product.

# Overcommand

Experimental offline single-player trainer for Red Alert 2. Source only. No games, executables, artwork or rules files are distributed.

## Quick start

Use Windows with Python 3.12 and Tk. Back up saves. Start a local single-player match, run `py -3.12 trainer.py` and click Connect. Ctrl+Shift+F10 toggles the floating menu. Use All off before closing. One-time changes such as added credits persist in the match.

Only one game.exe fingerprint is recognized. Other builds may fail to connect. The tool reads and writes game memory. Crashes and changes affecting AI are possible. Multiplayer is not reliably blocked. Never use online or in network games. Gameplay remains unverified.

## Optional modes

All factions requires a separately prepared local profile in %LOCALAPPDATA%\RA2Trainer\All-Factions. It is not included.

The experimental Yuri tab requires your own trusted gamemd.exe installation and an original rulesmd.ini. It copies local game data into a new Overcommand-* directory under %LOCALAPPDATA% on each launch. Allow space and retain any saves before removing old profiles. Changes apply to AI too. Live commands are for the base game only.

## Credits

Patch references from [Rivoreo](https://src.rivoreo.one/ra2-trainer/). See LICENSE for MIT terms. Game assets and trademarks belong to their respective owners.

EA has not endorsed and does not support this product.

# Overcommand 0.5.2 alpha

Experimental Windows trainer for Red Alert 2 and Yuri's Revenge. Offline single player only. This repository distributes source and build assets. Supply your own game installation.

## Quick start

1. Back up saves and close older trainer instances.
2. Start an offline match. Yuri live controls require a recognized 1.001 build in Skirmish. Detection uses executable fingerprints.
3. With Python 3.12 and Tk installed, run `py -3.12 trainer.py` and check the detected game before enabling controls.
4. Use All off before closing. Credits, rank and explored terrain can persist.

## Instant production in Yuri

Version 0.5.2 fixes skipped manual orders and advances active production timers while respecting paused queues. Start an order with enough credits. The game handles the final step and you place buildings yourself.

| Default | Action |
| --- | --- |
| Alt + I | Instant buildings and defenses |
| Alt + T | Instant units |
| Alt + Q | Finish current production once |
| Alt + O | Toggle overlay |
| Alt + 0 | All off |

Saved shortcuts can override defaults. Check the Shortcuts panel.

## Limitations

The trainer reads and writes game memory. Crashes are possible. Never use online or in network games. Some options also affect AI. All factions requires a new match and your own original rulesmd.ini for Yuri. Each launch of that mode copies game files into a new local directory. Allow space for these copies.

Live checks in 0.5 covered Yuri detection, credits, elite rank and map reveal. The 0.5.2 production fix passed 120 simulated cases and still needs live verification. An earlier test of 0.3 flagged an unexplained connection. Its origin remains unresolved.

## Test and build on Windows

```powershell
py -3.12 test_yuri.py
py -3.12 -m pip install pyinstaller==6.22.3
py -3.12 -m PyInstaller Overcommand-0.5.2.spec
```

The executable is written to `dist/Overcommand-0.5.2.exe`.

## Credits

Patch references from [Rivoreo](https://src.rivoreo.one/ra2-trainer/) and game layout references from YRpp. See LICENSE for MIT terms. Game assets and trademarks belong to their respective owners.

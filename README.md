# Overcommand · 0.7.1 Shield Alpha

Offline single-player trainer for **Red Alert 2**, **Yuri's Revenge** and **Mental Omega 3.3.6** on Windows. English and Hebrew. EA has not endorsed and does not support this product.

**[Download 0.7.1 Shield (source ZIP)](https://github.com/Kashtie/Overcommand/archive/refs/heads/main.zip)** · Windows · Python 3.12 with Tk required. Extract the ZIP and open PowerShell in the extracted folder.

```powershell
py -3.12 -m pip install -r requirements.txt
py -3.12 trainer.py
```

The standalone EXE below predates Shield, phone controls and Chrono. Screenshots show the earlier 0.5.2 interface.

[![Previous Windows build 0.6.3](https://img.shields.io/badge/Previous_EXE-0.6.3-16803c?style=for-the-badge)](https://github.com/Kashtie/Overcommand/releases/download/v0.6.3/Overcommand-0.6.3.exe)

[Older EXE 0.6.3](https://github.com/Kashtie/Overcommand/releases/download/v0.6.3/Overcommand-0.6.3.exe) · [SHA-256](https://github.com/Kashtie/Overcommand/releases/download/v0.6.3/Overcommand-0.6.3.exe.sha256) · [All releases](https://github.com/Kashtie/Overcommand/releases) · [Previous builds](https://github.com/Kashtie/Overcommand/releases/tag/archive-0.2-0.5.1) · [Source for 0.6.3](https://github.com/Kashtie/Overcommand/tree/v0.6.3)

> **Experimental, unsigned software.** This trainer modifies game memory. Back up saves and never use it in online or network games. Review the [limitations](#limitations) before running it.

![Overcommand overview in English showing credits, production and favorites](docs/Overview-en-052.png)

## Quick start

1. Close older copies and run the source version above. Bring your own game.
2. Start an offline match. For Yuri, use a recognized 1.001 build in Skirmish.
3. Open Overcommand and check the detected game. Press **Alt+C** to connect. For English, open **הגדרות** (Settings), choose English and save.
4. Press **Alt+O** for the floating menu. Try **Alt+I**, then order a structure. When it is ready, place it on the map.
5. Use **Alt+0** before closing. Credits, rank and explored terrain can persist.

## Verify the older Windows EXE

Open PowerShell in the download folder and run

```powershell
(Get-FileHash .\Overcommand-0.6.3.exe -Algorithm SHA256).Hash.ToLower()
```

Expected result for 0.6.3

```text
3af031b90d54acdba780dbfc0a321d0db638c5c9b187c1d7120227b3280bf156
```

Stop if the values differ. A matching checksum verifies file integrity. It does not authenticate the publisher or guarantee safety.

## Changes in 0.7.1 Shield

- **Protection** in Yuri and Mental Omega now refreshes the game’s Iron Curtain timer on selected player-owned objects. Use Alt+D to protect, Alt+X to remove. Keep the trainer running. The visual effect was observed on infantry and a building in Mental Omega. Damage resistance against every attack and scripted destruction is unverified.
- **Remote** opens a QR pairing screen. Use only on trusted private Wi-Fi. The connection uses local HTTP without encryption. Never forward its port. Available commands depend on the detected game and extension.
- **Mental Omega** adds speed controls, compact cards, active colors and optional native commands. Stop your ground units with S before changing movement. Wait for teleportation to finish before restoring normal movement.
- **Optional extension** is supplied as C++ source only. Running the Python trainer alone does not install it. See [extension notes](EXTENSION.md).

## Mental Omega 3.3.6

Use offline Skirmish or Campaign with one human player. Check the detected version and credits. Only recognized game builds with the original GameOptions.ini are supported. The game and mod are separate downloads.

| Default shortcuts | Player controls |
| --- | --- |
| Alt+1 / 2 / 3 | Add 25,000 / 100,000 / 500,000 credits |
| Alt+F / 6 / E | Free spending / credit floor / power |
| Alt+I / T / Q / H | Instant buildings / units / finish once / auto finish |
| Alt+S / D / X | Promote / protect / remove protection from selection |
| Alt+W / P / J | Boost speed / restore speed / toggle rapid fire on selection |
| Alt+5 | Toggle veteran infantry and vehicle production |
| Alt+M | Experimental local map reveal |
| Alt+K | Clone selection (extension) |
| Alt+N / V | Chrono / normal movement (extension) |
| Alt+B | Build beyond base (extension) |

**Save first.** Alt+M starts a single scan. The progress indicator counts cell updates. It does not confirm visible results. The toggle switches off after the scan. Revealed terrain may persist. This feature passed simulated tests only. Ownership checks stop further changes after a unit changes sides, but prior boosts may remain. Shared rule changes are disabled for Mental Omega.

## Instant production in Yuri

![Production controls for structures and units](docs/Production-en-052.png)

Version 0.5.2 fixed skipped manual orders and advanced active production timers while respecting paused queues. Start an order with enough credits. The game handles the final step and you place buildings yourself.

## Commands and shortcuts

The table shows the default Alt layout. Availability depends on the detected game and mode. Saved key mappings take priority. Check **Shortcuts** if a key does not respond.

| Shortcut | Action |
| --- | --- |
| `Alt+0` | All off |
| `Alt+1` | + $25,000 |
| `Alt+2` | + $100,000 |
| `Alt+3` | + $500,000 |
| `Alt+4` | Radar always on |
| `Alt+5` | Veteran factory |
| `Alt+6` | Credit floor |
| `Alt+A` | All factions |
| `Alt+B` | Build beyond base |
| `Alt+C` | Connect |
| `Alt+D` | Protect selection |
| `Alt+E` | Unlimited energy |
| `Alt+F` | Free spending |
| `Alt+H` | Auto finish |
| `Alt+I` | Instant buildings |
| `Alt+J` | Rapid fire |
| `Alt+L` | Build limit off |
| `Alt+M` | Reveal map |
| `Alt+O` | Command menu |
| `Alt+P` | Normal speed |
| `Alt+Q` | Finish current construction |
| `Alt+S` | Make elite |
| `Alt+T` | Instant units |
| `Alt+U` | Selection menu |
| `Alt+W` | Speed increase |
| `Alt+X` | Remove protection |
| `Alt+Y` | Start all-factions Skirmish |

## Limitations

The trainer reads and writes game memory. Crashes are possible. Never use online or in network games. Some options also affect AI. All factions requires a new match and your own original rulesmd.ini for Yuri. Each launch of that mode copies game files into a new local directory. Allow space for these copies.

Live checks in 0.5 covered Yuri detection, credits, elite rank and map reveal. Production passed 120 simulated cases. Live coverage varies by game and build. An earlier test of 0.3 flagged an unexplained connection. Its origin remains unresolved.

## Test and build on Windows

To run from source, use Python 3.12 with Tk and run `py -3.12 trainer.py` from the project folder.

```powershell
py -3.12 -m pip install -r requirements.txt
py -3.12 test_shield.py
py -3.12 test_yuri.py
py -3.12 test_reveal.py
py -3.12 -m pip install pyinstaller==6.22.3
py -3.12 -m PyInstaller Overcommand-0.7.1.spec
```

The executable is written to `dist/Overcommand-0.7.1.exe`.

## Credits

Patch references from [Rivoreo](https://src.rivoreo.one/ra2-trainer/) and game layout references from YRpp. See LICENSE for MIT terms. Game assets and trademarks belong to their respective owners.


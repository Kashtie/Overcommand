# Overcommand — Red Alert 2, Yuri’s Revenge & Mental Omega Trainer

Overcommand is a Windows trainer for **Command & Conquer: Red Alert 2 (RA2)**, **Yuri’s Revenge (YR)** and **Mental Omega 3.3.6**. Use it in offline single-player games to adjust credits, speed up production and protect selected units. The interface supports English and Hebrew.

## Downloads

[![Download Overcommand for Windows](https://img.shields.io/badge/Download_0.7.1_Shield-Windows_x64-16803c?style=for-the-badge)](https://github.com/Kashtie/Overcommand/releases/download/v0.7.1/Overcommand-0.7.1.exe)

| 0.7.1 Shield Alpha | Download | Verification |
| --- | --- | --- |
| Standalone trainer for all three games, no Python required | [Windows EXE · 30.1 MB](https://github.com/Kashtie/Overcommand/releases/download/v0.7.1/Overcommand-0.7.1.exe) | [SHA-256](https://github.com/Kashtie/Overcommand/releases/download/v0.7.1/Overcommand-0.7.1.exe.sha256) |
| Optional Mental Omega 3.3.6 extension for Clone, Chrono and build range | [DLL and instructions · ZIP](https://github.com/Kashtie/Overcommand/releases/download/v0.7.1/Overcommand-Mental-Omega-0.7.1.zip) | [SHA-256](https://github.com/Kashtie/Overcommand/releases/download/v0.7.1/Overcommand-Mental-Omega-0.7.1.zip.sha256) |

[Source ZIP](https://github.com/Kashtie/Overcommand/archive/refs/tags/v0.7.1.zip) · [All releases](https://github.com/Kashtie/Overcommand/releases) · [Archived builds](https://github.com/Kashtie/Overcommand/releases/tag/archive-0.2-0.5.1) · [Keyboard shortcuts](#commands-and-shortcuts) · [Mental Omega guide](#mental-omega-336)

**Looking for Chrono or Clone?** These Mental Omega commands require a separate [native extension](EXTENSION.md). Read README.txt in the extension ZIP before installing it manually.

EA has not endorsed and does not support this product.

> **Experimental, unsigned software.** This trainer modifies game memory. Back up saves and never use it in online or network games. Review the [limitations](#limitations) before running it.

*Screenshots show the English interface in version 0.5.2.*

![Overcommand overview in English showing credits, production and favorites](docs/Overview-en-052.png)

## Quick start

Close older copies of Overcommand. You need your own game installation.

1. [Verify the EXE](#verify-the-windows-exe), then open Overcommand-0.7.1.exe.
2. Start an offline match. For Yuri, use a recognized 1.001 build in Skirmish.
3. Open Overcommand and check the detected game. Press **Alt+C** to connect. For English, open **הגדרות** (Settings), choose English and save.
4. Press **Alt+O** for the floating menu. Try **Alt+I**, then order a structure. When it is ready, place it on the map.
5. Use **Alt+0** before closing. Credits, rank and explored terrain can persist.

### Control the trainer from your phone

1. Connect your phone and PC to the same trusted private network.
2. In 0.7.1, open **Remote** and scan the pairing QR code with your phone. Keep the code private.
3. Start an offline match and check the game name on the phone. Available buttons depend on the game, mode and installed extension.
4. Select units on the PC before using a selection command. Keep the game in the foreground for native commands.

## Verify the Windows EXE

Open PowerShell in the download folder and run

```powershell
(Get-FileHash .\Overcommand-0.7.1.exe -Algorithm SHA256).Hash.ToLower()
```

Expected result for 0.7.1

```text
f9192441fd3e6985277608a65b7064473d628e7e86348bb0985db1e9dfacbf0f
```

Stop if the values differ. A matching checksum verifies file integrity. It does not authenticate the publisher or guarantee safety.

## Changes in 0.7.1 Shield

- **Protection** in Yuri and Mental Omega now refreshes the game’s Iron Curtain timer on selected player-owned objects. Use Alt+D to protect, Alt+X to remove. Keep the trainer running. The visual effect was observed on infantry and a building in Mental Omega. Damage resistance against every attack and scripted destruction is unverified.
- **Remote** opens a QR pairing screen. Use only on trusted private Wi-Fi. The connection uses local HTTP without encryption. Never forward its port. Available commands depend on the detected game and extension.
- **Mental Omega** adds speed controls, compact cards, active colors and optional native commands. Stop your ground units with S before changing movement. Wait for teleportation to finish before restoring normal movement.
- **Optional extension** is a separate download. See [extension notes](EXTENSION.md).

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
| Alt+↑ / ↓ | Increase / decrease match speed |
| Alt+Space | Open the game menu |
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


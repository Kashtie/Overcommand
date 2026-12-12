# Optional Mental Omega extension

[Download the DLL and instructions](https://github.com/Kashtie/Overcommand/releases/download/v0.7.1/Overcommand-Mental-Omega-0.7.1.zip) · [SHA-256](https://github.com/Kashtie/Overcommand/releases/download/v0.7.1/Overcommand-Mental-Omega-0.7.1.zip.sha256)

Use a separate offline Mental Omega 3.3.6 installation. No game files are included. Close the game and client, back up KeyboardMD.ini and any previous extension, then follow README.txt inside the ZIP. Back up your game settings and saves. Do not use with multiplayer.

The local build uses Visual Studio 2022 Build Tools (MSVC x86 and Windows SDK), with compatible YRpp headers in ../yrref. Run build.cmd from the source directory. The Python adapter checks the exact extension digest and key bindings. A different local build will not automatically enable extension controls. The extension requires a compatible offline mod loader and command registration, and is not installed by the Python launcher.

| Command | Binding |
| --- | --- |
| OvercommandClone | Alt+K |
| OCChronoKey | Alt+N |
| OCRestoreKey | Alt+V |
| OCPhoneClone | F13 |
| OCChrono | F14 |
| OCRestore | F15 |
| OCRestoreAll | F16 |

Phone commands require the game in the foreground. Movement changes skip ineligible and moving units. Recheck the selection after restoring. Clone actions persist for the match.

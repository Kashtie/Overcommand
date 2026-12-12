# Optional Mental Omega extension

Experimental developer source for a separate offline Mental Omega 3.3.6 installation. No game files or prebuilt DLL are included. Back up your game settings and saves. Do not use with multiplayer.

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

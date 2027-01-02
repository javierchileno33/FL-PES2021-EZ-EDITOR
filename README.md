# EZ EDITOR

All-in-One editor for **SP Football Life 2027**, **SP Football Life 2026**, and **eFootball PES 2021**, inspired by **PES Editor AIo (PES 6)** and built on the technical foundations of **FL Mod Studio** ([Matozanato/FootballLife-new-leagues](https://github.com/Matozanato/FootballLife-new-leagues)) and **blue41 PES2021 Mod Studio** ([LimaDiogenes/blue41_PES2021_MOD_STUDIO](https://github.com/LimaDiogenes/blue41_PES2021_MOD_STUDIO)).

## Download
Download the ready-to-run Windows executable (`EZ.EDITOR.<ver>.exe`) from **[Releases](https://github.com/javierchileno33/FL-PES2021-EZ-EDITOR/releases/latest)** (portable, no installation required).

## Features (v0.2.0 — PES-13-EDITOR Port for SP Football Life 2027 & PES 2021)
- **Identical workflow & classic light UI to [PES-GANG/PES-13-EDITOR](https://github.com/PES-GANG/PES-13-EDITOR)**: 3 tabs (**Teams**, **Transfers**, **Cups**), `File / Tools / Help` menus, and `1320×760` layout.
- **Teams tab + Inline League Editor**: flat grouped list with bold tinted league headers and real club crests; inline Squad table (Starting XI highlighted, reorder, shirt numbers, release, `.fl27player` & `.fl27team` export/import), Emblem PNG export/import/restore (`livecpk`), and clicking any league header opens the inline **LeaguePanel** (rename competition in `CompetitionRegulation.bin`, `emblemLc` logo PNG export/import/restore, reorder clubs, Sort A-Z, swap clubs).
- **Transfers tab**: two side-by-side panels (`<Free agents>`, `<All players>`, or any team) with `>>`, `<<`, `<->`, and `Release` buttons.
- **Cups tab**: edit domestic, continental, and international cups, their `emblemLc` PNG logos, and participant teams (`CompetitionEntry.bin`).
- **Dedicated Kits window (`Kits...`) & Squad/Tactics dialog**: per-team Kits window with **Game kits (CPK/livecpk)** and **Sider kits (`content/kits`)** tabs + 2D front/back & UV preview + PNG/FTEX import; interactive 2D drag-and-drop tactical pitch.
- **Tools**: **Team selection: add / remove teams...**, **Create new team...**, and **Decrypt / Encrypt a save file...** (`EDIT00000000` / `SYSTEM00000000`). **Match rules > Substitutions per team** (Sider module `ezsubs.lua`, 5 changes per team by default).
- **Safe hybrid saving**: never modifies original `.cpk` files; writes to `SiderAddons\livecpk\PES21EditorAIo` and/or re-encrypts `EDIT00000000`, always creating dated backups before overwriting.

## Run from Source
Requires Python 3.11+ with `PySide6`, `Pillow`, and `numpy`:

```powershell
python run_editor.py
```

## Automated Tests
```powershell
python tests/selftest.py
```

## Build Executable (`.exe`)
```powershell
python -m PyInstaller --noconfirm --onefile --windowed --name "EZ.EDITOR.0.2.1" run_editor.py
```

## Shared core with the sibling tool
`core/` modules `backup`, `cpk`, `editfile`, `ftex`, `gamefiles`, `kits`, `kitreg`, `pesdb`, `rating` and `uniparam` are identical in [EZ MISC. EDITOR](https://github.com/javierchileno33/FL-PES2021-MISC.EDITOR) and [EZ EDITOR](https://github.com/javierchileno33/FL-PES2021-EZ-EDITOR). Fix them in both and check with `herramientas/check_core_sync.py` from [FL-PES-2021-CONOCIMIENTO](https://github.com/javierchileno33/FL-PES-2021-CONOCIMIENTO/blob/main/10-sincronia-otpe-megaeditor.md).

## FL Mod Studio modules
The Sider modules in `pes21editor/resources/sider_fl27` and `sider_pack` are those of **FL Mod Studio 0.5.0** by Matozanato and team, unmodified, under the **FL Mod Studio License** (free, never for sale; text in each folder). **Powered by FL ModStudio.**

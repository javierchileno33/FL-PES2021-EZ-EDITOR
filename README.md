# Football Life / PES 2021 Mega Editor (PES 2021 Editor AIo)

All-in-One editor for **SP Football Life 2027**, **SP Football Life 2026**, and **eFootball PES 2021**, inspired by **PES Editor AIo (PES 6)** and built on the technical foundations of **FL Mod Studio** ([Matozanato/FootballLife-new-leagues](https://github.com/Matozanato/FootballLife-new-leagues)) and **blue41 PES2021 Mod Studio** ([LimaDiogenes/blue41_PES2021_MOD_STUDIO](https://github.com/LimaDiogenes/blue41_PES2021_MOD_STUDIO)).

## Download
Download the ready-to-run Windows executable (`PES2021.Editor.AIo.<ver>.exe`) from **[Releases](https://github.com/javierchileno33/FL-2027-PES-2021--MEGA-EDITOR/releases/latest)** (portable, no installation required).

## Features (v0.1.6 — SP Football Life 2027 & PES 2021)
- **Game selector on launch**: choose between **SP Football Life 2027**, **SP Football Life 2026**, or **eFootball PES 2021**, each with independent paths, cache, and backups.
- **Live Sider & FL Mod Studio integration**: reads live data following `sider.ini` priority (`livecpk` -> `download/*.cpk` -> `Data/*.cpk`), detecting custom leagues, updated club crests, and kits mapped in `content/kits/map.txt`. Press **`F5`** for instant reload.
- **Teams & Leagues**: tree grouped by real leagues and national teams by confederation (EN/ES), background loading of real club emblems with automatic cache invalidation on `livecpk` changes, team name/abbreviation/stadium editing, slot swapping, and moving clubs between leagues.
- **Squad, Tactics & Player Editor**:
  - Real Starting XI loaded from `EDIT00000000` Game Plan (highlighted in green), with automatic role-based fallback when `EDIT00000000` is absent.
  - Interactive 2D tactical pitch: drag-and-drop players, switch formations (`4-3-3`, `4-2-3-1`, `4-4-2`, `3-5-2`, `3-4-3`, `5-3-2`, `4-1-4-1`, `4-1-2-1-2`, `4-2-2-2`), and edit each starter's role.
  - Full player editor with explanatory tooltips (EN/ES) for all **25 abilities**, **13 positions (`A/B/C`)**, and **48 player skills**.
- **Kits**: browse Sider (`content/kits`, `content/kit-server`) and CPK/`livecpk` kits, **2D front & back preview** + full UV view, PNG export, and safe `.ftex` replacement with automatic backup.
- **Safe hybrid saving**: writes to `SiderAddons\livecpk\PES21EditorAIo` and/or re-encrypts `EDIT00000000`, always creating dated backups before overwriting.
- **Bilingual UI (English / Spanish)**: defaults to English, with instant switching to Spanish from the menu or game selector.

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
python -m PyInstaller --noconfirm --onefile --windowed --name "PES2021.Editor.AIo.0.1.6" run_editor.py
```

# Changelog

## 0.1.5 (2026-12-01)
- Fixed parsing of `SiderAddons/content/kits/map.txt` (and `content/kit-server/map.txt`) to strip inline `#` / `;` comments added by FL Mod Studio, detecting all custom teams' kits (4,494+ teams).
- Sorted Sider kit folders naturally (`p1`, `p2`, `p3`... before `g1`, `g2`...).

## 0.1.4 (2026-12-01)
- Fixed disk thumbnail cache invalidation in Teams & Leagues so updated crests written by FL Mod Studio into `SiderAddons/livecpk` refresh automatically on load and on `F5`.

## 0.1.3 (2026-12-01)
- Added full Spanish & English explanatory tooltips for all 25 player abilities, all 48 player skills, and position ratings (`A (2)`, `B (1)`, `C (0)`).
- Integrated live `SiderAddons/livecpk` priority (reading FL Mod Studio worlds and custom leagues automatically via `sider.ini`), added `F5` reload shortcut, and displayed the active DB source in the status bar.

## 0.1.2 (2026-12-01)
- Highlighted the starting 11 players in Squad & Tactics with an emerald row tint and role-colored positions.
- Added interactive mouse drag-and-drop on the 2D tactical pitch to move players, formation presets (`4-3-3`, `4-2-3-1`, `4-4-2`, `3-5-2`, `3-4-3`, `5-3-2`, `4-1-4-1`, `4-1-2-1-2`, `4-2-2-2`), and per-starter tactical role editing (right-click on pitch or role selector).
- Added lossless write support for `TacticsFormation.bin` (`livecpk`) and the `EDIT00000000` Game Plan block.

## 0.1.1 (2026-12-01)
- Fixed Starting XI loading by reading the real `EDIT00000000` Game Plan table (`0xA09880`, 628 B/team, lineup permutation at `+0x1E4`), with a smart `best_eleven` fallback when `EDIT00000000` is absent.
- Fixed `+1` shirt number offset in `PlayerAssignment.bin`.

## 0.1.0 (2026-12-01)
- Initial release for SP Football Life 2027 (with startup Game Selector prepared for FL 2026 and eFootball PES 2021).
- Hybrid engine: CRI CPK + Sider `livecpk` + WESYS `pesdb` + `EDIT00000000` decrypt/re-encrypt + FTEX decoder/encoder.
- Teams & Leagues tab with permanent background-loaded real in-game crests, localized ES/EN league and confederation names, club swapping, and league moves.
- Squad & Tactics window, global Players browser, and full Player Editor.
- Kits tab with 2D Front & Back jersey/shorts preview, full UV toggle, PNG export, and safe FTEX replacement.

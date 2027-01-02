# Changelog

## 0.1.24
- **Importing a team no longer leaves the old players' faces.** Players were written over the ones of the club, which kept their number (id), and faces and minifaces go by that number: a club made from Al Nassr had a striker with Cristiano Ronaldo's face. Imported players now come in as new players; only one with the same name is updated.
- **The copied club is not touched any more.** *Create new team* shares the players of the club it copies, so importing over the new club also changed them in the original one and in their national teams. Now they stay there.
- **Repair: import the same team again.** Players of the game that an older version overwrote get their own record back, in their club and their national team, and the imported club gets its own players.
- The club ends up with exactly the players of the file. The ones that leave keep their other teams, or are left without a club.
- Not yet verified in game.

## 0.1.23
- **Importing a team now works on a club with no players.** The players were only written over the ones the club already had, so after releasing the whole squad *Import FULL pack* and *Import team* brought the crest and the kits but nobody to play. The missing players are now created as new ones, also when the club has fewer players than the file.
- The message at the end says how many players were updated and how many were created.
- Not yet verified in game.

## 0.1.22
- **Best XI fixed: every team gets the best player for each position of its own formation.** It is now the combination with the highest total, counting how good each player is *in that position*. Before, a place could go to someone who never plays there because another place was filled first.
- **It works with EDIT00000000 loaded.** It uses the formation stored in your save and writes the line-up there. In 0.1.19 and 0.1.20 it only reordered `PlayerAssignment.bin`, which scrambled the teams in the game, and 0.1.21 skipped them.
- **New: *Best XI* button in the squad window**, for one club. *Best XI of all teams* asks first, because it replaces every line-up.
- **When a starter leaves a club, his place goes to the best player for that position.**
- Not yet verified in game.

## 0.1.21
- **New clubs keep their own name.** A club cloned from a national team kept that team's name in the other languages, so a whole new league was called "Irlanda" in the game. Clones now lose those names, and also the country, coach and national-team mark. New leagues start from a club of their country instead of the first team of the list (Ireland).
- **New clubs field their own starting XI.** EDIT00000000 has no room for them, and the game then used the line-up positions of the first team in the file: strikers at full back. On every save the editor leaves that first line-up in plain order (Ireland keeps its XI, captain and takers), and new clubs are written with the best XI for their formation.
- **"Fix starting XIs of all teams" only touches clubs that are not in EDIT00000000.** With the save loaded, changing the others mixed up line-ups that were fine.
- Not yet verified in game.

## 0.1.20
- **Kits you import no longer risk crashing the game.** *Replace with PNG* wrote the kit uncompressed, a format that can close Football Life when the kit is picked. Kits are now written compressed and with all their sizes, the same way as EZ KITMAKER.
- **Old uncompressed kits are fixed on the way in**: importing a team pack or registering a club's kits rewrites them in the good format.
- Not yet verified in game with this editor.

## 0.1.19
Compatibility with [FL Mod Studio 0.5.0](https://github.com/Matozanato/FootballLife-new-leagues) (Matozanato and team).
- **Sider modules updated from 0.4.1 to 0.5.0.** Among others: no more crash when opening *Players* in Master League with empty squads, cups registered twice in old careers, and faster loading. The list of changes to the game's memory that decides whether a career loads is the same as in 0.4.1.
- **"Install / update FL26 pack modules" now really updates.** Modules an older EZ EDITOR installed are replaced (backup first, your cup settings in `fl26chain.lua` are kept); files of any other version, such as FL Mod Studio's own, are left alone and named in the message.
- **The load order in sider.ini is corrected.** Each module checks what the ones before it left, so one out of place switched itself off. The two modules that exist under two names (`fl26regs2000` / `fl26regs600`, `fl26slots465` / `fl26slots250`) are never loaded together. Only fl26 lines are touched.
- **New: Tools > Sider modules > Promotion and relegation of new leagues (fl26world.txt)...** writes your leagues into the file the modules read, so clubs go up and down between linked divisions. Before, that file had to be written by hand.
- **fl26world.txt follows your changes.** If the file exists, leagues you create, link, unlink or delete are updated in it on every save, and so is the cup of two divisions. Before, a new league missing from it was never registered in the season. Lines of other leagues are not touched.
- **Fixed: the setting that keeps a second division out of the Libertadores** could end up inside the league's name in `fl26world.txt`, where it did nothing.
- **New leagues and cups get a competition number the game can use.** From the 16th new league on, and for every new cup, the editor took "the highest number + 1". In Football Life that is a phase of another competition (the engine packs phase and competition in one number), so the new one had no calendar of its own. Now they come from the ranges FL Mod Studio uses, and never repeat one.
- **Linking a division to another one clears its old link**, so a league no longer stays as the upper or lower division of two others.
- Modules: FL Mod Studio License (free, never for sale), included next to them. Powered by FL ModStudio.
- Needs a **new Master League** and restarting the game. Not yet verified in game.

## 0.1.18
- **After a Football Life update, the new players are no longer hidden.** Sider loads one whole `Player.bin`, so a copy made before the update covered the new one (27.1.2: 608 new players and 4,228 updated ones). The editor now notices when it opens, merges both lists keeping every player you created or edited, says so, and writes it on the next save.
- **Squads are the ones in your save.** Squads were read from `PlayerAssignment.bin`, which stays behind when transfers come from the game, from Fldailyedit or from an update, and saving a club could undo those transfers. Now the squad, shirt numbers and line-up come from EDIT00000000, and they keep their order when another club changes.
- **EDIT00000000 is checked before it is written.** Repeated players, gaps, repeated shirt numbers, a player in two clubs, squads under 16, a formation without a goalkeeper or a captain who is not in the squad: what has one right answer is repaired, and if something would be left wrong nothing is saved and the message says what. Files are written to a temporary copy first, so a crash never leaves half a file.
- **Both EZ editors keep the same player list.** An older `Player.bin` in one editor's folder no longer covers the one saved by the other.
- **Warning when another program changed the same files** while the editor was open, instead of silently undoing it.
- **New players get ids from 200001 up** (never the ones a future update will use) and never over the engine's limit, 262143.
- **Fldailyedit sees the players you create**: if `SPGAME\fldailyedit` exists, its `download\data_extra.cpk` is refreshed on every save.
- Not yet verified in game.

## 0.1.17
- **EDIT00000000: the starting XI no longer shifts when a starter leaves.** Selling or releasing a starter moved everybody after him up one place, so a club could line up with a bench goalkeeper as striker. Now the other starters keep their places and the best player of the squad for that role comes in.
- **EDIT00000000: takers pointing to an empty squad place** (fldailyedit rejects the save for this) are given to a starter on the next save.
- Not yet verified in game.

## 0.1.16
- **Overall ratings are now the ones the game shows.** The editor used a plain average of a few abilities; it now uses the game's own formula (a weight per ability and position, weak foot, position bonus and a final curve). Courtois is 87 as on the FL 2027 screen (before: 92). On average goalkeepers were 6 points too high, centre-backs 4 too high and the best strikers up to 6 too low. Formula ported from [fldailyedit](https://github.com/gvoze32/fldailyedit) (MIT), and it matches the rules Epsi measured in the game with 249 test players.
- **Rebalance team ratings** works on the new scale: the ability change is searched so the club lands on the chosen level, and a division is worth 6 points (Chilean Primera 75.3, Primera B 68.9).
- **EDIT00000000: player changes are no longer written in the wrong format.** Older versions copied the `Player.bin` record into the option file, which stores players in another layout, so the game read them as players without an id. Player changes now go only to `Player.bin`, which is what the game uses for everyone who was not edited inside the game. The wrong entries left by older versions are removed the next time the editor saves the option file (backup first, as always); players edited or created inside the game are kept byte for byte.
- **EDIT00000000: captain and set-piece takers stay on the same players.** They are stored as positions in the squad list, and saving a squad reordered that list without moving them, so the armband, corners, free kicks and penalties jumped to other players. If one of them leaves the club, the player who takes his place in the starting XI gets the role.
- If you edit a player who was also edited inside the game, the editor now tells you that the game keeps using that version.
- Checked on a copy of a real option file (745 teams): all squads, lineups and roles are the same after saving. Not yet verified in game.

## 0.1.15
- **Top menu bar reorganised:**
  - New **Create** menu between *File* and *Tools*, with **Create new club...** and **Create new league...** (*Replace a league (PES 2021)...* on PES 2021).
  - **Game & Sider folders (Settings)...** moved to **File**, right under *Open / Switch game...*.
  - **Match rules > Substitutions per team (5 by default)...** now appears only when opened on the **PES 2021** profile.
- **Hidden internal Master League placeholders and grouped Classics / Legends:**
  - Konami's five non-playable Master League internal records in `Team.bin` — `4971` (*The Old Boys*) and `5129` (*World Selection*), empty runtime shells filled in RAM for ML Testimonial and World Selection Challenge, plus `140`, `2469` and `2696` (*ML Default Europe / Latin America / Asia*, `Team.bin +0x4F == 0x53`, whose names SmokePatch blanked to `"-"` in FL 2027 so they showed up as unnamed `2469` / `2696` / `140` clubs) — are now hidden from every club list, transfer dropdown and picker in the editor while staying untouched in `Team.bin` so saving remains 100% lossless.
  - Playable legend squads (`900..910` *Classics* in Football Life, `2703`/`2704` *European / World Classics* in PES 2021) now appear under their own **Classics / Legends** section in *Other / Unassigned* instead of mixed into country club lists.

## 0.1.14
- **Teams & Leagues: "Other / Unassigned" is now ordered.** It was one long A-Z list mixing national teams, clubs of every country and the classic / special teams. Now it shows *National teams* first, then *Clubs · <country>* groups (countries A-Z, teams A-Z inside each). The country comes from `Team.bin +0x46` (9 bits from bit 2; it matches the squad's main nationality for 711 of 759 FL 2027 teams) and national teams from `Team.bin +0x47` bit 7 (set on every national team and no club), or a team named like its own country. The search box also finds teams by their country name. Only the list changes: nothing is written to the game files. Not yet verified in the app.

## 0.1.13
- Release that joins 0.1.11 (*Rebalance team ratings*, until now only on its branch) and 0.1.12 (*Substitutions per team*). 5 substitutions verified in game (FL 2027, 2026-12-14).

## 0.1.12
- **Tools > Match rules > Substitutions per team (5 by default).** The number of changes a team may make is not in the database tables: the game sets it when each match starts, and Football Life's own `matchset.lua` leaves the game's number (3). The new tool writes a small Sider module, `SiderAddons\modules\ezsubs.lua`, that raises it to 5 (or the number you pick, 1-11) in every match: Liga Master, leagues, cups and, if ticked, exhibition / Kick Off. It never lowers a mode that already allows more. It is registered in `sider.ini` right **before** `matchset.lua`, because Sider stops at the first module that returns the match options (backup of `sider.ini` first; *Remove* takes the line out again). Each match writes `ezsubs: tournament ... subs 3 -> 5, extra time N` in `sider.log`. Works for Football Life and PES 2021 (same Sider event). Extra-time substitutions are left as the game sets them. Not yet verified in game.

## 0.1.11
- **Tools > Teams & Leagues > Rebalance team ratings (star level).** The stars a club gets in the game follow its squad (average overall of its best 11). A club filled with players that FL rates for a higher division ends up too strong: Atletico Colina (id 200, third tier in Chile) had a best-11 average of 74.4, above almost all of Primera B (71.4 to 74.6, average 73.1; Primera average 77.1). Pick the club (type to search), a reference league and how many divisions below it the club plays (about 4 points per division, measured on the Chilean leagues): the dialog previews each player's OVR before and after, and Apply moves every ability of the club's own players by the same amount (relative strengths kept, abilities stay in 40..99). Players who also belong to another club are left alone. Save writes Player.bin. Not yet verified in game.

## 0.1.10
- **Fake clubs turned into real ones now show their crest and kits.** Some clubs of the game are "fake" (unlicensed), e.g. Ceres Negros (id 200), Zalgiris Vilnius, Zamora FC: `Team.bin +0x54` is `0x04` instead of `0x0F`. For them the game draws the fake crest `e_<id>_f*.png` (not the imported `e_<id>_r*.png`), and Sider's `kits.lua` drops their Kitserver kits ("Team 200 is in the map, but it is unlicensed"). Renaming such a club or importing its crest now marks it as licensed (`0x0F`, written on File > Save) and registers real kit definitions (`*_realUni`, from its Kitserver folder in `map.txt` if it has one) in `UniformParameter.bin`; the fake clubs only had 96-byte plain ones. New checkbox *Licensed club* in Team details. Imported crests are also written with the `_f` names, and new teams are always created licensed. Not yet verified in game.

## 0.1.9
- **PES 2021: Teams & Leagues > Replace a league.** The plain PES 2021 exe only shows the competitions it already has, so on the PES 2021 profile the league dialog reuses one of them instead of creating a new competition ID: pick the league to replace (type to search), its new name, country/flag and confederation, and exactly as many clubs as it has (its fixtures stay valid). Clubs taken from another league swap places with the clubs that leave, so no league of the game is left short. Football Life keeps *Create new league*. Checked on the real PES 2021 tables; not yet verified in the game.

## 0.1.8
- **PES 2021: the FL26 Sider modules can no longer be installed.** *Add ALL modules*, *New Leagues Engine* and *FL26 pack modules* copy `fl26*.lua/.dll`, which patch `FL_2027.exe` at fixed addresses; on PES 2021 every patch mismatches and the game does not start (seen in `sider.log`: `fl26caps: MISMATCH ...`). They are now disabled in the menu for the PES 2021 profile and refuse to run in a folder that has `PES2021.exe`. If they are already installed, remove the `fl26*`, `flflags` and `flmenuorder` lines from `sider.ini`.

## 0.1.7
- **eFootball PES 2021 can now be opened from the game selector** (it was locked as "Coming next"). Beta: it reads the pesdb tables (Data\\dt00) and saves to `livecpk\\PES21EditorAIo` through Sider. Verified in game: a team-name change. For plain PES 2021 the Sider folder is the game folder itself (Sider sits next to `PES2021.exe`); use Tools > Sider modules > Install Sider itself first. Not yet verified: EDIT00000000 saving, kits, faces.

## 0.1.6
- **Tools > Sider modules > Install Sider itself (PES 2021).** A plain PES 2021 has no Sider (Football Life ships its own). The new action downloads the official Sider 7.4.1 (pes-modding/sider7, by juce) and copies `sider.exe`, `sider.dll`, `sider.ini`, `gamepad.ini` and `toggle.wav` next to `PES2021.exe`, plus empty `modules`, `livecpk` and `content` folders. Nothing existing is overwritten; `Data` and `download` are never touched. Verified on a PES 2021 install (Sider loads, hooks the game, rewrites UniformParameter); the button itself is not yet tried in the app.

## 0.1.5
- **Fix starting XIs now orders by line and builds a real bench.** The XI keeps formation-slot order (what the game fields), but each slot now takes the best player *of its line* (GK / DEF / MID / FWD); a player from another line is only used when the line has no one left. The bench (order 11..21) follows the formation: the best spare GK, then as many spare defenders / midfielders / forwards as the XI has in each line (4-3-3 gives 4 DEF, 3 MID, 3 FWD), each line sorted by position; a short line is filled with the best remaining outfielders. The rest of the squad follows grouped by position. Same change in the shared core of EZ MISC. EDITOR. Not verified in game.

## 0.1.4
- **Tools menu organised by topic.** Same actions and names, now grouped in submenus: *Teams & Leagues*, *Fixes*, *Sider modules*, *Save files*; *Game & Sider folders (Settings)* and *Language* stay at the top level. Nothing changes in what each tool does.

## 0.1.3
- **`fl26world.txt` follows the lower division's confederation.** When a league is linked as a lower division (0.1.2 already sets `conf = 0` in `Competition.bin`), saving now also writes `conf=0` on that league's `league <reg>` line of `SiderAddons\modules\fl26world.txt` (backup first; only an existing file and an existing line are edited, the file is never created). The fix needs both at once.

## 0.1.2
- **A lower division no longer gets continental places.** Linking a league as the division below another one (*Promotion / Relegation* in the new-league dialog, or *Link promotion/relegation* in the league panel) now sets the lower league's confederation in `Competition.bin` to **None (0)**. The game gives every league whose confederation is CONMEBOL/UEFA/... its own places in the continental cup, so Chile's Primera B sent 4 clubs to the Libertadores. Verified in game (Liga Master): Libertadores only with the Primera clubs and Copa Chile with its 32 teams. (Using another confederation such as OFC also removed the places but broke the national cup.) Leagues already linked keep their old value: re-link them or set the confederation to None. If you use a `fl26world.txt`, the league line must have `conf=0` too.

## 0.1.1
- **Ko-fi button** in the top-right corner of EZ EDITOR: opens https://ko-fi.com/javierchileno33 in the browser.

## 0.1.0 (2026-12-11)
- **FL/PES 2021 MEGAEDITOR is now EZ EDITOR** and the version counter restarts at 0.1.0 (last MEGAEDITOR build was 0.3.1; every entry below is the history before the rename). The exe is `EZ.EDITOR.<version>.exe` and releases use the tag `ez-v<version>` (old `v0.x` tags are the pre-rename MEGAEDITOR builds). Settings and data folders keep their names (`%APPDATA%\PES2021EditorAIo`, `livecpk\PES21EditorAIo`), so nothing saved before is lost. No functional changes.

## 0.3.1 (2026-12-10)
- **League lists follow the game's own order.** The game's Kick Off order lives in the exe, so it cannot be computed from the data files. `flmenuorder.lua` now always runs (even with no positions chosen) and logs the real order it builds as `flmenuorder: ORDER <reg ids>` in `sider.log`; the editor reads the last such line when it opens (`core/menuorder.load_game_order`) and sorts every league list (Teams, selectors, New team/league, Select team) by it, with positions chosen but not yet played applied on top. Leagues the game did not list, and everything when no log exists yet, stay A-Z. **To activate:** save once (or Tools > Add ALL modules) so the module is rewritten, start the game once with Sider, then reopen the editor. Not verified in game.
- **Full league pack**: League panel > *Export FULL league pack* writes every club (crest, kits, faces, tattoos) plus the competition (name, rules record, logo, flag area) into one `.fl27pack`; *Import FULL league pack* creates the league on another installation. A club whose id and name already exist there is updated in place; any other is created as a new team with its own **new players** (new `PesDatabase.create_player_from_raw`, `create_new_team(share_squad=False)`). Packs also carry each player's miniface (`common/render/symbol/player/<id>.dds`, path inferred from the Regen pack and Misc. Editor). Same undo journal as the club pack. **Untested in game.**

## 0.3.0 (2026-12-10)
- **Tools > Add ALL modules...**: one command that installs the New Leagues Engine, the 42 FL26 pack modules, `flflags.lua`, `flmenuorder.lua`, the livecpk root in `sider.ini` and the UniformParameter entries of Kitserver clubs (each step reported; backups first; nothing overwritten or reordered).
- **Full club pack `.fl27pack`** (Teams tab: *Export FULL pack...*, *Import FULL pack...*, *Undo last pack import*). One zip carries the club's data, squad, crests (`e_<id>_*.png`), kits (UniformParameter definitions + kit textures + Kitserver folder) and, per player, his real-face folder (`face.fpk`, tattoos `arm_bsm`/`thigh_bsm`) and PlayerAppearance record. Players are matched by squad position, so it imports onto a club whose players have other ids. Every file overwritten is journalled under the backups folder (`pack-<stamp>`) and *Undo* restores it; EDIT00000000 is never touched. Database part is applied in memory (File > Save writes it). Core: `core/teampack.py`. Not yet verified in game on a clean install; league pack and chants/minifaces come next.

## 0.2.29 (2026-12-10)
- **Real control of the league order in the game's Kick Off / Edit team list**. 0.2.26/0.2.27 reordered rows of `Competition.bin`, which does NOT change that menu (tested by Javier). The menu sorts by the league's internal *slot* in a fixed list of 89 slots inside the exe; slots not on it go to the very end (that is why Primera B sits after MLS). League panel: new **Place after...** / **Default position**. On save the editor writes `SiderAddons\modules\flmenuorder.lua` (with backup, registered in `sider.ini`), which rebuilds that list in memory (same patch `fl26comptab.lua` does for a world file, without needing `fl26world.txt`). Needs the FL26 pack; restart game + Sider. *Default position* / deleting the module goes back to the game's order. **Not verified in game yet**; look for `flmenuorder:` lines in `sider.log`.
- The row-move buttons of 0.2.26 are gone and lists are A-Z again (the in-game order cannot be computed from the data files).

## 0.2.28 (2026-12-10)
- **Fewer teams in "Other / Unassigned"**: national teams (Spain, England... they only sit in EURO / World Cup / Copa America / Asian Cup / Africa Cup, not in a confederation group) and clubs that only play continental cups now show under that competition ("EURO (no league)", ...). "Other / Unassigned" keeps only teams with no competition at all.

## 0.2.27 (2026-12-10)
- **Leagues are listed in the in-game order** (row order of `Competition.bin`, which *League up / down / Place below...* edit) instead of A-Z: Teams tab list, league selector, Add/remove teams, New team, Add league, Link D2. New `PesDatabase.comp_rank()` (shared core, same in Misc. Editor).

## 0.2.26 (2026-12-10)
- **Move a league up/down in the game's league list**: in the league panel (Teams tab) new *League up*, *League down* and *Place below...* buttons reorder the league's row in `Competition.bin` (e.g. put Primera B right below Primera). Only the row order changes (ids, entries and regulations are untouched). Shows the current position. New `PesDatabase.move_competition()` / `competition_order()` (shared core, identical in Misc. Editor).
- Untested in game: the row order of `Competition.bin` is the leading hypothesis for the Select Team list order (vanilla order England, Italy, Spain, France... matches the file); new leagues were appended at the end.

## 0.2.25 (2026-12-10)
- **Edit Player shows the player ID** (read only, first row of *Basic Info*).
- **New "Appearance" tab in Edit Player** (read only, new MEGA-only `core/appearance.py`):
  - *Face*: whether the player has a real face (`Asset/model/character/face/real/<id>/#Win/face.fpk`) and where it comes from (facepack `.cpk` or Sider `livecpk` folder); otherwise the game draws the generic face from his `PlayerAppearance.bin` record. Players listed in `modules\fl26world.txt` (`newfaces` / `faceapp`, FL26 regen pack) are shown as such.
  - *Tattoos*: FL 2027 has no tattoo field in `Player.bin` / `PlayerAppearance.bin`; tattoos are the `arm_bsm.ftex` (arms) and `thigh_bsm.ftex` (legs) textures in the player's real-face folder (691 and 67 players in FL 2027's facepacks).
  - Whether the player has a `PlayerAppearance.bin` record, the files of his face folder, and thumbnails of the face and tattoo textures.
- OTPE: not affected (MEGA only, no shared core module changed).

## 0.2.24 (2026-12-10)
- **Add league now makes the game really use the clubs** (what FL Mod Studio does with `cupall=1`): FL 2027 fills the national cup of a region with the region's league of LOWEST regulation id plus the league linked below it. Primera B (reg 11) is lower than Primera (reg 67), so after adding it to Copa Chile the game showed only the 16 Primera B clubs even though all 32 were in `CompetitionEntry`. After *Add league...* the editor offers to write a managed line in `SiderAddons\modules\fl26chain.lua` (`CUPS = { {cup_reg, upper_reg, lower_reg, true, size} }`, with backup) so `fl26chain.dll` fills the cup with both leagues. Needs the FL26 pack (Tools menu) and a NEW Master League. Tested in game: Copa Chile shows both leagues.
- New shared `core/chaincups.py` (identical in OTPE 0.0.22) and `PesDatabase.comp_reg_id()`.

## 0.2.23 (2026-12-10)
- **Squads show the in-game Starting XI**: without a readable `EDIT00000000` the editor used to show a best XI it computed itself, while FL 2027 fields `PlayerAssignment.bin` `order` 0..10. It now lists every squad in that `order`, so what you see is what the game plays (with `EDIT00000000` it keeps showing its Game Plan lineup, as before).
- Synced with FL: OTPE 0.0.21 (same change in its `session.py`).

## 0.2.22 (2026-12-10)
- **Removed "Reset EDIT00000000"** (Tools menu and the prompt after saving league/cup changes). Deleting `EDIT00000000` also deletes every team's Game Plan, and without it FL 2027 fields `PlayerAssignment.bin` `order` 0..10 as the Starting XI. That table comes sorted by position in the game data (GK, GK, GK, CB, CB, ...), so every team, Barcelona and Real Madrid included, started with 3 keepers and 8 defenders.
- **Tools > Fix starting XIs of all teams (best XI per formation)...** (`PesDatabase.fix_starting_elevens()`): puts each team's strongest XI for its own formation (`TacticsFormation.bin`, variant 0) in `order` 0..10, slot by slot, preferring natural positions, then A/B ratings, then overall; the rest of the squad keeps its order. Only the `order` bits change. Asks first when `EDIT00000000` is loaded, because its Game Plans already hold the lineups.
- Synced with FL: OTPE 0.0.20 (same `pesdb.py`, doc 10).

## 0.2.21 (2026-12-10)
- **Tools > Install FL26 pack modules (all fl26\*.lua / .dll)...**: bundles the 42 files of the FL26 / Mod Studio pack (`fl26chain`, `fl26clubs`, `fl26comptab`, `fl26confgroups`, `fl26swiss`, `fl26regen`... plus their `.dll` and `fl26regen_faces.bin`) and copies the ones missing into `SiderAddons\modules`, registering them in `sider.ini` in the pack's own load order. It never overwrites a file, never removes or reorders a line already in `sider.ini`, keeps `flflags.lua` last among the fl26 modules, and skips `fl26regs600` / `fl26slots250` when the larger `fl26regs2000` / `fl26slots465` are registered. The pack files carry no licence text (see `resources/sider_pack/NOTICE.txt`).
- If an antivirus deletes the `.dll` files after installing, add `SiderAddons` to its exclusions and run the command again.
- OTPE: not affected (MEGA only, no shared core change).

## 0.2.20 (2026-12-10)
- **Clubs added to a cup no longer replace the ones already in it** (`PesDatabase._next_entry_row()` / `repair_entry_row_ids()`): only the low 16 bits of a `CompetitionEntry.bin` row id are a row number; group-stage cups (EURO) pack extra data in the high bytes (`0x1829209c`). New rows were numbered `max(row_id) + 1`, so they inherited those high bytes (`0x182920d3`), and FL 2027 then kept only those clubs: after adding the Primera B to Copa Chile the game showed only the 16 Primera B clubs out of 32. New rows now take `max(row_id & 0xFFFF) + 1`, and on load the entries of leagues and knockout cups that already had packed high bytes get a plain row id (save once to write the fix). EURO entries are left untouched.
- Synced with FL: OTPE 0.0.19 (same `pesdb.py`, doc 10).

## 0.2.19 (2026-12-10)
- **Flag of new leagues in Select Team now actually loads**: `flflags.lua` (0.2.15 / 0.0.15) stopped with *"attempt to call global 'next' (a nil value)"* and Sider left it *NOT activated*, because Sider's Lua sandbox has no `next()` (nor `pcall()`). It now counts with `pairs()` and declares its own `flflags_VirtualAlloc` (no clash with `fl26comptab`). Tested against a Lua environment with only Sider's globals.

## 0.2.18 (2026-12-10)
- **Cups > Master League cups: new "Add league..." button**: enters every club of a league into the selected cup in one step (e.g. all 16 clubs of *Primera B de Chile*, ID 150, into *Copa Chile*, ID 56). Clubs already in the cup are skipped, so there are no duplicates, and every club stays in its league. The list shows how many clubs of each league are not in the cup yet.
- **Knockout cups grow their team count** (`PesDatabase.grow_cup_num_teams()`): a pure knockout cup (`reg_type 3` only, e.g. Copa Chile) keeps its size in `CompetitionRegulation.bin` `+11` (`num_teams`). When clubs are added (by league or one by one) and the cup has more entries than that number, it is raised to match (Copa Chile 16 -> 32), so the new clubs are not left out. It is never lowered, and group-stage cups (UCL, Libertadores...) are left alone.
- Synced with FL: OTPE 0.0.17 (same `pesdb.py`, doc 10).
## 0.2.17 (2026-12-10)
- **New clubs no longer disappear after saving with the other tool** (`PesDatabase.stale_tables()`): when saving, every `pesdb` table already present in the tool's own livecpk folder (`Team`, `PlayerAssignment`, `Tactics`, `TacticsFormation` and the `Competition*` tables) is rewritten from what the editor loaded. Before, saving with MEGA put `PES21EditorAIo` first in `sider.ini` while its old `Team.bin` (from before OTPE created clubs 71581-71596) hid OTPE's, and the game showed `(PT)(C)` and blank crests for those clubs. `Player.bin` is not rewritten (it carries the `EDIT00000000` overlay in memory).
- Synced with FL: OTPE 0.0.16 (doc 10).

## 0.2.16 (2026-12-10)
- **Cups tab split into three sub-tabs** so each kind of competition is edited on its own:
  - **Menu cups**: the 9 tournaments played from the main menu (Cup mode): UEFA EURO, UEFA Champions League, UEFA Europa League, Copa Libertadores, AFC Champions League, FIFA World Cup, Copa América, AFC Asian Cup and Custom Cup ("Cup"). The game has no data flag for them (the list is in `FL_2027.exe`), so they are matched by their `Competition.bin` code. *Delete* is hidden here.
  - **Master League cups**: domestic cups, super cups, promotion play-offs, pre-season friendly cups (`CHAMPIONS_CUP_*`, not listed before), Club World Cup, UEFA Super Cup, etc., each tagged with its kind.
  - **Leagues**: domestic leagues (`reg_type` 4 / 5 / 9), tagged D1 / D2 / New. Adding a team to a league moves it out of its old league (a club can enter any number of cups).
- Fixed the cups list jumping to another competition after adding/removing a team or renaming; the team counts in the list now update right away.

## 0.2.15 (2026-12-10)
- **Flag next to new leagues in Select Team** (new shared module `core/leagueflags.py`): the game does not read that flag from `Competition.bin` (`area`); `FL_2027.exe` answers it from a hard-coded list of 23 `{slot -> country}` pairs, so leagues on the free native `reg_id`s (`11, 60, 61, ...`, e.g. Primera B de Chile) never had one. On save, the tools now write the Sider module `SiderAddons\modules\flflags.lua` (hook by Stagnant09 / Matozanato's `fl26comptab.lua`, MIT) with `{reg_id -> country}` for every new league and register it in `sider.ini`. The country comes from the league's `area` (Chile -> `flag_147`) unless a flag was chosen by hand.
- **Competition tables no longer shadowed**: when saving, the `Competition*.bin` tables already present in the tool's own livecpk folder are rewritten too, so an old copy there cannot hide the newer one written by the other tool once this folder moves first in `sider.ini` (doc 10).
- **League panel**: new **Flag in Select Team** box (automatic, no flag, or any country of `Country.bin`, with preview). The **Country / Flag in-game** box now applies as soon as it changes (before it only applied when pressing *Apply* on the name) and shows areas that are not in the list instead of keeping the previous league's value.

## 0.2.14 (2026-12-09)
- **OTPE and MEGA EDITOR share their kit registrations**: `UniformParameter.bin` / `UniColor.bin` in `livecpk\FLOTPE` and `livecpk\PES21EditorAIo` are merged and kept identical, so the clubs registered by either tool keep their kits whichever folder is first in `sider.ini`.
- **Kits of new clubs now work in game (ported from FL: OTPE 0.0.13)**: `Create new team` and `Create new league` register the new club in `UniformParameter.bin` (+ `UniColor.bin`) under `livecpk\PES21EditorAIo`, with the names the engine asks for (`num = tid & 0x23FFF` + tag, e.g. `71582` -> `6046/6046_ACL_1st_realUni.bin`). Before, kit files were copied to `<tid>/<tid>_*` (never read by the game) and Sider's `kits.lua` said *"the team is unlicensed. Disabling kits."*
- **Tools > Fix kits of new clubs (UniformParameter.bin)...**: registers every club with Kitserver kits that is still missing from `UniformParameter.bin`.
- The Kits window also finds kit definitions stored under the engine's folder number (`6046/...`).
- **Synced with FL: OTPE 0.0.14**: both tools now share the same core modules (`pesdb.py`, `ftex.py`, `kits.py`, `uniparam.py`, `kitreg.py`, `cpk.py`, `editfile.py`, `backup.py`, `gamefiles.py`), following FL-PES-2021-CONOCIMIENTO doc 10. Also indexes `Asset/model/character/face/real/` in the game file list.

## 0.2.13 (2026-12-09)
- **Fixed black preview on BC7 (`fmt = 11`) kits with `alpha = 0`**: stripped the FTEX alpha channel (`convert("RGB")`) before `LANCZOS` resizing in both 2D Front/Back and Full UV preview modes so BC7 kits (e.g., Deportes Santa Cruz, Cobreloa) render in full original colors.

## 0.2.12 (2026-12-09)
- **Fixed BC7 (`fmt = 10 / 11`) FTEX kit decoding**: modern Sider/FL kits compressed in BC7 (`1 B/px`) were previously decoded as DXT5, producing pink/noisy artifacts in the Kits preview. Added DDS `DX10` (`DXGI_FORMAT_BC7_UNORM` / `BC4` / `BC5` / `DXT3`) support in `ftex.py`.

## 0.2.11 (2026-12-09)
- **Zero-config fresh-install workflow**: `File > Save` now automatically installs and registers Matozanato's 4 MIT-licensed FL 2027 Sider Lua capacity modules (`fl26caps.lua`, `fl26regs2000.lua`, `fl26hdr255.lua`, `fl26slots465.lua`) whenever custom leagues (`ID 150+`) or >745 teams are saved, so a brand-new user on a clean FL 2027 install gets working custom leagues on the first try.
- **Automatic kit cloning (`realUni.bin`) for new teams**: `Create new team` and `Create new league` (auto-cloned clubs) now clone `realUni.bin` kit descriptors into `livecpk` so newly created clubs immediately have working Home/Away/GK kits in-game.

## 0.2.10 (2026-12-09)
- **Critical fix — New leagues now appear in-game (Select Team / Master League / Kick Off)**: `create_new_league()` now allocates `reg_id` from the **15 free native selectable regulation IDs** (`11, 60, 61, 62, 93, 94, 96, 98, 138, 139, 140, 143, 144, 145, 146`) that already have clean league rows in `FL_2027.exe`'s 165-row parameter table, instead of `12323+` (which the executable hid).

## 0.2.9 (2026-12-09)
- **Tools > Install FL 2027 New Leagues Engine (Sider Lua)...**: bundles Matozanato's MIT-licensed FL 2027 Sider Lua capacity modules (`fl26caps.lua`, `fl26regs2000.lua`, `fl26hdr255.lua`, `fl26slots465.lua`) and installs + registers them in `sider.ini` in one click (unlocking 8,000 clubs, 2,000 regulations, 465 competition slots, and custom league IDs `150+` in `FL_2027.exe`).

## 0.2.8 (2026-12-09)
- **Critical fix — Starting XI double-permutation (`PlayerAssignment.bin` + `EDIT00000000`)**: stopped overwriting `AssignmentRecord.order` when displaying the `EDIT00000000` Game Plan lineup in the UI, preventing `FL_2027.exe` from applying `lineup_order` twice and filling Starting XIs with defenders/GKs.
- **Critical fix — Match entry crash on newly created teams (`Tactics.bin`)**: `create_new_team()` now clones **both** required `Tactics.bin` rows (and all 2 × 33 = 66 `TacticsFormation.bin` slots) instead of only 1 row, matching all 745 vanilla teams in `data_s2627.cpk`.

## 0.2.7 (2026-12-09)
- **League Country / Flag selector (`Competition.bin` byte `+3` `area`)**: pick the country flag displayed next to any league in-game, both in **Tools > Create new league...** and in the inline **LeaguePanel**.
- **`sider.ini` top-priority enforcement**: `File > Save` now ensures `cpk.root = ".\livecpk\PES21EditorAIo"` is placed **first** in `sider.ini` so other livecpk folders (such as `FLOTPE`) cannot shadow your edited `pesdb` tables.
- **One-click `Reset EDIT00000000` (with automatic backup)**: added **Tools > Reset EDIT00000000 (backup & regenerate in-game)...** and an automatic prompt after saving `Competition*.bin` changes so Football Life 2027 regenerates its edit cache and displays new leagues.

## 0.2.6 (2026-12-09)
- **Delete teams, leagues, and cups**:
  - **Delete team** button and right-click context menu in **Teams** (cleanly removes the club from `Team.bin`, `PlayerAssignment.bin`, `CompetitionEntry.bin`, `Tactics.bin`, and `TacticsFormation.bin`).
  - **Delete league** button in the inline **LeaguePanel** and **Delete cup** button in **Cups** (automatically unlinks any D1 ↔ D2 promotion/relegation references and cleans `Competition.bin`, `CompetitionRegulation.bin`, and `CompetitionEntry.bin` without deleting clubs).

## 0.2.5 (2026-12-09)
- **Promotion / Relegation (`D1 ↔ D2`) linking**: link or unlink any two domestic leagues via `CompetitionRegulation.bin` (`+0 lower_reg_id`, `+2 reg_id`, `+4 upper_reg_id`) and shared country `area` byte in `Competition.bin`, available both inside **Create new league** and in the inline **LeaguePanel** (`Link D2 below...` / `Unlink`).
- **Automatic Domestic Cup creation**: option in **Tools > Create new league...** to automatically generate a knockout domestic cup (`reg_type = 3`) populated with the new league's clubs (and any linked D1/D2 division's clubs).

## 0.2.4 (2026-12-09)
- **Tools > Create new league... (`NewLeagueDialog`)**: create brand-new custom domestic leagues directly in `Competition.bin`, `CompetitionRegulation.bin`, and `CompetitionEntry.bin` (with confederation, rules template, optional PNG logo imported to `emblemLc`, two-column club picker, and optional auto-cloning of placeholder clubs).

## 0.2.3 (2026-12-09)
- **~10× faster startup & database loading** (~14.8 s → ~1.76 s on Football Life 2027 with 135,094 players and 5,239 teams):
  - Added `LazyPlayerDict` with vectorized `numpy` ID indexing and on-demand 68-byte bitfield parsing + zero-copy raw-buffer `Player.bin` serialization.
  - Added `O(1)` `team_id → tactics_key` index and lazy best-eleven squad ordering (`_LazySquadDict`) instead of sorting all 5,239 teams at startup.
  - Switched `PlayerAssignment.bin`, `CompetitionEntry.bin`, and `TacticsFormation.bin` loading to `struct.iter_unpack`.
  - Made **Transfers** and **Cups** tabs lazy-load on first visit, with raw-byte fast search in Transfers (`search_ids`).

## 0.2.2 (2026-12-09)
- Fixed text/background contrast for substitutes and starters in **Squad and tactics** (`#e8f5e9` starters, `#ffffff`/`#f4f6f9` substitutes, dark `#111111` text and high-contrast role colors), **Player Editor** positions legend, and **Kits** preview mode buttons / `FRONT`/`BACK` labels.
- Added all 12 official tactical formation presets (`4-3-3 (4-1-2-3)`, `4-3-3 (4-2-1-3)`, `4-5-1 (4-2-3-1)`, `4-4-2 (4-2-2-2)`, `4-4-2 (4-3-1-2)`, `4-5-1 (4-1-4-1)`, `4-5-1 (4-3-2-1)`, `3-5-2 (3-2-3-2)`, `3-4-3 (3-2-2-3)`, `3-6-1 (3-2-4-1)`, `5-3-2 (5-2-1-2)`, `5-4-1 (5-2-2-1)`).

## 0.2.1 (2026-12-09)
- Renamed the application and release executable to **FL/PES 2021 MEGAEDITOR** (`FL-PES.2021.MEGAEDITOR.<ver>.exe`).

## 0.2.0 (2026-12-09)
- **Full PES-13-EDITOR port for SP Football Life 2027 & PES 2021**:
  - Classic light Windows/Swing-style desktop interface (`1320×760`) matching `PES-GANG/PES-13-EDITOR` (`File`, `Tools`, `Help` menus and exact 3-tab structure: **Teams**, **Transfers**, **Cups**).
  - **Teams tab**: flat grouped list with bold tinted league headers (`#e1e6f0`) and real club crests; inline **Squad table** (starters highlighted, Move up/down, Shirt No., Edit player, Release, Export/Import `.fl27player`), **Emblem PNG** box (Export, Import to `livecpk`, Restore original), and Export/Import whole team (`.fl27team`).
  - **Inline LeaguePanel** (click any league header in the Teams list): rename competitions in `CompetitionRegulation.bin`, view/export/import/restore competition logos (`common/render/symbol/emblemLc/emb_XXXX_*.png`), reorder clubs, Sort A-Z / Sort all leagues A-Z, and swap clubs across leagues.
  - **Transfers tab**: two side-by-side panels (`<Free agents>`, `<All players>`, or any team) with `>>`, `<<`, `<->`, and `Release` buttons.
  - **Cups tab**: browse domestic, continental, and international cups, rename them, edit their `emblemLc` PNG logos, and add/remove participant teams in `CompetitionEntry.bin`.
  - **Dedicated Kits window (`Kits...`)**: per-team dialog with two tabs (`Game kits (CPK / livecpk)` and `Sider kits (content/kits)`), 2D front/back + full UV preview, Export PNG, and Import PNG (`-> .ftex`).
  - **Tools > Team selection: add / remove teams...** (`SelectionDialog`), **Tools > Create new team...** (`NewTeamDialog` cloning `Team.bin`, `PlayerAssignment.bin`, `Tactics.bin`, `TacticsFormation.bin`, `CompetitionEntry.bin`, and emblem), and **Tools > Decrypt / Encrypt a save file...** (`EDIT00000000` / `SYSTEM00000000`).

## 0.1.6 (2026-12-01)
- Default UI language set to English and translated README.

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

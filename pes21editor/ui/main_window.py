"""Main editor window — modeled directly on PES-13-EDITOR's `Editor.java`.

Exact 3-tab structure:
  - Teams (flat grouped list + Team view with inline Squad + inline LeaguePanel)
  - Transfers (two side-by-side lists with >>, <<, <->, Release)
  - Cups (sub-tabs: menu cups, Master League cups, leagues — name, logo & teams)
"""

import os

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStatusBar,
    QTabWidget,
)

from .. import __version__
from ..config import AppConfig
from ..core.editfile import decrypt_save_file, encrypt_save_file
from ..core.packmodules import install_fl27_leagues_engine, install_fl27_pack_modules
from ..core.session import EditorSession
from ..i18n import set_language, tr
from .cups_tab import CupsTab
from .kits_dialog import GameKitsDialog
from .league_panel import LeaguePanel
from .new_league_dialog import NewLeagueDialog
from .new_team_dialog import NewTeamDialog
from .selection_dialog import SelectionDialog
from .settings_dialog import SettingsDialog
from .squad_dialog import SquadDialog
from .teams_tab import TeamsTab
from .transfers_tab import TransfersTab


KOFI_URL = "https://ko-fi.com/javierchileno33"


def kofi_button(parent=None) -> QPushButton:
    """Small Ko-fi support button; opens the page in the default browser."""
    b = QPushButton("\u2615 Ko-fi", parent)
    b.setToolTip("Support the author on Ko-fi")
    b.setCursor(Qt.PointingHandCursor)
    b.setStyleSheet("QPushButton{background:#ff5e5b;color:white;font-weight:bold;border:none;border-radius:4px;padding:3px 10px;margin:2px}"
                    "QPushButton:hover{background:#e04643}")
    b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(KOFI_URL)))
    return b


class MainWindow(QMainWindow):
    switch_game_requested = Signal()

    def __init__(self, config: AppConfig, session: EditorSession, parent=None):
        super().__init__(parent)
        self.config = config
        self.session = session
        self.resize(1320, 760)
        self._build_menus()
        self._build_central()
        self._update_title_and_status()
        QTimer.singleShot(0, self._show_sync_note)

    def _show_sync_note(self) -> None:
        note, self.session.sync_note = self.session.sync_note, ""
        if self.session.edit_error:
            note += ("\n\n" if note else "") + f"EDIT00000000 could not be opened: {self.session.edit_error}"
        if note:
            QMessageBox.information(self, self._game_display_name(), note)

    def _confirm_outside_changes(self) -> bool:
        """Ask before overwriting what another program (Fldailyedit, the other EZ editor...) saved meanwhile."""
        names = self.session.watch.changed()
        if not names:
            return True
        if QMessageBox.question(
            self, "Save",
            "Another program changed these files after you opened them here:\n" + "\n".join(names)
            + "\n\nSaving now undoes those changes. Save anyway?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return False
        self.session.watch.accept()
        return True

    def _game_display_name(self) -> str:
        gid = self.session.profile.game_id
        if gid == "fl2027":
            return tr("game_fl27")
        if gid == "fl2026":
            return tr("game_fl26")
        return tr("game_pes21")

    def _build_menus(self) -> None:
        mb = self.menuBar()
        mb.clear()
        if mb.cornerWidget(Qt.TopRightCorner) is None:
            mb.setCornerWidget(kofi_button(mb), Qt.TopRightCorner)

        # File menu (matching PES-13-EDITOR)
        m_file = mb.addMenu("File")
        act_open = QAction("Open / Switch game...", self)
        act_open.setShortcut("Ctrl+O")
        act_open.triggered.connect(self._request_switch_game)
        m_file.addAction(act_open)

        act_settings = QAction("Game && Sider folders (Settings)...", self)
        act_settings.triggered.connect(self._open_settings)
        m_file.addAction(act_settings)

        m_file.addSeparator()
        act_save = QAction("Save", self)
        act_save.setShortcut("Ctrl+S")
        act_save.triggered.connect(self._save_both)
        m_file.addAction(act_save)

        act_save_live = QAction("Save to livecpk only (Sider)", self)
        act_save_live.triggered.connect(self._save_livecpk)
        m_file.addAction(act_save_live)

        act_save_edit = QAction("Save to EDIT00000000 only", self)
        act_save_edit.setEnabled(self.session.edit_file is not None)
        act_save_edit.triggered.connect(self._save_edit)
        m_file.addAction(act_save_edit)

        act_save_as = QAction("Save EDIT00000000 as...", self)
        act_save_as.setEnabled(self.session.edit_file is not None)
        act_save_as.triggered.connect(self._save_edit_as)
        m_file.addAction(act_save_as)

        m_file.addSeparator()
        act_reload = QAction("Reload from disk (F5)", self)
        act_reload.setShortcut("F5")
        act_reload.triggered.connect(self._reload_session)
        m_file.addAction(act_reload)

        m_file.addSeparator()
        act_exit = QAction("Exit", self)
        act_exit.triggered.connect(self.close)
        m_file.addAction(act_exit)

        def _add(menu, text, slot):
            act = QAction(text, self)
            act.triggered.connect(slot)
            menu.addAction(act)
            return act

        # Create menu (clubs & leagues)
        m_create = mb.addMenu("Create")
        _add(m_create, "Create new club...", self._open_new_team)
        _add(m_create, "Replace a league (PES 2021)..." if self.session.profile.game_id == "pes2021"
             else "Create new league...", self._open_new_league)

        # Tools menu, grouped by topic
        m_tools = mb.addMenu("Tools")

        m_teams = m_tools.addMenu("Teams && Leagues")
        _add(m_teams, "Team selection: add / remove teams...", lambda: self._open_selection(None))
        _add(m_teams, "Rebalance team ratings (star level)...", self._open_rebalance)

        m_fix = m_tools.addMenu("Fixes")
        _add(m_fix, "Fix starting XIs of all teams (best XI per formation)...", self._fix_starting_elevens)
        _add(m_fix, "Fix kits of new clubs (UniformParameter.bin)...", self._fix_new_club_kits)

        m_mods = m_tools.addMenu("Sider modules")
        _add(m_mods, "Install Sider itself (PES 2021)...", self._install_sider_app)
        m_mods.addSeparator()
        fl_only = self.session.profile.game_id == "pes2021"
        fl_acts = [
            _add(m_mods, "Add ALL modules (engine + FL26 pack + flags + menu order + kits)...", self._install_all_modules),
        ]
        m_mods.addSeparator()
        fl_acts.append(_add(m_mods, "Install FL 2027 New Leagues Engine (Sider Lua)...", self._install_fl27_engine))
        fl_acts.append(_add(m_mods, "Install / update FL26 pack modules (all fl26*.lua / .dll)...", self._install_fl27_pack))
        fl_acts.append(_add(m_mods, "Promotion and relegation of new leagues (fl26world.txt)...", self._write_world_file))
        if fl_only:  # these patch FL_2027.exe: on PES 2021 they stop the game from starting
            for _act in fl_acts:
                _act.setEnabled(False)
                _act.setToolTip("Football Life only: these modules patch FL_2027.exe and break PES 2021.")

        if self.session.profile.game_id == "pes2021":
            m_rules = m_tools.addMenu("Match rules")
            _add(m_rules, "Substitutions per team (5 by default)...", self._open_subs_rule)

        m_saves = m_tools.addMenu("Save files")
        _add(m_saves, "Decrypt a save file...", self._decrypt_save)
        _add(m_saves, "Encrypt a save file...", self._encrypt_save)

        m_tools.addSeparator()
        m_lang = m_tools.addMenu("Language")
        _add(m_lang, "English", lambda: self._change_lang("en"))
        _add(m_lang, "Español", lambda: self._change_lang("es"))

        # Help menu
        m_help = mb.addMenu("Help")
        act_about = QAction("About...", self)
        act_about.triggered.connect(self._show_about)
        m_help.addAction(act_about)

    def _build_central(self) -> None:
        self.tabs = QTabWidget()
        self.teams_tab = TeamsTab(self.session)
        self.transfers_tab = TransfersTab(self.session)
        self.cups_tab = CupsTab(self.session)

        self.teams_tab.open_squad_requested.connect(self._open_squad)
        self.teams_tab.open_kits_requested.connect(self._open_kits)
        self.teams_tab.open_selection_requested.connect(self._open_selection)
        self.teams_tab.data_changed.connect(self._on_data_changed)
        self.transfers_tab.data_changed.connect(self._on_transfers_changed)
        self.cups_tab.data_changed.connect(self._on_data_changed)

        self.tabs.addTab(self.teams_tab, "Teams")
        self.tabs.addTab(self.transfers_tab, "Transfers")
        self.tabs.addTab(self.cups_tab, "Cups")
        self.tabs.currentChanged.connect(self._on_tab_changed)

        self.setCentralWidget(self.tabs)
        self.setStatusBar(QStatusBar())

    def _on_tab_changed(self, idx: int) -> None:
        w = self.tabs.widget(idx)
        if w is self.transfers_tab:
            self.transfers_tab.refresh()
        elif w is self.cups_tab:
            self.cups_tab.refresh()
        else:
            self.teams_tab.refresh()
        self._update_title_and_status()

    def _update_title_and_status(self) -> None:
        dirty_mark = " *" if self.session.is_dirty else ""
        self.setWindowTitle(
            f"EZ EDITOR {__version__} — {self._game_display_name()}{dirty_mark}"
        )
        db = self.session.db
        edit_txt = (
            f"EDIT00000000 active ({len(self.session.edit_file.player_slots)} players edited in game)"
            if self.session.edit_file is not None
            else "EDIT00000000 not loaded"
        )
        status = (
            f" {len(db.visible_teams())} teams  |  {len(db.players)} players  |  "
            f"{len(db.competitions)} competitions  |  Source: {db.describe_source()}  |  {edit_txt}"
        )
        if self.session.is_dirty:
            status = " [Unsaved changes] " + status
        self.statusBar().showMessage(status)

    def _on_data_changed(self) -> None:
        self._update_title_and_status()

    def _on_transfers_changed(self) -> None:
        self.teams_tab.refresh()
        self._update_title_and_status()

    def _open_squad(self, team_id: int) -> None:
        dlg = SquadDialog(self.session, team_id, self)
        dlg.exec()
        if dlg.changed:
            self.teams_tab.refresh()
            self._update_title_and_status()

    def _open_kits(self, team_id: int) -> None:
        dlg = GameKitsDialog(self.session, team_id, self)
        dlg.exec()

    def _open_selection(self, comp_id: int | None) -> None:
        dlg = SelectionDialog(self.session, initial_comp_id=comp_id, parent=self)
        dlg.exec()
        if dlg.changed:
            self.teams_tab.refresh()
            self.cups_tab.refresh()
            self._update_title_and_status()

    def _open_new_team(self) -> None:
        dlg = NewTeamDialog(self.session, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.teams_tab.refresh()
            self.transfers_tab.refresh()
            self._update_title_and_status()

    def _open_rebalance(self) -> None:
        from .rebalance_dialog import RebalanceDialog

        dlg = RebalanceDialog(self.session, self)
        dlg.exec()
        if dlg.changed:
            self.teams_tab.refresh()
            self.transfers_tab.refresh()
            self._update_title_and_status()

    def _open_new_league(self) -> None:
        dlg = NewLeagueDialog(self.session, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.teams_tab.refresh()
            self.cups_tab.refresh()
            self._update_title_and_status()

    def _fix_starting_elevens(self) -> None:
        """Without EDIT00000000 FL 2027 fields PlayerAssignment order 0..10 as the Starting XI.

        The vanilla table is sorted by position (GK, GK, GK, CB, ...), so teams start with
        keepers and defenders. Put each team's best XI for its formation first.
        """
        db = self.session.db
        only = None
        if self.session.edit_file is not None:
            # Teams with a Game Plan keep it: changing their PlayerAssignment order too mixes up the XI
            only = [tid for tid in dict.keys(db.team_squads) if tid in db.teams
                    and tid not in self.session.edit_file.gp_slots]
            if not only:
                QMessageBox.information(
                    self, "Fix starting XIs",
                    "Nothing to fix: EDIT00000000 already holds the line-up of every team.",
                )
                return
        n = db.fix_starting_elevens(only)
        self._update_title_and_status()
        QMessageBox.information(
            self,
            "Fix starting XIs",
            f"{n} teams now list their best XI (by position, in formation order) and a bench with the best spare GK + defenders/midfielders/forwards matching the formation.\n\nSave to write PlayerAssignment.bin.",
        )

    def _fix_new_club_kits(self) -> None:
        """Register every club with Kitserver kits that UniformParameter.bin does not know (same as FL: OTPE)."""
        from ..config import BACKUP_DIR
        from ..core import kitreg
        from ..core.session import ensure_sider_livecpk_root

        sess = self.session
        try:
            fixed = kitreg.repair_all(sess)
            if sess.profile.sider_dir:
                ensure_sider_livecpk_root(
                    sess.profile.sider_dir, sess.profile.output_livecpk_name,
                    os.path.join(BACKUP_DIR, sess.profile.game_id),
                )
        except Exception as exc:
            QMessageBox.critical(self, "Fix kits", str(exc))
            return
        if fixed:
            names = ", ".join(
                f"{t} {sess.db.teams[t].name}" if t in sess.db.teams else str(t) for t in fixed
            )
            msg = f"Registered {len(fixed)} clubs in UniformParameter.bin:\n{names}"
        else:
            msg = "Every club with Kitserver kits is already registered in UniformParameter.bin."
        self.statusBar().showMessage(msg.splitlines()[0])
        QMessageBox.information(self, "Fix kits", msg)

    def _install_sider_app(self) -> None:
        """PES 2021 only: put sider.exe / sider.dll / sider.ini next to PES2021.exe (FL already has its own)."""
        from ..config import BACKUP_DIR
        from ..core.siderinstall import SIDER_VERSION, install_sider, is_sider_installed
        gdir = self.session.profile.game_dir
        if self.session.profile.game_id != "pes2021" or not gdir or not os.path.isfile(os.path.join(gdir, "PES2021.exe")):
            QMessageBox.information(
                self, "Install Sider",
                "This installs Sider next to PES2021.exe. Pick the PES 2021 profile first (Football Life already "
                "has its own Sider in SiderAddons).")
            return
        if is_sider_installed(gdir):
            QMessageBox.information(self, "Install Sider", f"Sider is already installed in:\n{gdir}")
            return
        ans = QMessageBox.question(
            self, "Install Sider",
            f"Download the official Sider {SIDER_VERSION} (github.com/pes-modding/sider7, by juce) and copy "
            f"sider.exe, sider.dll, sider.ini and gamepad.ini into:\n{gdir}\n\nData and download are never touched. "
            "Existing files are not overwritten. Then start the game with sider.exe.")
        if ans != QMessageBox.StandardButton.Yes:
            return
        try:
            written = install_sider(gdir, backup_root=os.path.join(BACKUP_DIR, "pes2021"))
            QMessageBox.information(self, "Install Sider", "Installed: " + ", ".join(written) + "\n\nStart the game with sider.exe.")
        except Exception as exc:
            QMessageBox.critical(self, "Install Sider", str(exc))

    def _install_fl27_pack(self) -> None:
        sdir = self.session.profile.sider_dir
        if not sdir or not os.path.isdir(sdir):
            QMessageBox.warning(self, "FL26 pack modules", "Configure SiderAddons folder first in File > Game & Sider folders.")
            return
        ans = QMessageBox.question(
            self,
            "Install FL26 pack modules",
            "Copy the modules of FL Mod Studio 0.5.0 (by Matozanato and team; fl26chain, fl26clubs, fl26comptab,\n"
            f"fl26swiss, fl26regen, ... and their .dll files) into:\n{sdir}\\modules\n\nand load them in sider.ini?\n\n"
            "Modules an older EZ EDITOR installed are updated; a file of any other version is left alone. In\n"
            "sider.ini only fl26 lines change (missing ones, a second line of the same one, their order).\n"
            "Everything is backed up first. Close the game before. If an antivirus deletes the .dll files, add\n"
            "the SiderAddons folder to its exclusions first.",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        try:
            from ..config import BACKUP_DIR
            bdir = os.path.join(BACKUP_DIR, self.session.profile.game_id)
            res = install_fl27_pack_modules(sdir, backup_root=bdir)
            QMessageBox.information(
                self,
                "FL26 pack modules",
                res.summary().replace("; ", "\n") + "\n\nRestart the game via Sider.",
            )
        except Exception as exc:
            QMessageBox.critical(self, "FL26 pack modules", str(exc))

    def _write_world_file(self) -> None:
        from ..config import BACKUP_DIR
        from ..core import worldconf

        title = "Promotion and relegation of new leagues"
        sess = self.session
        sdir = sess.profile.sider_dir
        if not sdir or not os.path.isdir(sdir):
            QMessageBox.warning(self, title, "Configure SiderAddons folder first in File > Game & Sider folders.")
            return
        ours = worldconf.our_leagues(sess.db)
        if not ours:
            QMessageBox.information(self, title, "This database has no leagues created with the editor.")
            return
        if not os.path.isfile(os.path.join(sdir, "modules", "fl26chain.lua")):
            QMessageBox.warning(self, title, "Install the FL26 pack modules first (Tools > Sider modules).")
            return
        names = "\n".join("- " + sess.db.competitions[c].display_name("en") for c in ours)
        ans = QMessageBox.question(
            self, title,
            "Write these leagues into SiderAddons\\modules\\fl26world.txt?\n\n" + names + "\n\n"
            "With this file the modules register the leagues in every season and move clubs up and down between "
            "linked divisions. From then on it is kept up to date on every save. To go back, delete the file.\n\n"
            "It takes effect in a NEW Master League.")
        if ans != QMessageBox.StandardButton.Yes:
            return
        try:
            path, done = worldconf.create(sess.db, sdir, backup_root=os.path.join(BACKUP_DIR, sess.profile.game_id))
            QMessageBox.information(self, title, f"{len(done)} league(s) written to:\n{path}\n\n"
                                    "Save the database too (File > Save) and restart the game via Sider.")
        except Exception as exc:
            QMessageBox.critical(self, title, str(exc))

    def _install_all_modules(self) -> None:
        """One click: every Sider module this editor knows, so a clean install works like the main one."""
        from ..config import BACKUP_DIR
        from ..core import kitreg, leagueflags, menuorder
        from ..core.session import ensure_sider_livecpk_root

        sess = self.session
        sdir = sess.profile.sider_dir
        if not sdir or not os.path.isdir(sdir):
            QMessageBox.warning(self, "Add all modules", "Configure SiderAddons folder first in File > Game & Sider folders.")
            return
        ans = QMessageBox.question(
            self,
            "Add all modules",
            f"Install into {sdir}:\n"
            "1. FL 2027 New Leagues Engine (fl26caps, regs2000, hdr255, slots465)\n"
            "2. the FL26 pack modules of FL Mod Studio 0.5.0 (chain, clubs, comptab, swiss, regen... and their .dll)\n"
            "3. flflags.lua (league flags) and flmenuorder.lua (league order) for this database\n"
            "4. the editor's livecpk folder first in sider.ini\n"
            "5. UniformParameter.bin entries for clubs with Kitserver kits\n\n"
            "Everything is backed up first. Modules an older EZ EDITOR installed are updated, files of any other "
            "version are left alone, and in sider.ini only the fl26 lines are put in their load order. "
            "If an antivirus deletes the .dll files, add SiderAddons to its exclusions.",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        bdir = os.path.join(BACKUP_DIR, sess.profile.game_id)
        lines: list[str] = []
        errors: list[str] = []

        def step(label: str, fn) -> None:
            try:
                lines.append(f"OK  {label}: {fn()}")
            except Exception as exc:  # noqa: BLE001 - report every step, keep going
                errors.append(f"FAIL {label}: {exc}")

        step("New Leagues Engine", lambda: install_fl27_leagues_engine(sdir, backup_root=bdir).summary())
        step("FL26 pack", lambda: install_fl27_pack_modules(sdir, backup_root=bdir).summary())
        step("livecpk root", lambda: ensure_sider_livecpk_root(sdir, sess.profile.output_livecpk_name, bdir))
        step("flflags.lua", lambda: leagueflags.install(sess.db, sdir, backup_root=bdir) or "nothing needed")
        step("flmenuorder.lua", lambda: menuorder.install(sess.db, sdir, backup_root=bdir) or "nothing needed")
        step("kits", lambda: f"{len(kitreg.repair_all(sess))} clubs registered")
        msg = "\n".join(lines + errors)
        self.statusBar().showMessage("Add all modules: " + ("done" if not errors else "finished with errors"))
        QMessageBox.information(self, "Add all modules", msg + "\n\nRestart the game via Sider.")

    def _install_fl27_engine(self) -> None:
        sdir = self.session.profile.sider_dir
        if not sdir or not os.path.isdir(sdir):
            QMessageBox.warning(self, "FL 2027 Engine", "Configure SiderAddons folder first in File > Game & Sider folders.")
            return
        ans = QMessageBox.question(
            self,
            "Install FL 2027 New Leagues Engine",
            "Install the capacity modules of FL Mod Studio 0.5.0 (by Matozanato and team)\n"
            "(fl26caps.lua, fl26regs2000.lua, fl26hdr255.lua, fl26slots465.lua)\n"
            f"into:\n{sdir}\\modules\n\nand register them in sider.ini (with backup)?\n\n"
            "This unlocks 8,000 teams, 2,000 regulations, 465 competition slots and custom league IDs (150+) in FL_2027.exe.",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        try:
            from ..config import BACKUP_DIR
            bdir = os.path.join(BACKUP_DIR, self.session.profile.game_id)
            res = install_fl27_leagues_engine(sdir, backup_root=bdir)
            QMessageBox.information(
                self,
                "FL 2027 Engine Installed",
                res.summary().replace("; ", "\n")
                + "\n\nLaunch the game via FL 2027 start.exe (with Sider).",
            )
        except Exception as exc:
            QMessageBox.critical(self, "FL 2027 Engine", str(exc))

    def _open_subs_rule(self) -> None:
        from ..config import BACKUP_DIR
        from .subs_dialog import SubsRuleDialog

        sdir = self.session.profile.sider_dir
        if not sdir or not os.path.isdir(sdir):
            QMessageBox.warning(self, "Substitutions", "Configure Sider folder first in File > Game & Sider folders.")
            return
        SubsRuleDialog(sdir, os.path.join(BACKUP_DIR, self.session.profile.game_id), self).exec()

    def _save_livecpk(self) -> None:
        if not self._confirm_outside_changes():
            return
        try:
            overridden = self.session.players_overridden_by_game()
            written = self.session.save_livecpk()
            if not written:
                QMessageBox.information(self, "Save", "No pending database changes.")
                return
            self._update_title_and_status()
            QMessageBox.information(
                self,
                "Save",
                "Saved to Sider livecpk:\n" + "\n".join(written) + self._overridden_note(overridden),
            )
        except Exception as exc:
            QMessageBox.critical(self, "Save", str(exc))

    def _players_pending_note(self) -> str:
        """Player data lives in Player.bin, so 'EDIT00000000 only' never saves it."""
        if "Player" not in self.session.db.dirty_tables:
            return ""
        return "\n\nPlayer changes are not part of this file: save them with File > Save (Player.bin in Sider)."

    def _overridden_note(self, names: list[str]) -> str:
        if not names:
            return ""
        shown = ", ".join(names[:10]) + (f" and {len(names) - 10} more" if len(names) > 10 else "")
        return (
            "\n\nThese players were also edited inside the game, and the game uses that version, not this one: "
            f"{shown}."
        )

    def _save_edit(self) -> None:
        if not self._confirm_outside_changes():
            return
        try:
            dst = self.session.save_edit_file()
            self._update_title_and_status()
            QMessageBox.information(self, "Save", f"Saved EDIT00000000:\n{dst}" + self._players_pending_note())
        except Exception as exc:
            QMessageBox.critical(self, "Save", str(exc))

    def _save_edit_as(self) -> None:
        if self.session.edit_file is None:
            return
        dst, _ = QFileDialog.getSaveFileName(self, "Save EDIT00000000 as", self.session.edit_file.path)
        if not dst:
            return
        try:
            saved = self.session.save_edit_file(dst)
            self._update_title_and_status()
            QMessageBox.information(self, "Save as", f"Saved EDIT00000000:\n{saved}" + self._players_pending_note())
        except Exception as exc:
            QMessageBox.critical(self, "Save as", str(exc))

    def _save_both(self) -> None:
        lines = []
        overridden = self.session.players_overridden_by_game()
        if not self._confirm_outside_changes():
            return
        try:
            self.session.check_save()
            if self.session.db.dirty_tables:
                written = self.session.save_livecpk()
                lines.extend(written)
            else:
                written = []
            if self.session.edit_file is not None and self.session.edit_file_dirty:
                lines.append(self.session.save_edit_file())
            self._update_title_and_status()
            if not lines:
                QMessageBox.information(self, "Save", "No pending changes to save.")
            else:
                QMessageBox.information(self, "Save", "Saved:\n" + "\n".join(lines) + self._overridden_note(overridden))
        except Exception as exc:
            QMessageBox.critical(self, "Save", str(exc))

    def _decrypt_save(self) -> None:
        kf = self.session.profile.key_file
        if not kf or not os.path.isfile(kf):
            kf, _ = QFileDialog.getOpenFileName(self, "Select fl_key.bin / decrypter key")
            if not kf:
                return
        src, _ = QFileDialog.getOpenFileName(self, "Select encrypted save file (EDIT00000000 / SYSTEM00000000)")
        if not src:
            return
        dst, _ = QFileDialog.getSaveFileName(self, "Save decrypted file", src + ".dec")
        if not dst:
            return
        try:
            with open(kf, "rb") as fh:
                key_blob = fh.read()
            n = decrypt_save_file(src, dst, key_blob)
            QMessageBox.information(self, "Decrypt save file", f"Decrypted {n:,} bytes to:\n{dst}")
        except Exception as exc:
            QMessageBox.critical(self, "Decrypt save file", str(exc))

    def _encrypt_save(self) -> None:
        kf = self.session.profile.key_file
        if not kf or not os.path.isfile(kf):
            kf, _ = QFileDialog.getOpenFileName(self, "Select fl_key.bin / decrypter key")
            if not kf:
                return
        dec_src, _ = QFileDialog.getOpenFileName(self, "Select decrypted .dec file")
        if not dec_src:
            return
        tpl, _ = QFileDialog.getOpenFileName(self, "Select original encrypted save file (for headers)")
        if not tpl:
            return
        dst, _ = QFileDialog.getSaveFileName(self, "Save encrypted file", tpl + ".new")
        if not dst:
            return
        try:
            with open(kf, "rb") as fh:
                key_blob = fh.read()
            n = encrypt_save_file(dec_src, tpl, dst, key_blob)
            QMessageBox.information(self, "Encrypt save file", f"Encrypted {n:,} bytes to:\n{dst}")
        except Exception as exc:
            QMessageBox.critical(self, "Encrypt save file", str(exc))

    def _open_settings(self) -> None:
        dlg = SettingsDialog(self.config, self.session.profile, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.config.save()
            self._reload_session()

    def _reload_session(self) -> None:
        self.teams_tab.stop_background()
        try:
            self.session = EditorSession(self.session.profile)
        except Exception as exc:
            QMessageBox.critical(self, "Reload", str(exc))
            return
        self._build_menus()
        self._build_central()
        self._update_title_and_status()
        self._show_sync_note()

    def _change_lang(self, lang: str) -> None:
        self.config.language = lang
        set_language(lang)
        self.config.save()
        self.teams_tab.refresh()
        self.cups_tab.refresh()
        self._update_title_and_status()

    def _request_switch_game(self) -> None:
        if self.session.is_dirty:
            if QMessageBox.question(
                self, "Unsaved changes", "Discard unsaved changes and switch game?"
            ) != QMessageBox.StandardButton.Yes:
                return
        self.teams_tab.stop_background()
        self.switch_game_requested.emit()

    def _show_about(self) -> None:
        QMessageBox.about(
            self,
            "About",
            f"<b>EZ EDITOR v{__version__}</b><br><br>"
            "Port of <b>PES Editor 2013 AIo</b> (PES-GANG/PES-13-EDITOR) to SP Football Life 2027 & PES 2021.<br>"
            "Built on the technical foundations of FL Mod Studio and blue41 PES2021 Mod Studio.<br><br>"
            "Safe by design: never modifies original CPK files; writes to Sider livecpk and/or EDIT00000000 with automatic backups.",
        )

    def closeEvent(self, event) -> None:
        if self.session.is_dirty:
            if QMessageBox.question(
                self, "Exit", "You have unsaved changes. Exit anyway?"
            ) != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        self.teams_tab.stop_background()
        super().closeEvent(event)

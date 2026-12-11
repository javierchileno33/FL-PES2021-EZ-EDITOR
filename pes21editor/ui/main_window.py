"""Main editor window — modeled directly on PES-13-EDITOR's `Editor.java`.

Exact 3-tab structure:
  - Teams (flat grouped list + Team view with inline Squad + inline LeaguePanel)
  - Transfers (two side-by-side lists with >>, <<, <->, Release)
  - Cups (sub-tabs: menu cups, Master League cups, leagues — name, logo & teams)
"""

import os

from PySide6.QtCore import Qt, QUrl, Signal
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
from ..core.session import EditorSession, install_fl27_leagues_engine, install_fl27_pack_modules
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

        # Tools menu (matching PES-13-EDITOR)
        m_tools = mb.addMenu("Tools")
        act_sel = QAction("Team selection: add / remove teams...", self)
        act_sel.triggered.connect(lambda: self._open_selection(None))
        m_tools.addAction(act_sel)

        act_new_team = QAction("Create new team...", self)
        act_new_team.triggered.connect(self._open_new_team)
        m_tools.addAction(act_new_team)

        act_new_league = QAction("Create new league...", self)
        act_new_league.triggered.connect(self._open_new_league)
        m_tools.addAction(act_new_league)

        m_tools.addSeparator()
        act_settings = QAction("Game & Sider folders (Settings)...", self)
        act_settings.triggered.connect(self._open_settings)
        m_tools.addAction(act_settings)

        act_fix_xi = QAction("Fix starting XIs of all teams (best XI per formation)...", self)
        act_fix_xi.triggered.connect(self._fix_starting_elevens)
        m_tools.addAction(act_fix_xi)

        act_fix_kits = QAction("Fix kits of new clubs (UniformParameter.bin)...", self)
        act_fix_kits.triggered.connect(self._fix_new_club_kits)
        m_tools.addAction(act_fix_kits)

        act_all = QAction("Add ALL modules (engine + FL26 pack + flags + menu order + kits)...", self)
        act_all.triggered.connect(self._install_all_modules)
        m_tools.addAction(act_all)

        act_lua_eng = QAction("Install FL 2027 New Leagues Engine (Sider Lua)...", self)
        act_lua_eng.triggered.connect(self._install_fl27_engine)
        m_tools.addAction(act_lua_eng)

        act_pack = QAction("Install FL26 pack modules (all fl26*.lua / .dll)...", self)
        act_pack.triggered.connect(self._install_fl27_pack)
        m_tools.addAction(act_pack)

        m_tools.addSeparator()
        act_dec = QAction("Decrypt a save file...", self)
        act_dec.triggered.connect(self._decrypt_save)
        m_tools.addAction(act_dec)

        act_enc = QAction("Encrypt a save file...", self)
        act_enc.triggered.connect(self._encrypt_save)
        m_tools.addAction(act_enc)

        m_tools.addSeparator()
        m_lang = m_tools.addMenu("Language")
        act_en = QAction("English", self)
        act_en.triggered.connect(lambda: self._change_lang("en"))
        act_es = QAction("Español", self)
        act_es.triggered.connect(lambda: self._change_lang("es"))
        m_lang.addAction(act_en)
        m_lang.addAction(act_es)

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
            f"EDIT00000000 active ({self.session.edit_file.edited_player_count} edited)"
            if self.session.edit_file is not None
            else "EDIT00000000 not loaded"
        )
        status = (
            f" {len(db.teams)} teams  |  {len(db.players)} players  |  "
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
        if self.session.edit_file is not None:
            ans = QMessageBox.question(
                self,
                "Fix starting XIs",
                "EDIT00000000 is loaded: its Game Plans already hold the lineups, and changing the "
                "PlayerAssignment order can mix them up.\n\nFix the PlayerAssignment order anyway?",
            )
            if ans != QMessageBox.StandardButton.Yes:
                return
        n = db.fix_starting_elevens()
        self._update_title_and_status()
        QMessageBox.information(
            self,
            "Fix starting XIs",
            f"{n} teams now list their best XI for their formation first.\n\nSave to write PlayerAssignment.bin.",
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

    def _install_fl27_pack(self) -> None:
        sdir = self.session.profile.sider_dir
        if not sdir or not os.path.isdir(sdir):
            QMessageBox.warning(self, "FL26 pack modules", "Configure SiderAddons folder first in Tools > Settings.")
            return
        ans = QMessageBox.question(
            self,
            "Install FL26 pack modules",
            "Copy the bundled FL26 pack modules (fl26chain, fl26clubs, fl26comptab, fl26swiss, fl26regen, ... and\n"
            f"their .dll files) into:\n{sdir}\\modules\n\nand register the missing ones in sider.ini (with backup)?\n\n"
            "Modules or lines already there are never overwritten, removed or reordered. If an antivirus deletes the\n"
            ".dll files, add the SiderAddons folder to its exclusions first.",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        try:
            from ..config import BACKUP_DIR
            bdir = os.path.join(BACKUP_DIR, self.session.profile.game_id)
            copied, registered = install_fl27_pack_modules(sdir, backup_root=bdir)
            QMessageBox.information(
                self,
                "FL26 pack modules",
                f"Copied {len(copied)} new file(s) and registered {len(registered)} module(s) in sider.ini.\n"
                + ("\nRegistered:\n" + "\n".join(registered) if registered else "\nNothing new to register."),
            )
        except Exception as exc:
            QMessageBox.critical(self, "FL26 pack modules", str(exc))

    def _install_all_modules(self) -> None:
        """One click: every Sider module this editor knows, so a clean install works like the main one."""
        from ..config import BACKUP_DIR
        from ..core import kitreg, leagueflags, menuorder
        from ..core.session import ensure_sider_livecpk_root

        sess = self.session
        sdir = sess.profile.sider_dir
        if not sdir or not os.path.isdir(sdir):
            QMessageBox.warning(self, "Add all modules", "Configure SiderAddons folder first in Tools > Settings.")
            return
        ans = QMessageBox.question(
            self,
            "Add all modules",
            f"Install into {sdir}:\n"
            "1. FL 2027 New Leagues Engine (fl26caps, regs2000, hdr255, slots465)\n"
            "2. the 42 FL26 pack modules (chain, clubs, comptab, swiss, regen... and their .dll)\n"
            "3. flflags.lua (league flags) and flmenuorder.lua (league order) for this database\n"
            "4. the editor's livecpk folder first in sider.ini\n"
            "5. UniformParameter.bin entries for clubs with Kitserver kits\n\n"
            "sider.ini is backed up first; existing pack files are never overwritten, and no line is "
            "removed or reordered. If an antivirus deletes the .dll files, add SiderAddons to its exclusions.",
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

        step("New Leagues Engine", lambda: f"{len(install_fl27_leagues_engine(sdir, backup_root=bdir))} files")
        step("FL26 pack", lambda: "{} files copied, {} registered".format(*map(len, install_fl27_pack_modules(sdir, backup_root=bdir))))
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
            QMessageBox.warning(self, "FL 2027 Engine", "Configure SiderAddons folder first in Tools > Settings.")
            return
        ans = QMessageBox.question(
            self,
            "Install FL 2027 New Leagues Engine",
            "Install Matozanato's MIT-licensed Sider Lua expansion modules\n"
            "(fl26caps.lua, fl26regs2000.lua, fl26hdr255.lua, fl26slots465.lua)\n"
            f"into:\n{sdir}\\modules\n\nand register them in sider.ini (with backup)?\n\n"
            "This unlocks 8,000 teams, 2,000 regulations, 465 competition slots and custom league IDs (150+) in FL_2027.exe.",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        try:
            from ..config import BACKUP_DIR
            bdir = os.path.join(BACKUP_DIR, self.session.profile.game_id)
            installed = install_fl27_leagues_engine(sdir, backup_root=bdir)
            QMessageBox.information(
                self,
                "FL 2027 Engine Installed",
                f"Installed {len(installed)} Sider Lua modules and updated sider.ini:\n"
                + "\n".join(os.path.basename(p) for p in installed)
                + "\n\nLaunch the game via FL 2027 start.exe (with Sider).",
            )
        except Exception as exc:
            QMessageBox.critical(self, "FL 2027 Engine", str(exc))

    def _save_livecpk(self) -> None:
        try:
            written = self.session.save_livecpk()
            if not written:
                QMessageBox.information(self, "Save", "No pending database changes.")
                return
            self._update_title_and_status()
            QMessageBox.information(
                self,
                "Save",
                "Saved to Sider livecpk:\n" + "\n".join(written),
            )
        except Exception as exc:
            QMessageBox.critical(self, "Save", str(exc))

    def _save_edit(self) -> None:
        try:
            dst = self.session.save_edit_file()
            self._update_title_and_status()
            QMessageBox.information(self, "Save", f"Saved EDIT00000000:\n{dst}")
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
            QMessageBox.information(self, "Save as", f"Saved EDIT00000000:\n{saved}")
        except Exception as exc:
            QMessageBox.critical(self, "Save as", str(exc))

    def _save_both(self) -> None:
        lines = []
        try:
            if self.session.db.dirty_tables:
                written = self.session.save_livecpk()
                lines.extend(written)
            else:
                written = []
            if self.session.edit_file is not None and (
                self.session.modified_players
                or self.session.modified_teams
                or self.session.modified_squads
                or self.session.modified_tactics
            ):
                lines.append(self.session.save_edit_file())
            self._update_title_and_status()
            if not lines:
                QMessageBox.information(self, "Save", "No pending changes to save.")
            else:
                QMessageBox.information(self, "Save", "Saved:\n" + "\n".join(lines))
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

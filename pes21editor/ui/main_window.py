"""Main editor window with Teams/Leagues, Players, and Kits tabs + safe hybrid saving."""

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QDialog,
    QMainWindow,
    QMessageBox,
    QStatusBar,
    QTabWidget,
)

from .. import __version__
from ..config import AppConfig
from ..core.session import EditorSession
from ..i18n import set_language, tr
from .kits_tab import KitsTab
from .players_tab import PlayersTab
from .settings_dialog import SettingsDialog
from .squad_dialog import SquadDialog
from .teams_tab import TeamsTab


class MainWindow(QMainWindow):
    switch_game_requested = Signal()

    def __init__(self, config: AppConfig, session: EditorSession, parent=None):
        super().__init__(parent)
        self.config = config
        self.session = session
        self.resize(1160, 720)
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

        # File
        m_file = mb.addMenu(tr("menu_file"))
        act_switch = QAction(tr("menu_switch_game"), self)
        act_switch.triggered.connect(self._request_switch_game)
        m_file.addAction(act_switch)
        m_file.addSeparator()

        act_save_live = QAction(tr("menu_save_livecpk"), self)
        act_save_live.triggered.connect(self._save_livecpk)
        m_file.addAction(act_save_live)

        act_save_edit = QAction(tr("menu_save_edit"), self)
        act_save_edit.setEnabled(self.session.edit_file is not None)
        act_save_edit.triggered.connect(self._save_edit)
        m_file.addAction(act_save_edit)

        act_save_both = QAction(tr("menu_save_both"), self)
        act_save_both.setShortcut("Ctrl+S")
        act_save_both.triggered.connect(self._save_both)
        m_file.addAction(act_save_both)

        m_file.addSeparator()
        act_reload = QAction(tr("menu_reload"), self)
        act_reload.setShortcut("F5")
        act_reload.triggered.connect(self._reload_session)
        m_file.addAction(act_reload)

        m_file.addSeparator()
        act_exit = QAction(tr("menu_exit"), self)
        act_exit.triggered.connect(self.close)
        m_file.addAction(act_exit)

        # Tools
        m_tools = mb.addMenu(tr("menu_tools"))
        act_settings = QAction(tr("menu_settings"), self)
        act_settings.triggered.connect(self._open_settings)
        m_tools.addAction(act_settings)

        m_lang = m_tools.addMenu(tr("menu_language"))
        act_es = QAction("Español", self)
        act_es.triggered.connect(lambda: self._change_lang("es"))
        act_en = QAction("English", self)
        act_en.triggered.connect(lambda: self._change_lang("en"))
        m_lang.addAction(act_es)
        m_lang.addAction(act_en)

        # Help
        m_help = mb.addMenu(tr("menu_help"))
        act_about = QAction(tr("menu_about"), self)
        act_about.triggered.connect(self._show_about)
        m_help.addAction(act_about)

    def _build_central(self) -> None:
        self.tabs = QTabWidget()
        self.teams_tab = TeamsTab(self.session)
        self.players_tab = PlayersTab(self.session)
        self.kits_tab = KitsTab(self.session)

        self.teams_tab.open_squad_requested.connect(self._open_squad)
        self.teams_tab.open_kits_requested.connect(self._open_kits)
        self.teams_tab.data_changed.connect(self._on_data_changed)
        self.players_tab.data_changed.connect(self._on_data_changed)

        self.tabs.addTab(self.teams_tab, tr("tab_teams"))
        self.tabs.addTab(self.players_tab, tr("tab_players"))
        self.tabs.addTab(self.kits_tab, tr("tab_kits"))
        self.setCentralWidget(self.tabs)
        self.setStatusBar(QStatusBar())

    def _update_title_and_status(self) -> None:
        dirty_mark = " *" if self.session.is_dirty else ""
        self.setWindowTitle(
            f"{tr('app_title')} v{__version__} — {self._game_display_name()}{dirty_mark}"
        )
        db = self.session.db
        edit_txt = (
            tr("edit_overlay_active", count=self.session.edit_file.edited_player_count)
            if self.session.edit_file is not None
            else tr("edit_overlay_none")
        )
        db_src = db.describe_source()
        status = tr(
            "status_ready",
            teams=len(db.teams),
            players=len(db.players),
            leagues=len(db.competitions),
            source=f"{db_src}  •  {edit_txt}",
        )
        if self.session.is_dirty:
            status = f"[{tr('status_dirty')}]  " + status
        self.statusBar().showMessage(status)

    def _on_data_changed(self) -> None:
        self._update_title_and_status()

    def _open_squad(self, team_id: int) -> None:
        dlg = SquadDialog(self.session, team_id, self)
        dlg.exec()
        if dlg.changed:
            self.teams_tab.refresh()
            self.players_tab.refresh()
            self._update_title_and_status()

    def _open_kits(self, team_id: int) -> None:
        self.tabs.setCurrentWidget(self.kits_tab)
        self.kits_tab.select_team(team_id)

    def _save_livecpk(self) -> None:
        try:
            written = self.session.save_livecpk()
            if not written:
                QMessageBox.information(self, tr("msg_info"), "No hay cambios de base de datos pendientes.")
                return
            details = "\n".join(written) + "\n\n" + tr("msg_backup_note")
            QMessageBox.information(self, tr("msg_info"), tr("msg_saved_ok", details=details))
            self._update_title_and_status()
        except Exception as exc:
            QMessageBox.critical(self, tr("msg_error"), str(exc))

    def _save_edit(self) -> None:
        try:
            saved = self.session.save_edit_file()
            details = f"{saved}\n\n{tr('msg_backup_note')}"
            QMessageBox.information(self, tr("msg_info"), tr("msg_saved_ok", details=details))
            self._update_title_and_status()
        except Exception as exc:
            QMessageBox.critical(self, tr("msg_error"), str(exc))

    def _save_both(self) -> None:
        msgs = []
        try:
            if self.session.db.dirty_tables:
                written = self.session.save_livecpk()
                msgs.extend(written)
            if self.session.edit_file is not None and (
                self.session.modified_players
                or self.session.modified_teams
                or self.session.modified_squads
                or self.session.modified_tactics
            ):
                msgs.append(self.session.save_edit_file())
            if not msgs:
                QMessageBox.information(self, tr("msg_info"), "No hay cambios pendientes.")
                return
            details = "\n".join(msgs) + "\n\n" + tr("msg_backup_note")
            QMessageBox.information(self, tr("msg_info"), tr("msg_saved_ok", details=details))
            self._update_title_and_status()
        except Exception as exc:
            QMessageBox.critical(self, tr("msg_error"), str(exc))

    def _reload_session(self) -> None:
        if self.session.is_dirty:
            ans = QMessageBox.question(self, tr("msg_confirm"), tr("msg_unsaved"))
            if ans != QMessageBox.StandardButton.Yes:
                return
        try:
            self.session = EditorSession(self.session.profile)
            self._build_menus()
            self._build_central()
            self._update_title_and_status()
        except Exception as exc:
            QMessageBox.critical(self, tr("msg_error"), str(exc))

    def _open_settings(self) -> None:
        dlg = SettingsDialog(self.config, self.session.profile, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._build_menus()
            self._update_title_and_status()

    def _change_lang(self, lang: str) -> None:
        if lang != self.config.language:
            self.config.language = lang
            set_language(lang)
            self.config.save()
            self._build_menus()
            self._build_central()
            self._update_title_and_status()

    def _request_switch_game(self) -> None:
        if self.session.is_dirty:
            ans = QMessageBox.question(self, tr("msg_confirm"), tr("msg_unsaved"))
            if ans != QMessageBox.StandardButton.Yes:
                return
        self.switch_game_requested.emit()

    def _show_about(self) -> None:
        QMessageBox.information(self, tr("menu_about"), tr("about_text", version=__version__))

    def closeEvent(self, event) -> None:
        if self.session.is_dirty:
            ans = QMessageBox.question(self, tr("msg_confirm"), tr("msg_unsaved"))
            if ans != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        if hasattr(self, "teams_tab"):
            self.teams_tab._stop_loader()
        event.accept()

"""Startup Game Selector dialog (SP Football Life 2027, SP Football Life 2026, eFootball PES 2021)."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from .. import __version__
from ..config import AppConfig
from ..i18n import set_language, tr
from .settings_dialog import SettingsDialog


class GameSelectorDialog(QDialog):
    """Shown on startup so the user picks Football Life (year) or PES 2021."""

    def __init__(self, config: AppConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self.selected_game_id: str | None = None
        self.setMinimumSize(680, 480)
        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(24, 20, 24, 20)
        self._root.setSpacing(14)
        self._build_ui()

    def _clear_layout(self, layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
            elif item.layout() is not None:
                self._clear_layout(item.layout())

    def _build_ui(self) -> None:
        self._clear_layout(self._root)
        self.setWindowTitle(tr("selector_title"))

        # Top bar: Title + Language picker
        top = QHBoxLayout()
        title_box = QVBoxLayout()
        lbl_title = QLabel(f"{tr('app_title')}  v{__version__}")
        lbl_title.setStyleSheet("font-size: 18px; font-weight: 700; color: #111111;")
        lbl_sub = QLabel(tr("selector_subtitle"))
        lbl_sub.setStyleSheet("color: #444444;")
        lbl_sub.setWordWrap(True)
        title_box.addWidget(lbl_title)
        title_box.addWidget(lbl_sub)
        top.addLayout(title_box, 1)

        cmb_lang = QComboBox()
        cmb_lang.addItem("Español", "es")
        cmb_lang.addItem("English", "en")
        idx = cmb_lang.findData(self.config.language)
        if idx >= 0:
            cmb_lang.setCurrentIndex(idx)
        cmb_lang.currentIndexChanged.connect(lambda: self._switch_lang(cmb_lang.currentData()))
        top.addWidget(cmb_lang, 0, Qt.AlignmentFlag.AlignTop)
        self._root.addLayout(top)

        # Game cards
        cards_spec = [
            ("fl2027", tr("game_fl27"), tr("game_fl27_desc"), True),
            ("fl2026", tr("game_fl26"), tr("game_fl26_desc"), True),
            ("pes2021", tr("game_pes21"), tr("game_pes21_desc"), False),
        ]
        for gid, title, desc, enabled in cards_spec:
            self._root.addWidget(self._make_card(gid, title, desc, enabled))

        self._root.addStretch()

        bottom = QHBoxLayout()
        bottom.addStretch()
        btn_close = QPushButton(tr("btn_close"))
        btn_close.clicked.connect(self.reject)
        bottom.addWidget(btn_close)
        self._root.addLayout(bottom)

    def _make_card(self, gid: str, title: str, desc: str, enabled: bool) -> QFrame:
        prof = self.config.get_profile(gid)
        card = QFrame()
        card.setObjectName("Card")
        card.setStyleSheet("QFrame#Card { background-color: #ffffff; border: 1px solid #c0c0c0; border-radius: 4px; }")
        row = QHBoxLayout(card)
        row.setContentsMargins(14, 12, 14, 12)
        row.setSpacing(12)

        info = QVBoxLayout()
        info.setSpacing(4)
        hdr = QHBoxLayout()
        lbl_t = QLabel(title)
        lbl_t.setStyleSheet("font-size: 14px; font-weight: 700; color: #111111; background: transparent;")
        hdr.addWidget(lbl_t)

        badge = QLabel()
        if not enabled:
            badge.setText(tr("status_coming_soon"))
            badge.setStyleSheet(
                "background-color: #fff3cd; color: #856404; padding: 2px 8px; border-radius: 8px; font-size: 11px; font-weight: 600;"
            )
        elif prof.is_configured():
            badge.setText(tr("status_detected"))
            badge.setStyleSheet(
                "background-color: #d4edda; color: #155724; padding: 2px 8px; border-radius: 8px; font-size: 11px; font-weight: 600;"
            )
        else:
            badge.setText(tr("status_not_found"))
            badge.setStyleSheet(
                "background-color: #f8d7da; color: #721c24; padding: 2px 8px; border-radius: 8px; font-size: 11px; font-weight: 600;"
            )
        hdr.addWidget(badge)
        hdr.addStretch()
        info.addLayout(hdr)

        lbl_d = QLabel(desc)
        lbl_d.setStyleSheet("color: #444444; font-size: 12px; background: transparent;")
        lbl_d.setWordWrap(True)
        info.addWidget(lbl_d)

        if prof.game_dir:
            lbl_p = QLabel(prof.game_dir)
            lbl_p.setStyleSheet("color: #005a9e; font-size: 11px; background: transparent;")
            info.addWidget(lbl_p)
        row.addLayout(info, 1)

        actions = QVBoxLayout()
        actions.setSpacing(6)
        btn_open = QPushButton(tr("btn_open"))
        btn_open.setObjectName("Primary" if enabled and prof.is_configured() else "")
        btn_open.setEnabled(enabled and prof.is_configured())
        btn_open.clicked.connect(lambda: self._open_game(gid))

        btn_cfg = QPushButton(tr("btn_configure"))
        btn_cfg.clicked.connect(lambda: self._configure_game(gid))

        actions.addWidget(btn_open)
        actions.addWidget(btn_cfg)
        row.addLayout(actions)
        return card

    def _switch_lang(self, lang: str) -> None:
        if lang and lang != self.config.language:
            self.config.language = lang
            set_language(lang)
            self.config.save()
            self._build_ui()

    def _configure_game(self, gid: str) -> None:
        prof = self.config.get_profile(gid)
        dlg = SettingsDialog(self.config, prof, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._build_ui()

    def _open_game(self, gid: str) -> None:
        prof = self.config.get_profile(gid)
        if not prof.is_configured():
            QMessageBox.warning(self, tr("msg_error"), tr("status_not_found"))
            return
        self.selected_game_id = gid
        self.config.last_game = gid
        self.config.save()
        self.accept()

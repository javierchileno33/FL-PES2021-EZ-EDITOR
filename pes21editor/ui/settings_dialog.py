"""Settings & folders configuration dialog for a GameProfile + app language."""

import os

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..config import AppConfig, GameProfile, auto_detect_profile
from ..i18n import set_language, tr


class SettingsDialog(QDialog):
    def __init__(self, config: AppConfig, profile: GameProfile, parent=None):
        super().__init__(parent)
        self.config = config
        self.profile = profile
        self.setWindowTitle(tr("settings_title"))
        self.setMinimumWidth(620)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self.ed_game = self._dir_row(profile.game_dir)
        self.ed_sider = self._dir_row(profile.sider_dir)
        self.ed_pesdb = self._dir_row(profile.pesdb_dir)
        self.ed_edit = self._file_row(profile.edit_file, "EDIT00000000 (*)")
        self.ed_key = self._file_row(profile.key_file, "Key / Decrypter (*.bin *.exe *)")
        self.ed_out = QLineEdit(profile.output_livecpk_name)

        self.cmb_lang = QComboBox()
        self.cmb_lang.addItem("Español", "es")
        self.cmb_lang.addItem("English", "en")
        idx = self.cmb_lang.findData(config.language)
        if idx >= 0:
            self.cmb_lang.setCurrentIndex(idx)

        form.addRow(tr("lbl_game_dir"), self.ed_game[0])
        form.addRow(tr("lbl_sider_dir"), self.ed_sider[0])
        form.addRow(tr("lbl_pesdb_dir"), self.ed_pesdb[0])
        form.addRow(tr("lbl_edit_file"), self.ed_edit[0])
        form.addRow(tr("lbl_key_file"), self.ed_key[0])
        form.addRow(tr("lbl_output_root"), self.ed_out)
        form.addRow(tr("lbl_language"), self.cmb_lang)
        layout.addLayout(form)

        btns = QHBoxLayout()
        btn_auto = QPushButton(tr("btn_autodetect"))
        btn_auto.clicked.connect(self._autodetect)
        btns.addWidget(btn_auto)
        btns.addStretch()

        btn_cancel = QPushButton(tr("btn_cancel"))
        btn_cancel.clicked.connect(self.reject)
        btn_ok = QPushButton(tr("btn_apply"))
        btn_ok.setObjectName("Primary")
        btn_ok.clicked.connect(self._apply)
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_ok)
        layout.addLayout(btns)

    def _dir_row(self, initial: str) -> tuple[QWidget, QLineEdit]:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        ed = QLineEdit(initial)
        btn = QPushButton(tr("btn_browse"))
        btn.clicked.connect(lambda: self._pick_dir(ed))
        h.addWidget(ed, 1)
        h.addWidget(btn)
        return w, ed

    def _file_row(self, initial: str, flt: str) -> tuple[QWidget, QLineEdit]:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        ed = QLineEdit(initial)
        btn = QPushButton(tr("btn_browse"))
        btn.clicked.connect(lambda: self._pick_file(ed, flt))
        h.addWidget(ed, 1)
        h.addWidget(btn)
        return w, ed

    def _pick_dir(self, ed: QLineEdit) -> None:
        start = ed.text().strip() or os.path.expanduser("~")
        path = QFileDialog.getExistingDirectory(self, tr("btn_browse"), start)
        if path:
            ed.setText(os.path.normpath(path))

    def _pick_file(self, ed: QLineEdit, flt: str) -> None:
        start = os.path.dirname(ed.text().strip()) if ed.text().strip() else os.path.expanduser("~")
        path, _ = QFileDialog.getOpenFileName(self, tr("btn_browse"), start, flt)
        if path:
            ed.setText(os.path.normpath(path))

    def _autodetect(self) -> None:
        det = auto_detect_profile(self.profile.game_id)
        if det.game_dir:
            self.ed_game[1].setText(det.game_dir)
        if det.sider_dir:
            self.ed_sider[1].setText(det.sider_dir)
        if det.pesdb_dir:
            self.ed_pesdb[1].setText(det.pesdb_dir)
        if det.edit_file:
            self.ed_edit[1].setText(det.edit_file)
        if det.key_file:
            self.ed_key[1].setText(det.key_file)

    def _apply(self) -> None:
        self.profile.game_dir = self.ed_game[1].text().strip()
        self.profile.sider_dir = self.ed_sider[1].text().strip()
        self.profile.pesdb_dir = self.ed_pesdb[1].text().strip()
        self.profile.edit_file = self.ed_edit[1].text().strip()
        self.profile.key_file = self.ed_key[1].text().strip()
        out_name = self.ed_out.text().strip() or "PES21EditorAIo"
        self.profile.output_livecpk_name = out_name

        lang = self.cmb_lang.currentData()
        if lang:
            self.config.language = lang
            set_language(lang)
        self.config.save()
        self.accept()

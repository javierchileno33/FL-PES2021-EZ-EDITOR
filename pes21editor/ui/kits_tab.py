"""Kits viewer & editor tab: inspect Sider + CPK kits, preview FTEX/PNG, export & replace safely."""

import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ..config import BACKUP_DIR
from ..core.kit_preview import render_front_back
from ..core.kits import KitEntry
from ..core.session import EditorSession
from ..i18n import get_language, tr
from .theme import pil_to_qpixmap


class KitsTab(QWidget):
    def __init__(self, session: EditorSession, parent=None):
        super().__init__(parent)
        self.session = session
        self._current_tid: int | None = None
        self._current_entries: list[KitEntry] = []
        self._selected_entry: KitEntry | None = None
        self._view_mode: str = "2d"  # "2d" or "uv"
        self._current_img = None

        root = QHBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(splitter)

        # Left: team search + list
        left = QWidget()
        l_lay = QVBoxLayout(left)
        l_lay.setContentsMargins(0, 0, 6, 0)
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText(tr("search_placeholder"))
        self.ed_search.textChanged.connect(self._populate_teams)
        l_lay.addWidget(self.ed_search)

        self.lst_teams = QListWidget()
        self.lst_teams.currentItemChanged.connect(self._on_team_selected)
        l_lay.addWidget(self.lst_teams, 1)
        splitter.addWidget(left)

        # Middle: kits of selected team
        mid = QWidget()
        m_lay = QVBoxLayout(mid)
        m_lay.setContentsMargins(4, 0, 4, 0)
        self.lbl_team = QLabel(tr("kits_team_select"))
        self.lbl_team.setStyleSheet("font-size: 14px; font-weight: 700; color: #ffffff;")
        m_lay.addWidget(self.lbl_team)

        self.lst_kits = QListWidget()
        self.lst_kits.currentRowChanged.connect(self._on_kit_selected)
        m_lay.addWidget(self.lst_kits, 1)
        splitter.addWidget(mid)

        # Right: texture preview + view mode toggle + actions
        right = QFrame()
        right.setObjectName("Card")
        r_lay = QVBoxLayout(right)
        r_lay.setContentsMargins(16, 16, 16, 16)
        r_lay.setSpacing(10)

        mode_bar = QHBoxLayout()
        self.btn_mode_2d = QPushButton(tr("kits_view_2d"))
        self.btn_mode_2d.setCheckable(True)
        self.btn_mode_2d.setChecked(True)
        self.btn_mode_2d.clicked.connect(lambda: self._set_view_mode("2d"))
        self.btn_mode_uv = QPushButton(tr("kits_view_uv"))
        self.btn_mode_uv.setCheckable(True)
        self.btn_mode_uv.clicked.connect(lambda: self._set_view_mode("uv"))
        mode_bar.addWidget(self.btn_mode_2d)
        mode_bar.addWidget(self.btn_mode_uv)
        mode_bar.addStretch()
        r_lay.addLayout(mode_bar)

        self.lbl_preview = QLabel(tr("kits_team_select"))
        self.lbl_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_preview.setMinimumSize(480, 380)
        self.lbl_preview.setStyleSheet(
            "background-color: #0f141a; border: 1px solid #2b3441; border-radius: 8px; color: #8b949e;"
        )
        r_lay.addWidget(self.lbl_preview, 1)

        self.lbl_meta = QLabel("")
        self.lbl_meta.setStyleSheet("color: #9aa7b8; font-size: 12px;")
        self.lbl_meta.setWordWrap(True)
        r_lay.addWidget(self.lbl_meta)

        btns = QHBoxLayout()
        self.btn_export = QPushButton(tr("btn_export_png"))
        self.btn_export.setObjectName("Accent")
        self.btn_export.clicked.connect(self._export_png)
        self.btn_replace = QPushButton(tr("btn_replace_png"))
        self.btn_replace.setObjectName("Primary")
        self.btn_replace.clicked.connect(self._replace_png)
        self.btn_open_dir = QPushButton(tr("btn_open_kit_folder"))
        self.btn_open_dir.clicked.connect(self._open_folder)
        btns.addWidget(self.btn_export)
        btns.addWidget(self.btn_replace)
        btns.addWidget(self.btn_open_dir)
        r_lay.addLayout(btns)

        splitter.addWidget(right)
        splitter.setSizes([240, 220, 480])

        self._set_kit_actions_enabled(False)
        self._populate_teams()

    def _set_kit_actions_enabled(self, enabled: bool) -> None:
        self.btn_export.setEnabled(enabled)
        self.btn_replace.setEnabled(enabled)
        self.btn_open_dir.setEnabled(enabled)

    def _populate_teams(self) -> None:
        q = self.ed_search.text().strip().lower()
        self.lst_teams.clear()
        for tid, t in sorted(self.session.db.visible_teams().items(), key=lambda x: x[1].name.lower()):
            if not t.name or t.name.strip() == "-":
                continue
            if q and q not in t.name.lower() and q not in t.short_name.lower() and q != str(tid):
                continue
            it = QListWidgetItem(f"{t.name} ({t.short_name}) [{tid}]")
            it.setData(Qt.ItemDataRole.UserRole, tid)
            self.lst_teams.addItem(it)

    def select_team(self, team_id: int) -> None:
        self.ed_search.clear()
        for i in range(self.lst_teams.count()):
            it = self.lst_teams.item(i)
            if it.data(Qt.ItemDataRole.UserRole) == team_id:
                self.lst_teams.setCurrentRow(i)
                self.lst_teams.scrollToItem(it)
                break

    def _on_team_selected(self, current: QListWidgetItem | None, _prev) -> None:
        if current is None:
            return
        tid = int(current.data(Qt.ItemDataRole.UserRole))
        self._current_tid = tid
        t = self.session.db.teams.get(tid)
        self.lbl_team.setText(f"{t.name} (ID {tid})" if t else f"ID {tid}")

        self.lst_kits.clear()
        self._selected_entry = None
        self._set_kit_actions_enabled(False)
        self._current_entries = self.session.kits.list_kits(tid)
        if not self._current_entries:
            self.lbl_preview.setPixmap(QPixmap())
            self.lbl_preview.setText(tr("kits_no_kits"))
            self.lbl_meta.setText("")
            return

        for entry in self._current_entries:
            src_tag = "Sider" if entry.source == "sider" else entry.where
            self.lst_kits.addItem(f"{entry.label}  [{src_tag}]")
        self.lst_kits.setCurrentRow(0)

    def _set_view_mode(self, mode: str) -> None:
        self._view_mode = mode
        self.btn_mode_2d.setChecked(mode == "2d")
        self.btn_mode_uv.setChecked(mode == "uv")
        self._render_current_preview()

    def _render_current_preview(self) -> None:
        if self._current_img is None:
            return
        if self._view_mode == "2d":
            card = render_front_back(self._current_img, lang=get_language())
            pm = pil_to_qpixmap(card, (660, 460))
        else:
            pm = pil_to_qpixmap(self._current_img, (440, 440))
        self.lbl_preview.setPixmap(pm)

    def _on_kit_selected(self, row: int) -> None:
        if row < 0 or row >= len(self._current_entries):
            self._selected_entry = None
            self._current_img = None
            self._set_kit_actions_enabled(False)
            return
        entry = self._current_entries[row]
        self._selected_entry = entry
        self._set_kit_actions_enabled(True)
        try:
            img = self.session.kits.load_image(entry)
            self._current_img = img
            self._render_current_preview()
            src_desc = tr("kits_source_sider") if entry.source == "sider" else tr("kits_source_game")
            self.lbl_meta.setText(
                f"{entry.label}  •  {img.width}×{img.height}  •  {src_desc}\n"
                f"{entry.tex_name}  ({entry.where})"
            )
        except Exception as exc:
            self._current_img = None
            self.lbl_preview.setPixmap(QPixmap())
            self.lbl_preview.setText(f"{tr('msg_error')}: {exc}")
            self.lbl_meta.setText("")

    def _export_png(self) -> None:
        if self._selected_entry is None:
            return
        default_name = f"{self._selected_entry.team_id}_{self._selected_entry.tex_name}.png"
        dst, _ = QFileDialog.getSaveFileName(self, tr("btn_export_png"), default_name, "PNG (*.png)")
        if not dst:
            return
        try:
            self.session.kits.export_png(self._selected_entry, dst)
            QMessageBox.information(self, tr("msg_info"), f"PNG: {dst}")
        except Exception as exc:
            QMessageBox.critical(self, tr("msg_error"), str(exc))

    def _replace_png(self) -> None:
        if self._selected_entry is None:
            return
        src, _ = QFileDialog.getOpenFileName(
            self, tr("btn_replace_png"), "", "Images (*.png *.dds *.ftex)"
        )
        if not src:
            return
        try:
            bdir = os.path.join(BACKUP_DIR, self.session.profile.game_id, "kits")
            written = self.session.kits.replace_texture_from_png(self._selected_entry, src, bdir)
            # Refresh game_files roots so preview reads new livecpk override if needed
            out_root = self.session.profile.output_livecpk_dir()
            if out_root and os.path.isdir(out_root) and out_root not in self.session.game_files.roots:
                self.session.game_files.roots.insert(0, out_root)
            self._on_kit_selected(self.lst_kits.currentRow())
            QMessageBox.information(
                self,
                tr("msg_info"),
                tr("msg_saved_ok", details=f"{written}\n\n{tr('msg_backup_note')}"),
            )
        except Exception as exc:
            QMessageBox.critical(self, tr("msg_error"), str(exc))

    def _open_folder(self) -> None:
        if self._selected_entry is None:
            return
        if self._selected_entry.disk_path:
            folder = os.path.dirname(self._selected_entry.disk_path)
        else:
            folder = os.path.join(
                self.session.profile.output_livecpk_dir(),
                *os.path.dirname(self._selected_entry.inner_tex_path).split("/"),
            )
            os.makedirs(folder, exist_ok=True)
        if os.path.isdir(folder):
            os.startfile(folder)

"""Team Kits dialog — modeled directly on PES-13-EDITOR's `GameKitsDialog.java`.

One window per team with two tabs:
  1. Game kits (CPK / livecpk)
  2. Sider kits (content/kits)
Each kit has 2D front/back + full UV preview, Export PNG, Import PNG (-> FTEX with backup), and Restore.
"""

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..config import BACKUP_DIR
from ..core.kit_preview import render_front_back
from ..core.kits import KitEntry
from ..core.session import EditorSession
from .theme import pil_to_qpixmap


class _KitSourcePane(QWidget):
    def __init__(self, session: EditorSession, team_id: int, entries: list[KitEntry], note_html: str, parent=None):
        super().__init__(parent)
        self.session = session
        self.team_id = team_id
        self.entries = entries
        self._selected: KitEntry | None = None
        self._view_mode = "2d"
        self._current_img = None

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        lbl_note = QLabel(note_html)
        lbl_note.setWordWrap(True)
        lbl_note.setStyleSheet("color: #333333; padding: 2px 4px;")
        root.addWidget(lbl_note)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(splitter, 1)

        self.lst = QListWidget()
        self.lst.setMinimumWidth(200)
        self.lst.currentRowChanged.connect(self._on_selected)
        for e in entries:
            it = QListWidgetItem(f"{e.label}   [{e.source}]")
            self.lst.addItem(it)
        splitter.addWidget(self.lst)

        right = QWidget()
        r_lay = QVBoxLayout(right)
        r_lay.setContentsMargins(6, 0, 0, 0)
        r_lay.setSpacing(6)

        mode_bar = QHBoxLayout()
        self.btn_2d = QPushButton("2D Preview (Front / Back)")
        self.btn_2d.setCheckable(True)
        self.btn_2d.setChecked(True)
        self.btn_2d.clicked.connect(lambda: self._set_mode("2d"))
        self.btn_uv = QPushButton("Full UV Texture (2048x2048)")
        self.btn_uv.setCheckable(True)
        self.btn_uv.clicked.connect(lambda: self._set_mode("uv"))
        mode_bar.addWidget(self.btn_2d)
        mode_bar.addWidget(self.btn_uv)
        mode_bar.addStretch()
        r_lay.addLayout(mode_bar)

        self.lbl_preview = QLabel("No kits in this tab." if not entries else "Select a kit...")
        self.lbl_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_preview.setMinimumSize(520, 340)
        self.lbl_preview.setStyleSheet("background-color: #ffffff; border: 1px solid #bdbdbd;")
        r_lay.addWidget(self.lbl_preview, 1)

        self.lbl_meta = QLabel(" ")
        self.lbl_meta.setStyleSheet("color: #555555; font-size: 11px;")
        r_lay.addWidget(self.lbl_meta)

        btns = QHBoxLayout()
        self.btn_exp = QPushButton("Export PNG...")
        self.btn_exp.clicked.connect(self._export_png)
        self.btn_imp = QPushButton("Import PNG (replace kit)...")
        self.btn_imp.clicked.connect(self._import_png)
        btns.addWidget(self.btn_exp)
        btns.addWidget(self.btn_imp)
        btns.addStretch()
        r_lay.addLayout(btns)

        splitter.addWidget(right)
        splitter.setSizes([240, 860])

        if entries:
            self.lst.setCurrentRow(0)
        else:
            self.btn_exp.setEnabled(False)
            self.btn_imp.setEnabled(False)

    def _set_mode(self, mode: str) -> None:
        self._view_mode = mode
        self.btn_2d.setChecked(mode == "2d")
        self.btn_uv.setChecked(mode == "uv")
        self._render()

    def _on_selected(self, row: int) -> None:
        if not (0 <= row < len(self.entries)):
            self._selected = None
            return
        self._selected = self.entries[row]
        try:
            self._current_img = self.session.kits.load_image(self._selected)
        except Exception as exc:
            self._current_img = None
            self.lbl_preview.clear()
            self.lbl_preview.setText(f"Failed to decode texture:\n{exc}")
            return
        self.lbl_meta.setText(
            f"{self._selected.label}  |  {self._selected.source}  |  {self._selected.where or self._selected.disk_path or self._selected.inner_tex_path}"
        )
        self._render()

    def _render(self) -> None:
        if self._current_img is None:
            return
        img = (
            render_front_back(self._current_img)
            if self._view_mode == "2d"
            else self._current_img.convert("RGB")
        )
        pm = pil_to_qpixmap(img).scaled(
            max(480, self.lbl_preview.width() - 12),
            max(320, self.lbl_preview.height() - 12),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.lbl_preview.setPixmap(pm)
        self.lbl_preview.setText("")

    def _export_png(self) -> None:
        if self._selected is None:
            return
        safe_tex = self._selected.tex_name.replace(".ftex", "").replace(".png", "")
        dst, _ = QFileDialog.getSaveFileName(
            self,
            "Export kit PNG",
            f"team_{self.team_id}_{safe_tex}.png",
            "PNG Images (*.png)",
        )
        if not dst:
            return
        try:
            self.session.kits.export_png(self._selected, dst)
            QMessageBox.information(self, "Export PNG", f"Saved to:\n{dst}")
        except Exception as exc:
            QMessageBox.critical(self, "Export PNG", str(exc))

    def _import_png(self) -> None:
        if self._selected is None:
            return
        src, _ = QFileDialog.getOpenFileName(
            self, "Import kit PNG", "", "Images (*.png *.jpg *.bmp *.webp)"
        )
        if not src:
            return
        try:
            bdir = os.path.join(BACKUP_DIR, self.session.profile.game_id)
            dst = self.session.kits.replace_texture_from_png(self._selected, src, backup_root=bdir)
            self._current_img = self.session.kits.load_image(self._selected)
            self._render()
            QMessageBox.information(self, "Import PNG", f"Kit updated:\n{dst}")
        except Exception as exc:
            QMessageBox.critical(self, "Import PNG", str(exc))


class GameKitsDialog(QDialog):
    """Per-team Kits window with Game kits (CPK/livecpk) and Sider kits (content/kits) tabs."""

    def __init__(self, session: EditorSession, team_id: int, parent=None):
        super().__init__(parent)
        self.session = session
        self.team_id = team_id
        team = session.db.teams.get(team_id)
        tname = team.name if team else f"Team #{team_id}"
        self.setWindowTitle(f"Kits - {tname} ({team_id})")
        self.resize(1160, 620)

        all_kits = session.kits.list_kits(team_id)
        cpk_kits = [k for k in all_kits if k.source != "sider"]
        sider_kits = [k for k in all_kits if k.source == "sider"]

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)

        tabs = QTabWidget()
        tabs.addTab(
            _KitSourcePane(
                session,
                team_id,
                cpk_kits,
                "<b>Game kits (CPK / livecpk).</b> Kits from the game archives (<tt>realUni.bin</tt> + <tt>.ftex</tt>). "
                "Importing a PNG writes a <tt>.ftex</tt> override into <tt>SiderAddons\\livecpk\\PES21EditorAIo</tt> without touching original CPKs.",
            ),
            f"Game kits (CPK / livecpk) [{len(cpk_kits)}]",
        )
        tabs.addTab(
            _KitSourcePane(
                session,
                team_id,
                sider_kits,
                "<b>Sider kits (content/kits).</b> Kits mapped in <tt>SiderAddons\\content\\kits\\map.txt</tt> "
                "(including FL Mod Studio packs). When a team has a Sider kit, Sider displays it in-game over the CPK kit.",
            ),
            f"Sider kits (content/kits) [{len(sider_kits)}]",
        )
        if sider_kits:
            tabs.setCurrentIndex(1)
        root.addWidget(tabs, 1)

        foot = QHBoxLayout()
        foot.addStretch()
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        foot.addWidget(btn_close)
        root.addLayout(foot)

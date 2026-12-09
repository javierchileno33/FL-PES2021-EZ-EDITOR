"""Cups tab — modeled directly on PES-13-EDITOR's `CupPanel.java`.

Left: list of domestic, continental, and international cups.
Right: cup name (CompetitionRegulation.bin), logo PNG (emblemLc), and participant teams (CompetitionEntry.bin).
"""

import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QGroupBox,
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
from ..core import ftex, team_io
from ..core.session import EditorSession
from ..i18n import get_language
from .league_panel import _ClubPickDialog
from .theme import pil_to_qpixmap


class CupsTab(QWidget):
    data_changed = Signal()

    def __init__(self, session: EditorSession, parent=None):
        super().__init__(parent)
        self.session = session
        self._current_cid: int | None = None

        root = QHBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(splitter)

        # Left: Cups and tournaments list
        left_grp = QGroupBox("Cups and tournaments")
        left_grp.setMinimumWidth(260)
        l_lay = QVBoxLayout(left_grp)
        l_lay.setSpacing(4)

        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("Filter cups...")
        self.ed_search.textChanged.connect(self._fill_cups)
        l_lay.addWidget(self.ed_search)

        self.lst_cups = QListWidget()
        self.lst_cups.currentItemChanged.connect(self._on_cup_selected)
        l_lay.addWidget(self.lst_cups, 1)
        splitter.addWidget(left_grp)

        # Right: Settings + Logo + Participant teams
        right = QWidget()
        r_lay = QVBoxLayout(right)
        r_lay.setContentsMargins(4, 2, 4, 2)
        r_lay.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(6)

        grp_set = QGroupBox("Cup (CompetitionRegulation.bin)")
        s_lay = QVBoxLayout(grp_set)
        row = QHBoxLayout()
        row.addWidget(QLabel("Name:"))
        self.ed_name = QLineEdit()
        row.addWidget(self.ed_name, 1)
        self.btn_apply = QPushButton("Apply")
        self.btn_apply.clicked.connect(self._apply_name)
        self.btn_reset = QPushButton("Reset name")
        self.btn_reset.clicked.connect(self._reset_name)
        self.btn_del_cup = QPushButton("Delete cup")
        self.btn_del_cup.setStyleSheet("color: #b91c1c;")
        self.btn_del_cup.clicked.connect(self._delete_cup)
        row.addWidget(self.btn_apply)
        row.addWidget(self.btn_reset)
        row.addWidget(self.btn_del_cup)
        s_lay.addLayout(row)

        self.lbl_info = QLabel(" ")
        self.lbl_info.setStyleSheet("color: #444444;")
        s_lay.addWidget(self.lbl_info)
        s_lay.addStretch()
        top.addWidget(grp_set, 1)

        grp_logo = QGroupBox("Logo (PNG, emblemLc)")
        lg_lay = QVBoxLayout(grp_logo)
        lg_row = QHBoxLayout()
        self.lbl_logo = QLabel("No logo")
        self.lbl_logo.setFixedSize(112, 112)
        self.lbl_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_logo.setStyleSheet("background-color: #ffffff; border: 1px solid #c0c0c0;")
        lg_row.addWidget(self.lbl_logo)

        lg_btns = QVBoxLayout()
        self.btn_exp = QPushButton("Export PNG...")
        self.btn_exp.clicked.connect(self._export_logo)
        self.btn_imp = QPushButton("Import PNG...")
        self.btn_imp.clicked.connect(self._import_logo)
        self.btn_rst = QPushButton("Restore original")
        self.btn_rst.clicked.connect(self._restore_logo)
        lg_btns.addWidget(self.btn_exp)
        lg_btns.addWidget(self.btn_imp)
        lg_btns.addWidget(self.btn_rst)
        lg_btns.addStretch()
        lg_row.addLayout(lg_btns)
        lg_lay.addLayout(lg_row)

        self.lbl_logo_info = QLabel(" ")
        self.lbl_logo_info.setStyleSheet("color: #555555; font-size: 10px;")
        lg_lay.addWidget(self.lbl_logo_info)
        top.addWidget(grp_logo)
        r_lay.addLayout(top)

        # Participant teams
        grp_teams = QGroupBox("Participant / eligible teams (CompetitionEntry.bin)")
        t_lay = QVBoxLayout(grp_teams)
        self.lbl_teams_info = QLabel(" ")
        self.lbl_teams_info.setStyleSheet("color: #444444;")
        t_lay.addWidget(self.lbl_teams_info)

        self.lst_teams = QListWidget()
        t_lay.addWidget(self.lst_teams, 1)

        t_btns = QHBoxLayout()
        self.btn_add_team = QPushButton("Add team...")
        self.btn_add_team.clicked.connect(self._add_team)
        self.btn_rem_team = QPushButton("Remove team")
        self.btn_rem_team.clicked.connect(self._remove_team)
        t_btns.addWidget(self.btn_add_team)
        t_btns.addWidget(self.btn_rem_team)
        t_btns.addStretch()
        t_lay.addLayout(t_btns)
        r_lay.addWidget(grp_teams, 1)

        splitter.addWidget(right)
        splitter.setSizes([310, 980])
        self._initialized = False

    def ensure_loaded(self) -> None:
        if not self._initialized:
            self._initialized = True
            self._fill_cups()

    def _fill_cups(self) -> None:
        self.lst_cups.clear()
        q = self.ed_search.text().strip().lower()
        lang = get_language()
        cups = self.session.db.cups_list()
        sel_item = None
        for c in cups:
            nm = c.display_name(lang)
            if q and q not in nm.lower() and q not in c.code.lower() and q != str(c.id):
                continue
            cnt = len(self.session.db.comp_teams.get(c.id, []))
            it = QListWidgetItem(f"  {nm}   [{cnt}]  ({c.id})")
            it.setData(Qt.ItemDataRole.UserRole, c.id)
            self.lst_cups.addItem(it)
            if c.id == self._current_cid:
                sel_item = it
        if sel_item is not None:
            self.lst_cups.setCurrentItem(sel_item)
        elif self.lst_cups.count() > 0:
            self.lst_cups.setCurrentRow(0)

    def _on_cup_selected(self, item: QListWidgetItem | None, _prev=None) -> None:
        if item is None:
            return
        self._current_cid = int(item.data(Qt.ItemDataRole.UserRole))
        self._show_cup(self._current_cid)

    def _show_cup(self, cid: int) -> None:
        comp = self.session.db.competitions.get(cid)
        if comp is None:
            return
        lang = get_language()
        self.ed_name.setText(comp.display_name(lang))
        tids = self.session.db.comp_teams.get(cid, [])
        self.lbl_info.setText(f"ID: {cid}   |   Code: {comp.code}   |   Reg types: {sorted(comp.reg_types)}")
        self.lbl_teams_info.setText(f"{len(tids)} registered teams in CompetitionEntry.bin")

        raw = self.session.game_files.read_comp_logo(cid)
        if raw:
            try:
                img = ftex.load_any_image(raw)
                pm = pil_to_qpixmap(img).scaled(
                    104, 104, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
                self.lbl_logo.setPixmap(pm)
                self.lbl_logo.setText("")
            except Exception:
                self.lbl_logo.clear()
                self.lbl_logo.setText("Error")
            self.lbl_logo_info.setText(self.session.game_files.where_comp_logo(cid) or "CPK")
        else:
            self.lbl_logo.clear()
            self.lbl_logo.setText("No logo")
            self.lbl_logo_info.setText(f"emb_{cid:04d}_l.png not found")

        self.lst_teams.clear()
        for idx, tid in enumerate(tids, start=1):
            t = self.session.db.teams.get(tid)
            tname = t.name if t else f"Team #{tid}"
            it = QListWidgetItem(f"{idx:2d}.  {tname}   ({tid})")
            it.setData(Qt.ItemDataRole.UserRole, tid)
            self.lst_teams.addItem(it)

    def _apply_name(self) -> None:
        if self._current_cid is None:
            return
        nm = self.ed_name.text().strip()
        if not nm:
            return
        self.session.db.rename_competition(self._current_cid, nm)
        self._fill_cups()
        self.data_changed.emit()

    def _reset_name(self) -> None:
        if self._current_cid is None:
            return
        self.session.db.reset_competition_name(self._current_cid)
        self._fill_cups()
        self.data_changed.emit()

    def _delete_cup(self) -> None:
        if self._current_cid is None:
            return
        cid = self._current_cid
        comp = self.session.db.competitions.get(cid)
        if comp is None:
            return
        ans = QMessageBox.question(
            self,
            "Delete cup",
            f"Delete cup '{comp.display_name(get_language())}' (ID {cid})?\n\n"
            "Participant clubs will NOT be deleted.\n"
            "Changes take effect after File > Save.",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        if self.session.db.delete_competition(cid):
            self._current_cid = None
            self._fill_cups()
            self.data_changed.emit()

    def _export_logo(self) -> None:
        if self._current_cid is None:
            return
        raw = self.session.game_files.read_comp_logo(self._current_cid)
        if not raw:
            QMessageBox.information(self, "Export PNG", "No logo found for this cup.")
            return
        dst, _ = QFileDialog.getSaveFileName(
            self, "Export cup logo", f"emb_{self._current_cid:04d}.png", "PNG Images (*.png)"
        )
        if not dst:
            return
        ftex.load_any_image(raw).save(dst, "PNG")
        QMessageBox.information(self, "Export PNG", f"Saved to:\n{dst}")

    def _import_logo(self) -> None:
        if self._current_cid is None:
            return
        out_root = self.session.profile.output_livecpk_dir()
        if not out_root:
            QMessageBox.warning(self, "Import PNG", "Configure Sider folder first in Tools > Settings.")
            return
        src, _ = QFileDialog.getOpenFileName(
            self, "Import cup logo PNG", "", "Images (*.png *.webp *.jpg *.bmp)"
        )
        if not src:
            return
        bdir = os.path.join(BACKUP_DIR, self.session.profile.game_id)
        written = team_io.import_comp_logo(out_root, self._current_cid, src, backup_root=bdir)
        self.session.game_files.invalidate_comp_logo(self._current_cid)
        if out_root not in self.session.game_files.roots:
            self.session.game_files.roots.insert(0, out_root)
        self._show_cup(self._current_cid)
        QMessageBox.information(self, "Import PNG", f"Cup logo imported ({len(written)} sizes written).")

    def _restore_logo(self) -> None:
        if self._current_cid is None:
            return
        out_root = self.session.profile.output_livecpk_dir()
        if not out_root:
            return
        bdir = os.path.join(BACKUP_DIR, self.session.profile.game_id)
        removed = team_io.restore_comp_logo(out_root, self._current_cid, backup_root=bdir)
        self.session.game_files.invalidate_comp_logo(self._current_cid)
        self._show_cup(self._current_cid)
        if removed:
            QMessageBox.information(self, "Restore original", f"Removed {len(removed)} override file(s).")
        else:
            QMessageBox.information(self, "Restore original", "Already using original game logo.")

    def _add_team(self) -> None:
        if self._current_cid is None:
            return
        existing = set(self.session.db.comp_teams.get(self._current_cid, []))
        items = [
            (tid, f"{t.name}  (ID {tid})")
            for tid, t in sorted(self.session.db.teams.items(), key=lambda kv: kv[1].name.lower())
            if tid not in existing
        ]
        dlg = _ClubPickDialog("Add team to cup", "Select a team to add:", items, self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_id is not None:
            if self.session.db.add_team_to_comp(dlg.selected_id, self._current_cid, remove_from_other_league=False):
                self._show_cup(self._current_cid)
                self.data_changed.emit()

    def _remove_team(self) -> None:
        if self._current_cid is None:
            return
        it = self.lst_teams.currentItem()
        if it is None:
            return
        tid = int(it.data(Qt.ItemDataRole.UserRole))
        if self.session.db.remove_team_from_comp(tid, self._current_cid):
            self._show_cup(self._current_cid)
            self.data_changed.emit()

    def refresh(self) -> None:
        self._initialized = True
        self._fill_cups()

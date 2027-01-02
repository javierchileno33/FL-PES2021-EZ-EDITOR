"""Create New League dialog — inspired by FL Mod Studio & PES-13-EDITOR.

Creates a brand-new domestic league in Competition.bin, CompetitionRegulation.bin, and CompetitionEntry.bin,
with optional PNG logo (emblemLc) and club selection or auto-cloned teams.
"""

import os
import re

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCompleter
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from ..config import BACKUP_DIR
from ..core import gamesync, team_io
from ..core.pesdb import COMP_AREAS
from ..core.session import EditorSession
from ..i18n import get_language
from .theme import pil_to_qpixmap

CONFEDERATIONS = (
    (2, "Europe (UEFA)"),
    (4, "South America (CONMEBOL)"),
    (3, "Asia / Oceania (AFC)"),
    (5, "Africa (CAF)"),
    (6, "North & Central America (CONCACAF)"),
)


class NewLeagueDialog(QDialog):
    def __init__(self, session: EditorSession, parent=None):
        super().__init__(parent)
        self.session = session
        self.created_cid: int | None = None
        self._logo_path: str = ""
        self._selected_tids: list[int] = []

        self.setWindowTitle("Create new league")
        self.resize(860, 580)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # Top section: League properties + optional logo preview
        top = QHBoxLayout()
        top.setSpacing(10)

        grp_props = QGroupBox("League settings (Competition.bin + CompetitionRegulation.bin)")
        form = QFormLayout(grp_props)
        form.setSpacing(6)

        self.ed_name = QLineEdit()
        self.ed_name.setPlaceholderText("e.g. Liga Uruguaya, Primera B Chile, Liga MX...")
        self.ed_name.textChanged.connect(self._auto_code)
        form.addRow("League name:", self.ed_name)

        self.ed_code = QLineEdit()
        self.ed_code.setPlaceholderText("URUGUAY_D1_LEAGUE")
        self._code_edited_manually = False
        self.ed_code.textEdited.connect(self._mark_code_manual)
        form.addRow("Internal code:", self.ed_code)

        self.cmb_conf = QComboBox()
        for cid_val, label in CONFEDERATIONS:
            self.cmb_conf.addItem(label, cid_val)
        form.addRow("Confederation:", self.cmb_conf)

        self.cmb_area = QComboBox()
        for area_id, area_label in COMP_AREAS:
            self.cmb_area.addItem(f"{area_label} (area {area_id})", area_id)
        form.addRow("Country / Flag in-game:", self.cmb_area)

        self.cmb_tpl = QComboBox()
        lang = get_language()
        leagues = [c for c in session.db.competitions.values() if c.is_league]
        leagues.sort(key=lambda c: session.db.league_sort_key(c, lang))
        for c in leagues:
            cnt = len(session.db.comp_teams.get(c.id, []))
            self.cmb_tpl.addItem(f"{c.display_name(lang)} ({cnt} teams, ID {c.id})", c.id)
        form.addRow("Rules template:", self.cmb_tpl)

        # Promotion / Relegation (D1 <-> D2) link
        link_row = QHBoxLayout()
        self.cmb_link_mode = QComboBox()
        self.cmb_link_mode.addItem("None (standalone)", "none")
        self.cmb_link_mode.addItem("D2 below (promotes to):", "below")
        self.cmb_link_mode.addItem("D1 above (relegates to):", "above")
        self.cmb_link_target = QComboBox()
        self.cmb_link_target.setEnabled(False)
        for c in leagues:
            self.cmb_link_target.addItem(f"{c.display_name(lang)} (ID {c.id})", c.id)
        self.cmb_link_mode.currentIndexChanged.connect(
            lambda: self.cmb_link_target.setEnabled(self.cmb_link_mode.currentData() != "none")
        )
        link_row.addWidget(self.cmb_link_mode)
        link_row.addWidget(self.cmb_link_target, 1)
        form.addRow("Promotion / Relegation:", link_row)

        # Optional automatic domestic cup
        cup_row = QHBoxLayout()
        self.chk_cup = QCheckBox("Create domestic cup:")
        self.ed_cup_name = QLineEdit()
        self.ed_cup_name.setPlaceholderText("e.g. Copa Uruguay")
        self.ed_cup_name.setEnabled(False)
        self._cup_edited_manually = False
        self.ed_cup_name.textEdited.connect(self._mark_cup_manual)
        self.chk_cup.toggled.connect(self.ed_cup_name.setEnabled)
        cup_row.addWidget(self.chk_cup)
        cup_row.addWidget(self.ed_cup_name, 1)
        form.addRow("Domestic Cup:", cup_row)

        next_id = session.db.next_free_comp_id()
        self.lbl_id_hint = QLabel(f"Assigned Competition ID: {next_id}")
        self.lbl_id_hint.setStyleSheet("color: #005a9e; font-weight: 600;")
        form.addRow("", self.lbl_id_hint)
        top.addWidget(grp_props, 1)

        # Logo box
        grp_logo = QGroupBox("League logo (optional)")
        l_lay = QVBoxLayout(grp_logo)
        self.lbl_logo = QLabel("No logo")
        self.lbl_logo.setFixedSize(96, 96)
        self.lbl_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_logo.setStyleSheet("background-color: #ffffff; border: 1px solid #c0c0c0;")
        l_lay.addWidget(self.lbl_logo, 0, Qt.AlignmentFlag.AlignCenter)

        btn_pick_logo = QPushButton("Choose PNG...")
        btn_pick_logo.clicked.connect(self._pick_logo)
        l_lay.addWidget(btn_pick_logo)
        top.addWidget(grp_logo)
        root.addLayout(top)

        # Middle section: Two-column team picker
        cols = QHBoxLayout()
        cols.setSpacing(8)

        # Left: teams in new league
        g_in = QGroupBox("Teams in this new league")
        l_in = QVBoxLayout(g_in)
        self.lbl_in_cnt = QLabel("0 teams selected")
        l_in.addWidget(self.lbl_in_cnt)
        self.lst_in = QListWidget()
        l_in.addWidget(self.lst_in, 1)

        in_btns = QHBoxLayout()
        btn_rem = QPushButton("Remove")
        btn_rem.clicked.connect(self._remove_team)
        btn_up = QPushButton("Up")
        btn_up.clicked.connect(lambda: self._move_team(-1))
        btn_dn = QPushButton("Down")
        btn_dn.clicked.connect(lambda: self._move_team(1))
        in_btns.addWidget(btn_rem)
        in_btns.addWidget(btn_up)
        in_btns.addWidget(btn_dn)
        in_btns.addStretch()
        l_in.addLayout(in_btns)

        self.chk_move = QCheckBox("Take teams out of their previous league")
        self.chk_move.setChecked(True)
        l_in.addWidget(self.chk_move)

        # Optional auto-create cloned teams
        clone_row = QHBoxLayout()
        self.chk_auto = QCheckBox("Also create")
        self.spn_auto = QSpinBox()
        self.spn_auto.setRange(1, 30)
        self.spn_auto.setValue(16)
        clone_row.addWidget(self.chk_auto)
        clone_row.addWidget(self.spn_auto)
        clone_row.addWidget(QLabel("new placeholder clubs (cloned)"))
        clone_row.addStretch()
        l_in.addLayout(clone_row)
        cols.addWidget(g_in, 1)

        # Right: available clubs
        g_all = QGroupBox("Existing clubs (double-click or click Add)")
        l_all = QVBoxLayout(g_all)
        sr = QHBoxLayout()
        sr.addWidget(QLabel("Search:"))
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("Club name or ID...")
        self.ed_search.textChanged.connect(self._fill_all)
        sr.addWidget(self.ed_search, 1)
        l_all.addLayout(sr)

        self.lst_all = QListWidget()
        self.lst_all.itemDoubleClicked.connect(self._add_team)
        l_all.addWidget(self.lst_all, 1)

        btn_add = QPushButton("<< Add selected club")
        btn_add.clicked.connect(self._add_team)
        l_all.addWidget(btn_add)
        cols.addWidget(g_all, 1)

        root.addLayout(cols, 1)

        # Footer buttons
        foot = QHBoxLayout()
        foot.addStretch()
        btn_create = QPushButton("Create league")
        btn_create.setObjectName("Primary")
        btn_create.clicked.connect(self._create)
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        foot.addWidget(btn_create)
        foot.addWidget(btn_cancel)
        root.addLayout(foot)

        # PES 2021: the plain exe only shows the competitions it already has, so a league is made by
        # reusing one of them (same slot, regulation and number of clubs) instead of a new comp_id.
        self.replace_mode = session.profile.game_id == "pes2021"
        if self.replace_mode:
            self.setWindowTitle("Replace a league (PES 2021)")
            form.labelForField(self.cmb_tpl).setText("League to replace:")
            self.cmb_tpl.setEditable(True)
            self.cmb_tpl.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            comp = QCompleter(self.cmb_tpl.model(), self.cmb_tpl)
            comp.setFilterMode(Qt.MatchFlag.MatchContains)
            comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            self.cmb_tpl.setCompleter(comp)
            self.cmb_tpl.currentIndexChanged.connect(self._load_replaced)
            for field in (self.ed_code, link_row, cup_row):
                lbl = form.labelForField(field)
                if lbl is not None:
                    lbl.setVisible(False)
            for w in (self.ed_code, self.cmb_link_mode, self.chk_cup):
                w.setVisible(False)
            for w in (self.cmb_link_target, self.ed_cup_name, self.chk_auto, self.spn_auto):
                w.setVisible(False)
            self.lbl_id_hint.setText("PES 2021: the league keeps its slot and its number of clubs; pick exactly that many.")
            g_in.setTitle("Clubs of the league")
            btn_create.setText("Replace league")
            self._load_replaced()

        self._fill_all()

    def _load_replaced(self) -> None:
        cid = self.cmb_tpl.currentData()
        if cid is None:
            return
        comp = self.session.db.competitions.get(int(cid))
        self._selected_tids = list(self.session.db.comp_teams.get(int(cid), []))
        if comp is not None and not self.ed_name.text().strip():
            self.ed_name.setText(comp.display_name(get_language()))
        self._fill_in()
        self._fill_all()

    def _mark_code_manual(self) -> None:
        self._code_edited_manually = True

    def _mark_cup_manual(self) -> None:
        self._cup_edited_manually = True

    def _auto_code(self, text: str) -> None:
        if not self._code_edited_manually:
            slug = re.sub(r"[^A-Z0-9]+", "_", text.strip().upper()).strip("_")
            if slug and not slug.endswith("_LEAGUE"):
                slug = f"{slug[:20]}_LEAGUE"
            self.ed_code.setText(slug[:27])
        if not self._cup_edited_manually:
            nm = text.strip()
            self.ed_cup_name.setText(f"{nm} Cup" if nm else "")

    def _pick_logo(self) -> None:
        src, _ = QFileDialog.getOpenFileName(
            self, "Select league logo PNG", "", "Images (*.png *.webp *.jpg *.bmp)"
        )
        if not src:
            return
        try:
            img = Image.open(src)
            pm = pil_to_qpixmap(img).scaled(
                88, 88, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            self.lbl_logo.setPixmap(pm)
            self.lbl_logo.setText("")
            self._logo_path = src
        except Exception as exc:
            QMessageBox.critical(self, "Logo", str(exc))

    def _fill_all(self) -> None:
        self.lst_all.clear()
        q = self.ed_search.text().strip().lower()
        lang = get_language()
        sel_set = set(self._selected_tids)
        for tid, t in sorted(self.session.db.visible_teams().items(), key=lambda kv: kv[1].name.lower()):
            if tid in sel_set:
                continue
            if q and q not in t.name.lower() and q != str(tid):
                continue
            cid = self.session.db.team_comp.get(tid)
            cname = self.session.db.competitions[cid].display_name(lang) if cid in self.session.db.competitions else "-"
            it = QListWidgetItem(f"{t.name}   [{cname}]   ({tid})")
            it.setData(Qt.ItemDataRole.UserRole, tid)
            self.lst_all.addItem(it)

    def _fill_in(self) -> None:
        self.lst_in.clear()
        for idx, tid in enumerate(self._selected_tids, start=1):
            t = self.session.db.teams.get(tid)
            tname = t.name if t else f"Team #{tid}"
            it = QListWidgetItem(f"{idx:2d}.  {tname}   ({tid})")
            it.setData(Qt.ItemDataRole.UserRole, tid)
            self.lst_in.addItem(it)
        self.lbl_in_cnt.setText(f"{len(self._selected_tids)} teams selected")

    def _add_team(self) -> None:
        it = self.lst_all.currentItem()
        if it is None:
            return
        tid = int(it.data(Qt.ItemDataRole.UserRole))
        if tid not in self._selected_tids:
            self._selected_tids.append(tid)
            self._fill_in()
            self._fill_all()

    def _remove_team(self) -> None:
        row = self.lst_in.currentRow()
        if 0 <= row < len(self._selected_tids):
            self._selected_tids.pop(row)
            self._fill_in()
            self._fill_all()

    def _move_team(self, delta: int) -> None:
        row = self.lst_in.currentRow()
        nxt = row + delta
        if 0 <= row < len(self._selected_tids) and 0 <= nxt < len(self._selected_tids):
            self._selected_tids[row], self._selected_tids[nxt] = self._selected_tids[nxt], self._selected_tids[row]
            self._fill_in()
            self.lst_in.setCurrentRow(nxt)

    def _create(self) -> None:
        nm = self.ed_name.text().strip()
        if not nm:
            QMessageBox.warning(self, "Create new league", "Enter a league name.")
            return
        if getattr(self, "replace_mode", False):
            self._replace(nm)
            return
        code = self.ed_code.text().strip() or nm
        conf = int(self.cmb_conf.currentData() or 2)
        tpl_cid = self.cmb_tpl.currentData()

        tids = list(self._selected_tids)
        try:
            # Optional auto-create placeholder clubs cloned from first available club
            if self.chk_auto.isChecked():
                n_new = int(self.spn_auto.value())
                area = self.cmb_area.currentData()
                src_tid = tids[0] if tids else self.session.db.template_club(int(area) if area is not None else None)
                prefix = nm[:16].strip()
                out_root = self.session.profile.output_livecpk_dir()
                for i in range(1, n_new + 1):
                    nt = self.session.db.create_new_team(src_tid, f"{prefix} Club {i:02d}", f"C{i:02d}", None,
                                                         tactics_tid=gamesync.first_game_plan(self.session))
                    tids.append(nt.id)
                    if out_root:
                        team_io.give_new_team_kits(self.session, src_tid, nt.id)

            comp = self.session.db.create_new_league(
                name=nm,
                code=code,
                conf=conf,
                template_cid=int(tpl_cid) if tpl_cid is not None else None,
                team_ids=tids,
                remove_from_other_league=self.chk_move.isChecked(),
                area=int(self.cmb_area.currentData()) if self.cmb_area.currentData() is not None else None,
            )
            self.created_cid = comp.id

            extra_notes = []
            # Link D1 <-> D2 if requested
            lmode = self.cmb_link_mode.currentData()
            ltgt = self.cmb_link_target.currentData()
            if lmode == "below" and ltgt is not None:
                self.session.db.link_promotion_relegation(int(ltgt), comp.id)
                extra_notes.append(f"Linked as D2 promoting to ID {ltgt}. Its confederation was set to None (no Libertadores / continental places).")
            elif lmode == "above" and ltgt is not None:
                self.session.db.link_promotion_relegation(comp.id, int(ltgt))
                extra_notes.append(f"Linked as D1 relegating to ID {ltgt}. The lower league (ID {ltgt}) now has confederation None (no continental places).")

            # Create domestic cup if requested
            if self.chk_cup.isChecked():
                cup_name = self.ed_cup_name.text().strip() or f"{nm} Cup"
                cup_code = re.sub(r"_LEAGUE$", "", comp.code) + "_CUP"
                cup = self.session.db.create_domestic_cup(cup_name, cup_code, comp.id)
                extra_notes.append(
                    f"Domestic cup '{cup.name}' (ID {cup.id}, {len(self.session.db.comp_teams.get(cup.id, []))} teams) created."
                )

            # Optional logo import to livecpk/emblemLc
            if self._logo_path and self.session.profile.output_livecpk_dir():
                out_root = self.session.profile.output_livecpk_dir()
                bdir = os.path.join(BACKUP_DIR, self.session.profile.game_id)
                team_io.import_comp_logo(out_root, comp.id, self._logo_path, backup_root=bdir)
                self.session.game_files.invalidate_comp_logo(comp.id)
                if out_root not in self.session.game_files.roots:
                    self.session.game_files.roots.insert(0, out_root)

            summary = "\n".join(extra_notes)
            if summary:
                summary = "\n" + summary + "\n"
            QMessageBox.information(
                self,
                "Create new league",
                f"League '{comp.name}' (ID {comp.id}, {len(tids)} teams) was created.{summary}\n"
                "Now press File > Save to write Competition.bin, CompetitionRegulation.bin, "
                "and CompetitionEntry.bin to Sider livecpk.",
            )
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self, "Create new league", str(exc))

    def _replace(self, nm: str) -> None:
        cid = self.cmb_tpl.currentData()
        if cid is None:
            QMessageBox.warning(self, "Replace a league", "Pick the league to replace.")
            return
        try:
            comp = self.session.db.replace_league(
                int(cid), nm, list(self._selected_tids),
                remove_from_other_league=self.chk_move.isChecked(),
                area=int(self.cmb_area.currentData()) if self.cmb_area.currentData() is not None else None,
                conf=int(self.cmb_conf.currentData()) if self.cmb_conf.currentData() is not None else None,
            )
            self.created_cid = comp.id
            if self._logo_path and self.session.profile.output_livecpk_dir():
                out_root = self.session.profile.output_livecpk_dir()
                bdir = os.path.join(BACKUP_DIR, self.session.profile.game_id)
                team_io.import_comp_logo(out_root, comp.id, self._logo_path, backup_root=bdir)
                self.session.game_files.invalidate_comp_logo(comp.id)
            QMessageBox.information(
                self, "Replace a league",
                f"League ID {comp.id} is now '{nm}' with {len(self._selected_tids)} clubs.\n"
                "Press File > Save to write it to Sider livecpk.")
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self, "Replace a league", str(exc))

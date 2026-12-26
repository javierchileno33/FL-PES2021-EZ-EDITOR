"""Inline League / Competition editor shown on the right side of the Teams tab when a league header is clicked.

Modeled directly on PES-13-EDITOR's `LeaguePanel.java`.
"""

import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..config import BACKUP_DIR
from ..core import ftex, leagueflags, team_io
from ..core.pesdb import COMP_AREAS
from ..core.session import EditorSession
from ..i18n import get_language
from .theme import pil_to_qpixmap


class _ClubPickDialog(QDialog):
    def __init__(self, title: str, prompt: str, items: list[tuple[int, str]], parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(420, 460)
        self._items = items
        self.selected_id: int | None = None

        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(prompt))
        self.ed = QLineEdit()
        self.ed.setPlaceholderText("Search...")
        self.ed.textChanged.connect(self._fill)
        lay.addWidget(self.ed)

        self.lst = QListWidget()
        self.lst.itemDoubleClicked.connect(self._accept)
        lay.addWidget(self.lst, 1)

        btns = QHBoxLayout()
        btns.addStretch()
        b_ok = QPushButton("OK")
        b_ok.clicked.connect(self._accept)
        b_cancel = QPushButton("Cancel")
        b_cancel.clicked.connect(self.reject)
        btns.addWidget(b_ok)
        btns.addWidget(b_cancel)
        lay.addLayout(btns)
        self._fill()

    def _fill(self) -> None:
        q = self.ed.text().strip().lower()
        self.lst.clear()
        for tid, label in self._items:
            if not q or q in label.lower() or q == str(tid):
                it = QListWidgetItem(label)
                it.setData(Qt.ItemDataRole.UserRole, tid)
                self.lst.addItem(it)

    def _accept(self) -> None:
        it = self.lst.currentItem()
        if it is not None:
            self.selected_id = it.data(Qt.ItemDataRole.UserRole)
            self.accept()


class LeaguePanel(QWidget):
    league_changed = Signal()
    open_selection_requested = Signal(int)

    def __init__(self, session: EditorSession, parent=None):
        super().__init__(parent)
        self.session = session
        self._current_cid: int | None = None
        self._updating = False

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        # Top row: settings + logo box
        top = QHBoxLayout()
        top.setSpacing(6)

        # Settings GroupBox
        grp_set = QGroupBox("League / Competition (CompetitionRegulation.bin)")
        s_lay = QVBoxLayout(grp_set)
        s_lay.setSpacing(6)

        row0 = QHBoxLayout()
        row0.addWidget(QLabel("Competition:"))
        self.cmb_comp = QComboBox()
        self.cmb_comp.setMinimumWidth(260)
        self.cmb_comp.currentIndexChanged.connect(self._on_combo_changed)
        row0.addWidget(self.cmb_comp, 1)
        s_lay.addLayout(row0)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Name:"))
        self.ed_name = QLineEdit()
        row1.addWidget(self.ed_name, 1)
        self.btn_apply = QPushButton("Apply")
        self.btn_apply.clicked.connect(self._apply_name)
        self.btn_reset = QPushButton("Reset name")
        self.btn_reset.clicked.connect(self._reset_name)
        self.btn_del_league = QPushButton("Delete league")
        self.btn_del_league.setStyleSheet("color: #b91c1c;")
        self.btn_del_league.clicked.connect(self._delete_league)
        row1.addWidget(self.btn_apply)
        row1.addWidget(self.btn_reset)
        row1.addWidget(self.btn_del_league)
        s_lay.addLayout(row1)

        row_flag = QHBoxLayout()
        row_flag.addWidget(QLabel("Country / Flag in-game:"))
        self.cmb_area = QComboBox()
        for area_id, area_label in COMP_AREAS:
            self.cmb_area.addItem(f"{area_label} (area {area_id})", area_id)
        row_flag.addWidget(self.cmb_area, 1)
        self.cmb_area.currentIndexChanged.connect(self._on_area_changed)
        s_lay.addLayout(row_flag)

        # Flag next to the league in Select Team: not read from Competition.bin for new leagues,
        # installed through the Sider module flflags.lua on save (core/leagueflags.py).
        row_sel_flag = QHBoxLayout()
        row_sel_flag.addWidget(QLabel("Flag in Select Team:"))
        self.lbl_flag = QLabel()
        self.lbl_flag.setFixedSize(36, 24)
        self.lbl_flag.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row_sel_flag.addWidget(self.lbl_flag)
        self.cmb_flag = QComboBox()
        self.cmb_flag.setMinimumWidth(200)
        self.cmb_flag.currentIndexChanged.connect(self._on_flag_changed)
        row_sel_flag.addWidget(self.cmb_flag, 1)
        s_lay.addLayout(row_sel_flag)
        self.lbl_flag_info = QLabel(" ")
        self.lbl_flag_info.setWordWrap(True)
        self.lbl_flag_info.setStyleSheet("color: #555555; font-size: 10px;")
        s_lay.addWidget(self.lbl_flag_info)
        self._fill_flag_combo()

        self.lbl_comp_info = QLabel(" ")
        self.lbl_comp_info.setStyleSheet("color: #444444;")
        s_lay.addWidget(self.lbl_comp_info)

        pos_row = QHBoxLayout()
        self.lbl_pos = QLabel("Kick Off list position: default")
        self.lbl_pos.setStyleSheet("color: #005a9e;")
        self.lbl_pos.setWordWrap(True)
        self.btn_pos_after = QPushButton("Place after...")
        self.btn_pos_after.setToolTip("Put this league right after another one in the Kick Off / Edit team league list")
        self.btn_pos_after.clicked.connect(self._place_after)
        self.btn_pos_reset = QPushButton("Default position")
        self.btn_pos_reset.clicked.connect(self._reset_place)
        pos_row.addWidget(self.lbl_pos, 1)
        pos_row.addWidget(self.btn_pos_after)
        pos_row.addWidget(self.btn_pos_reset)
        s_lay.addLayout(pos_row)

        pr_row = QHBoxLayout()
        self.lbl_promo = QLabel("Promotion / Relegation: —")
        self.lbl_promo.setStyleSheet("color: #005a9e;")
        self.btn_link_d2 = QPushButton("Link D2 below...")
        self.btn_link_d2.clicked.connect(self._link_d2_below)
        self.btn_unlink = QPushButton("Unlink")
        self.btn_unlink.clicked.connect(self._unlink_promo)
        pr_row.addWidget(self.lbl_promo, 1)
        pr_row.addWidget(self.btn_link_d2)
        pr_row.addWidget(self.btn_unlink)
        s_lay.addLayout(pr_row)
        s_lay.addStretch()
        top.addWidget(grp_set, 1)

        # Logo GroupBox
        grp_logo = QGroupBox("Logo (PNG, emblemLc)")
        l_lay = QVBoxLayout(grp_logo)
        l_row = QHBoxLayout()
        self.lbl_logo = QLabel("No logo")
        self.lbl_logo.setFixedSize(112, 112)
        self.lbl_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_logo.setStyleSheet("background-color: #ffffff; border: 1px solid #c0c0c0;")
        l_row.addWidget(self.lbl_logo)

        l_btns = QVBoxLayout()
        self.btn_exp_logo = QPushButton("Export PNG...")
        self.btn_exp_logo.clicked.connect(self._export_logo)
        self.btn_imp_logo = QPushButton("Import PNG...")
        self.btn_imp_logo.clicked.connect(self._import_logo)
        self.btn_rst_logo = QPushButton("Restore original")
        self.btn_rst_logo.clicked.connect(self._restore_logo)
        l_btns.addWidget(self.btn_exp_logo)
        l_btns.addWidget(self.btn_imp_logo)
        l_btns.addWidget(self.btn_rst_logo)
        l_btns.addStretch()
        l_row.addLayout(l_btns)
        l_lay.addLayout(l_row)

        self.lbl_logo_info = QLabel(" ")
        self.lbl_logo_info.setStyleSheet("color: #555555; font-size: 10px;")
        l_lay.addWidget(self.lbl_logo_info)
        top.addWidget(grp_logo)
        root.addLayout(top)

        pack_row = QHBoxLayout()
        self.btn_exp_lpack = QPushButton("Export FULL league pack (.fl27pack)...")
        self.btn_exp_lpack.setToolTip("Every club with crest, kits, faces, tattoos + the competition, for another installation")
        self.btn_exp_lpack.clicked.connect(self._export_league_pack)
        self.btn_imp_lpack = QPushButton("Import FULL league pack (creates the league)...")
        self.btn_imp_lpack.clicked.connect(self._import_league_pack)
        pack_row.addWidget(self.btn_exp_lpack)
        pack_row.addWidget(self.btn_imp_lpack)
        pack_row.addStretch()
        root.addLayout(pack_row)

        # Bottom: League structure
        grp_struct = QGroupBox("League structure (CompetitionEntry.bin)")
        st_lay = QVBoxLayout(grp_struct)
        self.lbl_struct_info = QLabel(" ")
        self.lbl_struct_info.setStyleSheet("color: #444444;")
        st_lay.addWidget(self.lbl_struct_info)

        self.lst_teams = QListWidget()
        st_lay.addWidget(self.lst_teams, 1)

        grid = QGridLayout()
        grid.setSpacing(4)
        self.btn_up = QPushButton("Move up")
        self.btn_up.clicked.connect(lambda: self._move(-1))
        self.btn_down = QPushButton("Move down")
        self.btn_down.clicked.connect(lambda: self._move(1))
        self.btn_swap = QPushButton("Swap with another league...")
        self.btn_swap.clicked.connect(self._swap_team)
        self.btn_sort = QPushButton("Sort A-Z")
        self.btn_sort.clicked.connect(self._sort_league)
        self.btn_sort_all = QPushButton("Sort all leagues A-Z")
        self.btn_sort_all.clicked.connect(self._sort_all)
        self.btn_select = QPushButton("Add / remove teams...")
        self.btn_select.clicked.connect(self._open_selection)

        grid.addWidget(self.btn_up, 0, 0)
        grid.addWidget(self.btn_down, 0, 1)
        grid.addWidget(self.btn_swap, 0, 2)
        grid.addWidget(self.btn_sort, 1, 0)
        grid.addWidget(self.btn_sort_all, 1, 1)
        grid.addWidget(self.btn_select, 1, 2)
        st_lay.addLayout(grid)
        root.addWidget(grp_struct, 1)

        self._populate_combo()

    def _populate_combo(self) -> None:
        self._updating = True
        self.cmb_comp.clear()
        lang = get_language()
        comps = [
            c for c in self.session.db.competitions.values()
            if (c.is_league or c.is_national_group) and self.session.db.comp_teams.get(c.id)
        ]
        comps.sort(key=lambda c: self.session.db.league_sort_key(c, lang))
        for c in comps:
            self.cmb_comp.addItem(f"{c.display_name(lang)}  (ID {c.id})", c.id)
        self._updating = False

    def show_competition(self, comp_id: int) -> None:
        self._current_cid = comp_id
        self._updating = True
        idx = self.cmb_comp.findData(comp_id)
        if idx >= 0:
            self.cmb_comp.setCurrentIndex(idx)
        self._updating = False
        self._refresh_current()

    def refresh(self) -> None:
        cid = self._current_cid
        self._populate_combo()
        if cid is not None:
            self.show_competition(cid)

    def _on_combo_changed(self) -> None:
        if self._updating:
            return
        cid = self.cmb_comp.currentData()
        if cid is not None:
            self._current_cid = int(cid)
            self._refresh_current()

    def _refresh_current(self) -> None:
        cid = self._current_cid
        comp = self.session.db.competitions.get(cid) if cid is not None else None
        if comp is None:
            self.ed_name.setText("")
            self.lbl_comp_info.setText(" ")
            self.lst_teams.clear()
            self.lbl_logo.setPixmap(pil_to_qpixmap.__self__ if False else None)
            self.lbl_logo.setText("No logo")
            return
        self._update_pos_label()

        lang = get_language()
        self.ed_name.setText(comp.display_name(lang))
        was = self._updating
        self._updating = True
        aidx = self.cmb_area.findData(comp.area)
        if aidx < 0:
            self.cmb_area.addItem(f"Area {comp.area}", comp.area)
            aidx = self.cmb_area.count() - 1
        self.cmb_area.setCurrentIndex(aidx)
        self._updating = was
        self._refresh_flag()
        tids = self.session.db.comp_teams.get(cid, [])
        self.lbl_comp_info.setText(f"ID: {cid}   |   Code: {comp.code}   |   Teams: {len(tids)}")
        self.lbl_struct_info.setText(f"{len(tids)} teams in {comp.display_name(lang)} (use Move up/down or Sort A-Z)")

        up_cid, lo_cid = self.session.db.get_promotion_relegation(cid)
        parts = []
        if up_cid is not None and up_cid in self.session.db.competitions:
            parts.append(f"Promotes to: {self.session.db.competitions[up_cid].display_name(lang)} ({up_cid})")
        if lo_cid is not None and lo_cid in self.session.db.competitions:
            parts.append(f"Relegates to: {self.session.db.competitions[lo_cid].display_name(lang)} ({lo_cid})")
        self.lbl_promo.setText("   |   ".join(parts) if parts else "Promotion / Relegation: none")
        self.btn_unlink.setEnabled(bool(parts))

        # Logo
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
            src = self.session.game_files.where_comp_logo(cid) or "CPK"
            self.lbl_logo_info.setText(src)
        else:
            self.lbl_logo.clear()
            self.lbl_logo.setText("No logo")
            self.lbl_logo_info.setText(f"emb_{cid:04d}_l.png not found")

        # Teams list
        prev_row = self.lst_teams.currentRow()
        self.lst_teams.clear()
        for idx, tid in enumerate(tids, start=1):
            t = self.session.db.teams.get(tid)
            tname = t.name if t else f"Team #{tid}"
            it = QListWidgetItem(f"{idx:2d}.  {tname}   ({tid})")
            it.setData(Qt.ItemDataRole.UserRole, tid)
            self.lst_teams.addItem(it)
        if 0 <= prev_row < self.lst_teams.count():
            self.lst_teams.setCurrentRow(prev_row)

    # --- Select Team flag ---

    def _fill_flag_combo(self) -> None:
        was = self._updating
        self._updating = True
        self.cmb_flag.clear()
        self.cmb_flag.addItem("Automatic (league country)", -1)
        self.cmb_flag.addItem("No flag", leagueflags.NO_FLAG)
        db = self.session.db
        items = [(leagueflags.country_label(db, c) or f"Country {c}", c) for c in db.countries]
        for name, c in sorted(items, key=lambda x: x[0].lower()):
            self.cmb_flag.addItem(f"{name} ({c})", c)
        self._updating = was

    def _flag_pixmap(self, country: int | None):
        if country is None or country == leagueflags.NO_FLAG:
            return None
        raw = self.session.game_files.read_flag(country)
        if not raw:
            return None
        try:
            img = ftex.load_any_image(raw)
            return pil_to_qpixmap(img).scaled(
                34, 22, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
        except Exception:
            return None

    def _refresh_flag(self) -> None:
        cid = self._current_cid
        db = self.session.db
        if cid is None or cid not in db.competitions:
            return
        was = self._updating
        self._updating = True
        hooked = leagueflags.needs_hook(db, cid)
        manual = db.league_flags.get(cid)
        idx = self.cmb_flag.findData(manual if manual is not None else -1)
        self.cmb_flag.setCurrentIndex(max(0, idx))
        self.cmb_flag.setEnabled(hooked)
        self._updating = was

        country, how = leagueflags.flag_country(db, cid)
        pm = self._flag_pixmap(country)
        self.lbl_flag.clear()
        if pm is not None:
            self.lbl_flag.setPixmap(pm)
        else:
            self.lbl_flag.setText("-")
        if not hooked:
            rid = leagueflags.league_reg_id(db, cid)
            self.lbl_flag_info.setText(
                "Original league: the game draws its flag itself."
                if rid is not None else "This competition is not a league."
            )
        elif country is None:
            self.lbl_flag_info.setText(
                "No flag: pick a country here (or a country in the box above), then File > Save."
            )
        else:
            self.lbl_flag_info.setText(
                f"{leagueflags.country_label(db, country) or 'Country'} (flag_{country:03d}) - installed with "
                f"SiderAddons\\modules\\{leagueflags.MODULE_NAME} on File > Save."
            )

    def _on_area_changed(self) -> None:
        if self._updating or self._current_cid is None:
            return
        area_val = self.cmb_area.currentData()
        comp = self.session.db.competitions.get(self._current_cid)
        if area_val is None or comp is None or comp.area == int(area_val):
            return
        self.session.db.set_competition_area(self._current_cid, int(area_val))
        self._refresh_flag()
        self.league_changed.emit()

    def _on_flag_changed(self) -> None:
        if self._updating or self._current_cid is None:
            return
        val = self.cmb_flag.currentData()
        db = self.session.db
        if val is None or int(val) < 0:
            db.league_flags.pop(self._current_cid, None)
        else:
            db.league_flags[self._current_cid] = int(val)
        db.dirty_tables.add("Competition")
        self._refresh_flag()
        self.league_changed.emit()

    def _apply_name(self) -> None:
        if self._current_cid is None:
            return
        nm = self.ed_name.text().strip()
        if not nm:
            return
        self.session.db.rename_competition(self._current_cid, nm)
        area_val = self.cmb_area.currentData()
        if area_val is not None:
            self.session.db.set_competition_area(self._current_cid, int(area_val))
        self._populate_combo()
        self.show_competition(self._current_cid)
        self.league_changed.emit()

    def _reset_name(self) -> None:
        if self._current_cid is None:
            return
        self.session.db.reset_competition_name(self._current_cid)
        self._populate_combo()
        self.show_competition(self._current_cid)
        self.league_changed.emit()

    def _delete_league(self) -> None:
        if self._current_cid is None:
            return
        cid = self._current_cid
        comp = self.session.db.competitions.get(cid)
        if comp is None:
            return
        t_cnt = len(self.session.db.comp_teams.get(cid, []))
        ans = QMessageBox.question(
            self,
            "Delete league",
            f"Delete league '{comp.display_name(get_language())}' (ID {cid})?\n\n"
            f"Its {t_cnt} clubs will NOT be deleted — they will simply become unassigned.\n"
            "Changes take effect after File > Save.",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        if self.session.db.delete_competition(cid):
            self._current_cid = None
            self._populate_combo()
            if self.cmb_comp.count() > 0:
                self._current_cid = int(self.cmb_comp.currentData())
            self._refresh_current()
            self.league_changed.emit()

    def _export_league_pack(self) -> None:
        if self._current_cid is None:
            return
        from ..core import teampack

        comp = self.session.db.competitions[self._current_cid]
        safe = "".join(c if c.isalnum() or c in " _-" else "_" for c in comp.name).strip() or str(comp.id)
        dst, _ = QFileDialog.getSaveFileName(
            self, "Export league pack", f"{safe}.fl27pack", "FL27 Pack (*.fl27pack)"
        )
        if not dst:
            return
        try:
            m = teampack.export_league_pack(self.session, self._current_cid, dst)
        except Exception as exc:
            QMessageBox.critical(self, "Export league pack", str(exc))
            return
        tot = lambda k: sum(t[k] for t in m["teams"])  # noqa: E731
        QMessageBox.information(
            self,
            "Export league pack",
            f"Exported {comp.name} ({len(m['teams'])} clubs) to:\n{dst}\n\n"
            f"Crest files: {tot('crests')}, kit definitions: {tot('kit_defs')}, kit textures: {tot('kit_textures')}\n"
            f"Players with a real face: {tot('faces')} (tattoo textures: {tot('tattoos')})",
        )

    def _import_league_pack(self) -> None:
        from ..core import teampack

        src, _ = QFileDialog.getOpenFileName(self, "Import league pack", "", "FL27 Pack (*.fl27pack)")
        if not src:
            return
        try:
            m = teampack.read_manifest(src)
            if m.get("kind") != "league":
                QMessageBox.information(self, "Import league pack", "This is a single-club pack: import it from the Teams tab.")
                return
            if QMessageBox.question(
                self,
                "Import league pack",
                f"Create the league '{m.get('league', {}).get('name', '?')}' with {len(m['teams'])} clubs?\n"
                "Clubs missing here are created with NEW players (new ids). Files overwritten are backed up "
                "(Teams tab > Undo last pack import). The database part reaches disk with File > Save.",
            ) != QMessageBox.StandardButton.Yes:
                return
            res = teampack.import_league_pack(self.session, src)
        except Exception as exc:
            QMessageBox.critical(self, "Import league pack", str(exc))
            return
        self.league_changed.emit()
        new = sum(1 for t in res["teams"] if t["created"])
        QMessageBox.information(
            self,
            "Import league pack",
            f"League created (id {res['comp_id']}): {len(res['teams'])} clubs ({new} new, {len(res['teams']) - new} updated).\n"
            "Use File > Save to write the database.",
        )

    def _export_logo(self) -> None:
        if self._current_cid is None:
            return
        raw = self.session.game_files.read_comp_logo(self._current_cid)
        if not raw:
            QMessageBox.information(self, "Export PNG", "No logo found for this competition.")
            return
        dst, _ = QFileDialog.getSaveFileName(
            self, "Export competition logo", f"emb_{self._current_cid:04d}.png", "PNG Images (*.png)"
        )
        if not dst:
            return
        img = ftex.load_any_image(raw)
        img.save(dst, "PNG")
        QMessageBox.information(self, "Export PNG", f"Saved to:\n{dst}")

    def _import_logo(self) -> None:
        if self._current_cid is None:
            return
        out_root = self.session.profile.output_livecpk_dir()
        if not out_root:
            QMessageBox.warning(self, "Import PNG", "Configure Sider folder first in Tools > Settings.")
            return
        src, _ = QFileDialog.getOpenFileName(
            self, "Import competition logo PNG", "", "Images (*.png *.webp *.jpg *.bmp)"
        )
        if not src:
            return
        bdir = os.path.join(BACKUP_DIR, self.session.profile.game_id)
        written = team_io.import_comp_logo(out_root, self._current_cid, src, backup_root=bdir)
        self.session.game_files.invalidate_comp_logo(self._current_cid)
        if out_root not in self.session.game_files.roots:
            self.session.game_files.roots.insert(0, out_root)
        self._refresh_current()
        QMessageBox.information(
            self, "Import PNG", f"Logo imported ({len(written)} sizes written to livecpk)."
        )

    def _restore_logo(self) -> None:
        if self._current_cid is None:
            return
        out_root = self.session.profile.output_livecpk_dir()
        if not out_root:
            return
        bdir = os.path.join(BACKUP_DIR, self.session.profile.game_id)
        removed = team_io.restore_comp_logo(out_root, self._current_cid, backup_root=bdir)
        self.session.game_files.invalidate_comp_logo(self._current_cid)
        self._refresh_current()
        if removed:
            QMessageBox.information(self, "Restore original", f"Removed {len(removed)} override file(s).")
        else:
            QMessageBox.information(self, "Restore original", "Already using original game logo.")

    def _move(self, delta: int) -> None:
        if self._current_cid is None:
            return
        row = self.lst_teams.currentRow()
        if row < 0:
            return
        new_row = row + delta
        if self.session.db.reorder_league_team(self._current_cid, row, new_row):
            self._refresh_current()
            self.lst_teams.setCurrentRow(new_row)
            self.league_changed.emit()

    def _swap_team(self) -> None:
        if self._current_cid is None:
            return
        it = self.lst_teams.currentItem()
        if it is None:
            QMessageBox.information(self, "Swap team", "Select a team in the list first.")
            return
        tid_a = it.data(Qt.ItemDataRole.UserRole)
        team_a = self.session.db.teams[tid_a]
        lang = get_language()
        items = []
        for tid, t in sorted(self.session.db.visible_teams().items(), key=lambda kv: kv[1].name.lower()):
            if tid == tid_a:
                continue
            cid = self.session.db.team_comp.get(tid)
            cname = self.session.db.competitions[cid].display_name(lang) if cid in self.session.db.competitions else "Other"
            items.append((tid, f"{t.name}  [{cname}]  (ID {tid})"))
        dlg = _ClubPickDialog("Swap with another league", f"Swap '{team_a.name}' with:", items, self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_id is not None:
            if self.session.db.swap_clubs(tid_a, dlg.selected_id):
                self._refresh_current()
                self.league_changed.emit()

    def _sort_league(self) -> None:
        if self._current_cid is None:
            return
        if self.session.db.sort_league_teams(self._current_cid):
            self._refresh_current()
            self.league_changed.emit()

    def _sort_all(self) -> None:
        n = self.session.db.sort_all_leagues()
        if n:
            self._refresh_current()
            self.league_changed.emit()
            QMessageBox.information(self, "Sort all leagues", f"Sorted {n} leagues A-Z.")

    def _open_selection(self) -> None:
        if self._current_cid is not None:
            self.open_selection_requested.emit(self._current_cid)

    def _update_pos_label(self) -> None:
        db = self.session.db
        after = getattr(db, "menu_order", {}).get(self._current_cid)
        comp = db.competitions.get(after) if after is not None else None
        lang = get_language()
        if comp is not None:
            self.lbl_pos.setText(f"Kick Off list position: right after {comp.display_name(lang)} (saved on Save, needs fl26 pack)")
        else:
            self.lbl_pos.setText("Kick Off list position: the game's default")
        self.btn_pos_reset.setEnabled(comp is not None)

    def _place_after(self) -> None:
        if self._current_cid is None:
            return
        db = self.session.db
        lang = get_language()
        items = [
            (c.id, f"{c.display_name(lang)}  (ID {c.id})")
            for c in sorted(db.competitions.values(), key=lambda c: db.league_sort_key(c, lang))
            if c.is_league and c.id != self._current_cid
        ]
        cur = db.competitions[self._current_cid].display_name(lang)
        dlg = _ClubPickDialog("Place league after", f"Put '{cur}' right after which league in the game's list?", items, self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_id is not None:
            if not hasattr(db, "menu_order"):
                db.menu_order = {}
            db.menu_order[self._current_cid] = int(dlg.selected_id)
            db.dirty_tables.add("Competition")
            self._update_pos_label()
            self.league_changed.emit()

    def _reset_place(self) -> None:
        db = self.session.db
        if getattr(db, "menu_order", {}).pop(self._current_cid, None) is not None:
            db.dirty_tables.add("Competition")
            self._update_pos_label()
            self.league_changed.emit()

    def _link_d2_below(self) -> None:
        if self._current_cid is None:
            return
        lang = get_language()
        items = [
            (c.id, f"{c.display_name(lang)}  (ID {c.id}, {len(self.session.db.comp_teams.get(c.id, []))} teams)")
            for c in sorted(self.session.db.competitions.values(), key=lambda c: self.session.db.league_sort_key(c, lang))
            if c.is_league and c.id != self._current_cid
        ]
        cur_name = self.session.db.competitions[self._current_cid].display_name(lang)
        dlg = _ClubPickDialog("Link lower division (D2)", f"Select D2 league below '{cur_name}':", items, self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_id is not None:
            if self.session.db.link_promotion_relegation(self._current_cid, dlg.selected_id):
                self._refresh_current()
                self.league_changed.emit()

    def _unlink_promo(self) -> None:
        if self._current_cid is None:
            return
        if self.session.db.unlink_promotion_relegation(self._current_cid):
            self._refresh_current()
            self.league_changed.emit()

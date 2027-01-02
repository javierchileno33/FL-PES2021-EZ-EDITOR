"""Cups tab — modeled directly on PES-13-EDITOR's `CupPanel.java`.

Three sub-tabs, one per kind of competition (FL-PES-2021-CONOCIMIENTO doc 02):
  - Menu cups: the tournaments played straight from the game's main menu (Cup mode).
  - Master League cups: domestic cups, super cups, play-offs, pre-season and the
    continental competitions a club only plays inside Master League.
  - Leagues: domestic leagues (reg_type 4 / 5 / 9) and custom leagues.

Each sub-tab: list on the left; on the right the name (CompetitionRegulation.bin),
logo PNG (emblemLc), and participant teams (CompetitionEntry.bin).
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
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..config import BACKUP_DIR
from ..core import chaincups, ftex, team_io, worldconf
from ..core.chaincups import fit_size
from ..core.pesdb import CompetitionRecord
from ..core.session import EditorSession
from ..i18n import get_language
from .league_panel import _ClubPickDialog
from .theme import pil_to_qpixmap

KIND_MENU = "menu"
KIND_ML = "ml"
KIND_LEAGUE = "league"

# Cups the game offers in its main menu (Cup mode), in the menu's order.
# The game data has no flag for this: FL_2027.exe hard-codes the list, so it is
# matched by Competition.bin code (checked with Javier on FL 2027, 2026-12-10).
MENU_CUP_CODES = (
    "EURO",
    "UEFA_CHAMPIONS_LEAGUE",
    "UEFA_EUROPE_LEAGUE",
    "COPA_LIBERTADORES",
    "AFC_CHAMPIONS_LEAGUE",
    "FIFA_WORLD_CUP",
    "COPA_AMERICA",
    "AFC_ASIA_CUP",
    "CUSTOM_CUP",
)

# Codes that are not competitions a user would edit (friendlies, training, testimonials).
_NOT_A_CUP_PREFIXES = ("SPE_",)


def ml_cup_kind(comp: CompetitionRecord) -> str:
    """Short label of what a Master League cup is, from its code and area."""
    code = comp.code.upper()
    if code.startswith("CHAMPIONS_CUP_"):
        return "Pre-season"
    if "SUPER_CUP" in code:
        return "Super cup"
    if "PLAYOFF" in code:
        return "Play-off"
    if comp.area == 26:  # 26 = custom / special (e.g. World Selection Challenge)
        return "Special"
    if comp.area in (1, 25):  # 1 = clubs international, 25 = national teams
        return "International"
    return "Domestic cup"


def league_kind(comp: CompetitionRecord) -> str:
    code = comp.code.upper()
    for d in ("D1", "D2", "D3"):
        if f"_{d}_" in code:
            return d
    if code == "CUSTOM_LEAGUE":
        return "Custom (menu)"
    if comp.id >= 150:
        return "New"
    return "League"


def competitions_of_kind(db, kind: str) -> list[CompetitionRecord]:
    comps = db.competitions
    if kind == KIND_MENU:
        by_code = {c.code: c for c in comps.values()}
        return [by_code[code] for code in MENU_CUP_CODES if code in by_code]
    if kind == KIND_LEAGUE:
        return sorted((c for c in comps.values() if c.is_league), key=lambda c: c.id)
    menu = set(MENU_CUP_CODES)
    out = [c for c in db.cups_list() if c.code not in menu and not c.code.startswith(_NOT_A_CUP_PREFIXES)]
    seen = {c.id for c in out}
    # Pre-season friendly cups (CHAMPIONS_CUP_*) are Master League tournaments too.
    out += [c for c in comps.values() if c.code.startswith("CHAMPIONS_CUP_") and c.id not in seen]
    out.sort(key=lambda c: c.id)
    return out


_KIND_TEXT = {
    KIND_MENU: (
        "Cups playable from the main menu",
        "Played from the game's main menu (Cup mode). The list comes from the game executable, "
        "so cups cannot be added here; you can rename them, change the logo and the eligible teams.",
        "Filter menu cups...",
        "Cup",
    ),
    KIND_ML: (
        "Master League cups",
        "Domestic cups, super cups, play-offs, pre-season and international club cups "
        "that a team plays inside Master League.",
        "Filter Master League cups...",
        "Cup",
    ),
    KIND_LEAGUE: (
        "Leagues",
        "Domestic leagues (league tables) and new leagues. Adding a team here moves it out of its old league.",
        "Filter leagues...",
        "League",
    ),
}


class CupsTab(QWidget):
    """Container with one sub-tab per kind of competition."""

    data_changed = Signal()

    def __init__(self, session: EditorSession, parent=None):
        super().__init__(parent)
        self.session = session
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.sub_tabs = QTabWidget()
        self.panel_menu = CompetitionPanel(session, KIND_MENU)
        self.panel_ml = CompetitionPanel(session, KIND_ML)
        self.panel_leagues = CompetitionPanel(session, KIND_LEAGUE)
        self.panels = (self.panel_menu, self.panel_ml, self.panel_leagues)
        self.sub_tabs.addTab(self.panel_menu, "Menu cups")
        self.sub_tabs.addTab(self.panel_ml, "Master League cups")
        self.sub_tabs.addTab(self.panel_leagues, "Leagues")
        for p in self.panels:
            p.data_changed.connect(self._on_panel_changed)
        self.sub_tabs.currentChanged.connect(self._on_sub_tab_changed)
        lay.addWidget(self.sub_tabs)

    def _current_panel(self) -> "CompetitionPanel":
        return self.sub_tabs.currentWidget()

    def _on_sub_tab_changed(self, _idx: int) -> None:
        self._current_panel().ensure_loaded()

    def _on_panel_changed(self) -> None:
        sender = self.sender()
        for p in self.panels:
            if p is not sender:
                p.mark_stale()
        self.data_changed.emit()

    def ensure_loaded(self) -> None:
        self._current_panel().ensure_loaded()

    def refresh(self) -> None:
        for p in self.panels:
            p.mark_stale()
        self._current_panel().refresh()


class CompetitionPanel(QWidget):
    data_changed = Signal()

    def __init__(self, session: EditorSession, kind: str, parent=None):
        super().__init__(parent)
        self.session = session
        self.kind = kind
        self._current_cid: int | None = None
        title, help_text, placeholder, noun = _KIND_TEXT[kind]
        self._noun = noun

        root = QHBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(splitter)

        # Left: Cups and tournaments list
        left_grp = QGroupBox(title)
        left_grp.setMinimumWidth(260)
        l_lay = QVBoxLayout(left_grp)
        l_lay.setSpacing(4)

        lbl_help = QLabel(help_text)
        lbl_help.setWordWrap(True)
        lbl_help.setStyleSheet("color: #555555; font-size: 10px;")
        l_lay.addWidget(lbl_help)

        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText(placeholder)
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

        grp_set = QGroupBox(f"{noun} (CompetitionRegulation.bin)")
        s_lay = QVBoxLayout(grp_set)
        row = QHBoxLayout()
        row.addWidget(QLabel("Name:"))
        self.ed_name = QLineEdit()
        row.addWidget(self.ed_name, 1)
        self.btn_apply = QPushButton("Apply")
        self.btn_apply.clicked.connect(self._apply_name)
        self.btn_reset = QPushButton("Reset name")
        self.btn_reset.clicked.connect(self._reset_name)
        self.btn_del_cup = QPushButton(f"Delete {noun.lower()}")
        self.btn_del_cup.setStyleSheet("color: #b91c1c;")
        self.btn_del_cup.clicked.connect(self._delete_cup)
        row.addWidget(self.btn_apply)
        row.addWidget(self.btn_reset)
        row.addWidget(self.btn_del_cup)
        # Menu cups are hard-coded in the game executable: deleting one would only break the menu.
        self.btn_del_cup.setVisible(kind != KIND_MENU)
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
        self.btn_add_league = QPushButton("Add league...")
        self.btn_add_league.setToolTip("Add every club of a league to this cup in one step (clubs already in it are skipped).")
        self.btn_add_league.clicked.connect(self._add_league)
        # Leagues: a club plays in one league only, so adding a whole league there makes no sense.
        self.btn_add_league.setVisible(kind == KIND_ML)
        t_btns.addWidget(self.btn_add_team)
        t_btns.addWidget(self.btn_add_league)
        t_btns.addWidget(self.btn_rem_team)
        t_btns.addStretch()
        t_lay.addLayout(t_btns)
        r_lay.addWidget(grp_teams, 1)

        splitter.addWidget(right)
        splitter.setSizes([330, 960])
        self._initialized = False

    def ensure_loaded(self) -> None:
        if not self._initialized:
            self._initialized = True
            self._fill_cups()

    def mark_stale(self) -> None:
        """Data changed elsewhere: reload next time this sub-tab is shown."""
        self._initialized = False

    def _tag(self, c: CompetitionRecord) -> str:
        if self.kind == KIND_ML:
            return f"{ml_cup_kind(c)} · "
        if self.kind == KIND_LEAGUE:
            return f"{league_kind(c)} · "
        return ""

    def _fill_cups(self) -> None:
        # Rebuild without firing selection signals (clear()/addItem() would move the
        # selection to another competition), then show the kept one once.
        keep = self._current_cid
        q = self.ed_search.text().strip().lower()
        lang = get_language()
        cups = competitions_of_kind(self.session.db, self.kind)
        sel_row = -1
        self.lst_cups.blockSignals(True)
        try:
            self.lst_cups.clear()
            for c in cups:
                nm = c.display_name(lang)
                if q and q not in nm.lower() and q not in c.code.lower() and q != str(c.id):
                    continue
                cnt = len(self.session.db.comp_teams.get(c.id, []))
                it = QListWidgetItem(f"  {self._tag(c)}{nm}   [{cnt}]  ({c.id})")
                it.setData(Qt.ItemDataRole.UserRole, c.id)
                self.lst_cups.addItem(it)
                if c.id == keep:
                    sel_row = self.lst_cups.count() - 1
            if sel_row < 0 and self.lst_cups.count() > 0:
                sel_row = 0
            self.lst_cups.setCurrentRow(sel_row)
        finally:
            self.lst_cups.blockSignals(False)
        if sel_row >= 0:
            self._on_cup_selected(self.lst_cups.item(sel_row))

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
            f"Delete {self._noun.lower()}",
            f"Delete {self._noun.lower()} '{comp.display_name(get_language())}' (ID {cid})?\n\n"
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
            QMessageBox.information(self, "Export PNG", f"No logo found for this {self._noun.lower()}.")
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
            for tid, t in sorted(self.session.db.visible_teams().items(), key=lambda kv: kv[1].name.lower())
            if tid not in existing
        ]
        dlg = _ClubPickDialog(f"Add team to {self._noun.lower()}", "Select a team to add:", items, self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_id is not None:
            # A club plays in one league only; it can enter any number of cups.
            move = self.kind == KIND_LEAGUE
            if self.session.db.add_team_to_comp(dlg.selected_id, self._current_cid, remove_from_other_league=move):
                if not move:
                    self.session.db.grow_cup_num_teams(self._current_cid)
                self._fill_cups()
                self.data_changed.emit()

    def _add_league(self) -> None:
        if self._current_cid is None:
            return
        db = self.session.db
        cid = self._current_cid
        lang = get_language()
        in_cup = set(db.comp_teams.get(cid, []))
        items = []
        for lg in sorted((c for c in db.competitions.values() if c.is_league), key=lambda c: c.id):
            tids = db.comp_teams.get(lg.id, [])
            if not tids or lg.id == cid:
                continue
            new = sum(1 for t in tids if t not in in_cup)
            items.append((lg.id, f"{lg.display_name(lang)}  (ID {lg.id}) · {len(tids)} clubs, {new} not in this cup"))
        dlg = _ClubPickDialog(
            "Add league to cup", "Select a league; all its clubs will enter this cup:", items, self
        )
        if dlg.exec() != QDialog.DialogCode.Accepted or dlg.selected_id is None:
            return
        lg = db.competitions[dlg.selected_id]
        added = db.add_league_to_comp(lg.id, cid)
        if added:
            self._fill_cups()
            self.data_changed.emit()
        skipped = len(db.comp_teams.get(lg.id, [])) - len(added)
        msg = f"{len(added)} club(s) of '{lg.display_name(lang)}' added to this cup."
        if skipped:
            msg += f"\n{skipped} already in it (skipped)."
        msg += "\nChanges take effect after File > Save."
        QMessageBox.information(self, "Add league", msg)
        self._offer_chain_cup(lg.id, cid)

    def _offer_chain_cup(self, lower_cid: int, cup_cid: int) -> None:
        """FL 2027 fills a national cup with the region's lowest-regulation-id league and the one
        linked below it: tell fl26chain which leagues fill this cup (what FL Mod Studio does)."""
        db = self.session.db
        cup_reg = db.comp_reg_id(cup_cid)
        lower_reg = db.comp_reg_id(lower_cid)
        if not cup_reg or not lower_reg:
            return
        counts: dict[int, int] = {}
        for tid in db.comp_teams.get(cup_cid, []):
            for lg in db.competitions.values():
                if lg.is_league and lg.id != lower_cid and lg.id != cup_cid and tid in db.comp_teams.get(lg.id, []):
                    counts[lg.id] = counts.get(lg.id, 0) + 1
        if not counts:
            return
        upper_cid = max(counts, key=counts.get)
        upper_reg = db.comp_reg_id(upper_cid)
        sdir = self.session.profile.sider_dir
        if not upper_reg or not sdir or not os.path.isdir(sdir):
            return
        total = len(db.comp_teams.get(cup_cid, []))
        size = fit_size(total)
        ans = QMessageBox.question(
            self,
            "Add league",
            "FL 2027 fills a national cup with the region's league of lowest regulation id plus the league "
            "linked below it, so the added clubs may still be left out.\n\n"
            f"Tell the game to fill cup {cup_reg} with leagues {upper_reg} and {lower_reg} "
            f"(up to {size} clubs)? This adds one managed line to SiderAddons\\modules\\fl26chain.lua "
            "(needs the FL26 pack; backup made).",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        try:
            bdir = os.path.join(BACKUP_DIR, self.session.profile.game_id)
            chaincups.set_cup(sdir, cup_reg, upper_reg, lower_reg, size, backup_root=bdir)
            worldconf.set_cup(sdir, cup_reg, lower_reg, size, backup_root=bdir)
            QMessageBox.information(
                self, "Add league",
                f"fl26chain.lua updated: cup {cup_reg} <- leagues {upper_reg} + {lower_reg}, up to {size} clubs.\n"
                "Start a NEW Master League to see it.",
            )
        except Exception as exc:
            QMessageBox.warning(self, "Add league", str(exc))

    def _remove_team(self) -> None:
        if self._current_cid is None:
            return
        it = self.lst_teams.currentItem()
        if it is None:
            return
        tid = int(it.data(Qt.ItemDataRole.UserRole))
        if self.session.db.remove_team_from_comp(tid, self._current_cid):
            self._fill_cups()
            self.data_changed.emit()

    def refresh(self) -> None:
        self._initialized = True
        self._fill_cups()

"""Teams tab — modeled directly on PES-13-EDITOR's `TeamPanel.java`.

Left: Search + flat grouped list with bold tinted league headers (#e1e6f0) and teams with live crests.
Right: QStackedWidget switching between Team view (names, stadium, emblem, inline Squad table) and LeaguePanel.
"""

import io
import os

from PIL import Image
from PySide6.QtCore import QSize, Qt, QThread, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QFont, QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..config import BACKUP_DIR, CACHE_DIR
from ..core import ftex, kitreg, team_io
from ..core.session import EditorSession
from ..i18n import get_language
from .league_panel import LeaguePanel, _ClubPickDialog
from .player_dialog import PlayerDialog
from .theme import pil_to_qpixmap

ROLE_KIND = Qt.ItemDataRole.UserRole
ROLE_ID = Qt.ItemDataRole.UserRole + 1


class _CrestLoader(QThread):
    crest_ready = Signal(int, bytes)

    def __init__(self, session: EditorSession, team_ids: list[int], thumb_dir: str, parent=None):
        super().__init__(parent)
        self.session = session
        self.team_ids = team_ids
        self.thumb_dir = thumb_dir
        self._stop = False

    def stop(self) -> None:
        self._stop = True

    def run(self) -> None:
        os.makedirs(self.thumb_dir, exist_ok=True)
        for tid in self.team_ids:
            if self._stop:
                return
            cache_file = os.path.join(self.thumb_dir, f"{tid}.png")
            live_file = self.session.game_files.crest_disk_path(tid)
            use_cache = os.path.isfile(cache_file)
            if use_cache and live_file:
                try:
                    if os.path.getmtime(live_file) >= os.path.getmtime(cache_file):
                        use_cache = False
                except OSError:
                    use_cache = False
            if use_cache:
                try:
                    with open(cache_file, "rb") as fh:
                        self.crest_ready.emit(tid, fh.read())
                    continue
                except OSError:
                    pass
            raw = self.session.game_files.read_crest(tid)
            if not raw:
                continue
            try:
                img = ftex.load_any_image(raw)
                img.thumbnail((20, 20), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                img.save(buf, "PNG")
                png_bytes = buf.getvalue()
                try:
                    with open(cache_file, "wb") as fh:
                        fh.write(png_bytes)
                except OSError:
                    pass
                self.crest_ready.emit(tid, png_bytes)
            except Exception:
                continue


class TeamsTab(QWidget):
    open_squad_requested = Signal(int)
    open_kits_requested = Signal(int)
    open_selection_requested = Signal(int)
    data_changed = Signal()

    def __init__(self, session: EditorSession, parent=None):
        super().__init__(parent)
        self.session = session
        self._current_tid: int | None = None
        self._current_cid: int | None = None
        self._team_items: dict[int, QListWidgetItem] = {}
        self._icon_cache: dict[int, QIcon] = {}
        self._loader: _CrestLoader | None = None
        self._refilling = False

        root = QHBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(splitter)

        # ---- Left pane: Search + flat grouped list ----
        left = QWidget()
        left.setMinimumWidth(240)
        l_lay = QVBoxLayout(left)
        l_lay.setContentsMargins(2, 2, 2, 2)
        l_lay.setSpacing(4)

        sp = QHBoxLayout()
        sp.addWidget(QLabel("Search"))
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("Team, league or ID...")
        self.ed_search.textChanged.connect(self._fill_list)
        sp.addWidget(self.ed_search, 1)
        l_lay.addLayout(sp)

        self.lst = QListWidget()
        self.lst.setIconSize(QSize(20, 20))
        self.lst.currentItemChanged.connect(self._on_list_selected)
        self.lst.itemDoubleClicked.connect(self._on_list_double_clicked)
        self.lst.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.lst.customContextMenuRequested.connect(self._show_context_menu)
        l_lay.addWidget(self.lst, 1)
        splitter.addWidget(left)

        # ---- Right pane: QStackedWidget (page 0 = Team, page 1 = LeaguePanel) ----
        self.right_stack = QStackedWidget()
        self.team_page = self._build_team_page()
        self.league_panel = LeaguePanel(self.session)
        self.league_panel.league_changed.connect(self._on_league_panel_changed)
        self.league_panel.open_selection_requested.connect(self.open_selection_requested.emit)
        self.right_stack.addWidget(self.team_page)
        self.right_stack.addWidget(self.league_panel)
        splitter.addWidget(self.right_stack)
        splitter.setSizes([290, 1000])

        self._populate_stadiums()
        self._fill_list()
        self._start_crest_loader()

    def _build_team_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(6, 4, 6, 4)
        lay.setSpacing(6)

        # Top bar: Name, Short, Apply, Squad and tactics..., Kits...
        names_bar = QHBoxLayout()
        names_bar.setSpacing(6)
        names_bar.addWidget(QLabel("Name"))
        self.ed_name = QLineEdit()
        self.ed_name.setMinimumWidth(210)
        names_bar.addWidget(self.ed_name, 1)

        names_bar.addWidget(QLabel("Short"))
        self.ed_short = QLineEdit()
        self.ed_short.setMaxLength(3)
        self.ed_short.setFixedWidth(52)
        names_bar.addWidget(self.ed_short)

        self.btn_apply = QPushButton("Apply")
        self.btn_apply.clicked.connect(self._apply_team)
        names_bar.addWidget(self.btn_apply)

        self.btn_tactics = QPushButton("Squad and tactics...")
        self.btn_tactics.clicked.connect(self._open_tactics)
        names_bar.addWidget(self.btn_tactics)

        self.btn_kits = QPushButton("Kits...")
        self.btn_kits.setToolTip("Game kits (CPK / livecpk) and Sider kits (content/kits) in one window")
        self.btn_kits.clicked.connect(self._open_kits)
        names_bar.addWidget(self.btn_kits)
        lay.addLayout(names_bar)

        # Middle info + Emblem box
        mid = QHBoxLayout()
        mid.setSpacing(8)

        # Left info card (Stadium, league, team I/O)
        grp_info = QGroupBox("Team details")
        i_lay = QVBoxLayout(grp_info)
        i_lay.setSpacing(6)

        self.lbl_info = QLabel("Select a team or click a league header to edit a league.")
        self.lbl_info.setStyleSheet("color: #333333;")
        i_lay.addWidget(self.lbl_info)

        stad_row = QHBoxLayout()
        stad_row.addWidget(QLabel("Stadium:"))
        self.cmb_stadium = QComboBox()
        self.cmb_stadium.setEditable(True)
        self.cmb_stadium.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        stad_row.addWidget(self.cmb_stadium, 1)
        i_lay.addLayout(stad_row)

        self.chk_licensed = QCheckBox("Licensed club (real crest and kits)")
        self.chk_licensed.setToolTip(
            "Team.bin flag +0x54. Fake clubs (Ceres Negros, Zamora FC...) are unlicensed: the game shows\n"
            "their fake crest and Sider drops their Kitserver kits. Tick it when you turn one into a real club."
        )
        self.chk_licensed.toggled.connect(self._on_licensed_toggled)
        i_lay.addWidget(self.chk_licensed)

        io_row = QHBoxLayout()
        self.btn_exp_team = QPushButton("Export team...")
        self.btn_exp_team.clicked.connect(self._export_team)
        self.btn_imp_team = QPushButton("Import team...")
        self.btn_imp_team.clicked.connect(self._import_team)
        self.btn_swap = QPushButton("Swap club...")
        self.btn_swap.clicked.connect(self._swap_club)
        self.btn_move = QPushButton("Move to league...")
        self.btn_move.clicked.connect(self._move_club)
        self.btn_del_team = QPushButton("Delete team")
        self.btn_del_team.setStyleSheet("color: #b91c1c;")
        self.btn_del_team.clicked.connect(self._delete_team)
        io_row.addWidget(self.btn_exp_team)
        io_row.addWidget(self.btn_imp_team)
        io_row.addWidget(self.btn_swap)
        io_row.addWidget(self.btn_move)
        io_row.addWidget(self.btn_del_team)
        io_row.addStretch()
        i_lay.addLayout(io_row)

        pack_row = QHBoxLayout()
        self.btn_exp_pack = QPushButton("Export FULL pack (.fl27pack)...")
        self.btn_exp_pack.setToolTip("Team data + crest + kits + faces + tattoos, to move the club to another installation")
        self.btn_exp_pack.clicked.connect(self._export_pack)
        self.btn_imp_pack = QPushButton("Import FULL pack...")
        self.btn_imp_pack.clicked.connect(self._import_pack)
        self.btn_undo_pack = QPushButton("Undo last pack import")
        self.btn_undo_pack.clicked.connect(self._undo_pack)
        pack_row.addWidget(self.btn_exp_pack)
        pack_row.addWidget(self.btn_imp_pack)
        pack_row.addWidget(self.btn_undo_pack)
        pack_row.addStretch()
        i_lay.addLayout(pack_row)
        mid.addWidget(grp_info, 1)

        # Right Emblem box (like PES-13-EDITOR emblemBox())
        grp_emb = QGroupBox("Emblem (PNG, livecpk)")
        e_lay = QVBoxLayout(grp_emb)
        e_row = QHBoxLayout()
        self.lbl_emblem = QLabel("No emblem")
        self.lbl_emblem.setFixedSize(96, 96)
        self.lbl_emblem.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_emblem.setStyleSheet("background-color: #ffffff; border: 1px solid #c0c0c0;")
        e_row.addWidget(self.lbl_emblem)

        e_btns = QVBoxLayout()
        e_btns.setSpacing(3)
        self.btn_exp_emb = QPushButton("Export PNG...")
        self.btn_exp_emb.clicked.connect(self._export_emblem)
        self.btn_imp_emb = QPushButton("Import PNG...")
        self.btn_imp_emb.clicked.connect(self._import_emblem)
        self.btn_rst_emb = QPushButton("Restore original")
        self.btn_rst_emb.clicked.connect(self._restore_emblem)
        e_btns.addWidget(self.btn_exp_emb)
        e_btns.addWidget(self.btn_imp_emb)
        e_btns.addWidget(self.btn_rst_emb)
        e_btns.addStretch()
        e_row.addLayout(e_btns)
        e_lay.addLayout(e_row)

        self.lbl_emblem_info = QLabel(" ")
        self.lbl_emblem_info.setStyleSheet("color: #555555; font-size: 10px;")
        e_lay.addWidget(self.lbl_emblem_info)
        mid.addWidget(grp_emb)
        lay.addLayout(mid)

        # Squad GroupBox (exact PES-13-EDITOR layout!)
        grp_sq = QGroupBox("Squad (first 11 = starters; double-click a player to edit)")
        sq_lay = QVBoxLayout(grp_sq)
        sq_lay.setSpacing(4)

        self.tbl_squad = QTableWidget(0, 6)
        self.tbl_squad.setHorizontalHeaderLabels(["No.", "Name", "Pos", "OVR", "Age", "Nationality"])
        self.tbl_squad.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_squad.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tbl_squad.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_squad.verticalHeader().setVisible(False)
        self.tbl_squad.verticalHeader().setDefaultSectionSize(22)
        self.tbl_squad.setAlternatingRowColors(True)
        hh = self.tbl_squad.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.tbl_squad.setColumnWidth(0, 44)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.tbl_squad.setColumnWidth(2, 52)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.tbl_squad.setColumnWidth(3, 48)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.tbl_squad.setColumnWidth(4, 44)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.Interactive)
        self.tbl_squad.setColumnWidth(5, 130)
        self.tbl_squad.itemDoubleClicked.connect(self._on_squad_double_clicked)
        sq_lay.addWidget(self.tbl_squad, 1)

        sq_btns = QHBoxLayout()
        sq_btns.setSpacing(4)
        self.btn_edit_p = QPushButton("Edit player")
        self.btn_edit_p.clicked.connect(self._edit_selected_player)
        self.btn_up = QPushButton("Move up")
        self.btn_up.clicked.connect(lambda: self._move_player(-1))
        self.btn_down = QPushButton("Move down")
        self.btn_down.clicked.connect(lambda: self._move_player(1))
        self.btn_num = QPushButton("Shirt No...")
        self.btn_num.clicked.connect(self._change_shirt_num)
        self.btn_release = QPushButton("Release player")
        self.btn_release.setToolTip("Removes the player from this team (he becomes a free agent if in no other team).")
        self.btn_release.clicked.connect(self._release_selected_player)
        self.btn_exp_p = QPushButton("Export player...")
        self.btn_exp_p.clicked.connect(self._export_player)
        self.btn_imp_p = QPushButton("Import player...")
        self.btn_imp_p.clicked.connect(self._import_player)

        for b in (
            self.btn_edit_p, self.btn_up, self.btn_down, self.btn_num,
            self.btn_release, self.btn_exp_p, self.btn_imp_p,
        ):
            sq_btns.addWidget(b)
        sq_btns.addStretch()
        sq_lay.addLayout(sq_btns)
        lay.addWidget(grp_sq, 1)
        return page

    def _populate_stadiums(self) -> None:
        self.cmb_stadium.clear()
        self.cmb_stadium.addItem("-", 0)
        for sid, name in sorted(self.session.db.stadiums.items(), key=lambda kv: kv[1].lower()):
            self.cmb_stadium.addItem(f"{name} ({sid})", sid)

    def _fill_list(self) -> None:
        self._refilling = True
        self.lst.setUpdatesEnabled(False)
        self.lst.clear()
        self._team_items.clear()
        q = self.ed_search.text().strip().lower()
        db = self.session.db
        lang = get_language()

        header_bg = QBrush(QColor(225, 230, 240))
        header_font = QFont()
        header_font.setBold(True)

        leagues = [
            c for c in db.competitions.values()
            if (c.is_league or c.is_national_group) and db.comp_teams.get(c.id)
        ]
        leagues.sort(key=lambda c: db.league_sort_key(c, lang))

        shown_tids: set[int] = set()
        for comp in leagues:
            cname = comp.display_name(lang)
            tids = db.comp_teams.get(comp.id, [])
            matching = []
            for tid in tids:
                t = db.teams.get(tid)
                if t is None or t.is_internal_ml:
                    continue
                if not q or q in t.name.lower() or q == str(tid) or q in cname.lower():
                    matching.append(t)
            if not matching:
                continue
            hdr = QListWidgetItem(f" {cname}  ({len(tids)})")
            hdr.setFont(header_font)
            hdr.setBackground(header_bg)
            hdr.setData(ROLE_KIND, "league")
            hdr.setData(ROLE_ID, comp.id)
            self.lst.addItem(hdr)

            for t in matching:
                shown_tids.add(t.id)
                it = QListWidgetItem(f"    {t.name}   ({t.id})")
                it.setData(ROLE_KIND, "team")
                it.setData(ROLE_ID, t.id)
                if t.id in self._icon_cache:
                    it.setIcon(self._icon_cache[t.id])
                self.lst.addItem(it)
                self._team_items[t.id] = it

        # Teams without a league / national group but that play another competition (EURO, World Cup,
        # Copa America, UEFA/AFC/CONMEBOL clubs...): group them under that competition instead of "Other".
        vis_teams = db.visible_teams()
        rest_all = {tid for tid in vis_teams if tid not in shown_tids}
        pri = ("EURO", "COPA_AMERICA", "AFC_ASIA_CUP", "AFRICA_NATIONS_CUP", "FIFA_WORLD_CUP")
        extra = [
            c for c in db.competitions.values()
            if not (c.is_league or c.is_national_group)
            and (c.code in pri or not (c.code.endswith("_CUP") or "SUPER" in c.code or "MATCH" in c.code
                                       or c.code.startswith("CUSTOM") or c.code == "WORLD_SELECTION"))
        ]
        extra = [c for c in extra if db.comp_teams.get(c.id)]
        extra.sort(key=lambda c: (pri.index(c.code) if c.code in pri else len(pri), c.display_name(lang).lower()))
        for comp in extra:
            tids = [t for t in db.comp_teams.get(comp.id, []) if t in rest_all]
            if not tids:
                continue
            matching = [
                db.teams[t] for t in tids
                if not q or q in db.teams[t].name.lower() or q == str(t) or q in comp.display_name(lang).lower()
            ]
            rest_all.difference_update(tids)
            if not matching:
                continue
            hdr = QListWidgetItem(f" {comp.display_name(lang)} (no league)  ({len(tids)})")
            hdr.setFont(header_font)
            hdr.setBackground(header_bg)
            hdr.setData(ROLE_KIND, "other")
            hdr.setData(ROLE_ID, -1)
            self.lst.addItem(hdr)
            for t in matching:
                shown_tids.add(t.id)
                it = QListWidgetItem(f"    {t.name}   ({t.id})")
                it.setData(ROLE_KIND, "team")
                it.setData(ROLE_ID, t.id)
                if t.id in self._icon_cache:
                    it.setIcon(self._icon_cache[t.id])
                self.lst.addItem(it)
                self._team_items[t.id] = it

        # Unassigned teams: national teams first, then Classics / Legends, then clubs grouped by country (A-Z), each A-Z.
        def _country(t) -> str:
            return db.country_name(t.country_id) or f"Country #{t.country_id}"

        def _label(t) -> str:
            nm = t.name.strip()
            return nm if nm and nm != "-" else f"Club #{t.id}"

        others = [
            t for tid, t in vis_teams.items()
            if tid not in shown_tids
            and (not q or q in _label(t).lower() or q == str(tid) or q in _country(t).lower())
        ]
        if others:
            hdr = QListWidgetItem(f" Other / Unassigned  ({len(others)})")
            hdr.setFont(header_font)
            hdr.setBackground(header_bg)
            hdr.setData(ROLE_KIND, "other")
            hdr.setData(ROLE_ID, -1)
            self.lst.addItem(hdr)

            sub_font = QFont()
            sub_font.setBold(True)
            sub_fg = QBrush(QColor(70, 90, 130))
            def _is_nat(t) -> bool:
                # Flag bit, or a team named like its own country (a few national teams lack the bit)
                return t.is_national or t.name.lower() == db.country_name(t.country_id).lower()

            nationals = sorted((t for t in others if _is_nat(t)), key=lambda t: _label(t).lower())
            classics = sorted((t for t in others if not _is_nat(t) and t.is_classic), key=lambda t: _label(t).lower())
            by_country: dict[str, list] = {}
            cid_of: dict[str, int] = {}
            for t in others:
                if not _is_nat(t) and not t.is_classic:
                    by_country.setdefault(_country(t), []).append(t)
                    cid_of[_country(t)] = t.country_id
            groups = []
            if nationals:
                groups.append(("National teams", nationals))
            if classics:
                groups.append(("Classics / Legends", classics))
            # Real country names A-Z; unnamed ids ("Country #n") at the end
            for cname in sorted(by_country, key=lambda c: (c.startswith("Country #"), cid_of[c] if c.startswith("Country #") else 0, c.lower())):
                groups.append((f"Clubs · {cname}", sorted(by_country[cname], key=lambda t: _label(t).lower())))

            for title, teams in groups:
                sub = QListWidgetItem(f"   {title}  ({len(teams)})")
                sub.setFont(sub_font)
                sub.setForeground(sub_fg)
                sub.setData(ROLE_KIND, "other")
                sub.setData(ROLE_ID, -1)
                self.lst.addItem(sub)
                for t in teams:
                    it = QListWidgetItem(f"      {_label(t)}   ({t.id})")
                    it.setData(ROLE_KIND, "team")
                    it.setData(ROLE_ID, t.id)
                    if t.id in self._icon_cache:
                        it.setIcon(self._icon_cache[t.id])
                    self.lst.addItem(it)
                    self._team_items[t.id] = it

        # Restore previous selection
        if self._current_cid is not None:
            for i in range(self.lst.count()):
                it = self.lst.item(i)
                if it.data(ROLE_KIND) == "league" and it.data(ROLE_ID) == self._current_cid:
                    self.lst.setCurrentItem(it)
                    break
        elif self._current_tid is not None and self._current_tid in self._team_items:
            self.lst.setCurrentItem(self._team_items[self._current_tid])
        self.lst.setUpdatesEnabled(True)
        self._refilling = False

    def _start_crest_loader(self) -> None:
        if self._loader is not None and self._loader.isRunning():
            self._loader.stop()
            self._loader.wait(500)
        thumb_dir = os.path.join(CACHE_DIR, f"crests_{self.session.profile.game_id}")
        tids = list(self.session.db.visible_teams().keys())
        self._loader = _CrestLoader(self.session, tids, thumb_dir, self)
        self._loader.crest_ready.connect(self._on_crest_ready)
        self._loader.start()

    def _on_crest_ready(self, tid: int, png_bytes: bytes) -> None:
        pm = QPixmap()
        if not pm.loadFromData(png_bytes, "PNG"):
            return
        icon = QIcon(pm)
        self._icon_cache[tid] = icon
        it = self._team_items.get(tid)
        if it is not None:
            it.setIcon(icon)

    def _on_list_selected(self, item: QListWidgetItem | None, _prev=None) -> None:
        if self._refilling or item is None:
            return
        kind = item.data(ROLE_KIND)
        obj_id = item.data(ROLE_ID)
        if kind == "league":
            self._current_cid = int(obj_id)
            self._current_tid = None
            self.league_panel.show_competition(self._current_cid)
            self.right_stack.setCurrentWidget(self.league_panel)
        elif kind == "team":
            self._current_cid = None
            self._current_tid = int(obj_id)
            self.right_stack.setCurrentWidget(self.team_page)
            self._show_team(self._current_tid)

    def _on_list_double_clicked(self, item: QListWidgetItem) -> None:
        if item and item.data(ROLE_KIND) == "team":
            self.open_squad_requested.emit(int(item.data(ROLE_ID)))

    def _show_team(self, tid: int) -> None:
        db = self.session.db
        team = db.teams.get(tid)
        if team is None:
            return
        lang = get_language()
        self.ed_name.setText(team.name)
        self.ed_short.setText(team.short_name)

        cid = db.team_comp.get(tid)
        cname = db.competitions[cid].display_name(lang) if cid in db.competitions else "Unassigned"
        squad = db.team_squads.get(tid, [])
        self.lbl_info.setText(f"ID: {tid}   |   League: {cname}   |   Squad: {len(squad)} players")

        self.chk_licensed.blockSignals(True)
        self.chk_licensed.setChecked(team.licensed)
        self.chk_licensed.blockSignals(False)

        sidx = self.cmb_stadium.findData(team.stadium_id)
        if sidx >= 0:
            self.cmb_stadium.setCurrentIndex(sidx)
        else:
            self.cmb_stadium.setCurrentIndex(0)

        # Emblem preview
        raw = self.session.game_files.read_crest(tid)
        if raw:
            try:
                img = ftex.load_any_image(raw)
                pm = pil_to_qpixmap(img).scaled(
                    88, 88, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
                self.lbl_emblem.setPixmap(pm)
                self.lbl_emblem.setText("")
            except Exception:
                self.lbl_emblem.clear()
                self.lbl_emblem.setText("Error")
            self.lbl_emblem_info.setText(self.session.game_files.where_crest(tid) or "CPK")
        else:
            self.lbl_emblem.clear()
            self.lbl_emblem.setText("No emblem")
            self.lbl_emblem_info.setText(f"e_{tid:06d}_r_l.png not found")

        # Populate inline Squad table
        self._populate_squad_table(tid)

    def _populate_squad_table(self, tid: int) -> None:
        db = self.session.db
        squad = db.team_squads.get(tid, [])
        prev_row = self.tbl_squad.currentRow()
        self.tbl_squad.setRowCount(len(squad))
        starter_bg = QBrush(QColor(232, 245, 233))

        for row, a in enumerate(squad):
            p = db.players.get(a.player_id)
            if p is None:
                continue
            vals = [
                str(a.shirt_num),
                p.name,
                p.pos_str,
                str(p.overall()),
                str(p.age),
                db.country_name(p.nation),
            ]
            for col, txt in enumerate(vals):
                it = QTableWidgetItem(txt)
                if col in (0, 2, 3, 4):
                    it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if col == 0:
                    it.setData(Qt.ItemDataRole.UserRole, a.player_id)
                if row < 11:
                    it.setBackground(starter_bg)
                self.tbl_squad.setItem(row, col, it)
        if 0 <= prev_row < len(squad):
            self.tbl_squad.selectRow(prev_row)

    def _apply_team(self) -> None:
        if self._current_tid is None:
            return
        team = self.session.db.teams.get(self._current_tid)
        if team is None:
            return
        nm = self.ed_name.text().strip()
        if not nm:
            return
        renamed_fake = nm != team.name and not team.licensed
        team.name = nm
        team.short_name = self.ed_short.text().strip().upper()[:3]
        sid = self.cmb_stadium.currentData()
        if sid is not None:
            team.stadium_id = int(sid)
        self.session.mark_team_modified(self._current_tid)
        if renamed_fake:
            self._make_licensed(self._current_tid)
        it = self._team_items.get(self._current_tid)
        if it is not None:
            it.setText(f"    {team.name}   ({team.id})")
        self._show_team(self._current_tid)
        self.data_changed.emit()
        if renamed_fake:
            QMessageBox.information(
                self, "Apply",
                f"{team.name} was a fake (unlicensed) club. It is now marked as licensed so the game uses "
                "its real crest and its kits.\n\nPress File > Save to write it.",
            )

    def _make_licensed(self, tid: int) -> None:
        try:
            kitreg.license_team(self.session, tid)
        except Exception as exc:  # kits registration is best effort; the flag is already set
            QMessageBox.warning(self, "Licensed club", f"Kits could not be registered: {exc}")

    def _on_licensed_toggled(self, checked: bool) -> None:
        if self._current_tid is None:
            return
        team = self.session.db.teams.get(self._current_tid)
        if team is None or team.licensed == checked:
            return
        if checked:
            self._make_licensed(self._current_tid)
        else:
            team.licensed = False
            self.session.mark_team_modified(self._current_tid)
        self.data_changed.emit()

    def _open_tactics(self) -> None:
        if self._current_tid is not None:
            self.open_squad_requested.emit(self._current_tid)

    def _open_kits(self) -> None:
        if self._current_tid is not None:
            self.open_kits_requested.emit(self._current_tid)

    def _selected_squad_pid(self) -> int | None:
        row = self.tbl_squad.currentRow()
        if row < 0:
            return None
        it = self.tbl_squad.item(row, 0)
        return int(it.data(Qt.ItemDataRole.UserRole)) if it else None

    def _on_squad_double_clicked(self, item: QTableWidgetItem) -> None:
        if item.column() == 0:
            self._change_shirt_num()
        else:
            self._edit_selected_player()

    def _edit_selected_player(self) -> None:
        pid = self._selected_squad_pid()
        if pid is None:
            return
        dlg = PlayerDialog(self.session, pid, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            if self._current_tid is not None:
                self._populate_squad_table(self._current_tid)
            self.data_changed.emit()

    def _move_player(self, delta: int) -> None:
        if self._current_tid is None:
            return
        row = self.tbl_squad.currentRow()
        if row < 0:
            return
        target = row + delta
        if self.session.db.reorder_squad_slot(self._current_tid, row, target):
            self.session.mark_squad_modified(self._current_tid)
            self._populate_squad_table(self._current_tid)
            self.tbl_squad.selectRow(target)
            self.data_changed.emit()

    def _change_shirt_num(self) -> None:
        if self._current_tid is None:
            return
        pid = self._selected_squad_pid()
        if pid is None:
            return
        squad = self.session.db.team_squads.get(self._current_tid, [])
        cur = next((a.shirt_num for a in squad if a.player_id == pid), 1)
        val, ok = QInputDialog.getInt(self, "Shirt number", "New shirt number (1-99):", cur, 1, 99)
        if ok and self.session.db.set_shirt_number(self._current_tid, pid, val):
            self.session.mark_squad_modified(self._current_tid)
            self._populate_squad_table(self._current_tid)
            self.data_changed.emit()

    def _release_selected_player(self) -> None:
        if self._current_tid is None:
            return
        pid = self._selected_squad_pid()
        if pid is None:
            return
        p = self.session.db.players.get(pid)
        pname = p.name if p else str(pid)
        if QMessageBox.question(
            self, "Release player", f"Remove {pname} from this team?"
        ) != QMessageBox.StandardButton.Yes:
            return
        if self.session.db.remove_player_from_team(pid, self._current_tid):
            self.session.mark_squad_modified(self._current_tid)
            self._show_team(self._current_tid)
            self.data_changed.emit()

    def _export_player(self) -> None:
        pid = self._selected_squad_pid()
        if pid is None:
            return
        p = self.session.db.players.get(pid)
        if p is None:
            return
        safe = "".join(c if c.isalnum() or c in " _-" else "_" for c in p.name).strip() or str(pid)
        dst, _ = QFileDialog.getSaveFileName(
            self, "Export player", f"{safe}.fl27player", "FL27 Player (*.fl27player)"
        )
        if not dst:
            return
        team_io.export_player(p, dst)
        QMessageBox.information(self, "Export player", f"Exported {p.name} to:\n{dst}")

    def _import_player(self) -> None:
        pid = self._selected_squad_pid()
        if pid is None:
            QMessageBox.information(self, "Import player", "Select a player row to overwrite first.")
            return
        p = self.session.db.players.get(pid)
        if p is None:
            return
        src, _ = QFileDialog.getOpenFileName(
            self, "Import player", "", "FL27 Player (*.fl27player)"
        )
        if not src:
            return
        try:
            team_io.import_player_into(p, src, keep_id=True)
            self.session.mark_player_modified(pid)
            if self._current_tid is not None:
                self._populate_squad_table(self._current_tid)
            self.data_changed.emit()
        except Exception as exc:
            QMessageBox.critical(self, "Import player", str(exc))

    def _export_team(self) -> None:
        if self._current_tid is None:
            return
        t = self.session.db.teams[self._current_tid]
        safe = "".join(c if c.isalnum() or c in " _-" else "_" for c in t.name).strip() or str(t.id)
        dst, _ = QFileDialog.getSaveFileName(
            self, "Export team", f"{safe}.fl27team", "FL27 Team (*.fl27team)"
        )
        if not dst:
            return
        team_io.export_team(self.session, self._current_tid, dst)
        QMessageBox.information(self, "Export team", f"Exported {t.name} to:\n{dst}")

    def _import_team(self) -> None:
        if self._current_tid is None:
            return
        src, _ = QFileDialog.getOpenFileName(
            self, "Import team", "", "FL27 Team (*.fl27team)"
        )
        if not src:
            return
        try:
            res = team_io.import_team_into(self.session, self._current_tid, src)
            self._icon_cache.pop(self._current_tid, None)
            self.refresh()
            self.data_changed.emit()
            QMessageBox.information(
                self,
                "Import team",
                f"Imported team data ({res['players_updated']} players updated, "
                f"{res['players_created']} created, {res['players_restored']} original players restored).",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Import team", str(exc))

    def _export_pack(self) -> None:
        if self._current_tid is None:
            return
        from ..core import teampack

        t = self.session.db.teams[self._current_tid]
        safe = "".join(c if c.isalnum() or c in " _-" else "_" for c in t.name).strip() or str(t.id)
        dst, _ = QFileDialog.getSaveFileName(
            self, "Export full pack", f"{safe}.fl27pack", "FL27 Pack (*.fl27pack)"
        )
        if not dst:
            return
        try:
            m = teampack.export_pack(self.session, [self._current_tid], dst)
        except Exception as exc:
            QMessageBox.critical(self, "Export pack", str(exc))
            return
        r = m["teams"][0]
        QMessageBox.information(
            self,
            "Export pack",
            f"Exported {r['name']} to:\n{dst}\n\nPlayers: {r['players']}\nCrest files: {r['crests']}\n"
            f"Kit definitions: {r['kit_defs']}, kit textures: {r['kit_textures']}, Kitserver files: {r['sider_files']}\n"
            f"Players with a real face: {r['faces']} (tattoo textures: {r['tattoos']})",
        )

    def _import_pack(self) -> None:
        if self._current_tid is None:
            return
        from ..core import teampack

        src, _ = QFileDialog.getOpenFileName(self, "Import full pack", "", "FL27 Pack (*.fl27pack)")
        if not src:
            return
        try:
            m = teampack.read_manifest(src)
            if len(m.get("teams", [])) != 1:
                QMessageBox.information(
                    self, "Import pack", "This pack has several clubs (a league). Use the league import."
                )
                return
            name = m["teams"][0].get("name", "?")
            t = self.session.db.teams[self._current_tid]
            if QMessageBox.question(
                self,
                "Import pack",
                f"Replace {t.name} with {name} (data, squad, crest, kits, faces)?\n"
                "Every file overwritten is backed up and can be undone with 'Undo last pack import'. "
                "Players who leave stay in their other teams, or without a club. "
                "The database part is applied in memory: it reaches disk with File > Save.",
            ) != QMessageBox.StandardButton.Yes:
                return
            res = teampack.import_pack(self.session, src, {0: self._current_tid})
            self._icon_cache.pop(self._current_tid, None)
            self.refresh()
            self.data_changed.emit()
            r = res["teams"][0]
            QMessageBox.information(
                self,
                "Import pack",
                f"Imported {name}: {r['players_updated']} players updated, {r['players_created']} created, "
                f"{r['players_restored']} original players restored, {r['crests']} crest files, "
                f"{r['kit_files']} kit files, {r['face_files']} face files, {r['appearance']} appearance records.\n"
                "Use File > Save to write the database.",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Import pack", str(exc))

    def _undo_pack(self) -> None:
        from ..core import teampack

        try:
            n = teampack.undo_last_import(self.session)
        except Exception as exc:
            QMessageBox.warning(self, "Undo pack import", str(exc))
            return
        QMessageBox.information(
            self,
            "Undo pack import",
            f"Restored {n} files. Database edits are not saved until File > Save: close without saving "
            "(or press F5) to drop them.",
        )

    def _export_emblem(self) -> None:
        if self._current_tid is None:
            return
        raw = self.session.game_files.read_crest(self._current_tid)
        if not raw:
            QMessageBox.information(self, "Export PNG", "No emblem found for this team.")
            return
        dst, _ = QFileDialog.getSaveFileName(
            self, "Export team emblem", f"e_{self._current_tid:06d}.png", "PNG Images (*.png)"
        )
        if not dst:
            return
        ftex.load_any_image(raw).save(dst, "PNG")
        QMessageBox.information(self, "Export PNG", f"Saved to:\n{dst}")

    def _import_emblem(self) -> None:
        if self._current_tid is None:
            return
        out_root = self.session.profile.output_livecpk_dir()
        if not out_root:
            QMessageBox.warning(self, "Import PNG", "Configure Sider folder first in Tools > Settings.")
            return
        src, _ = QFileDialog.getOpenFileName(
            self, "Import team emblem PNG", "", "Images (*.png *.webp *.jpg *.bmp)"
        )
        if not src:
            return
        bdir = os.path.join(BACKUP_DIR, self.session.profile.game_id)
        written = team_io.import_team_emblem(out_root, self._current_tid, src, backup_root=bdir)
        team = self.session.db.teams.get(self._current_tid)
        licensed_now = team is not None and not team.licensed
        if licensed_now:
            self._make_licensed(self._current_tid)
            self.data_changed.emit()
        self.session.game_files.invalidate_crest(self._current_tid)
        if out_root not in self.session.game_files.roots:
            self.session.game_files.roots.insert(0, out_root)
        self._icon_cache.pop(self._current_tid, None)
        self._show_team(self._current_tid)
        self._start_crest_loader()
        msg = f"Emblem imported ({len(written)} files written to livecpk)."
        if licensed_now:
            msg += (
                "\n\nThis was a fake (unlicensed) club: it is now marked as licensed so the game shows "
                "this crest and its kits. Press File > Save to write it."
            )
        QMessageBox.information(self, "Import PNG", msg)

    def _restore_emblem(self) -> None:
        if self._current_tid is None:
            return
        out_root = self.session.profile.output_livecpk_dir()
        if not out_root:
            return
        bdir = os.path.join(BACKUP_DIR, self.session.profile.game_id)
        removed = team_io.restore_team_emblem(out_root, self._current_tid, backup_root=bdir)
        self.session.game_files.invalidate_crest(self._current_tid)
        self._icon_cache.pop(self._current_tid, None)
        self._show_team(self._current_tid)
        self._start_crest_loader()
        if removed:
            QMessageBox.information(self, "Restore original", f"Removed {len(removed)} override file(s).")
        else:
            QMessageBox.information(self, "Restore original", "Already using original game emblem.")

    def _swap_club(self) -> None:
        if self._current_tid is None:
            return
        tid_a = self._current_tid
        team_a = self.session.db.teams[tid_a]
        lang = get_language()
        items = []
        for tid, t in sorted(self.session.db.visible_teams().items(), key=lambda kv: kv[1].name.lower()):
            if tid == tid_a:
                continue
            cid = self.session.db.team_comp.get(tid)
            cname = self.session.db.competitions[cid].display_name(lang) if cid in self.session.db.competitions else "Other"
            items.append((tid, f"{t.name}  [{cname}]  (ID {tid})"))
        dlg = _ClubPickDialog("Swap club", f"Swap '{team_a.name}' with:", items, self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_id is not None:
            if self.session.db.swap_clubs(tid_a, dlg.selected_id):
                self._fill_list()
                self._show_team(tid_a)
                self.data_changed.emit()

    def _move_club(self) -> None:
        if self._current_tid is None:
            return
        tid = self._current_tid
        team = self.session.db.teams[tid]
        lang = get_language()
        leagues = [
            (c.id, f"{c.display_name(lang)}  (ID {c.id}, {len(self.session.db.comp_teams.get(c.id, []))} teams)")
            for c in sorted(self.session.db.competitions.values(), key=lambda c: self.session.db.league_sort_key(c, lang))
            if c.is_league or c.is_national_group
        ]
        dlg = _ClubPickDialog("Move to league", f"Move '{team.name}' to:", leagues, self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_id is not None:
            if self.session.db.move_club_to_league(tid, dlg.selected_id):
                self._fill_list()
                self._show_team(tid)
                self.data_changed.emit()

    def _delete_team(self) -> None:
        if self._current_tid is None:
            return
        tid = self._current_tid
        team = self.session.db.teams.get(tid)
        if team is None:
            return
        ans = QMessageBox.question(
            self,
            "Delete team",
            f"Delete '{team.name}' (ID {tid}) from Team.bin, squads, leagues and tactics?\n\n"
            "Its players will become free agents (if not in another team).\n"
            "Changes take effect after File > Save.",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        if self.session.db.delete_team(tid):
            self._current_tid = None
            self._icon_cache.pop(tid, None)
            self._fill_list()
            self.tbl_squad.setRowCount(0)
            self.ed_name.setText("")
            self.ed_short.setText("")
            self.lbl_info.setText("Team deleted.")
            self.data_changed.emit()

    def _show_context_menu(self, pos) -> None:
        it = self.lst.itemAt(pos)
        if it is None or it.data(ROLE_KIND) != "team":
            return
        self.lst.setCurrentItem(it)
        menu = QMenu(self)
        a_tac = QAction("Squad and tactics...", self)
        a_tac.triggered.connect(self._open_tactics)
        a_kits = QAction("Kits...", self)
        a_kits.triggered.connect(self._open_kits)
        a_exp = QAction("Export team...", self)
        a_exp.triggered.connect(self._export_team)
        a_imp = QAction("Import team...", self)
        a_imp.triggered.connect(self._import_team)
        a_swap = QAction("Swap with another club...", self)
        a_swap.triggered.connect(self._swap_club)
        a_move = QAction("Move to another league...", self)
        a_move.triggered.connect(self._move_club)
        a_del = QAction("Delete team...", self)
        a_del.triggered.connect(self._delete_team)
        menu.addAction(a_tac)
        menu.addAction(a_kits)
        menu.addSeparator()
        menu.addAction(a_exp)
        menu.addAction(a_imp)
        menu.addSeparator()
        menu.addAction(a_swap)
        menu.addAction(a_move)
        menu.addSeparator()
        menu.addAction(a_del)
        menu.exec(self.lst.viewport().mapToGlobal(pos))

    def _on_league_panel_changed(self) -> None:
        self._fill_list()
        self.data_changed.emit()

    def refresh(self) -> None:
        self._fill_list()
        if self._current_cid is not None:
            self.league_panel.refresh()
        elif self._current_tid is not None:
            self._show_team(self._current_tid)

    def stop_background(self) -> None:
        if self._loader is not None and self._loader.isRunning():
            self._loader.stop()
            self._loader.wait(500)

"""Teams & Leagues tab — grouped by leagues & confederations with permanent real in-game crests."""

import io
import os

from PIL import Image
from PySide6.QtCore import QSize, Qt, QThread, Signal
from PySide6.QtGui import QAction, QIcon, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..config import CACHE_DIR
from ..core import ftex
from ..core.session import EditorSession
from ..i18n import get_language, tr
from .theme import pil_to_qpixmap


class _CrestLoader(QThread):
    """Background worker that decodes team crests from CPK/livecpk and caches 24x24 PNG thumbs."""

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
                img.thumbnail((24, 24), Image.Resampling.LANCZOS)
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


class _PickDialog(QDialog):
    """Generic searchable picker dialog for swapping clubs or choosing a destination league."""

    def __init__(self, title: str, prompt: str, items: list[tuple[int, str]], parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(420, 460)
        self._items = items
        self.selected_id: int | None = None

        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(prompt))
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText(tr("search_placeholder"))
        self.ed_search.textChanged.connect(self._filter)
        lay.addWidget(self.ed_search)

        self.lst = QListWidget()
        self.lst.itemDoubleClicked.connect(self._accept_selected)
        lay.addWidget(self.lst, 1)

        btns = QHBoxLayout()
        btns.addStretch()
        b_cancel = QPushButton(tr("btn_cancel"))
        b_cancel.clicked.connect(self.reject)
        b_ok = QPushButton(tr("btn_apply"))
        b_ok.setObjectName("Primary")
        b_ok.clicked.connect(self._accept_selected)
        btns.addWidget(b_cancel)
        btns.addWidget(b_ok)
        lay.addLayout(btns)
        self._filter("")

    def _filter(self, query: str) -> None:
        q = query.strip().lower()
        self.lst.clear()
        for item_id, label in self._items:
            if not q or q in label.lower() or q == str(item_id):
                it = QListWidgetItem(label)
                it.setData(Qt.ItemDataRole.UserRole, item_id)
                self.lst.addItem(it)

    def _accept_selected(self) -> None:
        it = self.lst.currentItem()
        if it is None:
            return
        self.selected_id = it.data(Qt.ItemDataRole.UserRole)
        self.accept()


class TeamsTab(QWidget):
    open_squad_requested = Signal(int)
    open_kits_requested = Signal(int)
    data_changed = Signal()

    def __init__(self, session: EditorSession, parent=None):
        super().__init__(parent)
        self.session = session
        self._current_tid: int | None = None
        self._icon_cache: dict[int, QIcon] = {}
        self._pixmap_cache: dict[int, QPixmap] = {}
        self._items_by_tid: dict[int, list[QTreeWidgetItem]] = {}
        self._thumb_dir = os.path.join(CACHE_DIR, f"crests_24_{session.profile.game_id}")
        self._loader: _CrestLoader | None = None

        root = QHBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(splitter)

        # Left side: search + competition/team tree
        left = QWidget()
        l_lay = QVBoxLayout(left)
        l_lay.setContentsMargins(0, 0, 6, 0)
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText(tr("search_placeholder"))
        self.ed_search.textChanged.connect(self._rebuild_tree)
        l_lay.addWidget(self.ed_search)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([tr("team_name"), tr("team_short"), tr("col_id"), tr("team_squad_count")])
        self.tree.setIconSize(QSize(22, 22))
        self.tree.setAlternatingRowColors(True)
        self.tree.setColumnWidth(0, 270)
        self.tree.setColumnWidth(1, 60)
        self.tree.setColumnWidth(2, 65)
        self.tree.setColumnWidth(3, 60)
        self.tree.currentItemChanged.connect(self._on_select)
        self.tree.itemDoubleClicked.connect(self._on_double_click)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._show_context_menu)
        l_lay.addWidget(self.tree, 1)
        splitter.addWidget(left)

        # Right side: Team Details card
        right = QFrame()
        right.setObjectName("Card")
        r_lay = QVBoxLayout(right)
        r_lay.setContentsMargins(18, 18, 18, 18)
        r_lay.setSpacing(12)

        top_card = QHBoxLayout()
        self.lbl_crest = QLabel()
        self.lbl_crest.setFixedSize(96, 96)
        self.lbl_crest.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_crest.setStyleSheet(
            "background-color: #0f141a; border: 1px solid #2b3441; border-radius: 10px;"
        )
        top_card.addWidget(self.lbl_crest)

        hdr_info = QVBoxLayout()
        self.lbl_team_title = QLabel("—")
        self.lbl_team_title.setStyleSheet("font-size: 18px; font-weight: 700; color: #ffffff;")
        self.lbl_team_title.setWordWrap(True)
        self.lbl_team_sub = QLabel("")
        self.lbl_team_sub.setStyleSheet("color: #9aa7b8;")
        hdr_info.addWidget(self.lbl_team_title)
        hdr_info.addWidget(self.lbl_team_sub)
        hdr_info.addStretch()
        top_card.addLayout(hdr_info, 1)
        r_lay.addLayout(top_card)

        form = QFormLayout()
        form.setSpacing(8)
        self.lbl_id_val = QLabel("—")
        self.ed_name = QLineEdit()
        self.ed_short = QLineEdit()
        self.ed_short.setMaxLength(3)
        self.lbl_league_val = QLabel("—")
        self.cmb_stadium = QComboBox()
        self._populate_stadiums()
        self.lbl_squad_val = QLabel("—")

        form.addRow(tr("team_id"), self.lbl_id_val)
        form.addRow(tr("team_name"), self.ed_name)
        form.addRow(tr("team_short"), self.ed_short)
        form.addRow(tr("team_league"), self.lbl_league_val)
        form.addRow(tr("team_stadium"), self.cmb_stadium)
        form.addRow(tr("team_squad_count"), self.lbl_squad_val)
        r_lay.addLayout(form)

        self.btn_apply = QPushButton(tr("btn_apply_team"))
        self.btn_apply.setObjectName("Primary")
        self.btn_apply.clicked.connect(self._apply_team_changes)
        r_lay.addWidget(self.btn_apply)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: #2b3441;")
        r_lay.addWidget(sep)

        self.btn_squad = QPushButton(tr("btn_open_squad"))
        self.btn_squad.setObjectName("Accent")
        self.btn_squad.clicked.connect(self._open_squad)
        self.btn_kits = QPushButton(tr("btn_open_kits"))
        self.btn_kits.clicked.connect(self._open_kits)
        self.btn_swap = QPushButton(tr("btn_swap_club"))
        self.btn_swap.clicked.connect(self._swap_club)
        self.btn_move = QPushButton(tr("btn_move_league"))
        self.btn_move.clicked.connect(self._move_league)

        r_lay.addWidget(self.btn_squad)
        r_lay.addWidget(self.btn_kits)
        r_lay.addWidget(self.btn_swap)
        r_lay.addWidget(self.btn_move)
        r_lay.addStretch()

        splitter.addWidget(right)
        splitter.setSizes([560, 360])

        self._set_details_enabled(False)
        self._preload_disk_thumbs()
        self._rebuild_tree()
        self._start_crest_loader()

    def closeEvent(self, event) -> None:
        self._stop_loader()
        super().closeEvent(event)

    def _stop_loader(self) -> None:
        if self._loader is not None and self._loader.isRunning():
            self._loader.stop()
            self._loader.wait(500)

    def _preload_disk_thumbs(self) -> None:
        if not os.path.isdir(self._thumb_dir):
            return
        for fn in os.listdir(self._thumb_dir):
            if not fn.endswith(".png"):
                continue
            stem = fn[:-4]
            if not stem.isdigit():
                continue
            tid = int(stem)
            cache_file = os.path.join(self._thumb_dir, fn)
            # Skip stale cached thumb if Sider livecpk has a newer crest file on disk
            live_file = self.session.game_files.crest_disk_path(tid)
            if live_file:
                try:
                    if os.path.getmtime(live_file) >= os.path.getmtime(cache_file):
                        continue
                except OSError:
                    continue
            pm = QPixmap(cache_file)
            if not pm.isNull():
                self._icon_cache[tid] = QIcon(pm)

    def _start_crest_loader(self) -> None:
        missing = [tid for tid in self.session.db.teams if tid not in self._icon_cache]
        if not missing:
            return
        self._stop_loader()
        self._loader = _CrestLoader(self.session, missing, self._thumb_dir, self)
        self._loader.crest_ready.connect(self._on_crest_ready)
        self._loader.start()

    def _on_crest_ready(self, tid: int, png_bytes: bytes) -> None:
        pm = QPixmap()
        if not pm.loadFromData(png_bytes, "PNG"):
            return
        icon = QIcon(pm)
        self._icon_cache[tid] = icon
        for item in self._items_by_tid.get(tid, ()):
            try:
                item.setIcon(0, icon)
            except RuntimeError:
                pass

    def _populate_stadiums(self) -> None:
        self.cmb_stadium.clear()
        self.cmb_stadium.addItem("-", 0)
        for sid, sname in sorted(self.session.db.stadiums.items(), key=lambda x: x[1].lower()):
            self.cmb_stadium.addItem(f"{sname} (#{sid})", sid)

    def _set_details_enabled(self, enabled: bool) -> None:
        for w in (
            self.ed_name,
            self.ed_short,
            self.cmb_stadium,
            self.btn_apply,
            self.btn_squad,
            self.btn_kits,
            self.btn_swap,
            self.btn_move,
        ):
            w.setEnabled(enabled)

    def _get_crest_pixmap(self, tid: int) -> QPixmap | None:
        if tid in self._pixmap_cache:
            return self._pixmap_cache[tid]
        raw = self.session.game_files.read_crest(tid)
        if not raw:
            return None
        try:
            img = ftex.load_any_image(raw)
            pm = pil_to_qpixmap(img, (88, 88))
            self._pixmap_cache[tid] = pm
            if tid not in self._icon_cache:
                self._icon_cache[tid] = QIcon(
                    pm.scaled(22, 22, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                )
            return pm
        except Exception:
            return None

    def _rebuild_tree(self) -> None:
        query = self.ed_search.text().strip().lower()
        lang = get_language()
        db = self.session.db
        self.tree.clear()
        self._items_by_tid.clear()

        assigned_tids = set()

        # Group 1: Club domestic leagues (only real leagues, never cups!)
        # Group 2: National teams by confederation (localized ES/EN, never Korean!)
        league_cids = sorted(
            cid for cid, c in db.competitions.items() if c.is_league and cid in db.comp_teams
        )
        nat_cids = sorted(
            cid for cid, c in db.competitions.items() if c.is_national_group and cid in db.comp_teams
        )

        ordered_cids = league_cids + nat_cids
        for cid in ordered_cids:
            comp = db.competitions[cid]
            comp_name = comp.display_name(lang)
            tids = db.comp_teams.get(cid, [])
            matched = []
            for tid in tids:
                t = db.teams.get(tid)
                if not t or not t.name:
                    continue
                assigned_tids.add(tid)
                if (
                    not query
                    or query in t.name.lower()
                    or query in t.short_name.lower()
                    or query in comp_name.lower()
                    or query == str(tid)
                ):
                    matched.append(t)
            if not matched:
                continue
            parent_item = QTreeWidgetItem([f"{comp_name} ({len(matched)})", "", str(cid), ""])
            parent_item.setData(0, Qt.ItemDataRole.UserRole, None)
            font = parent_item.font(0)
            font.setBold(True)
            parent_item.setFont(0, font)
            for t in matched:
                squad_n = len(db.team_squads.get(t.id, []))
                child = QTreeWidgetItem([t.name, t.short_name, str(t.id), str(squad_n)])
                child.setData(0, Qt.ItemDataRole.UserRole, t.id)
                if t.id in self._icon_cache:
                    child.setIcon(0, self._icon_cache[t.id])
                self._items_by_tid.setdefault(t.id, []).append(child)
                parent_item.addChild(child)
            self.tree.addTopLevelItem(parent_item)
            if query:
                parent_item.setExpanded(True)

        # Group 3: Other / Unassigned clubs (Rest of World, classics, etc.)
        other = []
        for tid, t in sorted(db.teams.items(), key=lambda x: x[1].name.lower()):
            if tid in assigned_tids or not t.name:
                continue
            if not query or query in t.name.lower() or query in t.short_name.lower() or query == str(tid):
                other.append(t)
        if other:
            parent_item = QTreeWidgetItem([f"{tr('unassigned_teams')} ({len(other)})", "", "", ""])
            parent_item.setData(0, Qt.ItemDataRole.UserRole, None)
            font = parent_item.font(0)
            font.setBold(True)
            parent_item.setFont(0, font)
            for t in other:
                squad_n = len(db.team_squads.get(t.id, []))
                child = QTreeWidgetItem([t.name, t.short_name, str(t.id), str(squad_n)])
                child.setData(0, Qt.ItemDataRole.UserRole, t.id)
                if t.id in self._icon_cache:
                    child.setIcon(0, self._icon_cache[t.id])
                self._items_by_tid.setdefault(t.id, []).append(child)
                parent_item.addChild(child)
            self.tree.addTopLevelItem(parent_item)
            if query:
                parent_item.setExpanded(True)

        if not query and self.tree.topLevelItemCount() > 0:
            self.tree.topLevelItem(0).setExpanded(True)

    def refresh(self) -> None:
        self._rebuild_tree()
        if self._current_tid is not None:
            self._load_team_details(self._current_tid)

    def _on_select(self, current: QTreeWidgetItem | None, _prev) -> None:
        if current is None:
            return
        tid = current.data(0, Qt.ItemDataRole.UserRole)
        if tid is None:
            self._current_tid = None
            self._set_details_enabled(False)
            return
        self._current_tid = tid
        self._load_team_details(tid)
        if tid in self._icon_cache and current.icon(0).isNull():
            current.setIcon(0, self._icon_cache[tid])

    def _load_team_details(self, tid: int) -> None:
        db = self.session.db
        t = db.teams.get(tid)
        if not t:
            return
        self._set_details_enabled(True)
        self.lbl_team_title.setText(t.name)
        cid = db.team_comp.get(tid)
        comp_name = (
            db.competitions[cid].display_name(get_language())
            if cid in db.competitions
            else tr("unassigned_teams")
        )
        self.lbl_team_sub.setText(f"{comp_name}  •  ID {tid}")
        self.lbl_id_val.setText(str(tid))
        self.ed_name.setText(t.name)
        self.ed_short.setText(t.short_name)
        self.lbl_league_val.setText(comp_name)
        self.lbl_squad_val.setText(str(len(db.team_squads.get(tid, []))))

        idx = self.cmb_stadium.findData(t.stadium_id)
        if idx >= 0:
            self.cmb_stadium.setCurrentIndex(idx)
        else:
            self.cmb_stadium.setCurrentIndex(0)

        pm = self._get_crest_pixmap(tid)
        if pm is not None:
            self.lbl_crest.setPixmap(pm)
        else:
            self.lbl_crest.setPixmap(QPixmap())
            self.lbl_crest.setText(t.short_name or "?")

    def _on_double_click(self, item: QTreeWidgetItem, _col: int) -> None:
        tid = item.data(0, Qt.ItemDataRole.UserRole)
        if tid is not None:
            self.open_squad_requested.emit(tid)

    def _show_context_menu(self, pos) -> None:
        item = self.tree.itemAt(pos)
        if item is None:
            return
        tid = item.data(0, Qt.ItemDataRole.UserRole)
        if tid is None:
            return
        self._current_tid = tid
        menu = QMenu(self)
        act_squad = QAction(tr("btn_open_squad"), self)
        act_squad.triggered.connect(self._open_squad)
        act_kits = QAction(tr("btn_open_kits"), self)
        act_kits.triggered.connect(self._open_kits)
        act_swap = QAction(tr("btn_swap_club"), self)
        act_swap.triggered.connect(self._swap_club)
        act_move = QAction(tr("btn_move_league"), self)
        act_move.triggered.connect(self._move_league)
        menu.addAction(act_squad)
        menu.addAction(act_kits)
        menu.addSeparator()
        menu.addAction(act_swap)
        menu.addAction(act_move)
        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def _apply_team_changes(self) -> None:
        if self._current_tid is None:
            return
        t = self.session.db.teams.get(self._current_tid)
        if not t:
            return
        new_name = self.ed_name.text().strip()
        new_short = self.ed_short.text().strip().upper()[:3]
        new_stad = self.cmb_stadium.currentData() or 0
        if not new_name:
            return
        t.name = new_name
        t.short_name = new_short
        t.stadium_id = int(new_stad)
        self.session.mark_team_modified(t.id)
        self.data_changed.emit()
        self.refresh()

    def _open_squad(self) -> None:
        if self._current_tid is not None:
            self.open_squad_requested.emit(self._current_tid)

    def _open_kits(self) -> None:
        if self._current_tid is not None:
            self.open_kits_requested.emit(self._current_tid)

    def _swap_club(self) -> None:
        if self._current_tid is None:
            return
        db = self.session.db
        t = db.teams[self._current_tid]
        items = [
            (tid, f"{tm.name} ({tm.short_name}) [ID {tid}]")
            for tid, tm in sorted(db.teams.items(), key=lambda x: x[1].name.lower())
            if tid != self._current_tid and tm.name
        ]
        dlg = _PickDialog(tr("swap_dialog_title"), tr("swap_dialog_prompt", team=t.name), items, self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_id is not None:
            if db.swap_clubs(self._current_tid, dlg.selected_id):
                self.data_changed.emit()
                self.refresh()

    def _move_league(self) -> None:
        if self._current_tid is None:
            return
        db = self.session.db
        lang = get_language()
        t = db.teams[self._current_tid]
        items = [
            (cid, f"{comp.display_name(lang)} ({len(db.comp_teams.get(cid, []))} clubes) [ID {cid}]")
            for cid, comp in sorted(db.competitions.items(), key=lambda x: x[1].display_name(lang).lower())
            if comp.is_league and cid in db.comp_teams
        ]
        dlg = _PickDialog(tr("move_dialog_title"), tr("move_dialog_prompt", team=t.name), items, self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_id is not None:
            if db.move_club_to_league(self._current_tid, dlg.selected_id):
                self.data_changed.emit()
                self.refresh()

"""Transfers tab — modeled directly on PES-13-EDITOR's `TransferPanel.java`.

Two side-by-side player lists (any team, <Free agents>, or <All players>) with >>, <<, <->, and Release buttons.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.session import EditorSession
from .player_dialog import PlayerDialog

MODE_FREE = "__FREE__"
MODE_ALL = "__ALL__"


class _TransferSide(QWidget):
    player_edited = Signal()

    def __init__(self, session: EditorSession, parent=None):
        super().__init__(parent)
        self.session = session
        self._updating = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(4)

        top = QHBoxLayout()
        self.cmb = QComboBox()
        self.cmb.setMinimumWidth(220)
        self.cmb.setMaxVisibleItems(28)
        self.cmb.currentIndexChanged.connect(self.reload)
        top.addWidget(self.cmb, 1)

        top.addWidget(QLabel("Search"))
        self.ed_filter = QLineEdit()
        self.ed_filter.setFixedWidth(130)
        self.ed_filter.textChanged.connect(self.reload)
        top.addWidget(self.ed_filter)
        lay.addLayout(top)

        self.tbl = QTableWidget(0, 6)
        self.tbl.setHorizontalHeaderLabels(["No.", "Name", "Pos", "OVR", "Age", "Nationality"])
        self.tbl.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.verticalHeader().setDefaultSectionSize(22)
        self.tbl.setAlternatingRowColors(True)
        hh = self.tbl.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.tbl.setColumnWidth(0, 40)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.tbl.setColumnWidth(2, 46)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.tbl.setColumnWidth(3, 44)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.tbl.setColumnWidth(4, 40)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.Interactive)
        self.tbl.setColumnWidth(5, 110)
        self.tbl.itemDoubleClicked.connect(self._edit_double_clicked)
        lay.addWidget(self.tbl, 1)

        self.lbl_count = QLabel(" ")
        lay.addWidget(self.lbl_count)

    def populate_teams(self, default_mode=None) -> None:
        self._updating = True
        prev = self.cmb.currentData()
        self.cmb.clear()
        self.cmb.addItem("<Free agents>", MODE_FREE)
        self.cmb.addItem("<All players>", MODE_ALL)
        for tid, t in sorted(self.session.db.teams.items(), key=lambda kv: kv[1].name.lower()):
            self.cmb.addItem(f"{t.name} ({tid})", tid)
        target = prev if prev is not None else default_mode
        if target is not None:
            idx = self.cmb.findData(target)
            if idx >= 0:
                self.cmb.setCurrentIndex(idx)
        elif self.cmb.count() > 2:
            self.cmb.setCurrentIndex(2)
        self._updating = False
        self.reload()

    def current_team_id(self) -> int | None:
        val = self.cmb.currentData()
        return int(val) if isinstance(val, int) else None

    def reload(self) -> None:
        if self._updating:
            return
        db = self.session.db
        val = self.cmb.currentData()
        q = self.ed_filter.text().strip().lower()

        rows: list[tuple[str, int]] = []
        if isinstance(val, int):
            squad = db.team_squads.get(val, [])
            for a in squad:
                p = db.players.get(a.player_id)
                if p and (not q or q in p.name.lower() or q == str(p.id) or q == p.pos_str.lower()):
                    rows.append((str(a.shirt_num), p.id))
            self.lbl_count.setText(f" {len(squad)}/40 players")
        elif val == MODE_FREE:
            fa = db.free_agents()
            for p in fa:
                if not q or q in p.name.lower() or q == str(p.id) or q == p.pos_str.lower():
                    rows.append(("-", p.id))
                    if len(rows) >= 500 and not q:
                        break
            self.lbl_count.setText(f" {len(fa)} free agents (showing {len(rows)})")
        else:
            all_p = list(db.players.values())
            for p in all_p:
                if not q or q in p.name.lower() or q == str(p.id) or q == p.pos_str.lower():
                    rows.append(("-", p.id))
                    if len(rows) >= 500 and not q:
                        break
            self.lbl_count.setText(f" {len(all_p)} players (showing {len(rows)}; type in Search to filter)")

        self.tbl.setRowCount(len(rows))
        for r, (num_str, pid) in enumerate(rows):
            p = db.players[pid]
            vals = [num_str, p.name, p.pos_str, str(p.overall()), str(p.age), db.country_name(p.nation)]
            for c, txt in enumerate(vals):
                it = QTableWidgetItem(txt)
                if c in (0, 2, 3, 4):
                    it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if c == 0:
                    it.setData(Qt.ItemDataRole.UserRole, pid)
                self.tbl.setItem(r, c, it)

    def selected_pids(self) -> list[int]:
        pids: list[int] = []
        seen: set[int] = set()
        for idx in self.tbl.selectionModel().selectedRows():
            it = self.tbl.item(idx.row(), 0)
            if it:
                pid = int(it.data(Qt.ItemDataRole.UserRole))
                if pid not in seen:
                    seen.add(pid)
                    pids.append(pid)
        return pids

    def _edit_double_clicked(self, item: QTableWidgetItem) -> None:
        it = self.tbl.item(item.row(), 0)
        if it is None:
            return
        pid = int(it.data(Qt.ItemDataRole.UserRole))
        dlg = PlayerDialog(self.session, pid, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.reload()
            self.player_edited.emit()


class TransfersTab(QWidget):
    data_changed = Signal()

    def __init__(self, session: EditorSession, parent=None):
        super().__init__(parent)
        self.session = session

        root = QHBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        self.left = _TransferSide(session)
        self.right = _TransferSide(session)
        self.left.player_edited.connect(self._on_changed)
        self.right.player_edited.connect(self._on_changed)

        mid = QVBoxLayout()
        mid.addStretch()
        self.btn_lr = QPushButton("  >>  ")
        self.btn_lr.setToolTip("Move selected player(s) from left to right team")
        self.btn_lr.clicked.connect(lambda: self._move(self.left, self.right))

        self.btn_rl = QPushButton("  <<  ")
        self.btn_rl.setToolTip("Move selected player(s) from right to left team")
        self.btn_rl.clicked.connect(lambda: self._move(self.right, self.left))

        self.btn_swap = QPushButton("  <->  ")
        self.btn_swap.setToolTip("Swap one selected player on the left with one on the right")
        self.btn_swap.clicked.connect(self._swap)

        self.btn_release = QPushButton("Release")
        self.btn_release.setToolTip("Release selected player(s) from their team to Free Agents")
        self.btn_release.clicked.connect(self._release)

        for b in (self.btn_lr, self.btn_rl, self.btn_swap, self.btn_release):
            b.setMinimumWidth(78)
            mid.addWidget(b)
        mid.addStretch()

        root.addWidget(self.left, 1)
        root.addLayout(mid)
        root.addWidget(self.right, 1)

        self.left.populate_teams()
        self.right.populate_teams(default_mode=MODE_FREE)

    def _move(self, src: _TransferSide, dst: _TransferSide) -> None:
        dst_tid = dst.current_team_id()
        if dst_tid is None:
            QMessageBox.information(self, "Transfers", "Select a destination team on the target side.")
            return
        pids = src.selected_pids()
        if not pids:
            return
        src_tid = src.current_team_id()
        if src_tid == dst_tid:
            return
        db = self.session.db
        for pid in pids:
            if src_tid is not None:
                db.remove_player_from_team(pid, src_tid)
                self.session.mark_squad_modified(src_tid)
            db.add_player_to_team(pid, dst_tid)
            self.session.mark_squad_modified(dst_tid)
        self.left.reload()
        self.right.reload()
        self._on_changed()

    def _swap(self) -> None:
        tid_l = self.left.current_team_id()
        tid_r = self.right.current_team_id()
        if tid_l is None or tid_r is None or tid_l == tid_r:
            QMessageBox.information(self, "Swap", "Select two different teams on left and right.")
            return
        pids_l = self.left.selected_pids()
        pids_r = self.right.selected_pids()
        if len(pids_l) != 1 or len(pids_r) != 1:
            QMessageBox.information(self, "Swap", "Select exactly one player on each side to swap.")
            return
        pl, pr = pids_l[0], pids_r[0]
        db = self.session.db
        db.remove_player_from_team(pl, tid_l)
        db.remove_player_from_team(pr, tid_r)
        db.add_player_to_team(pr, tid_l)
        db.add_player_to_team(pl, tid_r)
        self.session.mark_squad_modified(tid_l)
        self.session.mark_squad_modified(tid_r)
        self.left.reload()
        self.right.reload()
        self._on_changed()

    def _release(self) -> None:
        changed = False
        for side in (self.left, self.right):
            tid = side.current_team_id()
            pids = side.selected_pids()
            if tid is not None and pids:
                for pid in pids:
                    if self.session.db.remove_player_from_team(pid, tid):
                        self.session.mark_squad_modified(tid)
                        changed = True
        if changed:
            self.left.reload()
            self.right.reload()
            self._on_changed()

    def _on_changed(self) -> None:
        self.data_changed.emit()

    def refresh(self) -> None:
        self.left.populate_teams()
        self.right.populate_teams()

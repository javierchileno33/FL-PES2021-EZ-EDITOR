"""Team selection dialog: add and remove teams per league — modeled on PES-13-EDITOR's `SelectionDialog.java`."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from ..core.session import EditorSession
from ..i18n import get_language


class SelectionDialog(QDialog):
    def __init__(self, session: EditorSession, initial_comp_id: int | None = None, parent=None):
        super().__init__(parent)
        self.session = session
        self.changed = False
        self.setWindowTitle("Team selection: add and remove teams")
        self.resize(980, 560)

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        cols = QHBoxLayout()
        cols.setSpacing(8)

        # Col 1: Leagues
        g_leagues = QGroupBox("Leagues")
        l1 = QVBoxLayout(g_leagues)
        self.lst_leagues = QListWidget()
        self.lst_leagues.currentItemChanged.connect(self._on_league_selected)
        l1.addWidget(self.lst_leagues)
        cols.addWidget(g_leagues, 1)

        # Col 2: Teams in selected league
        g_in = QGroupBox("Teams in this league")
        l2 = QVBoxLayout(g_in)
        self.lbl_in_count = QLabel("0 teams")
        l2.addWidget(self.lbl_in_count)
        self.lst_in = QListWidget()
        l2.addWidget(self.lst_in, 1)

        in_grid = QGridLayout()
        btn_rem = QPushButton("Remove")
        btn_rem.clicked.connect(self._remove)
        btn_up = QPushButton("Move up")
        btn_up.clicked.connect(lambda: self._move(-1))
        btn_down = QPushButton("Move down")
        btn_down.clicked.connect(lambda: self._move(1))
        btn_sort = QPushButton("Sort A-Z")
        btn_sort.clicked.connect(self._sort)
        in_grid.addWidget(btn_rem, 0, 0)
        in_grid.addWidget(btn_sort, 0, 1)
        in_grid.addWidget(btn_up, 1, 0)
        in_grid.addWidget(btn_down, 1, 1)
        l2.addLayout(in_grid)
        cols.addWidget(g_in, 1)

        # Col 3: All teams (search + add)
        g_all = QGroupBox("All teams (double-click or click Add)")
        l3 = QVBoxLayout(g_all)
        sr = QHBoxLayout()
        sr.addWidget(QLabel("Search"))
        self.ed_search = QLineEdit()
        self.ed_search.textChanged.connect(self._fill_all)
        sr.addWidget(self.ed_search, 1)
        l3.addLayout(sr)

        self.lst_all = QListWidget()
        self.lst_all.itemDoubleClicked.connect(self._add)
        l3.addWidget(self.lst_all, 1)

        self.chk_take_out = QCheckBox("Take it out of its other league")
        self.chk_take_out.setChecked(True)
        l3.addWidget(self.chk_take_out)

        btn_add = QPushButton("Add to league")
        btn_add.clicked.connect(self._add)
        l3.addWidget(btn_add)
        cols.addWidget(g_all, 1)

        root.addLayout(cols, 1)

        foot = QHBoxLayout()
        foot.addStretch()
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        foot.addWidget(btn_close)
        root.addLayout(foot)

        self._fill_leagues(initial_comp_id)
        self._fill_all()

    def _current_cid(self) -> int | None:
        it = self.lst_leagues.currentItem()
        return int(it.data(Qt.ItemDataRole.UserRole)) if it is not None else None

    def _fill_leagues(self, select_cid: int | None = None) -> None:
        self.lst_leagues.clear()
        lang = get_language()
        comps = [
            c for c in self.session.db.competitions.values()
            if c.is_league or c.is_national_group
        ]
        comps.sort(key=lambda c: (0 if c.is_league else 1, self.session.db.comp_rank(c.id)))
        target_item = None
        for c in comps:
            cnt = len(self.session.db.comp_teams.get(c.id, []))
            it = QListWidgetItem(f"{c.display_name(lang)}  ({cnt})")
            it.setData(Qt.ItemDataRole.UserRole, c.id)
            self.lst_leagues.addItem(it)
            if c.id == select_cid:
                target_item = it
        if target_item is not None:
            self.lst_leagues.setCurrentItem(target_item)
        elif self.lst_leagues.count() > 0:
            self.lst_leagues.setCurrentRow(0)

    def _on_league_selected(self, _cur=None, _prev=None) -> None:
        self._fill_in()

    def _fill_in(self, select_row: int = -1) -> None:
        self.lst_in.clear()
        cid = self._current_cid()
        if cid is None:
            self.lbl_in_count.setText("0 teams")
            return
        tids = self.session.db.comp_teams.get(cid, [])
        self.lbl_in_count.setText(f"{len(tids)} teams")
        for idx, tid in enumerate(tids, start=1):
            t = self.session.db.teams.get(tid)
            tname = t.name if t else f"Team #{tid}"
            it = QListWidgetItem(f"{idx:2d}.  {tname}   ({tid})")
            it.setData(Qt.ItemDataRole.UserRole, tid)
            self.lst_in.addItem(it)
        if 0 <= select_row < self.lst_in.count():
            self.lst_in.setCurrentRow(select_row)

    def _fill_all(self) -> None:
        self.lst_all.clear()
        q = self.ed_search.text().strip().lower()
        lang = get_language()
        for tid, t in sorted(self.session.db.teams.items(), key=lambda kv: kv[1].name.lower()):
            if q and q not in t.name.lower() and q != str(tid):
                continue
            cid = self.session.db.team_comp.get(tid)
            cname = self.session.db.competitions[cid].display_name(lang) if cid in self.session.db.competitions else "-"
            it = QListWidgetItem(f"{t.name}   [{cname}]   ({tid})")
            it.setData(Qt.ItemDataRole.UserRole, tid)
            self.lst_all.addItem(it)

    def _add(self) -> None:
        cid = self._current_cid()
        it = self.lst_all.currentItem()
        if cid is None or it is None:
            return
        tid = int(it.data(Qt.ItemDataRole.UserRole))
        if self.session.db.add_team_to_comp(tid, cid, remove_from_other_league=self.chk_take_out.isChecked()):
            self.changed = True
            self._fill_leagues(cid)
            self._fill_in(self.lst_in.count() - 1)
            self._fill_all()

    def _remove(self) -> None:
        cid = self._current_cid()
        it = self.lst_in.currentItem()
        if cid is None or it is None:
            return
        tid = int(it.data(Qt.ItemDataRole.UserRole))
        row = self.lst_in.currentRow()
        if self.session.db.remove_team_from_comp(tid, cid):
            self.changed = True
            self._fill_leagues(cid)
            self._fill_in(min(row, max(0, self.lst_in.count() - 1)))
            self._fill_all()

    def _move(self, delta: int) -> None:
        cid = self._current_cid()
        row = self.lst_in.currentRow()
        if cid is None or row < 0:
            return
        nxt = row + delta
        if self.session.db.reorder_league_team(cid, row, nxt):
            self.changed = True
            self._fill_in(nxt)

    def _sort(self) -> None:
        cid = self._current_cid()
        if cid is None:
            return
        if self.session.db.sort_league_teams(cid):
            self.changed = True
            self._fill_in(0)

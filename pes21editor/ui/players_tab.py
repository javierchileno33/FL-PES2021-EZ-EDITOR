"""Global Players browser tab: search and edit any player across the entire database."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.pesdb import POSITIONS
from ..core.session import EditorSession
from ..i18n import tr
from .player_dialog import PlayerDialog


class PlayersTab(QWidget):
    data_changed = Signal()

    def __init__(self, session: EditorSession, parent=None):
        super().__init__(parent)
        self.session = session

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)

        bar = QHBoxLayout()
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText(tr("search_player_placeholder"))
        self.ed_search.textChanged.connect(self._rebuild)
        bar.addWidget(self.ed_search, 1)

        self.cmb_pos = QComboBox()
        self.cmb_pos.addItem(tr("all_leagues") if False else "Pos: *", -1)
        for idx, pos in enumerate(POSITIONS):
            self.cmb_pos.addItem(pos, idx)
        self.cmb_pos.currentIndexChanged.connect(self._rebuild)
        bar.addWidget(self.cmb_pos)

        btn_edit = QPushButton(tr("btn_edit_player"))
        btn_edit.setObjectName("Accent")
        btn_edit.clicked.connect(self._edit_selected)
        bar.addWidget(btn_edit)
        lay.addLayout(bar)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([
            tr("col_id"), tr("col_name"), tr("col_pos"), tr("col_ovr"),
            tr("col_age"), tr("col_nation"), tr("col_team"),
        ])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 75)
        self.table.setColumnWidth(2, 52)
        self.table.setColumnWidth(3, 55)
        self.table.setColumnWidth(4, 48)
        self.table.setColumnWidth(5, 130)
        self.table.cellDoubleClicked.connect(lambda _r, _c: self._edit_selected())
        lay.addWidget(self.table, 1)

        self._rebuild()

    def refresh(self) -> None:
        self._rebuild()

    def _rebuild(self) -> None:
        q = self.ed_search.text().strip().lower()
        want_pos = self.cmb_pos.currentData()
        db = self.session.db

        matches = []
        for p in db.players.values():
            if want_pos is not None and want_pos >= 0 and p.reg_pos != want_pos:
                continue
            if q and q not in p.name.lower() and q != str(p.id):
                continue
            matches.append(p)
            if len(matches) >= 250:
                break

        self.table.setRowCount(len(matches))
        for row, p in enumerate(matches):
            tids = db.player_teams.get(p.id, [])
            tname = db.teams[tids[0]].name if tids and tids[0] in db.teams else "-"
            vals = [
                str(p.id), p.name, p.pos_str, str(p.overall()),
                str(p.age), db.country_name(p.nation), tname,
            ]
            for col, txt in enumerate(vals):
                it = QTableWidgetItem(txt)
                if col == 0:
                    it.setData(Qt.ItemDataRole.UserRole, p.id)
                if col in (2, 3, 4):
                    it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, col, it)

    def _edit_selected(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            return
        it = self.table.item(row, 0)
        if not it:
            return
        pid = int(it.data(Qt.ItemDataRole.UserRole))
        p = self.session.db.players.get(pid)
        if not p:
            return
        dlg = PlayerDialog(self.session, p, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.data_changed.emit()
            self._rebuild()

"""Rebalance a club's player ratings to the level of its division.

The star rating the game shows for a club follows its squad (average overall of the 11 best).
A club whose players come from elsewhere (e.g. a lower-division club filled with players that FL
rates for a higher division) ends up with too many stars. This dialog shifts the abilities of
the club's own players by the same amount so the club's level matches a reference league.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QCompleter,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from ..core.session import EditorSession

# Average gap between two divisions, measured on the Chilean leagues of FL 2027 (2027-01-02, game
# formula): Primera top-11 average 75.3, Primera B 68.9.
DIVISION_GAP = 6.0


def _searchable(cmb: QComboBox) -> None:
    """Let the user type to filter (project rule: every selector accepts typed names)."""
    cmb.setEditable(True)
    cmb.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
    comp = QCompleter(cmb.model(), cmb)
    comp.setFilterMode(Qt.MatchFlag.MatchContains)
    comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
    comp.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
    cmb.setCompleter(comp)


class RebalanceDialog(QDialog):
    def __init__(self, session: EditorSession, parent=None, team_id: int | None = None):
        super().__init__(parent)
        self.session = session
        self.db = session.db
        self.changed = 0
        self.setWindowTitle("Rebalance team ratings (star level)")
        self.setMinimumSize(620, 560)

        lay = QVBoxLayout(self)
        intro = QLabel(
            "The stars of a club come from its players (average overall of its best 11). "
            "Pick the club, a reference league and how many divisions below it the club plays: "
            "every ability of the club's own players moves by the same amount."
        )
        intro.setWordWrap(True)
        lay.addWidget(intro)

        form = QFormLayout()
        self.cmb_team = QComboBox()
        vis = self.db.visible_teams()
        for tid in sorted(vis, key=lambda t: vis[t].name.lower()):
            if self.db.team_squads.get(tid):
                self.cmb_team.addItem(f"{vis[tid].name} ({tid})", tid)
        _searchable(self.cmb_team)
        form.addRow("Club:", self.cmb_team)
        self.lbl_team = QLabel()
        form.addRow("", self.lbl_team)

        self.cmb_ref = QComboBox()
        leagues = [c for c in self.db.competitions.values() if c.is_league and self.db.comp_teams.get(c.id)]
        for c in sorted(leagues, key=lambda c: c.display_name("en").lower()):
            self.cmb_ref.addItem(f"{c.display_name('en')} ({c.id})", c.id)
        _searchable(self.cmb_ref)
        form.addRow("Reference league:", self.cmb_ref)
        self.lbl_ref = QLabel()
        form.addRow("", self.lbl_ref)

        self.sp_below = QSpinBox()
        self.sp_below.setRange(0, 4)
        self.sp_below.setSuffix(" division(s) below")
        form.addRow("Club plays:", self.sp_below)

        self.sp_target = QDoubleSpinBox()
        self.sp_target.setRange(45.0, 95.0)
        self.sp_target.setDecimals(1)
        self.sp_target.setSingleStep(0.5)
        form.addRow("Target level (best-11 average):", self.sp_target)
        lay.addLayout(form)

        self.tbl = QTableWidget(0, 4)
        self.tbl.setHorizontalHeaderLabels(["Player", "Pos", "OVR now", "OVR after"])
        self.tbl.horizontalHeader().setStretchLastSection(True)
        self.tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        lay.addWidget(self.tbl, 1)
        self.lbl_result = QLabel()
        lay.addWidget(self.lbl_result)

        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Apply | QDialogButtonBox.StandardButton.Close)
        bb.button(QDialogButtonBox.StandardButton.Apply).clicked.connect(self._apply)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

        self.cmb_team.currentIndexChanged.connect(self._team_changed)
        self.cmb_ref.currentIndexChanged.connect(self._suggest)
        self.sp_below.valueChanged.connect(self._suggest)
        self.sp_target.valueChanged.connect(self._preview)

        if team_id is not None:
            i = self.cmb_team.findData(team_id)
            if i >= 0:
                self.cmb_team.setCurrentIndex(i)
        self._team_changed()

    def _tid(self) -> int | None:
        return self.cmb_team.currentData()

    def _team_changed(self) -> None:
        tid = self._tid()
        if tid is None:
            return
        cid = self.db.team_comp.get(tid)
        comp = self.db.competitions.get(cid) if cid is not None else None
        where = comp.display_name("en") if comp is not None else "no league in Team/CompetitionEntry"
        self.lbl_team.setText(f"Level now: {self.db.team_level(tid):.1f}  ·  {where}")
        if comp is not None and comp.is_league:
            i = self.cmb_ref.findData(cid)
            if i >= 0:
                self.cmb_ref.blockSignals(True)
                self.cmb_ref.setCurrentIndex(i)
                self.cmb_ref.blockSignals(False)
                self.sp_below.blockSignals(True)
                self.sp_below.setValue(0)  # the club already plays in this league
                self.sp_below.blockSignals(False)
        self._suggest()

    def _suggest(self) -> None:
        cid = self.cmb_ref.currentData()
        if cid is None:
            return
        rows = [lv for t, lv in self.db.league_levels(cid) if t != self._tid()]
        if not rows:
            self.lbl_ref.setText("No clubs with players in this league.")
            return
        avg = sum(rows) / len(rows)
        self.lbl_ref.setText(f"{len(rows)} clubs · level {min(rows):.1f} to {max(rows):.1f} · average {avg:.1f}")
        self.sp_target.setValue(round((avg - DIVISION_GAP * self.sp_below.value()) * 2) / 2)
        self._preview()

    def _preview(self) -> None:
        tid = self._tid()
        if tid is None:
            return
        rows = self.db.rebalance_team(tid, self.sp_target.value(), apply=False)
        self.tbl.setRowCount(len(rows))
        for r, (pid, old, new) in enumerate(sorted(rows, key=lambda x: -x[1])):
            p = self.db.players[pid]
            for c, val in enumerate((p.name, p.pos_str, str(old), str(new))):
                self.tbl.setItem(r, c, QTableWidgetItem(val))
        self.tbl.resizeColumnsToContents()
        if rows:
            shift = rows[0][2] - rows[0][1]
            self.lbl_result.setText(f"{len(rows)} players change by about {shift:+d} OVR.")
        else:
            self.lbl_result.setText("Nothing to change.")

    def _apply(self) -> None:
        tid = self._tid()
        if tid is None:
            return
        rows = self.db.rebalance_team(tid, self.sp_target.value(), apply=True)
        self.changed += len(rows)
        self.lbl_team.setText(
            f"Level now: {self.db.team_level(tid):.1f}  ·  {len(rows)} players changed. Save to write Player.bin."
        )
        self._preview()

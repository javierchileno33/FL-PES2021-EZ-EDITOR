"""Squad & Tactics dialog: interactive drag-and-drop 2D pitch, presets, roles, and highlighted XI."""

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core import gamesync
from ..core.pesdb import POSITIONS, FormationSlot
from ..core.session import EditorSession
from ..i18n import tr
from .player_dialog import PlayerDialog

# Preset formations: list of 11 tuples (role_idx, depth 3..46, width 0..100)
FORMATION_PRESETS: dict[str, list[tuple[int, int, int]]] = {
    "4-3-3 (4-1-2-3)": [
        (0, 3, 52), (1, 10, 63), (1, 10, 41), (3, 12, 89), (2, 12, 15),
        (4, 18, 52), (8, 32, 70), (8, 32, 34), (10, 42, 85), (9, 42, 19), (12, 43, 52),
    ],
    "4-3-3 (4-2-1-3)": [
        (0, 3, 52), (1, 10, 63), (1, 10, 41), (3, 12, 89), (2, 12, 15),
        (4, 18, 64), (4, 18, 40), (8, 32, 52), (10, 42, 85), (9, 42, 19), (12, 43, 52),
    ],
    "4-5-1 (4-2-3-1)": [
        (0, 3, 52), (1, 10, 63), (1, 10, 41), (3, 12, 89), (2, 12, 15),
        (4, 18, 64), (4, 18, 40), (7, 30, 86), (6, 30, 18), (8, 32, 52), (12, 43, 52),
    ],
    "4-4-2 (4-2-2-2)": [
        (0, 3, 52), (1, 10, 63), (1, 10, 41), (3, 12, 89), (2, 12, 15),
        (5, 20, 64), (5, 20, 40), (7, 30, 87), (6, 30, 18), (11, 40, 66), (12, 43, 38),
    ],
    "4-4-2 (4-3-1-2)": [
        (0, 3, 52), (1, 10, 63), (1, 10, 41), (3, 12, 89), (2, 12, 15),
        (4, 18, 52), (5, 27, 70), (5, 27, 34), (8, 32, 52), (11, 40, 66), (12, 43, 38),
    ],
    "4-5-1 (4-1-4-1)": [
        (0, 3, 52), (1, 10, 63), (1, 10, 41), (3, 12, 89), (2, 12, 15),
        (4, 18, 52), (7, 30, 86), (6, 30, 18), (8, 32, 70), (8, 32, 34), (12, 43, 52),
    ],
    "4-5-1 (4-3-2-1)": [
        (0, 3, 52), (1, 10, 63), (1, 10, 41), (3, 12, 89), (2, 12, 15),
        (4, 18, 52), (5, 24, 78), (5, 24, 26), (8, 32, 70), (8, 32, 34), (12, 43, 52),
    ],
    "3-5-2 (3-2-3-2)": [
        (0, 3, 52), (1, 10, 52), (1, 10, 73), (1, 10, 31),
        (4, 18, 64), (4, 18, 40), (7, 30, 86), (6, 30, 18), (8, 32, 52), (11, 40, 66), (12, 43, 38),
    ],
    "3-4-3 (3-2-2-3)": [
        (0, 3, 52), (1, 10, 52), (1, 10, 73), (1, 10, 31),
        (5, 20, 70), (5, 20, 34), (7, 30, 86), (6, 30, 18), (10, 42, 85), (9, 42, 19), (12, 43, 52),
    ],
    "3-6-1 (3-2-4-1)": [
        (0, 3, 52), (1, 10, 52), (1, 10, 73), (1, 10, 31),
        (4, 18, 64), (4, 18, 40), (7, 30, 86), (6, 30, 18), (8, 32, 70), (8, 32, 34), (12, 43, 52),
    ],
    "5-3-2 (5-2-1-2)": [
        (0, 3, 52), (1, 10, 52), (1, 10, 73), (1, 10, 31), (3, 15, 89), (2, 15, 15),
        (4, 20, 64), (4, 20, 40), (8, 32, 52), (11, 40, 66), (12, 43, 38),
    ],
    "5-4-1 (5-2-2-1)": [
        (0, 3, 52), (1, 10, 52), (1, 10, 73), (1, 10, 31), (3, 15, 89), (2, 15, 15),
        (4, 20, 64), (4, 20, 40), (7, 34, 86), (6, 34, 18), (12, 43, 52),
    ],
}

ROLE_TABLE_COLORS = {
    0: QColor("#a16207"),  # GK
    1: QColor("#1d4ed8"), 2: QColor("#1d4ed8"), 3: QColor("#1d4ed8"),  # DEF
    4: QColor("#047857"), 5: QColor("#047857"), 6: QColor("#047857"),
    7: QColor("#047857"), 8: QColor("#047857"),  # MID
    9: QColor("#b91c1c"), 10: QColor("#b91c1c"), 11: QColor("#b91c1c"), 12: QColor("#b91c1c"),  # FWD
}

ROLE_COLORS = {
    0: QColor("#e3a008"),  # GK
    1: QColor("#2563eb"), 2: QColor("#2563eb"), 3: QColor("#2563eb"),  # DEF
    4: QColor("#10b981"), 5: QColor("#10b981"), 6: QColor("#10b981"),
    7: QColor("#10b981"), 8: QColor("#10b981"),  # MID
    9: QColor("#ef4444"), 10: QColor("#ef4444"), 11: QColor("#ef4444"), 12: QColor("#ef4444"),  # FWD
}


class PitchWidget(QWidget):
    """Interactive 2D football pitch: drag players to reposition, click to select, right-click for role."""

    slot_selected = Signal(int)
    slot_moved = Signal(int, int, int)  # (slot_idx, new_depth, new_width)
    slot_role_changed = Signal(int, int)  # (slot_idx, new_role)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(320, 450)
        self.setMouseTracking(True)
        self._slots: list[tuple[FormationSlot, str, int]] = []  # (slot, player_name, shirt_num)
        self._selected_idx: int = -1
        self._dragging_idx: int = -1

    def set_lineup(self, slots: list[tuple[FormationSlot, str, int]]) -> None:
        self._slots = slots
        self.update()

    def set_selected(self, idx: int) -> None:
        self._selected_idx = idx
        self.update()

    def _pitch_rect(self) -> QRectF:
        margin = 14
        return QRectF(margin, margin, self.width() - 2 * margin, self.height() - 2 * margin)

    def _slot_to_pos(self, slot: FormationSlot, rect: QRectF) -> QPointF:
        nx = max(0.06, min(0.94, slot.width / 100.0))
        ny = 1.0 - max(0.06, min(0.94, (slot.depth + 2.0) / 52.0))
        return QPointF(rect.left() + nx * rect.width(), rect.top() + ny * rect.height())

    def _pos_to_depth_width(self, pos: QPointF, rect: QRectF) -> tuple[int, int]:
        nx = max(0.04, min(0.96, (pos.x() - rect.left()) / max(1.0, rect.width())))
        ny = max(0.04, min(0.96, (pos.y() - rect.top()) / max(1.0, rect.height())))
        width = max(4, min(96, int(round(nx * 100.0))))
        depth = max(3, min(46, int(round((1.0 - ny) * 52.0 - 2.0))))
        return depth, width

    def _hit_test(self, pos: QPointF) -> int:
        rect = self._pitch_rect()
        for idx, (slot, _nm, _num) in enumerate(self._slots):
            center = self._slot_to_pos(slot, rect)
            dx = pos.x() - center.x()
            dy = pos.y() - center.y()
            if dx * dx + dy * dy <= 18 * 18:
                return idx
        return -1

    def mousePressEvent(self, event) -> None:
        pos = event.position()
        idx = self._hit_test(pos)
        if event.button() == Qt.MouseButton.LeftButton:
            if idx >= 0:
                self._selected_idx = idx
                self._dragging_idx = idx
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                self.slot_selected.emit(idx)
                self.update()
        elif event.button() == Qt.MouseButton.RightButton and idx >= 0:
            self._selected_idx = idx
            self.slot_selected.emit(idx)
            self.update()
            self._show_role_menu(idx, event.globalPosition().toPoint())

    def mouseMoveEvent(self, event) -> None:
        pos = event.position()
        if self._dragging_idx >= 0 and self._dragging_idx < len(self._slots):
            rect = self._pitch_rect()
            depth, width = self._pos_to_depth_width(pos, rect)
            slot, nm, num = self._slots[self._dragging_idx]
            slot.depth = depth
            slot.width = width
            self.update()
            return
        idx = self._hit_test(pos)
        self.setCursor(Qt.CursorShape.OpenHandCursor if idx >= 0 else Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._dragging_idx >= 0:
            idx = self._dragging_idx
            self._dragging_idx = -1
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            slot = self._slots[idx][0]
            self.slot_moved.emit(idx, slot.depth, slot.width)

    def _show_role_menu(self, slot_idx: int, global_pos) -> None:
        menu = QMenu(self)
        cur_role = self._slots[slot_idx][0].role
        for r_idx, r_name in enumerate(POSITIONS):
            act = QAction(r_name, self)
            act.setCheckable(True)
            act.setChecked(r_idx == cur_role)
            act.triggered.connect(lambda _checked=False, r=r_idx: self.slot_role_changed.emit(slot_idx, r))
            menu.addAction(act)
        menu.exec(global_pos)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self._pitch_rect()

        # Grass stripes
        stripes = 10
        sh = rect.height() / stripes
        for i in range(stripes):
            c = QColor("#1b5e34") if i % 2 == 0 else QColor("#1e693a")
            p.fillRect(QRectF(rect.left(), rect.top() + i * sh, rect.width(), sh + 1), c)

        # Pitch markings
        p.setPen(QPen(QColor(255, 255, 255, 175), 1.6))
        p.drawRect(rect)
        mid_y = rect.center().y()
        p.drawLine(QPointF(rect.left(), mid_y), QPointF(rect.right(), mid_y))
        r_circle = min(rect.width(), rect.height()) * 0.14
        p.drawEllipse(rect.center(), r_circle, r_circle)

        box_w = rect.width() * 0.56
        box_h = rect.height() * 0.16
        box_x = rect.center().x() - box_w / 2
        p.drawRect(QRectF(box_x, rect.top(), box_w, box_h))
        p.drawRect(QRectF(box_x, rect.bottom() - box_h, box_w, box_h))

        font_num = QFont("Segoe UI", 9, QFont.Weight.Bold)
        font_lbl = QFont("Segoe UI", 8, QFont.Weight.Bold)

        for idx, (slot, pname, num) in enumerate(self._slots):
            center = self._slot_to_pos(slot, rect)
            cx, cy = center.x(), center.y()

            if idx == self._selected_idx:
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor("#facc15"), 2.6))
                p.drawEllipse(center, 17, 17)

            col = ROLE_COLORS.get(slot.role, QColor("#38bdf8"))
            p.setBrush(QBrush(col))
            p.setPen(QPen(QColor("#ffffff"), 1.6))
            p.drawEllipse(center, 13, 13)

            p.setFont(font_num)
            p.setPen(QColor("#ffffff"))
            p.drawText(QRectF(cx - 14, cy - 10, 28, 20), Qt.AlignmentFlag.AlignCenter, str(num or ""))

            role_str = POSITIONS[slot.role] if 0 <= slot.role < len(POSITIONS) else "?"
            short_nm = pname.split()[-1][:11] if pname else role_str
            label = f"{role_str} {short_nm}"
            p.setFont(font_lbl)
            bg = QRectF(cx - 46, cy + 15, 92, 16)
            p.fillRect(bg, QColor(15, 20, 26, 210))
            p.setPen(QColor("#facc15") if idx == self._selected_idx else QColor("#e6edf3"))
            p.drawText(bg, Qt.AlignmentFlag.AlignCenter, label)


class _TransferPickerDialog(QDialog):
    """Search across all 27,000+ players to add a player to a team."""

    def __init__(self, session: EditorSession, team_name: str, parent=None):
        super().__init__(parent)
        self.session = session
        self.selected_pid: int | None = None
        self.selected_num: int = 0
        self.setWindowTitle(tr("transfer_dialog_title", team=team_name))
        self.setMinimumSize(460, 500)

        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(tr("transfer_dialog_prompt")))
        self.ed_q = QLineEdit()
        self.ed_q.setPlaceholderText(tr("search_player_placeholder"))
        self.ed_q.textChanged.connect(self._search)
        lay.addWidget(self.ed_q)

        self.lst = QListWidget()
        self.lst.itemDoubleClicked.connect(self._ok)
        lay.addWidget(self.lst, 1)

        row = QHBoxLayout()
        row.addWidget(QLabel(tr("lbl_shirt_num")))
        self.sp_num = QSpinBox()
        self.sp_num.setRange(0, 99)
        self.sp_num.setValue(0)
        row.addWidget(self.sp_num)
        row.addStretch()
        b_cancel = QPushButton(tr("btn_cancel"))
        b_cancel.clicked.connect(self.reject)
        b_ok = QPushButton(tr("btn_apply"))
        b_ok.setObjectName("Primary")
        b_ok.clicked.connect(self._ok)
        row.addWidget(b_cancel)
        row.addWidget(b_ok)
        lay.addLayout(row)

        self._search("")

    def _search(self, text: str) -> None:
        q = text.strip().lower()
        self.lst.clear()
        count = 0
        for p in self.session.db.players.values():
            if q and q not in p.name.lower() and q != str(p.id):
                continue
            it = QListWidgetItem(f"{p.name}  ({p.pos_str}, OVR {p.overall()})  [ID {p.id}]")
            it.setData(Qt.ItemDataRole.UserRole, p.id)
            self.lst.addItem(it)
            count += 1
            if count >= 150:
                break

    def _ok(self) -> None:
        it = self.lst.currentItem()
        if it is None:
            return
        self.selected_pid = it.data(Qt.ItemDataRole.UserRole)
        self.selected_num = self.sp_num.value()
        self.accept()


class SquadDialog(QDialog):
    def __init__(self, session: EditorSession, team_id: int, parent=None):
        super().__init__(parent)
        self.session = session
        self.team_id = team_id
        self.changed = False
        self._active_slot_idx: int = -1
        team = session.db.teams[team_id]
        self.setWindowTitle(tr("squad_window_title", team=team.name))
        self.setMinimumSize(1040, 660)

        root = QVBoxLayout(self)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(splitter, 1)

        # Left: Tactical variant + Formation preset + Interactive Pitch + Role editor
        left = QWidget()
        l_lay = QVBoxLayout(left)
        l_lay.setSpacing(6)

        top_var = QHBoxLayout()
        top_var.addWidget(QLabel(tr("tactic_variant")))
        self.cmb_var = QComboBox()
        self.cmb_var.addItem(tr("variant_offensive"), 0)
        self.cmb_var.addItem(tr("variant_defensive"), 1)
        self.cmb_var.addItem(tr("variant_custom"), 2)
        self.cmb_var.currentIndexChanged.connect(self._refresh)
        top_var.addWidget(self.cmb_var, 1)
        l_lay.addLayout(top_var)

        top_pre = QHBoxLayout()
        top_pre.addWidget(QLabel(tr("tactic_preset")))
        self.cmb_preset = QComboBox()
        for fname in FORMATION_PRESETS:
            self.cmb_preset.addItem(fname, fname)
        btn_apply_pre = QPushButton(tr("btn_apply"))
        btn_apply_pre.clicked.connect(self._apply_preset)
        top_pre.addWidget(self.cmb_preset, 1)
        top_pre.addWidget(btn_apply_pre)
        l_lay.addLayout(top_pre)

        self.pitch = PitchWidget()
        self.pitch.slot_selected.connect(self._on_pitch_select)
        self.pitch.slot_moved.connect(self._on_pitch_moved)
        self.pitch.slot_role_changed.connect(self._on_role_changed)
        l_lay.addWidget(self.pitch, 1)

        role_row = QHBoxLayout()
        self.lbl_slot_player = QLabel(tr("player_role_slot") + ": —")
        self.lbl_slot_player.setStyleSheet("font-weight: 600; color: #005a9e;")
        self.cmb_role = QComboBox()
        for r_idx, r_name in enumerate(POSITIONS):
            self.cmb_role.addItem(r_name, r_idx)
        self.cmb_role.setEnabled(False)
        self.cmb_role.currentIndexChanged.connect(self._on_role_combo_changed)
        role_row.addWidget(self.lbl_slot_player, 1)
        role_row.addWidget(self.cmb_role)
        l_lay.addLayout(role_row)

        lbl_hint = QLabel(tr("pitch_hint"))
        lbl_hint.setStyleSheet("color: #555555; font-size: 11px;")
        lbl_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        l_lay.addWidget(lbl_hint)

        splitter.addWidget(left)

        # Right: Squad table + action buttons
        right = QWidget()
        r_lay = QVBoxLayout(right)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([
            tr("col_num"), tr("col_pos"), tr("col_name"), tr("col_ovr"),
            tr("col_age"), tr("col_nation"), tr("col_id"),
        ])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(False)
        self.table.verticalHeader().setVisible(False)
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 44)
        self.table.setColumnWidth(1, 56)
        self.table.setColumnWidth(3, 52)
        self.table.setColumnWidth(4, 48)
        self.table.setColumnWidth(5, 115)
        self.table.setColumnWidth(6, 70)
        self.table.cellDoubleClicked.connect(self._on_double_click)
        self.table.itemChanged.connect(self._on_item_changed)
        self.table.currentCellChanged.connect(self._on_table_row_changed)
        r_lay.addWidget(self.table, 1)

        act = QHBoxLayout()
        b_edit = QPushButton(tr("btn_edit_player"))
        b_edit.setObjectName("Accent")
        b_edit.clicked.connect(self._edit_selected)
        b_up = QPushButton(tr("btn_move_up"))
        b_up.clicked.connect(lambda: self._move(-1))
        b_dn = QPushButton(tr("btn_move_down"))
        b_dn.clicked.connect(lambda: self._move(1))
        b_best = QPushButton(tr("btn_best_xi"))
        b_best.setToolTip(tr("tip_best_xi"))
        b_best.clicked.connect(self._best_eleven)
        b_add = QPushButton(tr("btn_transfer_in"))
        b_add.setObjectName("Primary")
        b_add.clicked.connect(self._transfer_in)
        b_rem = QPushButton(tr("btn_remove_player"))
        b_rem.setObjectName("Danger")
        b_rem.clicked.connect(self._remove_selected)

        for b in (b_edit, b_up, b_dn, b_best, b_add, b_rem):
            act.addWidget(b)
        r_lay.addLayout(act)
        splitter.addWidget(right)
        splitter.setSizes([380, 640])

        bottom = QHBoxLayout()
        bottom.addStretch()
        b_close = QPushButton(tr("btn_close"))
        b_close.clicked.connect(self.accept)
        bottom.addWidget(b_close)
        root.addLayout(bottom)

        self._populating = False
        self._refresh()

    def _current_variant(self) -> int:
        return int(self.cmb_var.currentData() or 0)

    def _refresh(self) -> None:
        self._populating = True
        db = self.session.db
        squad = db.team_squads.get(self.team_id, [])
        var = self._current_variant()
        fslots = [
            FormationSlot(s.place, s.role, s.depth, s.width)
            for s in self.session.team_formation(self.team_id, var)[:11]
        ]

        starter_bg = QColor("#e8f5e9")
        sub_bg_even = QColor("#ffffff")
        sub_bg_odd = QColor("#f4f6f9")
        text_fg = QColor("#111111")

        self.table.setRowCount(len(squad))
        for row, assign in enumerate(squad):
            p = db.players[assign.player_id]
            is_starter = row < 11

            it_num = QTableWidgetItem(str(assign.shirt_num))
            it_num.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            it_num.setData(Qt.ItemDataRole.UserRole, p.id)

            # For starters, show active tactical role on pitch; for subs, show registered pos
            pos_label = (
                POSITIONS[fslots[row].role]
                if is_starter and row < len(fslots) and 0 <= fslots[row].role < len(POSITIONS)
                else p.pos_str
            )
            it_pos = QTableWidgetItem(pos_label)
            it_pos.setFlags(it_pos.flags() & ~Qt.ItemFlag.ItemIsEditable)
            it_pos.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            it_name = QTableWidgetItem(p.name)
            it_name.setFlags(it_name.flags() & ~Qt.ItemFlag.ItemIsEditable)

            it_ovr = QTableWidgetItem(str(p.overall()))
            it_ovr.setFlags(it_ovr.flags() & ~Qt.ItemFlag.ItemIsEditable)
            it_ovr.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            it_age = QTableWidgetItem(str(p.age))
            it_age.setFlags(it_age.flags() & ~Qt.ItemFlag.ItemIsEditable)
            it_age.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            it_nat = QTableWidgetItem(db.country_name(p.nation))
            it_nat.setFlags(it_nat.flags() & ~Qt.ItemFlag.ItemIsEditable)

            it_id = QTableWidgetItem(str(p.id))
            it_id.setFlags(it_id.flags() & ~Qt.ItemFlag.ItemIsEditable)
            it_id.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            row_bg = starter_bg if is_starter else (sub_bg_even if row % 2 == 0 else sub_bg_odd)
            for col, it in enumerate((it_num, it_pos, it_name, it_ovr, it_age, it_nat, it_id)):
                it.setBackground(row_bg)
                it.setForeground(text_fg)
                if is_starter:
                    f = it.font()
                    f.setBold(col in (0, 1, 2))
                    it.setFont(f)
                    if col == 1 and row < len(fslots):
                        it.setForeground(ROLE_TABLE_COLORS.get(fslots[row].role, text_fg))
                self.table.setItem(row, col, it)

        # Update pitch formation
        lineup = []
        for idx, slot in enumerate(fslots):
            if idx < len(squad):
                a = squad[idx]
                p = db.players[a.player_id]
                lineup.append((slot, p.name, a.shirt_num))
            else:
                lineup.append((slot, "", 0))
        self.pitch.set_lineup(lineup)
        self._sync_role_controls(self._active_slot_idx, fslots, squad)
        self._populating = False

    def _sync_role_controls(self, slot_idx: int, fslots: list[FormationSlot], squad) -> None:
        if 0 <= slot_idx < len(fslots) and slot_idx < len(squad):
            p = self.session.db.players[squad[slot_idx].player_id]
            self.lbl_slot_player.setText(f"{tr('player_role_slot')}: #{squad[slot_idx].shirt_num} {p.name}")
            self.cmb_role.setEnabled(True)
            self.cmb_role.blockSignals(True)
            self.cmb_role.setCurrentIndex(max(0, min(len(POSITIONS) - 1, fslots[slot_idx].role)))
            self.cmb_role.blockSignals(False)
            self.pitch.set_selected(slot_idx)
        else:
            self.lbl_slot_player.setText(f"{tr('player_role_slot')}: —")
            self.cmb_role.setEnabled(False)
            self.pitch.set_selected(-1)

    def _on_pitch_select(self, slot_idx: int) -> None:
        self._active_slot_idx = slot_idx
        if 0 <= slot_idx < self.table.rowCount():
            self.table.selectRow(slot_idx)
        squad = self.session.db.team_squads.get(self.team_id, [])
        fslots = self.session.team_formation(self.team_id, self._current_variant())[:11]
        self._sync_role_controls(slot_idx, fslots, squad)

    def _on_table_row_changed(self, row: int, _col: int, _prev_r: int, _prev_c: int) -> None:
        if self._populating:
            return
        self._active_slot_idx = row if 0 <= row < 11 else -1
        squad = self.session.db.team_squads.get(self.team_id, [])
        fslots = self.session.team_formation(self.team_id, self._current_variant())[:11]
        self._sync_role_controls(self._active_slot_idx, fslots, squad)

    def _on_pitch_moved(self, slot_idx: int, depth: int, width: int) -> None:
        var = self._current_variant()
        slots = [
            FormationSlot(s.place, s.role, s.depth, s.width)
            for s in self.session.team_formation(self.team_id, var)[:11]
        ]
        if 0 <= slot_idx < len(slots):
            slots[slot_idx].depth = depth
            slots[slot_idx].width = width
            self.session.update_formation(self.team_id, var, slots)
            self.changed = True

    def _on_role_changed(self, slot_idx: int, new_role: int) -> None:
        var = self._current_variant()
        slots = [
            FormationSlot(s.place, s.role, s.depth, s.width)
            for s in self.session.team_formation(self.team_id, var)[:11]
        ]
        if 0 <= slot_idx < len(slots):
            slots[slot_idx].role = new_role
            self.session.update_formation(self.team_id, var, slots)
            self.changed = True
            self._active_slot_idx = slot_idx
            self._refresh()
            if slot_idx < self.table.rowCount():
                self.table.selectRow(slot_idx)

    def _on_role_combo_changed(self) -> None:
        if self._populating or not (0 <= self._active_slot_idx < 11):
            return
        new_role = int(self.cmb_role.currentData() or 0)
        self._on_role_changed(self._active_slot_idx, new_role)

    def _apply_preset(self) -> None:
        name = self.cmb_preset.currentData()
        preset = FORMATION_PRESETS.get(name)
        if not preset:
            return
        slots = [FormationSlot(i, role, depth, width) for i, (role, depth, width) in enumerate(preset)]
        self.session.update_formation(self.team_id, self._current_variant(), slots)
        self.changed = True
        self._refresh()

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._populating or item.column() != 0:
            return
        pid = item.data(Qt.ItemDataRole.UserRole)
        txt = item.text().strip()
        if pid and txt.isdigit():
            self.session.db.set_shirt_number(self.team_id, int(pid), int(txt))
            self.session.mark_squad_modified(self.team_id)
            self.changed = True
            self._refresh()

    def _selected_pid(self) -> int | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        it = self.table.item(row, 0)
        return int(it.data(Qt.ItemDataRole.UserRole)) if it else None

    def _on_double_click(self, row: int, col: int) -> None:
        if col != 0:
            self._edit_selected()

    def _edit_selected(self) -> None:
        pid = self._selected_pid()
        if pid is None:
            return
        p = self.session.db.players.get(pid)
        if not p:
            return
        dlg = PlayerDialog(self.session, p, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.changed = True
            self._refresh()

    def _move(self, delta: int) -> None:
        row = self.table.currentRow()
        if row < 0:
            return
        target = row + delta
        if self.session.db.reorder_squad_slot(self.team_id, row, target):
            self.session.mark_squad_modified(self.team_id)
            self.changed = True
            self._active_slot_idx = target if 0 <= target < 11 else -1
            self._refresh()
            self.table.selectRow(target)

    def _best_eleven(self) -> None:
        if gamesync.best_elevens(self.session, [self.team_id]):
            self.changed = True
            self._active_slot_idx = -1
            self._refresh()

    def _transfer_in(self) -> None:
        team = self.session.db.teams[self.team_id]
        dlg = _TransferPickerDialog(self.session, team.name, self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_pid is not None:
            self.session.db.add_player_to_team(dlg.selected_pid, self.team_id, dlg.selected_num)
            self.session.mark_squad_modified(self.team_id)
            self.changed = True
            self._refresh()

    def _remove_selected(self) -> None:
        pid = self._selected_pid()
        if pid is None:
            return
        p = self.session.db.players.get(pid)
        if not p:
            return
        ans = QMessageBox.question(
            self,
            tr("msg_confirm"),
            f"{tr('btn_remove_player')}: {p.name}?",
        )
        if ans == QMessageBox.StandardButton.Yes:
            if self.session.db.remove_player_from_team(pid, self.team_id):
                self.session.mark_squad_modified(self.team_id)
                self.changed = True
                self._refresh()

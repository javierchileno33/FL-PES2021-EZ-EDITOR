"""Full Player Editor dialog: bio, 25 abilities, 13 position ratings, and 48 skills."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.appearance import AppearanceIndex
from ..core.pesdb import ABILITIES, ABILITIES_ES, PLAYING_STYLES, POSITIONS, SKILLS, PlayerRecord
from ..core.session import EditorSession
from ..i18n import get_language, tr
from .theme import pil_to_qpixmap
from .player_tooltips import (
    ABILITY_TIPS_EN,
    ABILITY_TIPS_ES,
    POSITION_LEGEND_EN,
    POSITION_LEGEND_ES,
    POSITION_TOOLTIP_EN,
    POSITION_TOOLTIP_ES,
    SKILL_NAMES_ES,
    SKILL_TIPS_EN,
    SKILL_TIPS_ES,
)


def _stat_color(val: int) -> str:
    if val >= 90:
        return "#c62828"
    if val >= 80:
        return "#b26a00"
    if val >= 70:
        return "#1b5e20"
    return "#222222"


class PlayerDialog(QDialog):
    def __init__(self, session: EditorSession, player: PlayerRecord | int, parent=None):
        super().__init__(parent)
        self.session = session
        if isinstance(player, int):
            player = session.db.players[player]
        self.player = player
        self.setWindowTitle(tr("player_window_title", name=player.name, pid=player.id))
        self.setMinimumSize(760, 620)

        root = QVBoxLayout(self)

        # Header summary with live OVR
        hdr = QHBoxLayout()
        self.lbl_name_hdr = QLabel(f"{player.name}  ({player.pos_str})")
        self.lbl_name_hdr.setStyleSheet("font-size: 16px; font-weight: 700; color: #111111;")
        self.lbl_ovr_badge = QLabel(f"{tr('lbl_overall')}: {player.overall()}")
        self.lbl_ovr_badge.setStyleSheet(
            "background-color: #1f4e8c; color: #ffffff; padding: 6px 14px; border-radius: 8px; font-size: 14px; font-weight: 700;"
        )
        hdr.addWidget(self.lbl_name_hdr)
        hdr.addStretch()
        hdr.addWidget(self.lbl_ovr_badge)
        root.addLayout(hdr)

        tabs = QTabWidget()
        root.addWidget(tabs, 1)

        tabs.addTab(self._build_bio_tab(), tr("player_bio"))
        tabs.addTab(self._build_abilities_tab(), tr("player_abilities"))
        tabs.addTab(self._build_positions_tab(), tr("player_positions"))
        tabs.addTab(self._build_skills_tab(), tr("player_skills"))
        tabs.addTab(self._build_appearance_tab(), tr("player_appearance"))

        btns = QHBoxLayout()
        btns.addStretch()
        b_cancel = QPushButton(tr("btn_cancel"))
        b_cancel.clicked.connect(self.reject)
        b_ok = QPushButton(tr("btn_apply"))
        b_ok.setObjectName("Primary")
        b_ok.clicked.connect(self._apply)
        btns.addWidget(b_cancel)
        btns.addWidget(b_ok)
        root.addLayout(btns)

    def _build_bio_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setContentsMargins(16, 16, 16, 16)
        form.setSpacing(10)

        self.ed_pid = QLineEdit(str(self.player.id))
        self.ed_pid.setReadOnly(True)
        self.ed_pid.setStyleSheet("font-weight: 700;")

        self.ed_name = QLineEdit(self.player.name)
        self.ed_shirt = QLineEdit(self.player.shirt_name)

        self.cmb_pos = QComboBox()
        for idx, pos in enumerate(POSITIONS):
            self.cmb_pos.addItem(pos, idx)
        self.cmb_pos.setCurrentIndex(max(0, min(len(POSITIONS) - 1, self.player.reg_pos)))
        self.cmb_pos.currentIndexChanged.connect(self._refresh_ovr_preview)

        self.cmb_nation = QComboBox()
        self.cmb_nation.addItem("-", 0)
        for cid, names in sorted(self.session.db.countries.items(), key=lambda x: (x[1][0] if x[1] else "").lower()):
            nm = names[0] if names else ""
            if nm:
                self.cmb_nation.addItem(f"{nm} (#{cid})", cid)
        n_idx = self.cmb_nation.findData(self.player.nation)
        if n_idx >= 0:
            self.cmb_nation.setCurrentIndex(n_idx)

        self.sp_age = QSpinBox()
        self.sp_age.setRange(15, 60)
        self.sp_age.setValue(self.player.age)

        self.sp_height = QSpinBox()
        self.sp_height.setRange(140, 220)
        self.sp_height.setValue(self.player.height)

        self.sp_weight = QSpinBox()
        self.sp_weight.setRange(40, 140)
        self.sp_weight.setValue(self.player.weight)

        self.cmb_foot = QComboBox()
        self.cmb_foot.addItem(tr("foot_right"), 0)
        self.cmb_foot.addItem(tr("foot_left"), 1)
        self.cmb_foot.setCurrentIndex(1 if self.player.foot else 0)

        self.sp_weak_use = QSpinBox()
        self.sp_weak_use.setRange(1, 4)
        self.sp_weak_use.setValue(self.player.weak_use + 1)

        self.sp_weak_acc = QSpinBox()
        self.sp_weak_acc.setRange(1, 4)
        self.sp_weak_acc.setValue(self.player.weak_acc + 1)

        self.sp_form = QSpinBox()
        self.sp_form.setRange(1, 8)
        self.sp_form.setValue(self.player.form + 1)

        self.sp_injury = QSpinBox()
        self.sp_injury.setRange(1, 3)
        self.sp_injury.setValue(min(3, self.player.injury + 1))

        self.cmb_style = QComboBox()
        for idx, st in enumerate(PLAYING_STYLES):
            self.cmb_style.addItem(f"{idx}: {st}", idx)
        if 0 <= self.player.style < len(PLAYING_STYLES):
            self.cmb_style.setCurrentIndex(self.player.style)

        form.addRow(tr("lbl_player_id"), self.ed_pid)
        form.addRow(tr("lbl_full_name"), self.ed_name)
        form.addRow(tr("lbl_shirt_name"), self.ed_shirt)
        form.addRow(tr("lbl_reg_pos"), self.cmb_pos)
        form.addRow(tr("lbl_nation"), self.cmb_nation)
        form.addRow(tr("lbl_age"), self.sp_age)
        form.addRow(tr("lbl_height"), self.sp_height)
        form.addRow(tr("lbl_weight"), self.sp_weight)
        form.addRow(tr("lbl_foot"), self.cmb_foot)
        form.addRow(tr("lbl_weak_use"), self.sp_weak_use)
        form.addRow(tr("lbl_weak_acc"), self.sp_weak_acc)
        form.addRow(tr("lbl_form"), self.sp_form)
        form.addRow(tr("lbl_injury"), self.sp_injury)
        form.addRow(tr("lbl_style"), self.cmb_style)
        return w

    def _build_abilities_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        w = QWidget()
        grid = QGridLayout(w)
        grid.setContentsMargins(16, 16, 16, 16)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(8)

        is_es = get_language() == "es"
        labels = ABILITIES_ES if is_es else ABILITIES
        tips = ABILITY_TIPS_ES if is_es else ABILITY_TIPS_EN
        self.abil_spins: list[QSpinBox] = []
        for idx, name in enumerate(labels):
            col = 0 if idx < 13 else 2
            row = idx if idx < 13 else idx - 13
            lbl = QLabel(name)
            lbl.setToolTip(tips[idx])
            sp = QSpinBox()
            sp.setRange(40, 99)
            sp.setToolTip(tips[idx])
            val = self.player.abil[idx]
            sp.setValue(val)
            sp.setStyleSheet(f"color: {_stat_color(val)}; font-weight: 700;")
            sp.valueChanged.connect(lambda v, s=sp: self._on_stat_change(s, v))
            self.abil_spins.append(sp)
            grid.addWidget(lbl, row, col)
            grid.addWidget(sp, row, col + 1)

        scroll.setWidget(w)
        return scroll

    def _build_positions_tab(self) -> QWidget:
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(12)

        is_es = get_language() == "es"
        legend = QLabel(POSITION_LEGEND_ES if is_es else POSITION_LEGEND_EN)
        legend.setWordWrap(True)
        legend.setStyleSheet(
            "background-color: #e8f1fb; border: 1px solid #b6d4fe; border-radius: 4px; padding: 6px 8px; color: #084298;"
        )
        outer.addWidget(legend)

        grid = QGridLayout()
        grid.setSpacing(10)
        tip = POSITION_TOOLTIP_ES if is_es else POSITION_TOOLTIP_EN
        self.pos_combos: list[QComboBox] = []
        for idx, pos in enumerate(POSITIONS):
            lbl = QLabel(pos)
            lbl.setStyleSheet("font-weight: 700;")
            lbl.setToolTip(tip)
            cmb = QComboBox()
            cmb.addItem("C (0) — No domina" if is_es else "C (0) — Unfamiliar", 0)
            cmb.addItem("B (1) — Compatible" if is_es else "B (1) — Playable", 1)
            cmb.addItem("A (2) — Natural" if is_es else "A (2) — Natural", 2)
            cmb.setToolTip(tip)
            cmb.setCurrentIndex(max(0, min(2, self.player.pos_rating[idx])))
            self.pos_combos.append(cmb)
            grid.addWidget(lbl, idx // 3, (idx % 3) * 2)
            grid.addWidget(cmb, idx // 3, (idx % 3) * 2 + 1)
        outer.addLayout(grid)
        outer.addStretch()
        return w

    def _build_skills_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        w = QWidget()
        grid = QGridLayout(w)
        grid.setContentsMargins(16, 16, 16, 16)
        grid.setSpacing(8)
        is_es = get_language() == "es"
        names = SKILL_NAMES_ES if is_es else SKILLS
        tips = SKILL_TIPS_ES if is_es else SKILL_TIPS_EN
        self.skill_checks: list[QCheckBox] = []
        for idx, sk in enumerate(names):
            cb = QCheckBox(sk)
            cb.setChecked(self.player.skill[idx])
            cb.setToolTip(tips[idx])
            self.skill_checks.append(cb)
            grid.addWidget(cb, idx // 3, idx % 3)
        scroll.setWidget(w)
        return scroll

    def _appearance_index(self) -> AppearanceIndex:
        idx = getattr(self.session, "_appearance_index", None)
        if idx is None:
            gf = getattr(self.session, "game_files", None)
            sider_dir = getattr(self.session, "sider_dir", "") or ""
            idx = AppearanceIndex(gf, sider_dir)
            self.session._appearance_index = idx
        return idx

    def _build_appearance_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(12)

        idx = self._appearance_index()
        look = idx.look(self.player.id)

        form = QFormLayout()
        form.setSpacing(10)
        ok_css = "color: #1b5e20; font-weight: 700;"
        no_css = "color: #b26a00; font-weight: 700;"

        if look.has_face:
            face_txt, css = tr("app_face_real", src=look.face_source), ok_css
        elif look.regen_face:
            face_txt, css = tr("app_face_regen", kind=look.regen_face), ok_css
        else:
            face_txt, css = tr("app_face_none"), no_css
        self.lbl_app_face = QLabel(face_txt)
        self.lbl_app_face.setStyleSheet(css)
        self.lbl_app_face.setWordWrap(True)
        form.addRow(tr("app_face"), self.lbl_app_face)

        if look.has_tattoos:
            parts = ", ".join(f"{tr('app_part_' + part)} ({name}, {src})" for part, name, src in look.tattoos)
            tat_txt, css = f"{tr('app_yes')}: {parts}", ok_css
        elif look.has_face:
            tat_txt, css = tr("app_tattoos_none"), ""
        else:
            tat_txt, css = tr("app_tattoos_noface"), ""
        self.lbl_app_tattoos = QLabel(tat_txt)
        self.lbl_app_tattoos.setStyleSheet(css)
        self.lbl_app_tattoos.setWordWrap(True)
        form.addRow(tr("app_tattoos"), self.lbl_app_tattoos)

        lbl_rec = QLabel(tr("app_yes") if look.has_appearance_record else tr("app_no"))
        form.addRow(tr("app_record"), lbl_rec)

        if look.face_files:
            lbl_files = QLabel("\n".join(look.face_files))
            lbl_files.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lbl_files.setStyleSheet("font-family: Consolas, monospace; font-size: 11px;")
            form.addRow(tr("app_files"), lbl_files)
        outer.addLayout(form)

        # Texture thumbnails (face + tattoos), decoded on demand
        thumbs = QHBoxLayout()
        names = []
        if look.has_face:
            names.append(("face_bsm_alp.ftex", tr("app_preview_face")))
        names += [(name, f"{tr('app_tattoos')}: {tr('app_part_' + part)}") for part, name, _ in look.tattoos]
        for name, caption in names:
            img = idx.read_texture(self.player.id, name)
            if img is None:
                continue
            img.thumbnail((220, 220))
            box = QVBoxLayout()
            pic = QLabel()
            pic.setPixmap(pil_to_qpixmap(img))
            pic.setAlignment(Qt.AlignCenter)
            cap = QLabel(caption)
            cap.setAlignment(Qt.AlignCenter)
            box.addWidget(pic)
            box.addWidget(cap)
            thumbs.addLayout(box)
        thumbs.addStretch()
        outer.addLayout(thumbs)

        hint = QLabel(tr("app_help"))
        hint.setWordWrap(True)
        hint.setStyleSheet(
            "background-color: #e8f1fb; border: 1px solid #b6d4fe; border-radius: 4px; padding: 6px 8px; color: #084298;"
        )
        outer.addWidget(hint)
        outer.addStretch()
        scroll.setWidget(w)
        return scroll

    def _on_stat_change(self, sp: QSpinBox, val: int) -> None:
        sp.setStyleSheet(f"color: {_stat_color(val)}; font-weight: 700;")
        self._refresh_ovr_preview()

    def _refresh_ovr_preview(self) -> None:
        # Compute estimated OVR without mutating self.player yet
        tmp_pos = self.cmb_pos.currentData() or 0
        from ..core.pesdb import _OVERALL_CF, _OVERALL_GROUPS
        import math
        idxs = _OVERALL_GROUPS.get(tmp_pos, _OVERALL_CF)
        ovr = int(math.floor(sum(self.abil_spins[i].value() for i in idxs) / float(len(idxs)) + 0.5))
        self.lbl_ovr_badge.setText(f"{tr('lbl_overall')}: {ovr}")

    def _apply(self) -> None:
        p = self.player
        new_name = self.ed_name.text().strip()
        if new_name:
            p.name = new_name
        p.shirt_name = self.ed_shirt.text().strip().upper()
        p.reg_pos = int(self.cmb_pos.currentData() or 0)
        p.nation = int(self.cmb_nation.currentData() or 0)
        p.age = self.sp_age.value()
        p.height = self.sp_height.value()
        p.weight = self.sp_weight.value()
        p.foot = int(self.cmb_foot.currentData() or 0)
        p.weak_use = self.sp_weak_use.value() - 1
        p.weak_acc = self.sp_weak_acc.value() - 1
        p.form = self.sp_form.value() - 1
        p.injury = self.sp_injury.value() - 1
        p.style = int(self.cmb_style.currentData() or 0)
        p.abil = [sp.value() for sp in self.abil_spins]
        p.pos_rating = [int(c.currentData() or 0) for c in self.pos_combos]
        p.skill = [cb.isChecked() for cb in self.skill_checks]
        self.session.mark_player_modified(p.id)
        self.accept()

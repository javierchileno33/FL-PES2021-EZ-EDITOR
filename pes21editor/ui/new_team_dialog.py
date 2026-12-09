"""Create new team dialog — modeled on PES-13-EDITOR's `NewTeamDialog.java`."""

import io
import os

from PIL import Image
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from ..core import team_io
from ..core.session import EditorSession
from ..i18n import get_language


class NewTeamDialog(QDialog):
    def __init__(self, session: EditorSession, parent=None):
        super().__init__(parent)
        self.session = session
        self.created_tid: int | None = None
        self.setWindowTitle("Create new team")
        self.setMinimumWidth(420)

        lay = QVBoxLayout(self)
        lay.setSpacing(6)

        lay.addWidget(QLabel("Name:"))
        self.ed_name = QLineEdit()
        lay.addWidget(self.ed_name)

        lay.addWidget(QLabel("Short name (3 letters):"))
        self.ed_short = QLineEdit()
        self.ed_short.setMaxLength(3)
        lay.addWidget(self.ed_short)

        lay.addWidget(QLabel("Copy squad, tactics and emblem from:"))
        self.cmb_from = QComboBox()
        for tid, t in sorted(session.db.teams.items(), key=lambda kv: kv[1].name.lower()):
            self.cmb_from.addItem(f"{t.name} ({tid})", tid)
        lay.addWidget(self.cmb_from)

        lay.addWidget(QLabel("League in CompetitionEntry.bin:"))
        self.cmb_league = QComboBox()
        lang = get_language()
        leagues = [
            c for c in session.db.competitions.values()
            if c.is_league or c.is_national_group
        ]
        leagues.sort(key=lambda c: (0 if c.is_league else 1, c.display_name(lang).lower()))
        for c in leagues:
            self.cmb_league.addItem(f"{c.display_name(lang)} (ID {c.id})", c.id)
        lay.addWidget(self.cmb_league)

        note = QLabel(
            "<i>The squad shares the players of the copied team: "
            "change them afterwards in the Transfers tab.<br>"
            "Press File > Save afterwards to write livecpk tables.</i>"
        )
        note.setWordWrap(True)
        lay.addWidget(note)

        btns = QHBoxLayout()
        btns.addStretch()
        b_ok = QPushButton("Create")
        b_ok.setObjectName("Primary")
        b_ok.clicked.connect(self._create)
        b_cancel = QPushButton("Cancel")
        b_cancel.clicked.connect(self.reject)
        btns.addWidget(b_ok)
        btns.addWidget(b_cancel)
        lay.addLayout(btns)

    def _create(self) -> None:
        nm = self.ed_name.text().strip()
        sh = self.ed_short.text().strip().upper()[:3]
        if not nm or not sh:
            QMessageBox.warning(self, "Create new team", "Write the name and the 3-letter short name.")
            return
        src_tid = self.cmb_from.currentData()
        comp_id = self.cmb_league.currentData()
        if src_tid is None:
            return
        try:
            new_team = self.session.db.create_new_team(int(src_tid), nm, sh, int(comp_id) if comp_id is not None else None)
            self.created_tid = new_team.id
            # Copy source emblem & kit realUni descriptors into livecpk if available
            emblem_raw = self.session.game_files.read_crest(int(src_tid))
            out_root = self.session.profile.output_livecpk_dir()
            if out_root:
                team_io.clone_team_kits(self.session.game_files, out_root, int(src_tid), new_team.id)
                if emblem_raw:
                    img = Image.open(io.BytesIO(emblem_raw))
                    flag_dir = os.path.join(out_root, "common", "render", "symbol", "flag")
                    os.makedirs(flag_dir, exist_ok=True)
                    for suffix, sz in (("_r_ll.png", 512), ("_r_l.png", 256), ("_r.png", 128)):
                        team_io.fit_emblem_png(img, sz).save(
                            os.path.join(flag_dir, f"e_{new_team.id:06d}{suffix}"), "PNG"
                        )
                if out_root not in self.session.game_files.roots:
                    self.session.game_files.roots.insert(0, out_root)
            QMessageBox.information(
                self,
                "Create new team",
                f"{new_team.name} (ID {new_team.id}) was created.\n\n"
                "Now press File > Save to write the updated pesdb tables to Sider livecpk.",
            )
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self, "Create new team", str(exc))

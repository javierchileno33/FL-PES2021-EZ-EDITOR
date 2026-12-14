"""Tools > Match rules > Substitutions per team: installs/removes the ezsubs.lua Sider module."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from ..core import subsrule


class SubsRuleDialog(QDialog):
    def __init__(self, sider_dir: str, backup_root: str, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Substitutions per team")
        self.sider_dir = sider_dir
        self.backup_root = backup_root
        cur = subsrule.status(sider_dir)

        lay = QVBoxLayout(self)
        info = QLabel(
            "How many changes each team may make in a match. Without this the game uses its own number (usually 3);\n"
            "this installs a small Sider module (ezsubs.lua) that raises it in every match\n"
            "(Liga Master, cups, leagues and, if ticked, Kick Off). It never lowers a higher number.\n\n"
            f"Status: {'installed, ' + str(cur[0]) + ' substitutions' if cur else 'not installed (game default)'}"
        )
        lay.addWidget(info)

        row = QHBoxLayout()
        row.addWidget(QLabel("Substitutions per team:"))
        self.spin = QSpinBox()
        self.spin.setRange(1, subsrule.MAX_SUBS)
        self.spin.setValue(cur[0] if cur else subsrule.DEFAULT_SUBS)
        row.addWidget(self.spin)
        row.addStretch(1)
        lay.addLayout(row)

        self.chk_exh = QCheckBox("Also in exhibition matches (Kick Off)")
        self.chk_exh.setChecked(cur[1] if cur else True)
        lay.addWidget(self.chk_exh)

        btns = QHBoxLayout()
        b_apply = QPushButton("Install / Update")
        b_apply.clicked.connect(self._apply)
        b_remove = QPushButton("Remove (back to game default)")
        b_remove.setEnabled(cur is not None)
        b_remove.clicked.connect(self._remove)
        b_close = QPushButton("Close")
        b_close.clicked.connect(self.reject)
        for b in (b_apply, b_remove, b_close):
            btns.addWidget(b)
        lay.addLayout(btns)

    def _apply(self) -> None:
        try:
            path = subsrule.install(self.sider_dir, self.spin.value(), self.chk_exh.isChecked(), self.backup_root)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Substitutions", str(exc))
            return
        QMessageBox.information(
            self, "Substitutions",
            f"{self.spin.value()} substitutions per team installed:\n{path}\n\n"
            "sider.ini was backed up first. Restart the game via Sider to apply.",
        )
        self.accept()

    def _remove(self) -> None:
        try:
            subsrule.uninstall(self.sider_dir, self.backup_root)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Substitutions", str(exc))
            return
        QMessageBox.information(self, "Substitutions", "Removed from sider.ini. Restart the game via Sider.")
        self.accept()

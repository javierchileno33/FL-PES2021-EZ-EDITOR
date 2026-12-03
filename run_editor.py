"""Main entry point for PES 2021 Editor AIo."""

import sys

from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from pes21editor.config import AppConfig
from pes21editor.core.session import EditorSession
from pes21editor.i18n import set_language, tr
from pes21editor.ui.main_window import MainWindow
from pes21editor.ui.selector import GameSelectorDialog
from pes21editor.ui.theme import DARK_QSS


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_QSS)

    config = AppConfig.load()
    set_language(config.language)

    while True:
        selector = GameSelectorDialog(config)
        if selector.exec() != QDialog.DialogCode.Accepted or not selector.selected_game_id:
            return 0

        profile = config.get_profile(selector.selected_game_id)
        try:
            session = EditorSession(profile)
        except Exception as exc:
            QMessageBox.critical(None, tr("msg_error"), str(exc))
            continue

        switched = False
        win = MainWindow(config, session)

        def _on_switch():
            nonlocal switched
            switched = True
            win.close()

        win.switch_game_requested.connect(_on_switch)
        win.show()
        app.exec()
        if not switched:
            return 0


if __name__ == "__main__":
    raise SystemExit(main())

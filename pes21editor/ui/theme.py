"""Classic light desktop theme matching PES Editor 2013 AIo (Windows / Swing look & feel)."""

import io

from PIL import Image
from PySide6.QtGui import QPixmap

CLASSIC_LIGHT_QSS = """
QWidget {
    background-color: #f0f0f0;
    color: #111111;
    font-family: "Segoe UI", "Tahoma", sans-serif;
    font-size: 12px;
}

QMainWindow, QDialog {
    background-color: #f0f0f0;
}

QMenuBar {
    background-color: #f5f5f5;
    border-bottom: 1px solid #d0d0d0;
    padding: 1px 4px;
}
QMenuBar::item {
    padding: 4px 9px;
    background: transparent;
}
QMenuBar::item:selected {
    background-color: #cce4f7;
    border: 1px solid #0078d7;
}
QMenu {
    background-color: #ffffff;
    border: 1px solid #b8b8b8;
    padding: 3px;
}
QMenu::item {
    padding: 5px 24px 5px 12px;
}
QMenu::item:selected {
    background-color: #0078d7;
    color: #ffffff;
}

QTabWidget::pane {
    border: 1px solid #bdbdbd;
    background-color: #f0f0f0;
    top: -1px;
}
QTabBar::tab {
    background-color: #e4e4e4;
    color: #222222;
    padding: 6px 16px;
    margin-right: 2px;
    border: 1px solid #bdbdbd;
    border-bottom: none;
    border-top-left-radius: 3px;
    border-top-right-radius: 3px;
}
QTabBar::tab:selected {
    background-color: #f0f0f0;
    color: #000000;
    font-weight: 600;
    padding-bottom: 7px;
}
QTabBar::tab:hover:!selected {
    background-color: #ececec;
}

QGroupBox {
    border: 1px solid #c4c4c4;
    border-radius: 3px;
    margin-top: 9px;
    padding-top: 8px;
    font-weight: 600;
    color: #1f2937;
    background-color: #f4f4f4;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 8px;
    padding: 0 4px;
    background-color: #f0f0f0;
}

QLineEdit, QSpinBox, QComboBox {
    background-color: #ffffff;
    border: 1px solid #ababab;
    border-radius: 2px;
    padding: 3px 6px;
    color: #111111;
    selection-background-color: #0078d7;
    selection-color: #ffffff;
}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border: 1px solid #0078d7;
}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {
    background-color: #e8e8e8;
    color: #666666;
}

QPushButton {
    background-color: #e6e6e6;
    border: 1px solid #adadad;
    border-radius: 2px;
    padding: 4px 10px;
    color: #111111;
}
QPushButton:hover {
    background-color: #e5f1fb;
    border-color: #0078d7;
}
QPushButton:pressed {
    background-color: #cce4f7;
    border-color: #005499;
}
QPushButton:checked {
    background-color: #0078d7;
    border-color: #005a9e;
    color: #ffffff;
    font-weight: 600;
}
QPushButton:disabled {
    background-color: #ebebeb;
    color: #888888;
    border-color: #cccccc;
}
QPushButton#Primary {
    background-color: #0078d7;
    border-color: #005a9e;
    color: #ffffff;
    font-weight: 600;
}
QPushButton#Primary:hover {
    background-color: #106ebe;
}

QListWidget, QTreeWidget, QTableWidget {
    background-color: #ffffff;
    alternate-background-color: #f8f9fb;
    border: 1px solid #b5b5b5;
    gridline-color: #e2e2e2;
    color: #111111;
    outline: 0;
}
QListWidget::item, QTreeWidget::item {
    padding: 2px 4px;
}
QListWidget::item:selected, QTreeWidget::item:selected, QTableWidget::item:selected {
    background-color: #0078d7;
    color: #ffffff;
}

QHeaderView::section {
    background-color: #e9e9e9;
    color: #222222;
    padding: 4px 6px;
    border: none;
    border-right: 1px solid #cccccc;
    border-bottom: 1px solid #bdbdbd;
    font-weight: 600;
}

QSplitter::handle {
    background-color: #d6d6d6;
    width: 4px;
    height: 4px;
}

QStatusBar {
    background-color: #e8e8e8;
    border-top: 1px solid #c6c6c6;
    color: #222222;
    padding: 2px 6px;
}

QToolTip {
    background-color: #ffffe1;
    color: #111111;
    border: 1px solid #767676;
    padding: 4px 6px;
}
"""

# Keep backwards-compatible alias so any external reference still works
DARK_QSS = CLASSIC_LIGHT_QSS


def pil_to_qpixmap(img: Image.Image) -> QPixmap:
    buf = io.BytesIO()
    img.convert("RGBA").save(buf, format="PNG")
    pm = QPixmap()
    pm.loadFromData(buf.getvalue(), "PNG")
    return pm

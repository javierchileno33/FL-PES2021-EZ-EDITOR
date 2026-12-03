"""Modern dark theme stylesheet for PES 2021 Editor AIo."""

DARK_QSS = """
QWidget {
    background-color: #141920;
    color: #e6edf3;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}

QMainWindow, QDialog {
    background-color: #141920;
}

QMenuBar {
    background-color: #1b222c;
    border-bottom: 1px solid #2b3441;
    padding: 2px 6px;
}
QMenuBar::item {
    padding: 5px 10px;
    background: transparent;
    border-radius: 4px;
}
QMenuBar::item:selected {
    background-color: #293444;
}
QMenu {
    background-color: #1b222c;
    border: 1px solid #303a48;
    padding: 4px;
}
QMenu::item {
    padding: 6px 24px 6px 12px;
    border-radius: 4px;
}
QMenu::item:selected {
    background-color: #2b6cb0;
}

QTabWidget::pane {
    border: 1px solid #2b3441;
    background-color: #141920;
    border-radius: 6px;
}
QTabBar::tab {
    background-color: #1b222c;
    color: #9aa7b8;
    padding: 8px 18px;
    margin-right: 4px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    border: 1px solid #2b3441;
    border-bottom: none;
    font-weight: 600;
}
QTabBar::tab:selected {
    background-color: #222b37;
    color: #ffffff;
    border-color: #3b82f6;
}
QTabBar::tab:hover:!selected {
    background-color: #222a35;
    color: #d0d9e4;
}

QFrame#Card {
    background-color: #1b222c;
    border: 1px solid #2b3441;
    border-radius: 10px;
}

QLineEdit, QSpinBox, QComboBox {
    background-color: #0f141a;
    border: 1px solid #303a48;
    border-radius: 6px;
    padding: 6px 8px;
    color: #e6edf3;
    selection-background-color: #2b6cb0;
}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border-color: #3b82f6;
}
QComboBox::drop-down {
    border: none;
    width: 22px;
}

QPushButton {
    background-color: #242e3b;
    border: 1px solid #354254;
    border-radius: 6px;
    padding: 7px 14px;
    color: #e6edf3;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #2e3b4c;
    border-color: #4a5b73;
}
QPushButton:pressed {
    background-color: #1c242f;
}
QPushButton:disabled {
    background-color: #1a2028;
    color: #637080;
    border-color: #262e38;
}
QPushButton#Primary {
    background-color: #238636;
    border-color: #2ea043;
    color: #ffffff;
}
QPushButton#Primary:hover {
    background-color: #2ea043;
}
QPushButton#Accent {
    background-color: #1f6feb;
    border-color: #388bfd;
    color: #ffffff;
}
QPushButton#Accent:hover {
    background-color: #388bfd;
}
QPushButton#Danger {
    background-color: #8b2635;
    border-color: #b5384a;
    color: #ffffff;
}
QPushButton#Danger:hover {
    background-color: #a82f40;
}

QTreeWidget, QTableWidget, QListWidget {
    background-color: #0f141a;
    border: 1px solid #2b3441;
    border-radius: 6px;
    alternate-background-color: #141a22;
    gridline-color: #232c37;
    outline: 0;
}
QTreeWidget::item, QListWidget::item {
    padding: 4px 6px;
}
QTreeWidget::item:selected, QTableWidget::item:selected, QListWidget::item:selected {
    background-color: #1f4e8c;
    color: #ffffff;
}
QHeaderView::section {
    background-color: #1b222c;
    color: #b4c0cf;
    padding: 6px 8px;
    border: none;
    border-right: 1px solid #2b3441;
    border-bottom: 1px solid #2b3441;
    font-weight: 600;
}

QStatusBar {
    background-color: #1b222c;
    border-top: 1px solid #2b3441;
    color: #9aa7b8;
}

QGroupBox {
    border: 1px solid #2b3441;
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 10px;
    font-weight: 600;
    color: #9ec5fe;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}

QScrollBar:vertical {
    background: #141920;
    width: 10px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #303a48;
    min-height: 24px;
    border-radius: 5px;
}
QScrollBar::handle:vertical:hover {
    background: #465468;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
"""


def pil_to_qpixmap(img, max_size: tuple[int, int] | None = None):
    """Convert a PIL RGBA Image to a PySide6 QPixmap safely."""
    from PySide6.QtGui import QImage, QPixmap

    rgba = img.convert("RGBA")
    if max_size is not None:
        rgba = rgba.copy()
        rgba.thumbnail(max_size)
    data = rgba.tobytes("raw", "RGBA")
    qimg = QImage(data, rgba.width, rgba.height, rgba.width * 4, QImage.Format.Format_RGBA8888)
    return QPixmap.fromImage(qimg.copy())

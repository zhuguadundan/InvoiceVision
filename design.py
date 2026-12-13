"""Small vector assets rendered by Qt at the display's pixel density."""
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon, QPainter, QPixmap
from PyQt5.QtSvg import QSvgRenderer

LOGO = """
<rect width="24" height="24" rx="6" fill="#087e70"/>
<path d="M5 10V6H9 M15 6H19V10 M5 14V18H9 M15 18H19V14" stroke="white" stroke-width="1.8"/>
<path d="M9 10H15 M9 14H13" stroke="#97f6d0" stroke-width="1.8"/>
"""

PAPER = """
<ellipse cx="114" cy="119" rx="84" ry="7" fill="#e6f1f2"/>
<g stroke="#c4d8dc" fill="#f5fafc" stroke-width="1.5" transform="rotate(-14 90 83)">
  <rect x="44" y="31" width="77" height="80" rx="7"/>
  <path d="M55 46H91 M55 56H103 M55 66H87 M55 76H102 M55 86H96"/>
</g>
<g transform="rotate(12 159 91)">
  <rect x="113" y="39" width="72" height="76" rx="7" fill="#effaf8" stroke="#99d4ca" stroke-width="1.5"/>
  <rect x="121" y="49" width="55" height="12" rx="2" fill="#a1dfd4"/>
  <path d="M122 74H176 M122 85H176 M122 96H176 M161 63V101" stroke="#99d4ca"/>
</g>
<rect x="79" y="13" width="78" height="101" rx="8" fill="#c9e6e3"/>
<rect x="75" y="10" width="78" height="101" rx="8" fill="#fff" stroke="#6eb6ac" stroke-width="1.6"/>
<path d="M88 27H113" stroke="#087e70" stroke-width="6"/>
<path d="M88 40H138 M88 51H124 M88 74H99 M88 86H99 M88 98H99" stroke="#c6dadf" stroke-width="3"/>
<path d="M117 74H138 M117 86H138 M117 98H138" stroke="#72b9ae" stroke-width="3"/>
<rect x="59" y="55" width="111" height="15" rx="7" fill="#65f2cd" fill-opacity=".33"/>
<path d="M58 62H170" stroke="#09ad8c" stroke-width="2"/>
<circle cx="159" cy="99" r="18" fill="#087e70" stroke="white" stroke-width="3"/>
<path d="M152 99L157 104L166 94" stroke="white" stroke-width="3"/>
<path d="M30 27V39 M24 33H36 M196 72V80 M192 76H200" stroke="#77cabb" stroke-width="2.5"/>
<circle cx="192" cy="24" r="3" fill="#ffc078"/><circle cx="22" cy="96" r="2.5" fill="#b0cdd7"/>
"""

PATHS = {
    "file": "M14 3H5V21H19V8L14 3V8H19 M9 13H15 M12 10V16",
    "folder": "M2 7V5H10L12 7H22V19H2V7Z M2 10H22",
    "export": "M12 3V15 M7 10L12 15L17 10 M3 15V20H21V15",
    "clear": "M4 6H20 M9 6V3H15V6 M6 6L7 21H17L18 6 M10 10V17 M14 10V17",
    "shield": "M12 2L20 5V11Q20 18 12 22Q4 18 4 11V5Z M8 11L11 14L16 9",
    "ok": "M4 12L10 18L20 6",
    "warning": "M12 4L22 21H2Z M12 10V14 M12 17V17.5",
    "failed": "M5 5L19 19 M19 5L5 19",
    "page": "M14 3H5V21H19V8L14 3V8H19 M9 12H15 M9 16H14",
}


def vector(body, width, height, view="0 0 24 24"):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}" fill="none" stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    pixmap = QPixmap(width * 2, height * 2)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(2)
    return pixmap


def icon(name, color="#435669"):
    return QIcon(vector(f'<path d="{PATHS[name]}" stroke="{color}" stroke-width="1.9"/>', 18, 18))


STYLE = """
QWidget { color: #213344; font: 14px 'Microsoft YaHei UI', 'Segoe UI'; }
QMainWindow { background: #f3f6f9; }
#header { background: #ffffff; border-bottom: 1px solid #dee6ec; }
#brand { font: bold 21px 'Segoe UI'; color: #132f40; }
#muted { color: #627687; font-size: 13px; }
#safe { color: #087467; font-size: 13px; }
#heading { font-size: 19px; font-weight: bold; color: #142e40; }
#intro { font-size: 24px; font-weight: bold; color: #163247; }
#drop { border: 2px dashed #c3d8da; border-radius: 18px; background: #ffffff; }
#drop[hover="true"] { border-color: #0a9684; background: #f1fcf9; }
#panel, QTabWidget::pane { background: white; border: 1px solid #dfe7ed; border-radius: 12px; }
QPushButton { background: white; border: 1px solid #d2dfe6; border-radius: 7px;
    padding: 8px 15px; min-height: 20px; }
QPushButton:hover { background: #f7fbfb; border-color: #60ac9f; }
#modes { background: #f0f4f7; border-radius: 8px; }
#modes::tab { padding: 7px 14px; margin: 3px; font-size: 13px; border: none; border-radius: 6px; }
#modes::tab:selected { background: white; color: #08776c; border: 1px solid #d5e4e5; padding: 6px 13px; }
#primary { background: #07786b; color: white; border-color: #07786b; }
#primary:hover { background: #006457; }
#primary:pressed { background: #004e46; }
QPushButton:disabled, #primary:disabled { background: #e8eef3; color: #8294a3; border-color: #dee6ed; }
#drop QPushButton { padding: 12px 24px; font-size: 15px; }
QTableWidget, QPlainTextEdit { background: white; border: none; gridline-color: #e6edf1;
    selection-background-color: #dff4f0; selection-color: #075b50; }
QPlainTextEdit { padding: 10px; }
QTableWidget::item { padding: 0px 9px; border-bottom: 1px solid #edf1f4; }
QTableWidget::item:hover { background: #f4faf9; }
QTableWidget::item:selected { background: #e0f5ef; }
QHeaderView::section { background: #f6f8fb; border: none; padding: 10px 6px;
    color: #637586; font-size: 13px; }
QTabBar::tab { padding: 12px 18px; margin: 0 3px; color: #617386;
    border-bottom: 3px solid transparent; }
QTabBar::tab:selected { color: #08776c; font-weight: bold; border-bottom: 3px solid #08776c; }
QTabWidget::pane { border: none; }
QScrollBar:vertical { width: 9px; background: transparent; }
QScrollBar::handle:vertical { border-radius: 4px; min-height: 24px; background: #ced9e1; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QToolTip { color: #193447; background: white; border: 1px solid #ccd9df; padding: 6px; }
"""

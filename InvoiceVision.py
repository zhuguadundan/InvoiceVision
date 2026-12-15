"""Windows desktop entry point for offline invoice and table recognition."""
import sys
from decimal import Decimal
from pathlib import Path

# On Windows, ONNX Runtime must load before PyQt5 to avoid a native crash.
import onnxruntime  # noqa: F401
import PyQt5
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QColor, QIcon
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTabBar,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from design import LOGO, PAPER, STYLE, icon, vector
from export import export_excel
from MainAction import SUFFIXES, recognize

# Qt's compiled-in plugin path loses non-ASCII characters on some Windows builds.
QApplication.addLibraryPath(str(Path(PyQt5.__file__).parent / "Qt5/plugins"))


class Batch(QThread):
    ready = pyqtSignal(object)
    progress = pyqtSignal(str)

    def __init__(self, paths, mode):
        super().__init__()
        self.paths = paths
        self.mode = mode
        self.duplicates = 0
        self.archive_keys = set()

    def run(self):
        for i, path in enumerate(self.paths, 1):
            if self.isInterruptionRequested():
                return
            self.progress.emit(f"正在识别 {i} / {len(self.paths)}    {path.name}")
            for result in recognize(path, detailed=self.mode != 0, force=self.mode == 2):
                key = result.invoice_key if path.suffix.lower() == ".zip" else None
                if key in self.archive_keys:
                    self.duplicates += 1
                else:
                    if key:
                        self.archive_keys.add(key)
                    self.ready.emit(result)
                if self.isInterruptionRequested():
                    return


def table(headers):
    view = QTableWidget(0, len(headers))
    view.setHorizontalHeaderLabels(headers)
    view.setEditTriggers(QAbstractItemView.NoEditTriggers)
    view.setSelectionBehavior(QAbstractItemView.SelectRows)
    view.setSelectionMode(QAbstractItemView.SingleSelection)
    view.verticalHeader().hide()
    view.verticalHeader().setDefaultSectionSize(40)
    view.horizontalHeader().setStretchLastSection(True)
    view.setFocusPolicy(Qt.NoFocus)
    view.setWordWrap(False)
    view.setShowGrid(False)
    return view


def add_row(view, values):
    row = view.rowCount()
    view.insertRow(row)
    for i, value in enumerate(values):
        item = QTableWidgetItem(str(value))
        item.setToolTip(str(value))
        view.setItem(row, i, item)


def label(text, style):
    widget = QLabel(text)
    widget.setObjectName(style)
    widget.setTextFormat(Qt.PlainText)
    return widget


def panel(layout, name="panel"):
    widget = QWidget()
    widget.setObjectName(name)
    widget.setLayout(layout)
    return widget


def button(text, symbol, action, primary=False):
    control = QPushButton(icon(symbol, "white" if primary else "#536779"), "  " + text, clicked=action)
    control.setCursor(Qt.PointingHandCursor)
    if primary:
        control.setObjectName("primary")
    return control


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("InvoiceVision · 发票与表格识别")
        self.resize(1220, 784)
        self.setWindowIcon(QIcon(vector(LOGO, 64, 64)))
        self.setAcceptDrops(True)
        self.results = []
        self.worker = None
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(panel(layout, "workspace"))

        header = QHBoxLayout()
        header.setContentsMargins(28, 16, 28, 16)
        header.setSpacing(12)
        mark = QLabel()
        mark.setPixmap(vector(LOGO, 36, 36))
        header.addWidget(mark)
        header.addWidget(label("InvoiceVision", "brand"))
        header.addWidget(label("   /    发票与表格识别", "muted"))
        header.addStretch()
        shield = QLabel()
        shield.setPixmap(icon("shield", "#08776c").pixmap(18, 18))
        header.addWidget(shield)
        header.addWidget(label("本地离线", "safe"))
        header.addWidget(label("PP-OCRv6      ", "muted"))
        self.mode = QTabBar()
        self.mode.setObjectName("modes")
        self.mode.setDrawBase(False)
        self.mode.setCursor(Qt.PointingHandCursor)
        for title, tip in [("自动识别", "优先读取 PDF 文字，扫描件自动使用 OCR"),
                           ("精细识别", "提高扫描分辨率，适合密集小字"),
                           ("强制 OCR", "忽略 PDF 文字层，适合文字乱码或残缺的页面")]:
            self.mode.setTabToolTip(self.mode.addTab(title), tip)
        header.addWidget(self.mode)
        layout.addWidget(panel(header, "header"))

        body = QVBoxLayout()
        body.setContentsMargins(28, 24, 28, 20)
        body.setSpacing(16)
        layout.addLayout(body, 1)
        welcome = QVBoxLayout()
        welcome.setSpacing(14)
        welcome.addStretch()
        art = QLabel()
        art.setPixmap(vector(PAPER, 242, 143, "0 0 228 135"))
        welcome.addWidget(art, 0, Qt.AlignCenter)
        welcome.addWidget(label("拖入发票或表格，开始识别", "intro"), 0, Qt.AlignCenter)
        welcome.addWidget(label("支持 PDF、发票 ZIP、PNG、JPG、BMP、TIFF 和 WebP", "muted"), 0, Qt.AlignCenter)
        welcome.addSpacing(10)
        actions = QHBoxLayout()
        actions.setSpacing(14)
        actions.addStretch()
        actions.addWidget(button("选择文件", "file", self.choose_files, True))
        actions.addWidget(button("选择文件夹", "folder", self.choose_folder))
        actions.addStretch()
        welcome.addLayout(actions)
        welcome.addStretch()
        self.drop = panel(welcome, "drop")
        body.addWidget(self.drop, 1)

        bar = QHBoxLayout()
        bar.setSpacing(10)
        bar.addWidget(label("识别结果", "heading"))
        self.count = label("", "muted")
        bar.addWidget(self.count)
        bar.addStretch()
        self.files = button("添加文件", "file", self.choose_files)
        self.folder = button("添加文件夹", "folder", self.choose_folder)
        self.folder.setToolTip("包含所有子目录")
        self.cancel = QPushButton("停止", clicked=self.stop)
        self.clear = button("清空", "clear", self.reset)
        self.export = button("导出 Excel", "export", self.save, True)
        for item in [self.files, self.folder, self.cancel, self.clear, self.export]:
            bar.addWidget(item)
        bar.setContentsMargins(0, 0, 0, 0)
        self.toolbar = panel(bar, "toolbar")
        body.addWidget(self.toolbar)

        self.split = QSplitter()
        self.split.setHandleWidth(16)
        self.split.setChildrenCollapsible(False)
        self.summary = table(["文件名", "页码", "类型", "含税金额", "状态"])
        self.summary.horizontalHeader().setStretchLastSection(False)
        self.summary.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.summary.horizontalHeader().setMinimumSectionSize(62)
        self.summary.verticalHeader().setDefaultSectionSize(48)
        for i, width in enumerate([62, 74, 120, 112], 1):
            self.summary.setColumnWidth(i, width)
        self.summary.currentCellChanged.connect(self.show_result)
        left = QVBoxLayout()
        left.setContentsMargins(8, 10, 8, 10)
        left.addWidget(self.summary)
        self.split.addWidget(panel(left))
        right = QVBoxLayout()
        right.setContentsMargins(14, 10, 14, 12)
        self.tabs = QTabWidget()
        self.fields = table(["字段", "识别结果"])
        self.fields.setColumnWidth(0, 155)
        self.fields.horizontalHeader().hide()
        self.fields.verticalHeader().setDefaultSectionSize(39)
        self.grid = table([])
        self.grid.verticalHeader().show()
        self.grid.horizontalHeader().setMinimumSectionSize(85)
        self.grid.setShowGrid(True)
        self.raw = QPlainTextEdit(readOnly=True)
        self.tabs.addTab(self.fields, "发票字段")
        self.tabs.addTab(self.grid, "表格")
        self.tabs.addTab(self.raw, "原文")
        right.addWidget(self.tabs)
        self.split.addWidget(panel(right))
        self.split.setSizes([660, 500])
        body.addWidget(self.split, 1)
        self.status = label("", "muted")
        self.status.setWordWrap(True)
        body.addWidget(self.status)
        self.setStyleSheet(STYLE)
        self.reset()

    def dragEnterEvent(self, event):
        if self.files.isEnabled() and any(u.isLocalFile() for u in event.mimeData().urls()):
            event.acceptProposedAction()
            self.drop.setProperty("hover", True)
            self.drop.style().polish(self.drop)

    def dragLeaveEvent(self, event):
        self.drop.setProperty("hover", False)
        self.drop.style().polish(self.drop)

    def dropEvent(self, event):
        self.dragLeaveEvent(event)
        if self.files.isEnabled():
            self.add_paths([Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()])
            event.acceptProposedAction()

    def choose_files(self):
        patterns = " ".join("*" + s for s in SUFFIXES)
        paths, _ = QFileDialog.getOpenFileNames(self, "选择 PDF、发票 ZIP 或图片", "", f"文档 ({patterns})")
        if paths:
            self.add_paths([Path(path) for path in paths])

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "选择文件夹（含子目录）")
        if folder:
            self.add_paths([Path(folder)])

    def add_paths(self, paths):
        files = {}
        for path in paths:
            candidates = sorted(path.rglob("*")) if path.is_dir() else [path]
            for item in candidates:
                if item.suffix.lower() in SUFFIXES and item.is_file():
                    files[item] = None
        if files:
            self.start(list(files))
        else:
            self.status.setText("没有找到支持的 PDF、发票 ZIP 或图片。")

    def reset(self):
        self.results.clear()
        self.summary.setRowCount(0)
        self.fields.setRowCount(0)
        self.grid.setRowCount(0)
        self.grid.setColumnCount(0)
        self.raw.clear()
        self.busy(False)
        self.status.setText("文件夹会包含子目录。识别过程在本机完成，文件不会上传。")

    def busy(self, active):
        populated = active or bool(self.results)
        self.drop.setVisible(not populated)
        self.toolbar.setVisible(populated)
        self.split.setVisible(populated)
        self.count.setText(f"{len(self.results)} 条")
        for control in [self.files, self.folder, self.mode]:
            control.setEnabled(not active)
        self.cancel.setVisible(active)
        self.cancel.setEnabled(active)
        for control in [self.clear, self.export]:
            control.setEnabled(not active and bool(self.results))

    def start(self, paths):
        self.busy(True)
        self.worker = Batch(paths, self.mode.currentIndex())
        self.worker.archive_keys.update(r.invoice_key for r in self.results
                                        if r.path.parent.suffix.lower() == ".zip" and r.invoice_key)
        self.worker.progress.connect(self.status.setText)
        self.worker.ready.connect(self.receive)
        self.worker.finished.connect(self.finished)
        self.worker.start()

    def receive(self, result):
        self.results.append(result)
        self.count.setText(f"{len(self.results)} 条")
        amount = result.fields.get("金额（价税合计）", "")
        if result.error:
            status, symbol, color = "失败", "failed", "#bb3b39"
        elif result.warnings:
            status, symbol, color = "待核对", "warning", "#aa5d00"
        else:
            status, symbol, color = "完成", "ok", "#08776c"
        add_row(self.summary, [result.path.name, result.page_label or "—", result.kind,
                               f"¥ {amount:,.2f}" if amount != "" else "—", status])
        row = len(self.results) - 1
        name = self.summary.item(row, 0)
        name.setToolTip(str(result.path))
        name.setIcon(icon("page", "#63849a"))
        for col in (1, 2, 3):
            self.summary.item(row, col).setTextAlignment(Qt.AlignCenter)
        state = self.summary.item(row, 4)
        state.setToolTip(result.status)
        state.setIcon(icon(symbol, color))
        state.setForeground(QColor(color))
        if not row:
            self.summary.setCurrentCell(0, 0)

    def show_result(self, row):
        if row < 0:
            return
        r = self.results[row]
        self.fields.setRowCount(0)
        for key, value in r.fields.items():
            if isinstance(value, Decimal):
                value = f"¥ {value:,.2f}"
            if key == "日期" and value:
                value = f"{value[:4]}-{value[4:6]}-{value[6:]}"
            add_row(self.fields, [key, "—" if value == "" else value])
        add_row(self.fields, ["识别来源", r.source])
        add_row(self.fields, ["核对提示", r.status])
        for i in range(self.fields.rowCount()):
            self.fields.item(i, 0).setForeground(QColor("#617586"))
        self.raw.setPlainText(r.error or r.text)
        self.grid.setRowCount(0)
        self.grid.setColumnCount(max((len(line) for grid in r.tables for line in grid), default=0))
        for grid in r.tables:
            if self.grid.rowCount():
                add_row(self.grid, [])
            for line in grid:
                add_row(self.grid, line)
        self.grid.resizeColumnsToContents()
        self.tabs.setCurrentIndex(0 if r.fields else 1 if r.tables else 2)

    def stop(self):
        self.worker.requestInterruption()
        self.cancel.setEnabled(False)
        self.status.setText("处理完当前页后停止…")

    def finished(self):
        self.busy(False)
        failed = sum(bool(r.error) for r in self.results)
        check = sum(bool(r.warnings) for r in self.results)
        duplicates = f"    已跳过跨包重复发票 {self.worker.duplicates} 张" if self.worker.duplicates else ""
        self.status.setText(f"共 {len(self.results)} 条记录    待核对 {check}    失败 {failed}{duplicates}")

    def save(self):
        path, _ = QFileDialog.getSaveFileName(self, "导出结果", "识别结果.xlsx", "Excel (*.xlsx)")
        if path:
            try:
                export_excel(path, self.results)
                self.status.setText(f"已导出到 {path}")
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "导出失败", str(exc))

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.worker.finished.connect(self.close)
            self.stop()
            event.ignore()


def main():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = Window()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()

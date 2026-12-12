"""Windows desktop entry point for offline invoice and table recognition."""
import sys
from pathlib import Path

# On Windows, ONNX Runtime must load before PyQt5 to avoid a native crash.
import onnxruntime  # noqa: F401
import PyQt5
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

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

    def run(self):
        for i, path in enumerate(self.paths, 1):
            if self.isInterruptionRequested():
                return
            self.progress.emit(f"正在识别 {i} / {len(self.paths)}    {path.name}")
            for result in recognize(path, detailed=self.mode != 0, force=self.mode == 2):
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
    view.setAlternatingRowColors(True)
    view.setShowGrid(False)
    return view


def add_row(view, values):
    row = view.rowCount()
    view.insertRow(row)
    for i, value in enumerate(values):
        item = QTableWidgetItem(str(value))
        item.setToolTip(str(value))
        view.setItem(row, i, item)


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("InvoiceVision · 发票与表格识别")
        self.resize(1210, 740)
        self.results = []
        self.worker = None
        pane = QWidget()
        self.setCentralWidget(pane)
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(24, 20, 24, 18)
        layout.setSpacing(16)
        header = QHBoxLayout()
        title = QLabel("InvoiceVision")
        title.setObjectName("title")
        header.addWidget(title)
        header.addWidget(QLabel("  /   发票与表格识别"))
        header.addStretch()
        badge = QLabel("●  本地离线    PP-OCRv6")
        badge.setObjectName("badge")
        header.addWidget(badge)
        layout.addLayout(header)
        bar = QHBoxLayout()
        self.files = QPushButton("选择文件", clicked=self.choose_files)
        self.files.setObjectName("primary")
        self.folder = QPushButton("选择文件夹（含子目录）", clicked=self.choose_folder)
        self.mode = QComboBox()
        self.mode.addItems(["自动识别", "精细识别", "强制 OCR"])
        self.mode.setToolTip("精细识别提高扫描分辨率。PDF 文字层错误时选强制 OCR。")
        self.cancel = QPushButton("停止", clicked=self.stop)
        self.clear = QPushButton("清空", clicked=self.reset)
        self.export = QPushButton("导出 Excel", clicked=self.save)
        self.export.setObjectName("primary")
        for item in [self.files, self.folder, self.mode, self.cancel]:
            bar.addWidget(item)
        bar.addStretch()
        bar.addWidget(self.clear)
        bar.addWidget(self.export)
        layout.addLayout(bar)
        split = QSplitter()
        self.summary = table(["文件", "页", "类型", "含税金额", "核对提示"])
        for i, width in enumerate([205, 48, 72, 105]):
            self.summary.setColumnWidth(i, width)
        self.summary.currentCellChanged.connect(self.show_result)
        self.tabs = QTabWidget()
        self.fields = table(["字段", "识别结果"])
        self.fields.setColumnWidth(0, 145)
        self.grid = table([])
        self.grid.verticalHeader().show()
        self.grid.setShowGrid(True)
        self.raw = QPlainTextEdit(readOnly=True)
        self.tabs.addTab(self.fields, "发票字段")
        self.tabs.addTab(self.grid, "表格")
        self.tabs.addTab(self.raw, "原文")
        split.addWidget(self.summary)
        split.addWidget(self.tabs)
        split.setSizes([640, 510])
        layout.addWidget(split, 1)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        layout.addWidget(self.status)
        self.reset()
        self.setStyleSheet("""
            QWidget { color: #233446; font: 14px 'Microsoft YaHei UI'; }
            QMainWindow { background: #f4f7fa; }
            #title { font: bold 26px 'Segoe UI'; color: #163744; }
            #badge { color: #08766a; font-size: 13px; }
            QPushButton, QComboBox { background: white; border: 1px solid #d3dfe5;
                border-radius: 6px; padding: 8px 16px; }
            QComboBox { padding-right: 28px; }
            QComboBox::drop-down { border: none; width: 26px; }
            #primary { background: #08776c; color: white; border-color: #08776c; }
            QPushButton:hover { border-color: #0c8975; }
            #primary:hover { background: #006258; }
            QPushButton:disabled, #primary:disabled { background: #e8eef3; color: #8294a3;
                border-color: #dee6ed; }
            QTableWidget, QPlainTextEdit { background: white; alternate-background-color: #f9fbfc;
                border: 1px solid #dde6ec; gridline-color: #e1e9ee; selection-background-color: #d5f2ec;
                selection-color: #104a45; }
            QTableWidget::item { padding: 4px; }
            QHeaderView::section, QTabBar::tab { background: #eaf0f5; border: none;
                padding: 10px 8px; color: #475e72; }
            QTabBar::tab { padding: 10px 20px; }
            QTabBar::tab:selected { background: white; color: #08776c;
                border-bottom: 2px solid #08776c; }
            QTabWidget::pane { border: none; }
            QSplitter::handle { width: 14px; }
        """)

    def choose_files(self):
        patterns = " ".join("*" + s for s in SUFFIXES)
        paths, _ = QFileDialog.getOpenFileNames(self, "选择 PDF 或图片", "", f"文档 ({patterns})")
        if paths:
            self.start([Path(path) for path in paths])

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "选择文件夹")
        if folder:
            paths = sorted(p for p in Path(folder).rglob("*") if p.suffix.lower() in SUFFIXES and p.is_file())
            if paths:
                self.start(paths)
            else:
                self.status.setText("此文件夹内没有支持的 PDF 或图片。")

    def reset(self):
        self.results.clear()
        self.summary.setRowCount(0)
        self.fields.setRowCount(0)
        self.grid.setRowCount(0)
        self.grid.setColumnCount(0)
        self.raw.clear()
        self.busy(False)
        self.status.setText("选择 PDF、图片或文件夹即可开始。连续导入的结果会追加到列表中。")

    def busy(self, active):
        for control in [self.files, self.folder, self.mode]:
            control.setEnabled(not active)
        self.cancel.setVisible(active)
        self.cancel.setEnabled(active)
        for control in [self.clear, self.export]:
            control.setEnabled(not active and bool(self.results))

    def start(self, paths):
        self.busy(True)
        self.worker = Batch(paths, self.mode.currentIndex())
        self.worker.progress.connect(self.status.setText)
        self.worker.ready.connect(self.receive)
        self.worker.finished.connect(self.finished)
        self.worker.start()

    def receive(self, result):
        self.results.append(result)
        add_row(self.summary, [result.path.name, result.page or "—", result.kind,
                               result.fields.get("金额（价税合计）", ""), result.status])
        row = len(self.results) - 1
        self.summary.item(row, 0).setToolTip(str(result.path))
        if result.warnings or result.error:
            self.summary.item(row, 4).setForeground(QColor("#b34715"))
        if not row:
            self.summary.setCurrentCell(0, 0)

    def show_result(self, row):
        if row < 0:
            return
        r = self.results[row]
        self.fields.setRowCount(0)
        for key, value in r.fields.items():
            add_row(self.fields, [key, value])
        add_row(self.fields, ["识别来源", r.source])
        add_row(self.fields, ["核对提示", r.status])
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
        self.status.setText(f"共 {len(self.results)} 条记录    待核对 {check}    失败 {failed}")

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
    window = Window()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()

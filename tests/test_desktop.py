import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from samples import generate

from InvoiceVision import QApplication, Qt, Window


class Desktop(unittest.TestCase):
    def test_drop_files_and_folder(self):
        from PyQt5.QtCore import QMimeData, QPointF, QUrl
        from PyQt5.QtGui import QDropEvent

        app = QApplication.instance() or QApplication([])
        window = Window()
        with TemporaryDirectory() as temp:
            path = Path(temp) / "发票.PDF"
            path.touch()
            (path.parent / "ignore.txt").touch()
            mime = QMimeData()
            mime.setUrls([QUrl.fromLocalFile(str(file)) for file in (path, path.parent)])
            event = QDropEvent(QPointF(), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
            with patch.object(window, "start") as start:
                window.dropEvent(event)
                start.assert_called_once_with([path])
        window.close()
        app.processEvents()

    def test_folder_batch(self):
        from PyQt5.QtCore import QEventLoop, QTimer

        app = QApplication.instance() or QApplication([])
        window = Window()
        window.setAttribute(Qt.WA_DontShowOnScreen)
        window.show()
        self.assertTrue(window.drop.isVisible())
        self.assertFalse(window.split.isVisible())
        with TemporaryDirectory() as temp:
            root = Path(temp)
            nested = root / "嵌套目录"
            nested.mkdir()
            generate(nested)
            (root / "bad.png").write_bytes(b"broken")
            with patch("InvoiceVision.QFileDialog.getExistingDirectory", return_value=temp):
                window.choose_folder()
            loop = QEventLoop()
            window.worker.finished.connect(loop.quit)
            QTimer.singleShot(60000, loop.quit)
            loop.exec_()
            self.assertFalse(window.worker.isRunning())
            self.assertEqual(len(window.results), 13)
            self.assertEqual(sum(bool(r.error) for r in window.results), 1)
            self.assertTrue(window.export.isEnabled())
            self.assertTrue(window.split.isVisible())
            self.assertEqual(window.summary.item(0, 4).text(), "失败")
            window.summary.setCurrentCell(1, 0)
            self.assertEqual(window.fields.item(1, 1).text(), "00123456")
            self.assertEqual(window.fields.item(2, 1).text(), "2026-03-05")
            self.assertEqual(window.fields.item(3, 1).text(), "¥ 1,130.00")
            out = root / "导出结果.xlsx"
            with patch("InvoiceVision.QFileDialog.getSaveFileName", return_value=(str(out), "")):
                window.save()
            self.assertTrue(out.exists())
            window.reset()
            self.assertFalse(window.export.isEnabled())
            self.assertTrue(window.drop.isVisible())
        window.close()
        app.processEvents()

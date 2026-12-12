import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from samples import generate

from InvoiceVision import QApplication, Qt, Window


class Desktop(unittest.TestCase):
    def test_folder_batch(self):
        from PyQt5.QtCore import QEventLoop, QTimer

        app = QApplication.instance() or QApplication([])
        window = Window()
        window.setAttribute(Qt.WA_DontShowOnScreen)
        window.show()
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
            window.summary.setCurrentCell(1, 0)
            self.assertEqual(window.fields.item(1, 1).text(), "00123456")
            out = root / "导出结果.xlsx"
            with patch("InvoiceVision.QFileDialog.getSaveFileName", return_value=(str(out), "")):
                window.save()
            self.assertTrue(out.exists())
            window.reset()
            self.assertFalse(window.export.isEnabled())
        window.close()
        app.processEvents()

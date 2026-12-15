"""Smoke-test imports and the bundled recognition models without a network."""
import sys
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pymupdf as pdf

from InvoiceVision import QApplication
from MainAction import scan

if __name__ == "__main__":
    for name in ("rapidocr", "onnxruntime", "PyMuPDF", "PyQt5", "openpyxl"):
        print(name, version(name))
    app = QApplication([])
    if "--ocr" in sys.argv:
        with pdf.open() as doc:
            page = doc.new_page(width=380, height=100)
            page.insert_text((20, 60), "中文发票识别测试", fontsize=30, fontname="china-s")
            pix = page.get_pixmap()
            rgb = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, 3)
            result, = scan(Path("diagnose"), 1, rgb, False)
            if "发票" not in result.text:
                raise SystemExit("PP-OCRv6 self-test failed")
            print("PP-OCRv6 OK")

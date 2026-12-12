"""Run from either checkout's root using its own Python. See README."""
import os
import sys
import time
from decimal import Decimal
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from holdout import variants
from samples import EXPECTED, generate

sys.path.insert(0, os.getcwd())

TRUTH = EXPECTED + [
    ("哈尔滨演示软件有限公司", "26011000000000671002", "20260801", "1378.00", "开发服务"),
    ("大连演示公司", "00001234", "20251006", "88.00", "交通运输"),
]


def measure(folder):
    generate(folder)
    variants(folder)
    images = [folder / f"{i}.png" for i in range(4)] + [folder / "dense.jpg", folder / "vat.jpg"]
    pdfs = [folder / "invoices.pdf", folder / "more.pdf"]
    if "--legacy" in sys.argv:
        from MainAction import ocr_pdf_offline
        from OCRInvoice import OfflineOCRInvoice
        assert OfflineOCRInvoice.global_initialize_ocr()
        engine = OfflineOCRInvoice()

        def run(paths):
            for path in paths:
                if path.suffix == ".pdf":
                    data = ocr_pdf_offline(str(path), "快速", folder)["invoice_data"]
                    for row in sorted(data):
                        yield row[1:]
                else:
                    yield engine.run_ocr(str(path))[1:]
    else:
        from MainAction import recognize
        from OCRInvoice import FIELDS

        def run(paths):
            for path in paths:
                for page in recognize(path):
                    assert not page.error, page.error
                    yield [page.fields.get(key, "") for key in FIELDS[:5]]

    list(run(images[:1]))
    for paths in (images, pdfs):
        times = []
        for _ in range(3):
            start = time.perf_counter()
            results = list(run(paths))
            times.append((time.perf_counter() - start) / len(TRUTH))
            scores = [0] * 5
            for row, expected in zip(results, TRUTH, strict=True):
                for i, (value, truth) in enumerate(zip(row, expected, strict=True)):
                    if i == 3 and value != "":
                        scores[i] += Decimal(str(value)) == Decimal(truth)
                    else:
                        scores[i] += value == truth
            print("METRIC", paths[0].suffix, times, "seconds/page", median(times),
                  "matches", scores, sum(scores), "/", len(TRUTH) * 5, flush=True)


if __name__ == "__main__":
    with TemporaryDirectory() as root:
        measure(Path(root))

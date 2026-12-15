"""Synthetic digital invoices with vertical labels, wrapped lines and discounts."""
import unittest
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
import pymupdf as pdf
from openpyxl import load_workbook
from samples import put

from export import export_excel
from InvoiceVision import Batch
from layout import Box
from MainAction import analyze_rows, recognize, scan


def tickets(*numbers):
    with pdf.open() as doc:
        p = doc.new_page(width=600, height=400 * len(numbers))
        for i, number in enumerate(numbers):
            offset = 400 * i
            p.draw_rect((10, offset + 80, 590, offset + 330))
            p.draw_line((30, offset + 80), (30, offset + 330))
            for y in (145, 265, 295):
                p.draw_line((10, y + offset), (590, y + offset))
            for x, side in [(15, "购买方信息"), (301, "销售方信息")]:
                for j, ch in enumerate(side):
                    put(p, x, 100 + j * 10 + offset, ch, 9)
            for x, y, value in [
                (180, 35, "电子发票（普通发票）"), (375, 39, "发票号码：" + number),
                (260, 53, "印章"), (375, 60, "开票日期："), (450, 57, "2026年06月09日"),
                (35, 100, "名称：个人"), (320, 100, f"名称：测试商户{i}"),
                (35, 132, "统一社会信用代码/纳税人识别号："),
                (320, 132, "统一社会信用代码/纳税人识别号："), (465, 130, "91110000MA00000001"),
                (42, 158, "项目名称"), (120, 158, "规格型号"), (190, 158, "单 位"),
                (265, 158, "数 量"), (335, 158, "单 价"), (408, 158, "金 额"),
                (453, 158, "税率/征收率"), (550, 158, "税 额"),
                (14, 175, "*办公用品*彩色"), (14, 188, "打印纸"), (120, 175, "A4"),
                (200, 175, "包"), (283, 175, "2"), (335, 175, "50.00"), (400, 175, "100.00"),
                (460, 175, "13%"), (550, 175, "13.00"), (14, 206, "*办公用品*折扣"),
                (400, 206, "-10.00"), (460, 206, "13%"), (550, 206, "-1.30"),
                (60, 255, "合 计"), (400, 255, "¥90.00"), (550, 255, "¥11.70"),
                (38, 281, "价税合计（大写）"), (400, 281, "（小写）¥101.70"),
                (34, 311, "备注：实付金额：80.00元"),
            ]:
                put(p, x, y + offset, value, 9)
        doc.subset_fonts()
        return doc.tobytes(garbage=4, deflate=True)


class DigitalInvoices(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.numbers = ("00112233445566778899", "00112233445566778900")

    def test_two_invoices_per_page(self):
        file = self.root / "合并.pdf"
        file.write_bytes(tickets(*self.numbers))
        results = list(recognize(file))
        self.assertEqual(len(results), 2)
        out = self.root / "results.xlsx"
        export_excel(out, results)
        book = load_workbook(out)
        for sheet in book:
            self.assertEqual({cell.value for cell in sheet["B"][1:]}, {"1-1", "1-2"})
        book.close()
        for i, r in enumerate(results):
            self.assertEqual(r.page, 1)
            self.assertEqual(r.fields["发票号码"], self.numbers[i])
            self.assertEqual(r.fields["开票公司"], f"测试商户{i}")
            self.assertEqual(r.fields["日期"], "20260609")
            self.assertEqual(r.fields["购买方"], "个人")
            self.assertEqual(r.fields["购买方税号"], "")
            self.assertEqual(r.fields["销售方税号"], "91110000MA00000001")
            self.assertEqual(r.fields["项目名称"], "彩色打印纸")
            self.assertEqual(r.fields["金额（价税合计）"], Decimal("101.70"))
            self.assertEqual(r.tables[0][1], ["*办公用品*彩色打印纸", "A4", "包", "2", "50.00", "100.00", "13%", "13.00"])
            self.assertEqual(r.tables[0][2][1:], ["", "", "", "", "-10.00", "13%", "-1.30"])
            self.assertNotIn(self.numbers[1-i], r.text)

    def test_zip_with_both_originals_and_merged_copy(self):
        nested = BytesIO()
        with ZipFile(nested, "w") as inner:
            for i, number in enumerate(self.numbers):
                inner.writestr(f"{i}.pdf", tickets(number))
        path = self.root / "发票.zip"
        with ZipFile(path, "w") as outer:
            outer.writestr("合并.pdf", tickets(*self.numbers))
            outer.writestr("报销单.xlsx", b"ignored")
            outer.writestr("原票.zip", nested.getvalue())
        results = list(recognize(path))
        self.assertEqual([r.fields.get("发票号码") for r in results], list(self.numbers))
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_overlapping_archives(self):
        paths = [self.root / "a.zip", self.root / "b.zip"]
        for i, path in enumerate(paths):
            with ZipFile(path, "w") as archive:
                archive.writestr("合并.pdf", tickets(*self.numbers[:i+1]))
        batch = Batch(paths, 0)
        results = []
        batch.ready.connect(results.append)
        batch.run()
        self.assertEqual(batch.duplicates, 1)
        self.assertEqual([r.fields["发票号码"] for r in results], list(self.numbers))

    def test_joined_model_and_short_discount(self):
        def box(x, text, width=40):
            return Box(x, 0, x + width, 10, text)

        titles = ["项目名称", "规格型号", "单位", "数量", "单价", "金额", "税率", "税额"]
        rows = [[box(i * 100, s) for i, s in enumerate(titles)],
                [box(0, "*文具*纸A4", 150), box(300, "1 50.00", 150), box(500, "50.00"), box(700, "6.50")],
                [box(0, "白色")],
                [box(0, "*文具*纸"), box(500, "-10.00"), box(700, "-1.30")],
                [box(0, "白色")], [box(0, "价税合计")]]
        r = analyze_rows(self.root, 1, "PP-OCRv6", rows, None)
        self.assertEqual(r.tables[0][1][:5], ["*文具*纸白色", "A4", "", "1", "50.00"])
        rows[1][0] = box(0, "*文具*纸")
        rows.pop(4)
        r = analyze_rows(self.root, 1, "PP-OCRv6", rows, None)
        self.assertIn("折扣", r.status)

    def test_joined_quantity_requires_a_unique_matching_amount(self):
        def row(values):
            return [Box(i * 100, 0, i * 100 + 40, 10, value) for i, value in enumerate(values)]

        headers = row(["项目名称", "规格型号", "单位", "数量", "单价", "金额", "税率", "税额"])
        item = row(["*文具*铅笔", "", "盒", "", "", "25.56", "13%", "3.32"])
        item[3:5] = [Box(310, 0, 440, 10, "212.7798")]
        rows = [headers, item, row(["价税合计"])]
        r = analyze_rows(self.root, 1, "PP-OCRv6", rows, None)
        self.assertEqual(r.tables[0][1][3:5], ["2", "12.7798"])
        for value, total in [("212.7798", "12.00"), ("111.00", "11.00")]:
            item[3].text, item[4].text = value, total
            r = analyze_rows(self.root, 1, "PP-OCRv6", rows, None)
            self.assertIn("数量", r.status)
            self.assertEqual(r.tables[0][1][3:5], ["", ""])

    def test_inconsistent_or_missing_quantity(self):
        def line(values):
            return [Box(i * 100, 0, i * 100 + 40, 10, s) for i, s in enumerate(values)]

        titles = line(["项目名称", "规格型号", "单位", "数量", "单价", "金额", "税率", "税额"])
        for qty, price in [("33", "50.00"), ("", "100.00"), ("1", "")]:
            item = line(["*文具*笔", "", "盒", qty, price, "100.00", "13%", "13.00"])
            r = analyze_rows(self.root, 1, "PP-OCRv6", [titles, item], None)
            self.assertIn("数量", r.status)

        item = line(["*文具*笔", "", "盒", "1", "50.00", "50.00", "13%", "6.50"])
        totals = line(["合计", "100.00", "13.00"])
        rows = [titles, item, totals, line(["价税合计（小写）¥113.00"])]
        r = analyze_rows(self.root, 1, "PP-OCRv6", rows, None)
        self.assertIn("明细金额", r.status)

    def test_split_header_retries_at_higher_resolution(self):
        def detected(unit):
            titles = ["项目名称", "规格型号", *unit, "数量", "单价", "金额", "税率", "税额"]
            item = ["*文具*笔", "A", "盒", "1", "50.00", "50.00", "13%", "6.50"]
            words = titles + item
            boxes = [[[x, y], [x+40, y], [x+40, y+8], [x, y+8]]
                     for y, cells in [(0, titles), (20, item)] for x in range(0, len(cells)*50, 50)]
            return SimpleNamespace(boxes=np.array(boxes), txts=words, scores=[1] * len(words)), False

        image = np.full((60, 500, 3), 255, np.uint8)
        with patch("MainAction.engine") as engine, patch("MainAction.read_boxes", side_effect=[
            detected(["单", "位"]), detected(["单位"])
        ]):
            result, = scan(self.root, 1, image, False)
        self.assertEqual([c.args[0] for c in engine.call_args_list], [False, True])
        self.assertIn("单位", result.text)
        self.assertEqual(result.tables[0][1][3:6], ["1", "50.00", "50.00"])

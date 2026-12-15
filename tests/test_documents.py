import socket
import unittest
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pymupdf as pdf
from holdout import variants
from openpyxl import load_workbook
from PIL import Image
from samples import EXPECTED, GRID, generate, put

from export import export_excel
from layout import Box
from MainAction import Result, recognize
from OCRInvoice import FIELDS, extract


def parse(*lines):
    return extract([[Box(0, 0, 10, 10, text) for text in line.split("|")] for line in lines], [])


class Fields(unittest.TestCase):
    def test_split_labels_and_full_width(self):
        fields, warnings = parse("发票号码：|００１２３４５６", "开票日期：|２０２４年２月２９日",
                                 "销售方名称：|示例公司", "价税合计|（小写）|¥−1，234.50")
        self.assertEqual(list(fields.values())[:4], ["示例公司", "00123456", "20240229", Decimal("-1234.50")])
        self.assertFalse(warnings)

    def test_do_not_guess(self):
        fields, warnings = parse("增值税发票", "购买方名称：采购公司", "税号：123456789012345678",
                                 "开票日期：2023年02月29日", "单价：￥980.00")
        self.assertTrue(warnings)
        self.assertTrue(all(fields[k] == "" for k in FIELDS[:4]))

    def test_bank_details_do_not_replace_names(self):
        fields, _ = parse("电子发票", "购|名称：示例医院|销|名称：示例（华东）有限公司",
                          "项目名称|规格型号", "价税合计（小写）¥100.00",
                          "备|购方开户银行：甲行；银行账号：12345",
                          "注|销方开户银行：乙行；销方银行账号：67890")
        self.assertEqual(fields["购买方"], "示例医院")
        self.assertEqual(fields["开票公司"], "示例（华东）有限公司")

    def test_bank_details_alone_are_not_names(self):
        fields, warnings = parse("电子发票", "购方银行账号：12345", "销方开户银行：乙行；银行账号：67890")
        self.assertEqual(fields["购买方"], "")
        self.assertEqual(fields["开票公司"], "")
        self.assertIn("开票公司", warnings[0])

    def test_amount_check(self):
        fields, warnings = parse("合计|20.11|0.12", "价税合计：20.22")
        self.assertEqual(fields["税额"], Decimal("0.12"))
        self.assertIn("不等于", warnings[-1])
        self.assertEqual(parse("发票", "实付：0.00")[0][FIELDS[3]], Decimal("0.00"))


class Documents(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name) / "中文 路径"
        cls.root.mkdir()
        generate(cls.root)
        variants(cls.root)

    def test_direct_pdf(self):
        with patch("MainAction.engine", side_effect=AssertionError("unexpected OCR")):
            pages = list(recognize(self.root / "invoices.pdf"))
        self.assertEqual([r.page for r in pages], [1, 2, 3, 4])
        for r, truth in zip(pages, EXPECTED):
            self.assertEqual(tuple(str(r.fields[k]) for k in FIELDS[:5]), truth)
            self.assertEqual(r.status, "完成")

    def test_invoice_layouts(self):
        dense, vat = recognize(self.root / "more.pdf")
        self.assertEqual(dense.fields["销售方税号"], "91230100MA00000002")
        self.assertEqual(dense.tables[0][2][1:5], ["", "次", "2", "800.00"])
        self.assertEqual(vat.fields["发票代码"], "012345678901")
        self.assertEqual(vat.fields["开票公司"], "大连演示公司")
        self.assertEqual(vat.fields["购买方"], "上海样例公司")
        self.assertEqual(vat.fields["销售方税号"], "91210200MA00000004")

    def test_real_ocr_offline(self):
        with patch.object(socket.socket, "connect", side_effect=AssertionError("network")):
            for i, truth in enumerate(EXPECTED):
                r, = recognize(self.root / f"{i}.png")
                self.assertFalse(r.error, r.error)
                self.assertEqual(tuple(str(r.fields[k]) for k in FIELDS[:5]), truth)

    def test_tables(self):
        for filename in ("tables.pdf", "grid1.png", "grid0.png"):
            for r in recognize(self.root / filename):
                self.assertEqual(r.kind, "表格")
                self.assertEqual(r.tables, [GRID])

    def test_shared_horizontal_band(self):
        path = self.root / "明细.pdf"
        with pdf.open() as doc:
            p = doc.new_page(width=360, height=200)
            for x in (10, 160, 250, 350):
                p.draw_line((x, 20), (x, 175))
            for y in (20, 65, 175):
                p.draw_line((10, y), (350, y))
            rows = [["项目名称", "数量", "单价"], ["纸张", "5", "6.50"], ["文具", "7", "9.20"]]
            for y, row in zip((45, 95, 135), rows):
                for x, value in zip((30, 180, 270), row):
                    put(p, x, y, value)
            doc.save(path)
        self.assertEqual(next(recognize(path)).tables, [rows])

    def test_mixed_and_forced_pdf(self):
        path = self.root / "混排.pdf"
        with pdf.open() as doc:
            with pdf.open(self.root / "invoices.pdf") as source:
                doc.insert_pdf(source, from_page=0, to_page=0)
            p = doc.new_page(width=720, height=400)
            p.insert_image(p.rect, filename=str(self.root / "1.png"))
            put(p, 10, 387, "第 2 页")
            doc.save(path)
        a, b = recognize(path)
        self.assertEqual((a.source, b.source), ("PDF 文字", "PP-OCRv6"))
        self.assertEqual(b.fields["发票号码"], EXPECTED[1][1])
        forced = next(recognize(path, detailed=True, force=True))
        self.assertEqual(forced.source, "PP-OCRv6")
        self.assertEqual(forced.fields["开票公司"], EXPECTED[0][0])

    def test_orientation(self):
        with Image.open(self.root / "0.png") as im:
            for angle in (90, 180, 270, -3):
                path = self.root / "旋转.png"
                im.rotate(angle, expand=True, fillcolor="white").save(path)
                r, = recognize(path)
                self.assertEqual(r.fields["销售方税号"], "91310100MA00000002")
                self.assertEqual(r.tables[0][1][1:], ["1", "1000.00", "130.00"])

    def test_bad_and_blank(self):
        bad = self.root / "损坏.png"
        bad.write_bytes(b"broken")
        self.assertTrue(next(recognize(bad)).error)
        blank = self.root / "空白.png"
        Image.new("RGB", (400, 200), "white").save(blank)
        self.assertIn("未识别到文字", next(recognize(blank)).warnings)
        with pdf.open() as doc:
            doc.new_page()
            doc.save(self.root / "locked.pdf", encryption=pdf.PDF_ENCRYPT_AES_256,
                     user_pw="test", owner_pw="owner")
        self.assertIn("解密", next(recognize(self.root / "locked.pdf")).error)

    def test_excel(self):
        out = self.root / "结果.xlsx"
        results = list(recognize(self.root / "invoices.pdf"))
        results.append(Result(Path("=example"), 1, text="=1+1\x01", tables=[[["=1+1", "007"]]]))
        export_excel(out, results)
        book = load_workbook(out)
        self.assertEqual(book["汇总"]["E2"].value, "00123456")
        self.assertEqual(book["汇总"]["E3"].value, EXPECTED[1][1])
        self.assertEqual(book["汇总"]["G4"].value, -56.5)
        for tab in ("表格", "原文"):
            cell = list(book[tab].rows)[-1][4 if tab == "表格" else 3]
            self.assertEqual((cell.data_type, cell.value), ("s", "=1+1"))
        book.close()

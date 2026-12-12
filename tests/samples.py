"""Deterministic, fictional documents. No downloads or customer data."""
from pathlib import Path

import pymupdf as pdf

# Seller, number, date, gross amount, first item (the five legacy fields).
EXPECTED = [
    ("上海示例科技有限公司", "00123456", "20260305", "1130.00", "软件开发"),
    ("杭州演示服务有限公司", "26330100000000123456", "20261118", "212.00", "技术咨询"),
    ("深圳测试商贸有限公司", "09876543", "20240229", "-56.50", "文件夹"),
    ("北京样例文化有限公司", "26110100000000987654", "20260809", "680.00", "设计费"),
]
GRID = [
    ["物品名称", "数量", "单位", "金额"],
    ["打印纸", "12", "包", "300.00"],
    ["笔记本", "5", "", "45.00"],
    ["订书机", "2", "台", "56.00"],
]


def put(page, x, y, text, size=13):
    font = Path("C:/Windows/Fonts/msyh.ttc")
    options = {"fontname": "yahei", "fontfile": str(font)} if font.exists() else {"fontname": "china-s"}
    page.insert_text((x, y), text, fontsize=size, **options)


def grid(page, rows, ruled=True):
    xs = [30, 270, 390, 510, 690]
    if ruled:
        for x in xs:
            page.draw_line((x, 160), (x, 160 + 38 * len(rows)))
        for i in range(len(rows) + 1):
            page.draw_line((30, 160 + i * 38), (690, 160 + i * 38))
    for i, row in enumerate(rows):
        for x, text in zip(xs, row):
            if text:
                put(page, x + 12, 185 + 38 * i, text)


def invoice(doc, i):
    page = doc.new_page(width=720, height=400)
    seller, number, date, _, item = EXPECTED[i]
    put(page, 210, 36, "电子发票（普通发票）", 20)
    put(page, 35, 70, "发票号码：" + number)
    day = f"{date[:4]}年{date[4:6]}月{date[6:]}日" if i % 2 == 0 else f"{date[:4]}-{date[4:6]}-{date[6:]}"
    put(page, 410, 70, "开票日期：" + day)
    put(page, 35, 105, "购买方名称：南京虚构公司")
    put(page, 385, 105, "销售方名称：" + seller)
    put(page, 35, 132, "统一社会信用代码：91320100MA00000001", 11)
    put(page, 385, 132, "统一社会信用代码：91310100MA00000002", 11)
    net, tax = [("1000.00", "130.00"), ("200.00", "12.00"), ("-50.00", "-6.50"), ("680.00", "0.00")][i]
    grid(page, [["项目名称", "数量", "金额", "税额"], ["*测试*" + item, "1", net, tax]], i != 3)
    put(page, 40, 270, "合计")
    put(page, 400, 270, "￥" + net)
    put(page, 525, 270, "￥" + tax)
    label = ["价税合计：￥1,130.00", "价税合计（大写）贰佰壹拾贰元整     （小写）￥212.00",
             "价税合计：￥-56.50", "实付金额：680.00"][i]
    put(page, 40, 317, label, 15)
    put(page, 40, 370, "模拟数据  仅供软件测试", 10)
    return page


def generate(folder):
    with pdf.open() as doc:
        for i in range(len(EXPECTED)):
            invoice(doc, i).get_pixmap(matrix=pdf.Matrix(2, 2)).save(folder / f"{i}.png")
        doc.subset_fonts()
        doc.save(folder / "invoices.pdf", garbage=4, deflate=True)
    with pdf.open() as doc:
        for ruled in (True, False):
            page = doc.new_page(width=720, height=400)
            put(page, 260, 80, "办公用品清单", 20)
            grid(page, GRID, ruled)
            page.get_pixmap(matrix=pdf.Matrix(2, 2)).save(folder / f"grid{int(ruled)}.png")
        doc.subset_fonts()
        doc.save(folder / "tables.pdf", garbage=4, deflate=True)

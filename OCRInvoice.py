"""Chinese invoice fields. Keep identifiers as text and use Decimal for money."""
import re
import unicodedata
from datetime import date
from decimal import Decimal

FIELDS = ("开票公司", "发票号码", "日期", "金额（价税合计）", "项目名称",
          "购买方", "发票代码", "购买方税号", "销售方税号", "不含税金额", "税额")
MONEY = r"([-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)(?![\d.,])"


def normalize(text):
    return "".join(unicodedata.normalize("NFKC", text).split()).replace("−", "-")


def first(pattern, text):
    match = re.search(pattern, text, re.IGNORECASE)
    return match[1] if match else ""


def invoice_date(text):
    match = re.search(r"(?:开票|发票)日期:?\n?(\d{4})[年./-]?(\d{1,2})[月./-]?(\d{1,2})(?!\d)", text)
    if match:
        try:
            return date(*map(int, match.groups())).strftime("%Y%m%d")
        except ValueError:
            pass
    return ""


def parties(rows):
    names, ids = {}, {}
    side = None
    label = r"购买方|购方|销售方|销方|开票单位"
    tax = r"(?:信用代码|纳税人识别号|税号):?([A-Z0-9]{15,20})(?![A-Z0-9])"
    for line in rows:
        # Digital invoices often have two parallel columns without horizontal side labels.
        codes = re.findall(tax, line, re.IGNORECASE)
        if len(codes) == 2 and not re.search(label, line):
            ids["买"], ids["卖"] = (code.upper() for code in codes)
            continue
        if not re.search(label, line) and line.count("名称:") == 2:
            _, names["买"], names["卖"] = line.split("名称:")
            continue
        for section in re.split(rf"(?={label})", line):
            role = re.match(label, section)
            if section.startswith(("购买方", "购方")):
                side = "买"
            elif section.startswith(("销售方", "销方", "开票单位")):
                side = "卖"
            if not side:
                continue
            if role or section.startswith("名称:"):
                value = re.sub(rf"^(?:{label})?(?:信息)?:?(?:名称)?:?", "", section)
                value = re.split(r"统一社会|纳税人|税号|地址|开户行", value)[0]
                if value:
                    names[side] = value
            code = first(tax, section)
            if code:
                ids[side] = code.upper()
    return names, ids


def amount(value):
    return Decimal(value.replace(",", "")).quantize(Decimal("0.01")) if value else ""


def totals(text, rows):
    gross = ""
    for label in [r"小写\)?", "价税合计", r"实付金额|实付|应付金额|总金额|总计|金额\(含税\)"]:
        gross = first(r"(?:" + label + r"):?\n?[¥￥]?" + MONEY, text)
        if gross:
            break
    net = tax = ""
    for row in rows:
        if row.replace("\t", "").startswith("合计"):
            values = re.findall(MONEY, row)
            if len(values) == 2:
                net, tax = values
                break
    return amount(gross), amount(net), amount(tax)


def project(rows, tables):
    for table in tables:
        for i, row in enumerate(table[:-1]):
            for j, cell in enumerate(row):
                if re.search("项目名称|货物或应税|商品名称|服务名称", normalize(cell)):
                    item = table[i + 1][j]
                    if item:
                        return re.sub(r"^[*＊][^*＊]+[*＊]", "", item)
    return first(r"(?:\*[^*\t\n]+\*|(?:项目|商品|服务|费用)名称:)([^\n\t]+)", "\n".join(rows))


def extract(rows, tables):
    raw = ["\t".join(normalize(b.text) for b in row) for row in rows]
    compact = [line.replace("\t", "") for line in raw]
    text = "\n".join(compact)
    if not re.search("发票|开票日期|价税合计|购买方|销售方|实付金额", text):
        return {}, []
    number = first(r"(?:发票号(?:码)?|票据号码|No\.?):?\n?(\d{6,20})(?!\d)", text)
    code = first(r"发票代码:?\n?(\d{10,12})(?!\d)", text)
    names, ids = parties(compact)
    gross, net, tax = totals(text, raw)
    fields = dict(zip(FIELDS, (
        names.get("卖", ""), number, invoice_date(text), gross, project(raw, tables),
        names.get("买", ""), code, ids.get("买", ""), ids.get("卖", ""), net, tax,
    ), strict=True))
    missing = [key for key in FIELDS[:4] if fields[key] == ""]
    warnings = ["缺少" + "、".join(missing)] if missing else []
    if "" not in (gross, net, tax) and net + tax != gross:
        warnings.append("不含税金额与税额之和不等于价税合计")
    return fields, warnings

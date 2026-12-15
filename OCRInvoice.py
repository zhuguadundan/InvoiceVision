"""Chinese invoice fields. Keep identifiers as text and use Decimal for money."""
import re
import unicodedata
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from itertools import pairwise

FIELDS = ("开票公司", "发票号码", "日期", "金额（价税合计）", "项目名称",
          "购买方", "发票代码", "购买方税号", "销售方税号", "不含税金额", "税额")
MONEY = r"([-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)(?![\d.,])"
SPLIT_HEADER = "发票明细表头未能分列"
JOINED_MODEL = "项目名称与规格型号可能连在一起"
CHECK_QUANTITY = "请核对明细数量、单价和金额"
CHECK_TOTALS = "明细金额或税额与合计不符"
RETRY_DETAIL = {SPLIT_HEADER, JOINED_MODEL, CHECK_QUANTITY, CHECK_TOTALS}


def normalize(text):
    return "".join(unicodedata.normalize("NFKC", text).split()).replace("−", "-")


def first(pattern, text):
    match = re.search(pattern, text, re.IGNORECASE)
    return match[1] if match else ""


def invoice_date(text, rows):
    pattern = r"(\d{4})[年./-]?(\d{1,2})[月./-]?(\d{1,2})(?!\d)"
    match = re.search(r"(?:开票|发票)日期:?\n?" + pattern, text)
    if not match:
        # A nearby seal can put the value on a different text line from its label.
        boxes = [b for row in rows for b in row]
        label = next((b for b in boxes if normalize(b.text).rstrip(":") == "开票日期"), None)
        if label:
            for b in boxes:
                if b.left >= label.left and abs(b.y - label.y) < label.height:
                    match = re.fullmatch(pattern + "日?", normalize(b.text))
                    if match:
                        break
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
    for boxes in rows:
        row = [b.text.strip() for b in boxes if "下载次数" not in b.text]
        line = normalize("".join(row))
        # Vertical role labels straddle both columns. Never append them to a name.
        if line.count("名称:") == 2:
            clean = "".join(x for x in row if x not in ("购", "买", "方", "信", "息", "销", "售", "购买方信息", "销售方信息"))
            parts = re.split(r"名\s*称\s*[:：]", clean)
            if len(parts) == 3 and not re.search(label, clean):
                names["买"], names["卖"] = parts[1].strip(), parts[2].strip()
                continue
        # A personal buyer often has a blank ID. Keep its column in place.
        parts = re.split(r"(?:信用代码(?:/纳税人识别号)?|纳税人识别号|税号):?", line)
        if len(parts) == 3 and not re.search(label, line):
            for key, part in zip(("买", "卖"), parts[1:]):
                ids[key] = first(r"^([A-Z0-9]{15,20})(?![A-Z0-9])", part).upper()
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
                value = re.split(r"统一社会|纳税人|税号|地址|电话|开户银行|开户行|银行[账帐][户号]", value)[0]
                if value:
                    names.setdefault(side, value)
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
        if row.replace("\t", "").startswith(("合计", "计¥")):
            values = re.findall(MONEY, row)
            if len(values) == 2:
                net, tax = values
                break
    return amount(gross), amount(net), amount(tax)


def split_quantity_price(text, total):
    """Only split joined digits when a single quantity × price matches the printed amount."""
    total = normalize(total).replace(",", "")
    if len(text) > 26 or not re.fullmatch(MONEY, total):
        return None
    matches = []
    for i in range(1, len(text.partition(".")[0])):
        qty, price = text[:i], text[i:]
        if re.fullmatch(r"[1-9]\d*", qty) and re.fullmatch(r"(?:0|[1-9]\d*)(?:\.\d+)?", price):
            product = Decimal(qty) * Decimal(price)
            if product.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) == Decimal(total):
                matches.append((qty, price))
    return matches[0] if len(matches) == 1 else None


def invoice_table(rows, warnings):
    """Locate the eight printed VAT columns independently of the surrounding form."""
    for index, row in enumerate(rows):
        headers = [normalize(b.text) for b in row]
        if (headers[:6] != ["项目名称", "规格型号", "单位", "数量", "单价", "金额"]
                or len(headers) != 8 or not headers[6].startswith("税率") or headers[7] != "税额"):
            if re.match(r"项目名称规格型号单?位?数量单价金额税率", "".join(headers)):
                warnings.append(SPLIT_HEADER)
            continue
        table = [headers]
        for i in range(index + 1, len(rows)):
            line = rows[i]
            text = "".join(normalize(b.text) for b in line)
            if text.startswith(("合计", "价税合计", "计¥", "备注", "开票人")):
                break
            cells = [""] * len(row)
            joined = ""
            for b in line:
                # OCR may join adjacent columns into one box across the header centres.
                if b.left < row[0].x and b.right >= row[1].x:
                    cells[0] = b.text.strip()
                    if " " in cells[0]:
                        cells[0], cells[1] = cells[0].split(maxsplit=1)
                        if b.right >= row[2].x and " " in cells[1]:
                            cells[1], cells[2] = cells[1].rsplit(maxsplit=1)
                    else:
                        # A discount can repeat the same item without the model number.
                        for following in rows[i + 1:]:
                            if following[-1].x < row[5].left:
                                continue
                            name = following[0].text.strip()
                            if (name.startswith("*") and cells[0].startswith(name)
                                    and any(normalize(v.text).startswith("-") for v in following[1:])):
                                cells[0], cells[1] = name, cells[0][len(name):]
                            break
                        if not cells[1]:
                            warnings.append(JOINED_MODEL)
                    continue
                if b.left < row[3].right and b.right >= row[4].x:
                    if re.fullmatch(r"-?\d+(?:\.\d+)?\s+-?\d+(?:\.\d+)?", b.text):
                        cells[3], cells[4] = b.text.split()
                        continue
                    if re.fullmatch(r"\d+(?:\.\d+)?", b.text):
                        joined = b.text
                        continue
                col = min(range(len(row)), key=lambda j: abs(row[j].x - b.x))
                cells[col] += b.text.strip()
            if joined:
                pair = split_quantity_price(joined, cells[5])
                if pair:
                    cells[3], cells[4] = pair
                else:
                    warnings.append("数量和单价无法按金额拆分，请核对原文")
            if len(table) > 1 and not any(cells[2:]) and not cells[0].startswith("*"):
                table[-1][0] += cells[0]
                table[-1][1] += cells[1]
            else:
                table.append(cells)
        for item, discount in pairwise(table[1:]):
            if (normalize(discount[5]).startswith("-") and discount[0] != item[0]
                    and item[0].startswith(discount[0])):
                warnings.append("折扣行项目名称可能不完整")
        return table if len(table) > 1 else []
    return []


def check_details(detail, fields, warnings):
    for row in detail[1:]:
        qty, price, total = [normalize(s).replace(",", "") for s in row[3:6]]
        if not qty and not price:  # Discounts and some services have no quantity or price.
            continue
        if (not all(re.fullmatch(r"[+-]?\d+(?:\.\d+)?", v) for v in (qty, price, total))
                or abs(Decimal(qty) * Decimal(price) - Decimal(total)) > Decimal("0.005")):
            warnings.append(CHECK_QUANTITY)
            break
    for col, key in [(5, "不含税金额"), (7, "税额")]:
        values = [normalize(row[col]) for row in detail[1:]]
        if (fields.get(key, "") != "" and all(re.fullmatch(MONEY, v) for v in values)
                and sum(Decimal(v.replace(",", "")) for v in values) != fields[key]):
            warnings.append(CHECK_TOTALS)
            break


def project(rows, tables):
    for table in tables:
        for i, row in enumerate(table[:-1]):
            for j, cell in enumerate(row):
                if re.search("项目名称|货物或应税|商品名称|服务名称", normalize(cell)):
                    item = table[i + 1][j]
                    if item and "合计" not in item:
                        return re.sub(r"^[*＊][^*＊]+[*＊]", "", item)
    return first(r"(?:\*[^*\t\n]+\*|(?:项目|商品|服务|费用)名称:)([^\n\t]+)", "\n".join(rows))


def extract(rows, tables):
    tokens = [[normalize(b.text) for b in row if "下载次数" not in b.text] for row in rows]
    raw = ["\t".join(row) for row in tokens]
    compact = [line.replace("\t", "") for line in raw]
    text = "\n".join(compact)
    if not re.search("发票|开票日期|价税合计|购买方|销售方|实付金额", text):
        return {}, []
    number = first(r"(?:发票号(?:码)?|票据号码|No\.?):?\n?(\d{6,20})(?!\d)", text)
    code = first(r"发票代码:?\n?(\d{10,12})(?!\d)", text)
    names, ids = parties(rows)
    gross, net, tax = totals(text, raw)
    fields = dict(zip(FIELDS, (
        names.get("卖", ""), number, invoice_date(text, rows), gross, project(raw, tables),
        names.get("买", ""), code, ids.get("买", ""), ids.get("卖", ""), net, tax,
    ), strict=True))
    required = FIELDS[:5] if "项目名称" in text else FIELDS[:4]
    missing = [key for key in required if fields[key] == ""]
    warnings = ["缺少" + "、".join(missing)] if missing else []
    if "" not in (gross, net, tax) and net + tax != gross:
        warnings.append("不含税金额与税额之和不等于价税合计")
    return fields, warnings

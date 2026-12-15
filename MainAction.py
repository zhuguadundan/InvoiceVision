"""Read local files one page at a time. No intermediate page files."""
from dataclasses import dataclass, field
from functools import cache
from io import BytesIO
from itertools import pairwise
from pathlib import Path
from zipfile import ZipFile

import cv2
import numpy as np
import pymupdf as pdf
from PIL import Image, ImageOps

from layout import Box, aligned_tables, lines, ruled_tables
from OCRInvoice import RETRY_DETAIL, check_details, extract, invoice_table, normalize

SUFFIXES = (".pdf", ".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp", ".zip")


@dataclass
class Result:
    path: Path
    page: int
    source: str = ""
    text: str = ""
    fields: dict = field(default_factory=dict)
    tables: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    error: str = ""
    part: int = 0

    @property
    def page_label(self):
        return f"{self.page}-{self.part}" if self.part else self.page

    @property
    def invoice_key(self):
        number = self.fields.get("发票号码", "")
        gross = self.fields.get("金额（价税合计）", "")
        if len(number) == 20 and gross != "":
            return number, gross
        return None

    @property
    def kind(self):
        if self.error:
            return "失败"
        if self.fields:
            return "发票"
        return "表格" if self.tables else "文档"

    @property
    def status(self):
        return self.error or "；".join(self.warnings) or "完成"


@cache
def engine(detailed):
    import rapidocr

    # Explicit bundled paths bypass the runtime downloader, including on missing files.
    root = Path(rapidocr.__file__).parent / "models"
    return rapidocr.RapidOCR(params={
        "Det.model_path": str(root / "PP-OCRv6_det_small.onnx"),
        "Rec.model_path": str(root / "PP-OCRv6_rec_small.onnx"),
        "Cls.model_path": str(root / "ch_ppocr_mobile_v2.0_cls_mobile.onnx"),
        "Det.limit_type": "max",
        "Det.limit_side_len": 1920 if detailed else 1024,
        "Global.max_side_len": 2560 if detailed else 2000,
        "Global.log_level": "error",
        "EngineConfig.onnxruntime.intra_op_num_threads": 4,
        "EngineConfig.onnxruntime.inter_op_num_threads": 1,
    })


def analyze(path, page, source, boxes, gray):
    rows = lines(boxes)
    # Split stacked invoices in the whitespace after the previous total.
    cuts = [0]
    number_seen = False
    total = None
    for i, row in enumerate(rows):
        text = normalize("".join(b.text for b in row))
        if "发票号码" in text:
            if total is not None:
                cuts.append(max(range(total + 1, i + 1), key=lambda j: rows[j][0].y - rows[j-1][0].y))
            number_seen, total = True, None
        elif number_seen and "价税合计" in text:
            total = i
    cuts.append(len(rows))
    results = []
    for index, (start, end) in enumerate(pairwise(cuts), 1):
        result = analyze_rows(path, page, source, rows[start:end], gray)
        if len(cuts) > 2:
            result.part = index
        results.append(result)
    return results


def analyze_rows(path, page, source, rows, gray):
    text = "\n".join("\t".join(b.text for b in row) for row in rows)
    layout_warnings = []
    detail = invoice_table(rows, layout_warnings)
    tables = [detail] if detail else []
    if not tables and gray is not None and rows:
        tables = ruled_tables(gray, rows)
    if not tables:
        tables = aligned_tables(rows)
    fields, warnings = extract(rows, tables)
    if detail:
        check_details(detail, fields, warnings)
    warnings.extend(layout_warnings)
    if not text:
        warnings.append("未识别到文字")
    low = sum(b.score < 0.85 for row in rows for b in row)
    if low:
        warnings.append(f"{low} 个文本框置信度偏低")
    return Result(path, page, source, text, fields, tables, warnings)


def read_boxes(bgr, ocr):
    # Keep the orientation votes discarded by RapidOCR's convenience call.
    img, record = ocr.preprocess_img(bgr)
    det, cls, rec, crops = ocr.run_ocr_steps(img, record)
    flags = ocr.get_rotated_180_flags(cls) or []
    flipped = len(flags) >= 2 and sum(flags) > len(flags) * 0.6
    result = ocr.build_final_output(bgr, det, cls, rec, crops, record)
    return result, flipped


def scan(path, page, rgb, detailed):
    results = scan_once(path, page, rgb, detailed)
    # Try fine detection first, then enlarge only if columns or digits are still missing.
    for scale in ((1.25,) if detailed else (1, 1.25)):
        if not any(RETRY_DETAIL.intersection(r.warnings) for r in results):
            break
        image = rgb if scale == 1 else cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        retry = scan_once(path, page, image, True)
        if len(retry) != len(results):
            continue
        for i, (old, new) in enumerate(zip(results, retry)):
            if (RETRY_DETAIL.intersection(old.warnings) and not RETRY_DETAIL.intersection(new.warnings)
                    and old.invoice_key == new.invoice_key and new.tables
                    and new.tables[0][0][:2] == ["项目名称", "规格型号"]
                    and all(new.fields.get(k) == v for k, v in old.fields.items() if k != "项目名称" and v != "")):
                results[i] = new
    return results


def scan_once(path, page, rgb, detailed):
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    ocr = engine(detailed)
    result, flipped = read_boxes(bgr, ocr)
    if result.boxes is not None:
        widths, heights = np.ptp(result.boxes, axis=1).T
        if np.count_nonzero(heights > widths * 1.5) > len(widths) * 0.6:
            # The detector can miss short numbers in a sideways table.
            bgr = np.ascontiguousarray(np.rot90(bgr, -1 if flipped else 1))
            result, flipped = read_boxes(bgr, ocr)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    boxes = []
    if result.txts:
        polygons = result.boxes
        dx, dy = (polygons[:, 1] - polygons[:, 0]).T
        wide = dx > 3 * np.ptp(polygons[:, :, 1], axis=1)
        angle = float(np.median(np.degrees(np.arctan2(dy[wide], dx[wide])))) if wide.sum() >= 3 else 0
        if flipped or 0.6 < abs(angle) < 15:
            h, w = gray.shape
            matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle + 180 * flipped, 1)
            gray = cv2.warpAffine(gray, matrix, (w, h), borderValue=255)
            polygons = cv2.transform(polygons, matrix)
        for points, text, score in zip(polygons, result.txts, result.scores):
            boxes.append(Box(*points.min(axis=0), *points.max(axis=0), text, score))
    return analyze(path, page, "PP-OCRv6", boxes, gray)


def pdf_page(path, page, detailed, force):
    number = page.number + 1
    if not force:
        words = page.get_text("words")
        text = "".join(w[4] for w in words)
        # A scan can contain a selectable page number or watermark.
        sparse_scan = len(words) < 8 and any(
            pdf.Rect(info["bbox"]).get_area() > page.rect.get_area() / 2
            for info in page.get_image_info()
        )
        broken = "\ufffd" in text or any("\ue000" <= c <= "\uf8ff" for c in text)
        if text and not sparse_scan and not broken:
            page.set_rotation(0)
            scale = min(1, 2000 / max(page.rect.width, page.rect.height))
            if "发票号码" in text and "项目名称" in text:
                # Spans preserve spaced headers (e.g. 单 位) and model names with spaces.
                blocks = page.get_text("dict", flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES)["blocks"]
                words = [(*s["bbox"], s["text"]) for block in blocks for line in block["lines"]
                         for s in line["spans"] if s["text"].strip()]
            boxes = [Box(*(v * scale for v in w[:4]), w[4]) for w in words]
            gray = None
            if page.get_cdrawings():
                pix = page.get_pixmap(matrix=pdf.Matrix(scale, scale), colorspace=pdf.csGRAY)
                gray = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width)
            return analyze(path, number, "PDF 文字", boxes, gray)
    scale = min(3 if detailed else 2, 3000 / max(page.rect.width, page.rect.height))
    pix = page.get_pixmap(matrix=pdf.Matrix(scale, scale))
    rgb = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, 3)
    return scan(path, number, rgb, detailed)


def archive_pdfs(archive, prefix, nested=False):
    # Read the individual originals before any combined PDF. Nothing is extracted to disk.
    members = sorted(archive.infolist(), key=lambda e: not e.filename.lower().endswith(".zip"))
    for entry in members:
        member = prefix / Path(entry.filename).name
        suffix = member.suffix.lower()
        if suffix not in (".zip", ".pdf") or (nested and suffix == ".zip"):
            continue
        if entry.file_size > 128 * 1024 * 1024:
            raise ValueError("压缩包内单个文件超过 128 MiB")
        if suffix == ".zip":
            with ZipFile(BytesIO(archive.read(entry))) as inner:
                yield from archive_pdfs(inner, member, True)
        else:
            yield member, archive.read(entry)


def pdf_results(path, detailed, force, data=None):
    try:
        with (pdf.open(path) if data is None else pdf.open(stream=data, filetype="pdf")) as doc:
            if doc.needs_pass:
                raise ValueError("请先解密 PDF")
            for i in range(len(doc)):
                try:
                    yield from pdf_page(path, doc[i], detailed, force)
                except Exception as exc:  # noqa: BLE001 - keep reading subsequent pages
                    yield Result(path, i + 1, error=str(exc))
    except (RuntimeError, ValueError, OSError) as exc:
        yield Result(path, 0, error=str(exc))


def recognize(path, detailed=False, force=False):
    path = Path(path)
    try:
        if path.suffix.lower() == ".zip":
            seen = set()
            with ZipFile(path) as archive:
                found = False
                for member, data in archive_pdfs(archive, path):
                    found = True
                    for result in pdf_results(member, detailed, force, data):
                        key = result.invoice_key
                        if key and key in seen:
                            continue
                        seen.add(key)
                        yield result
                if not found:
                    raise ValueError("压缩包内没有 PDF 文件")
        elif path.suffix.lower() == ".pdf":
            yield from pdf_results(path, detailed, force)
        else:
            with Image.open(path) as image:
                for i in range(image.n_frames if image.format == "TIFF" else 1):
                    image.seek(i)
                    frame = ImageOps.exif_transpose(image)
                    frame.thumbnail((3000, 3000))
                    if "A" in frame.getbands() or "transparency" in frame.info:
                        frame = Image.alpha_composite(Image.new("RGBA", frame.size, "white"), frame.convert("RGBA"))
                    yield from scan(path, i + 1, np.asarray(frame.convert("RGB")), detailed)
    except Exception as exc:  # noqa: BLE001 - report decoder and inference failures per file
        yield Result(path, 0, error=str(exc))

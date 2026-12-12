"""Read local files one page at a time. No intermediate page files."""
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

import cv2
import numpy as np
import pymupdf as pdf
from PIL import Image, ImageOps

from layout import Box, aligned_tables, lines, ruled_tables
from OCRInvoice import extract

SUFFIXES = (".pdf", ".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp")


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
    text = "\n".join("\t".join(b.text for b in row) for row in rows)
    tables = ruled_tables(gray, rows) if gray is not None and rows else []
    if not tables:
        tables = aligned_tables(rows)
    fields, warnings = extract(rows, tables)
    if not text:
        warnings.append("未识别到文字")
    low = sum(b.score < 0.85 for b in boxes)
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


def recognize(path, detailed=False, force=False):
    path = Path(path)
    try:
        if path.suffix.lower() == ".pdf":
            with pdf.open(path) as doc:
                if doc.needs_pass:
                    raise ValueError("请先解密 PDF")
                for i in range(len(doc)):
                    try:
                        yield pdf_page(path, doc[i], detailed, force)
                    except Exception as exc:  # noqa: BLE001 - preserve subsequent pages in a batch
                        yield Result(path, i + 1, error=str(exc))
        else:
            with Image.open(path) as image:
                for i in range(image.n_frames if image.format == "TIFF" else 1):
                    image.seek(i)
                    frame = ImageOps.exif_transpose(image)
                    frame.thumbnail((3000, 3000))
                    if "A" in frame.getbands() or "transparency" in frame.info:
                        frame = Image.alpha_composite(Image.new("RGBA", frame.size, "white"), frame.convert("RGBA"))
                    yield scan(path, i + 1, np.asarray(frame.convert("RGB")), detailed)
    except Exception as exc:  # noqa: BLE001 - report decoder and inference failures per file
        yield Result(path, 0, error=str(exc))

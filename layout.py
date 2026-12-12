"""Shared page geometry for PDF text and OCR boxes."""
from bisect import bisect_right
from dataclasses import dataclass
from statistics import median

import cv2
import numpy as np


@dataclass
class Box:
    left: float
    top: float
    right: float
    bottom: float
    text: str
    score: float = 1.0

    @property
    def x(self):
        return (self.left + self.right) / 2

    @property
    def y(self):
        return (self.top + self.bottom) / 2

    @property
    def height(self):
        return self.bottom - self.top


def lines(boxes):
    rows = []
    for b in sorted(boxes, key=lambda b: b.y):
        if not rows or b.y - rows[-1][0].y > 0.55 * min(b.height, rows[-1][0].height):
            rows.append([])
        rows[-1].append(b)
    for row in rows:
        row.sort(key=lambda b: b.left)
    return rows


def boundaries(mask, axis):
    # Thick or double rules should yield a single boundary.
    positions = np.flatnonzero(np.mean(mask, axis=axis) > 255 * 0.4)
    if not positions.size:
        return []
    groups = np.split(positions, np.where(np.diff(positions) > 4)[0] + 1)
    return [float(g.mean()) for g in groups]


def ruled_tables(gray, rows):
    ink = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
                                cv2.THRESH_BINARY_INV, 25, 12)
    length = max(20, min(gray.shape) // 22)
    h, v = [cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones(shape, np.uint8))
            for shape in [(1, length), (length, 1)]]
    contours, _ = cv2.findContours(h | v, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    tables = []
    for x, y, w, height in sorted(map(cv2.boundingRect, contours), key=lambda r: (r[1], r[0])):
        if min(w, height) < length:
            continue
        xs = boundaries(v[y:y+height, x:x+w], 0)
        ys = boundaries(h[y:y+height, x:x+w], 1)
        if len(xs) < 3 or len(ys) < 3:
            continue
        bands = [[] for _ in ys[1:]]
        for row in rows:
            band = bisect_right(ys, median(b.y for b in row) - y) - 1
            if not 0 <= band < len(bands):
                continue
            values = [""] * (len(xs) - 1)
            for b in row:
                j = bisect_right(xs, b.x - x) - 1
                if 0 <= j < len(values):
                    values[j] += b.text
            if any(values):
                bands[band].append(values)
        cells = []
        for band in bands:
            # Multiple item rows often share a single horizontal band.
            if sum(sum(bool(v) for v in line) >= 2 for line in band) >= 2:
                cells.extend(band)
            else:
                cells.append(["".join(col) for col in zip(*band)] if band else [""] * (len(xs) - 1))
        if sum(any(row) for row in cells) >= 2:
            tables.append(cells)
    return tables


def aligned_tables(rows):
    """Infer columns from repeated left, centre or right alignment without shifting gaps."""
    tables = []
    start = 0
    while start < len(rows):
        header = rows[start]
        start += 1
        if len(header) < 2 or any("：" in b.text or ":" in b.text for b in header):
            continue
        size = median(b.height for b in header)
        cells = [[b.text for b in header]]
        previous_y = header[0].y
        for index in range(start, len(rows)):
            row = rows[index]
            if len(row) < 2 or row[0].y - previous_y > size * 4:
                break
            if row[0].text.startswith(("价税合计", "合计", "总计")):
                break
            previous_y = row[0].y
            values = [""] * len(header)
            for b in row:
                distances = [min(abs(b.left - a.left), abs(b.x - a.x), abs(b.right - a.right))
                             for a in header]
                col = distances.index(min(distances))
                if values[col] or distances[col] > size * 1.6:
                    break
                values[col] = b.text
            else:
                cells.append(values)
                continue
            break
        if len(cells) >= 3 or (len(cells) == 2 and len(header) >= 3):
            tables.append(cells)
            start += len(cells) - 1
    return tables

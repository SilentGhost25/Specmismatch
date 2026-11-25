"""Region patches for the CNN, built from rendered pages and their label boxes.

Positive patches come from label boxes (with random box jitter, because the detector's boxes are
never exact); `other` patches come from random page areas that touch no labelled box (this includes
unlabelled drawn text such as titles and remarks). Patches are letterboxed to PATCH_H x PATCH_W.
"""

from __future__ import annotations

import random
from pathlib import Path

import cv2
import numpy as np

from ..core.schemas import BBox
from ..render.dataset import load_manifest, load_sample, pdf_path
from ..render.degrade import degrade
from ..render.raster import crop, rasterize

CLASSES = ["beam_id", "dimension", "revision", "unit_note", "table", "linework", "other"]
CLS_ID = {c: i for i, c in enumerate(CLASSES)}
PATCH_H, PATCH_W = 32, 96


def letterbox(img: np.ndarray, h: int = PATCH_H, w: int = PATCH_W) -> np.ndarray:
    ih, iw = img.shape[:2]
    if ih == 0 or iw == 0:
        return np.full((h, w), 255, np.uint8)
    s = min(h / ih, w / iw)
    nh, nw = max(1, round(ih * s)), max(1, round(iw * s))
    small = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)
    out = np.full((h, w), 255, np.uint8)
    y0, x0 = (h - nh) // 2, (w - nw) // 2
    out[y0:y0 + nh, x0:x0 + nw] = small
    return out


def _overlaps(a: BBox, boxes: list[BBox]) -> bool:
    return any(min(a.x2, b.x2) > max(a.x1, b.x1) and min(a.y2, b.y2) > max(a.y1, b.y1) for b in boxes)


def sample_other_boxes(boxes: list[BBox], n: int, rng: random.Random, page_w=841.89, page_h=595.28):
    out, tries = [], 0
    while len(out) < n and tries < n * 30:
        tries += 1
        w, h = rng.uniform(25, 160), rng.uniform(9, 20)
        x, y = rng.uniform(0, page_w - w), rng.uniform(0, page_h - h)
        b = BBox(x1=x, y1=y, x2=x + w, y2=y + h)
        if not _overlaps(b, boxes):
            out.append(b)
    return out


def build_patches(root: Path | str, splits: tuple[str, ...], dpi: int = 150, kinds=("clean",),
                  degradation: tuple[str, int] | None = None, jitter: int = 2, other_per_doc: int = 25,
                  seed: int = 0, max_templates: int | None = None, size: tuple[int, int] = (PATCH_H, PATCH_W),
                  only: tuple[str, ...] | None = None, pad_range: tuple[int, int] = (2, 10),
                  det_negatives: int = 0):
    """Return X (N,H,W) uint8, y (N,), template_ids (N,) for the requested splits.

    `det_negatives` adds up to N `other` patches per page from the real text detector (titles, headers, file
    names, dates, markers) that do not overlap any labelled box: the hard negatives a pipeline meets.
    `only` keeps just those classes (no `other` patches unless listed); `size` is the letterbox size."""
    root, rng = Path(root), random.Random(seed)
    X, y, tid, seen = [], [], [], set()
    for row in load_manifest(root):
        if row["split"] not in splits or row["kind"] not in kinds:
            continue
        if max_templates and row["template_id"] not in seen and len(seen) >= max_templates:
            continue
        seen.add(row["template_id"])
        rec = load_sample(root, row["sample_id"])
        for doc_id, d in rec.documents.items():
            img = rasterize(pdf_path(root, rec, doc_id), dpi)
            if degradation:
                img = degrade(img, degradation[0], degradation[1], seed)[0]
            boxes = [lab.bbox for lab in d.labels]
            for lab in d.labels:
                if only is not None and lab.cls not in only:
                    continue
                for _ in range(jitter):
                    pad = rng.randint(*pad_range) if jitter > 1 else 4
                    X.append(letterbox(crop(img, lab.bbox, dpi, pad), *size))
                    y.append(CLS_ID[lab.cls]); tid.append(row["template_id"])  # noqa: E702
            if det_negatives:
                from ..pipeline import detect_lines  # lazy: pipeline imports this module
                big = rasterize(pdf_path(root, rec, doc_id), 200)
                hard = [x.box for x in detect_lines(big, 200) if not _overlaps(x.box, boxes)]
                rng.shuffle(hard)
                for b in hard[:det_negatives]:
                    X.append(letterbox(crop(big, b, 200, rng.randint(1, 4)), *size))
                    y.append(CLS_ID["other"]); tid.append(row["template_id"])  # noqa: E702
            for b in sample_other_boxes(boxes, other_per_doc if (only is None or "other" in only) else 0, rng):
                X.append(letterbox(crop(img, b, dpi, 0), *size))
                y.append(CLS_ID["other"]); tid.append(row["template_id"])  # noqa: E702
    return np.stack(X), np.array(y, np.int64), np.array(tid)

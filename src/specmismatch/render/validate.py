"""Check that every label box matches what is really inside the rendered PDF (pdfplumber)."""

from __future__ import annotations

from pathlib import Path

from ..core.schemas import LabelBox

TEXT_CLASSES = {"beam_id", "dimension", "revision", "unit_note"}
X_TOL = 2.5  # points: label box edges must match the real text extent this closely


def validate_pdf_labels(pdf_path: Path | str, labels: list[LabelBox]) -> list[str]:
    import pdfplumber

    errs: list[str] = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        if len(pdf.pages) != 1:
            return [f"{pdf_path}: expected 1 page, found {len(pdf.pages)}"]
        page = pdf.pages[0]
        pw, ph = float(page.width), float(page.height)
        words = page.extract_words(x_tolerance=1.5, y_tolerance=2)

    text_labels = []
    for lab in labels:
        b = lab.bbox
        tag = f"{lab.doc_id} {lab.cls} {lab.text!r}"
        if b.x1 < 0 or b.y1 < 0 or b.x2 > pw or b.y2 > ph:
            errs.append(f"{tag}: box outside page")
        if lab.cls not in TEXT_CLASSES:
            continue
        text_labels.append(lab)
        inside = [w for w in words
                  if b.x1 <= (w["x0"] + w["x1"]) / 2 <= b.x2 and b.y1 <= (w["top"] + w["bottom"]) / 2 <= b.y2]
        got = "".join(w["text"] for w in sorted(inside, key=lambda w: (round(w["top"]), w["x0"])))
        if got != "".join(lab.text.split()):
            errs.append(f"{tag}: PDF text in box is {got!r}")
            continue
        if abs(min(w["x0"] for w in inside) - b.x1) > X_TOL or abs(max(w["x1"] for w in inside) - b.x2) > X_TOL:
            errs.append(f"{tag}: box width does not match real text extent")

    for i, a in enumerate(text_labels):  # text labels must not collide
        for b2 in text_labels[i + 1:]:
            ox = min(a.bbox.x2, b2.bbox.x2) - max(a.bbox.x1, b2.bbox.x1)
            oy = min(a.bbox.y2, b2.bbox.y2) - max(a.bbox.y1, b2.bbox.y1)
            if ox > 0.5 and oy > 0.5:
                errs.append(f"{a.doc_id}: labels overlap: {a.text!r} / {b2.text!r}")
    return errs

"""Upload-to-findings pipeline. Works on unlabelled PDFs; no ground truth is used anywhere.

  PDF -> raster -> text-line detection (RapidOCR detector) -> region class (CNN, or text patterns
  for the baseline) -> crop reading (optionally restored / verified) -> geometry linking -> Facts
  -> graph -> deterministic rules -> Findings with page and box evidence.

Every choice that changes a result (classifier, preprocessing, restoration, verifier, rule mode) is
a field of PipelineConfig so the ablation can flip exactly one thing at a time.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from .core.graph import build_graph, graph_summary
from .core.rules import RuleConfig, detect_mismatches
from .core.schemas import BBox, DocType, Fact, Finding, LabelBox
from .extract import Read, facts_from_reads
from .ocr import EnsembleEngine, OcrResult, RapidEngine, TesseractEngine
from .parse import WHITELIST
from .render.raster import crop, rasterize
from .ml.patches import CLASSES, letterbox

TEXT_CLASSES = ("beam_id", "dimension", "revision", "unit_note")
_RX = {
    "beam_id": re.compile(r"^[Bb]\s?[-_]?\s?\d{1,3}$"),
    "dimension": re.compile(r"^\d+(\.\d+)?\s*[xX×]\s*\d+(\.\d+)?$|^\d+(\.\d+)?$"),
    "revision": re.compile(r"^[Rr]\s?\d{1,2}$"),
    "unit_note": re.compile(r"\(\s*[A-Za-z]{1,3}\s*\)|\bIN\s+[A-Za-z]{1,3}\b"),
}
_TITLES = (
    ("BEAM SCHEDULE", DocType.SCHEDULE),
    ("SCHEDULE", DocType.SCHEDULE),
    ("FRAMING PLAN", DocType.DRAWING),
    ("FRAMING", DocType.DRAWING),
    ("DRAWING", DocType.DRAWING),
    ("REVISION REGISTER", DocType.REVISION_REGISTER),
    ("REGISTER", DocType.REVISION_REGISTER),
)
_PDF_NAME = re.compile(r"[\w\-]+\.pdf", re.IGNORECASE)
_PROJECT = re.compile(r"PROJECT\s+([A-Za-z0-9\-]+)", re.IGNORECASE)


@dataclass
class PipelineConfig:
    dpi: int = 200
    classifier: str = "cnn"  # "cnn" | "regex" (baseline: classify from detector text)
    cnn: object | None = None  # RegionCNN, required when classifier == "cnn"
    reread: bool = True  # re-read each crop with the reader (needed for restore / verify)
    restorer: Callable[[np.ndarray], np.ndarray] | None = None
    restorer_name: str = ""
    verify: bool = False  # Tesseract second opinion on dimension/revision (flags, never corrects)
    rules: RuleConfig = field(default_factory=RuleConfig)
    min_class_prob: float = 0.0
    degradation: tuple[str, int] | None = None  # (kind, severity) applied to the page; used by the benchmark only


@dataclass
class Detection:
    box: BBox  # PDF points
    text: str
    score: float


@dataclass
class DocAnalysis:
    doc_id: str
    doc_type: DocType | None
    project_id: str | None
    image: np.ndarray
    dpi: int
    detections: int
    reads: list[Read]
    warnings: list[str]


@dataclass
class PipelineResult:
    facts: list[Fact]
    findings: list[Finding]
    docs: dict[str, DocAnalysis]
    graph: dict
    warnings: list[str]


_DET_CACHE: dict = {}
_ENGINES: dict = {}


def _rapid_page():
    if "page" not in _ENGINES:
        try:
            from rapidocr import RapidOCR
        except ImportError:
            from rapidocr_onnxruntime import RapidOCR
        _ENGINES["page"] = RapidOCR()
    return _ENGINES["page"]


def detect_lines(img: np.ndarray, dpi: int) -> list[Detection]:
    """Text-line boxes + first-pass text from the RapidOCR detector/recogniser. Cached by pixels."""
    key = (hashlib.sha1(img.tobytes()).hexdigest(), dpi)
    if key in _DET_CACHE:
        return _DET_CACHE[key]
    res = _rapid_page()(cv2.cvtColor(img, cv2.COLOR_GRAY2BGR))
    s, out = 72.0 / dpi, []
    if isinstance(res, tuple):
        items = res[0] or []
        for item in items:
            if item and len(item) >= 3:
                quad, txt, sc = item[0], item[1], item[2]
                q = np.asarray(quad)
                out.append(Detection(BBox(x1=float(q[:, 0].min() * s), y1=float(q[:, 1].min() * s),
                                          x2=float(q[:, 0].max() * s), y2=float(q[:, 1].max() * s)), str(txt), float(sc)))
    elif hasattr(res, "boxes"):
        for quad, txt, sc in zip(res.boxes if res.boxes is not None else [], res.txts or [], res.scores or []):
            q = np.asarray(quad)
            out.append(Detection(BBox(x1=float(q[:, 0].min() * s), y1=float(q[:, 1].min() * s),
                                      x2=float(q[:, 0].max() * s), y2=float(q[:, 1].max() * s)), txt, float(sc)))
    _DET_CACHE[key] = out
    return out


def classify_regex(text: str) -> str:
    t = text.strip()
    for cls in ("unit_note", "beam_id", "revision", "dimension"):
        if _RX[cls].search(t) if cls == "unit_note" else _RX[cls].match(t):
            return cls
    return "other"


def classify_cnn(model, img: np.ndarray, dets: list[Detection], dpi: int) -> list[tuple[str, float]]:
    from .ml.cnn import predict_proba
    if not dets:
        return []
    patches = np.stack([letterbox(crop(img, d.box, dpi, 2)) for d in dets])
    p = predict_proba(model, patches)
    return [(CLASSES[i], float(p[k, i])) for k, i in enumerate(p.argmax(1))]


def _cx(b): return (b.x1 + b.x2) / 2  # noqa: E704
def _vover(a, b): return max(0.0, min(a.y2, b.y2) - max(a.y1, b.y1)) / max(min(a.y2 - a.y1, b.y2 - b.y1), 1e-6)  # noqa: E704
def _hover(a, b): return max(0.0, min(a.x2, b.x2) - max(a.x1, b.x1))  # noqa: E704


def _reader(cfg: PipelineConfig):
    k = ("reader", cfg.verify)
    if k not in _ENGINES:
        rapid = RapidEngine()
        _ENGINES[k] = EnsembleEngine(rapid, TesseractEngine(7, "upscale2_otsu", True)) if cfg.verify else rapid
    return _ENGINES[k]


def analyze_page(doc_id: str, pdf: Path, cfg: PipelineConfig, project_hint: str | None = None
                 ) -> DocAnalysis:
    img = rasterize(pdf, cfg.dpi)
    if cfg.degradation:
        from .render.degrade import degrade
        img = degrade(img, cfg.degradation[0], cfg.degradation[1], 0)[0]
    dets = detect_lines(img, cfg.dpi)
    warnings: list[str] = []
    if cfg.classifier == "cnn":
        if cfg.cnn is None:
            raise ValueError("classifier='cnn' needs cfg.cnn")
        cls = classify_cnn(cfg.cnn, img, dets, cfg.dpi)
    else:
        cls = [(classify_regex(d.text), 1.0) for d in dets]

    # Document type and project come from the page's own text.
    joined = " | ".join(d.text.upper() for d in dets)
    doc_type = next((t for k, t in _TITLES if k in joined), None)
    if doc_type is None:
        low = doc_id.lower()
        if any(k in low for k in ("sched", "beam", "table")):
            doc_type = DocType.SCHEDULE
        elif any(k in low for k in ("draw", "fram", "plan", "layout", "slab")):
            doc_type = DocType.DRAWING
        elif any(k in low for k in ("reg", "rev", "log", "hist")):
            doc_type = DocType.REVISION_REGISTER
        else:
            warnings.append(f"{doc_id}: could not tell what kind of document this is (no known title)")
    m = _PROJECT.search(joined) or re.search(r"(?:PROJECT|PROJ|JOB|JOB\s*NO|PRJ)\s*[:#.]?\s*([A-Za-z0-9\-]+)", joined, re.I)
    project = m.group(1) if m else project_hint
    if project is None:
        project = "PRJ-" + hashlib.sha1(doc_id.encode()).hexdigest()[:8].upper()

    reader = _reader(cfg) if cfg.reread else None
    items = []  # (class, box, ocr result)
    crop_pad = max(4, round(6 * cfg.dpi / 200))
    for d, (c, p) in zip(dets, cls):
        if c not in TEXT_CLASSES or p < cfg.min_class_prob:
            items.append(("other", d, None))
            continue
        if reader is None:
            res = OcrResult(d.text, d.score)
        else:
            patch = crop(img, d.box, cfg.dpi, crop_pad)
            if cfg.restorer is not None:
                patch = cfg.restorer(patch)
            res = reader.read(patch, WHITELIST.get(c), cls=c) if getattr(reader, "verify_classes", None) \
                else reader.read(patch, WHITELIST.get(c))
        if c == "beam_id" and res.text.strip().isdigit():
            res.text = f"B{int(res.text.strip()):02d}"
        items.append((c, d, res))

    notes = [(d, r) for c, d, r in items if c == "unit_note"]
    other_lines = [d for c, d, _ in items if c == "other"]
    reads: list[Read] = []
    for c, d, res in items:
        if c == "other":
            continue
        values, prop, subject = {}, None, None
        if c == "dimension":
            if re.search(r"[xX×]", res.text):
                values = {"width": 0.0, "depth": 0.0}
            else:  # single cell: its column header tells width from depth
                hdr = max(notes, key=lambda n: _hover(d.box, n[0].box), default=None)
                if hdr and _hover(d.box, hdr[0].box) > 0:
                    word = hdr[1].text.lower()
                    key = "width" if "width" in word else "depth" if "depth" in word else None
                    values = {key: 0.0} if key else {}
                if not values:
                    continue  # unknown column (e.g. a span column) -> not a beam dimension
        elif c == "revision":
            from .core.schemas import Prop
            row = [o for o in other_lines if _vover(d.box, o.box) >= 0.5 and _cx(o.box) < _cx(d.box)
                   and _PDF_NAME.search(o.text)]
            if doc_type == DocType.REVISION_REGISTER and row:
                prop, subject = Prop.APPROVED_REVISION, _PDF_NAME.search(row[0].text).group(0)
            else:
                prop = Prop.DOC_REVISION
        lab = LabelBox(doc_id=doc_id, cls=c, text=res.text, bbox=d.box, prop=prop, subject_doc_id=subject,
                       values=values)
        reads.append(Read(lab, res))
    return DocAnalysis(doc_id, doc_type, project, img, cfg.dpi, len(dets), reads, warnings)


def analyze_documents(paths: dict[str, Path], cfg: PipelineConfig, cache: dict | None = None) -> PipelineResult:
    """paths: doc_id (file name) -> PDF path. Returns facts, findings, graph and per-document info.

    `cache` (optional dict) lets a benchmark reuse a page's analysis when the same PDF recurs."""
    def one(d: str, p: Path) -> DocAnalysis:
        if cache is None:
            return analyze_page(d, p, cfg)
        k = (d, hashlib.sha1(Path(p).read_bytes()).hexdigest())
        if k not in cache:
            cache[k] = analyze_page(d, p, cfg)
        return cache[k]
    docs = {d: one(d, p) for d, p in paths.items()}
    projects = [a.project_id for a in docs.values() if a.project_id]
    project = max(set(projects), key=projects.count) if projects else "UNKNOWN"
    warnings = [w for a in docs.values() for w in a.warnings]
    if len(set(projects)) > 1:
        warnings.append(f"documents name different projects: {sorted(set(projects))}")
    extractor = "+".join(filter(None, [cfg.classifier, "rapidocr", cfg.restorer_name,
                                       "verify" if cfg.verify else ""]))
    facts: list[Fact] = []
    for a in docs.values():
        if a.doc_type is not None:
            facts += facts_from_reads(project, a.doc_type, a.reads, extractor)
    if not any(a.doc_type == DocType.REVISION_REGISTER for a in docs.values()):
        warnings.append("no revision register supplied: revision conflicts cannot be verified")
    findings = detect_mismatches(facts, cfg.rules)
    return PipelineResult(facts, findings, docs, graph_summary(build_graph(facts)), warnings)

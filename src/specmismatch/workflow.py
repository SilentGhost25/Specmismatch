"""Step-by-step workflow behind the MCP tools. Every step reads/writes a run folder under data/runs/<id>/
and only ever touches PDFs/images inside the data directory."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from .core.graph import build_graph, graph_summary
from .core.rules import RuleConfig, detect_mismatches
from .core.schemas import BBox
from .core.security import resolve_inside
from .pipeline import PipelineConfig, analyze_documents, analyze_page, classify_cnn, classify_regex, detect_lines
from .preprocess import METHODS, preprocess
from .render.raster import crop, rasterize
from .report import build_report
from . import store

DPI = 200
RESTORE_METHODS = ("dae", "vae", "diffusion")


def _docs(d: Path) -> dict[str, str]:
    p = d / "docs.json"
    return json.loads(p.read_text()) if p.exists() else {}


def ingest_document(data_dir: Path, path: str, run_id: str | None = None) -> dict:
    pdf = resolve_inside(data_dir, path, suffixes={".pdf"})
    if not pdf.is_file():
        raise FileNotFoundError(path)
    if run_id is None:
        run_id, d = store.new_run(data_dir)
    else:
        d = store.run_dir(data_dir, run_id)
    docs = _docs(d)
    docs[pdf.name] = str(pdf.relative_to(Path(data_dir).resolve()))
    (d / "docs.json").write_text(json.dumps(docs, indent=1))
    return {"run_id": run_id, "doc_id": pdf.name, "documents": sorted(docs)}


def _pdf(data_dir: Path, d: Path, doc_id: str) -> Path:
    rel = _docs(d).get(doc_id)
    if rel is None:
        raise KeyError(f"{doc_id} was not ingested into this run")
    return resolve_inside(data_dir, rel, suffixes={".pdf"})


def preprocess_page(data_dir: Path, run_id: str, doc_id: str, method: str = "none") -> dict:
    if method not in METHODS:
        raise ValueError(f"method must be one of {METHODS}")
    d = store.run_dir(data_dir, run_id)
    img = preprocess(rasterize(_pdf(data_dir, d, doc_id), DPI), method)
    out = d / f"{doc_id}.{method}.png"
    cv2.imwrite(str(out), img)
    return {"image": str(out.relative_to(Path(data_dir).resolve())), "height": img.shape[0], "width": img.shape[1], "dpi": DPI,
            "note": "the original PDF is never modified"}


def classify_regions(data_dir: Path, run_id: str, doc_id: str, classifier: str = "regex",
                     cnn_path: str | None = None) -> list[dict]:
    d = store.run_dir(data_dir, run_id)
    img = rasterize(_pdf(data_dir, d, doc_id), DPI)
    dets = detect_lines(img, DPI)
    if classifier == "cnn":
        from .ml import cnn
        model = cnn.load(resolve_inside(data_dir, cnn_path or "models/cnn.pt", suffixes={".pt"}))
        cls = classify_cnn(model, img, dets, DPI)
    elif classifier == "regex":
        cls = [(classify_regex(x.text), 1.0) for x in dets]
    else:
        raise ValueError("classifier must be 'cnn' or 'regex'")
    return [{"cls": c, "prob": round(p, 3), "text": x.text, "bbox": x.box.model_dump()} for x, (c, p) in zip(dets, cls)]


def restore_patch(data_dir: Path, run_id: str, doc_id: str, bbox: dict, method: str = "dae") -> dict:
    """Restore ONE crop for visual inspection. The original crop is saved beside it and nothing is overwritten."""
    if method not in RESTORE_METHODS:
        raise ValueError(f"method must be one of {RESTORE_METHODS}")
    d = store.run_dir(data_dir, run_id)
    box = BBox.model_validate(bbox)
    patch = crop(rasterize(_pdf(data_dir, d, doc_id), DPI), box, DPI, 2)
    models = Path(data_dir).resolve().parent / "models"
    if method == "diffusion":
        from .restore.docdiff import DocDiffRestorer
        fn = DocDiffRestorer(str(models / "docdiff"), device="cpu", mode="init").restore
    else:
        from .ml import autoencoder as A
        fn = A.make_restorer(A.load(models / f"{method}.pt"))
    restored = fn(patch)
    tag = f"{doc_id}.{int(box.x1)}_{int(box.y1)}"
    cv2.imwrite(str(d / f"{tag}.original.png"), patch)
    cv2.imwrite(str(d / f"{tag}.{method}.png"), restored)
    return {"original": f"runs/{run_id}/{tag}.original.png", "restored": f"runs/{run_id}/{tag}.{method}.png",
            "warning": "restoration can change digits; read values from the original unless a person confirms them"}


def generate_augmentation(data_dir: Path, run_id: str, kind: str = "blur", severity: int = 2, doc_id: str | None = None,
                          n: int = 4) -> dict:
    """Training-time augmentation images only (degraded copies or screened line-work GAN texture). Never evidence."""
    from .render.degrade import degrade
    d = store.run_dir(data_dir, run_id)
    outs = []
    if kind == "gan_linework":
        from .ml import gan
        gp = Path(data_dir).resolve().parent / "models" / "gan_extra.npz"
        X = np.load(gp)["X"][:n]
        for i, x in enumerate(X):
            p = d / f"gan_linework_{i}.png"; cv2.imwrite(str(p), x); outs.append(p)  # noqa: E702
    else:
        if doc_id is None:
            raise ValueError("doc_id is required for degradations")
        img = rasterize(_pdf(data_dir, d, doc_id), DPI)
        for s in range(n):
            p = d / f"{doc_id}.{kind}{severity}.s{s}.png"
            cv2.imwrite(str(p), degrade(img, kind, severity, seed=s)[0]); outs.append(p)  # noqa: E702
    return {"images": [f"runs/{run_id}/{p.name}" for p in outs],
            "note": "augmentation for training only; contains no engineering values"}


def extract_facts(data_dir: Path, run_id: str, classifier: str = "regex", cnn_path: str | None = None) -> dict:
    d = store.run_dir(data_dir, run_id)
    cfg = PipelineConfig(classifier=classifier)
    if classifier == "cnn":
        from .ml import cnn
        if cnn_path:
            mp = resolve_inside(data_dir, cnn_path, suffixes={".pt"})
        else:
            cand = data_dir / "models" / "cnn.pt"
            mp = cand if cand.exists() else (data_dir.parent / "models" / "cnn.pt")
        cfg.cnn = cnn.load(mp)
    paths = {k: _pdf(data_dir, d, k) for k in _docs(d)}
    res = analyze_documents(paths, cfg)
    store.save_facts(d, res.facts)
    store.save_findings(d, res.findings)
    (d / "warnings.json").write_text(json.dumps(res.warnings))
    return {"facts": len(res.facts), "warnings": res.warnings}


def build_graph_tool(data_dir: Path, run_id: str) -> dict:
    return graph_summary(build_graph(store.load_facts(store.run_dir(data_dir, run_id))))


def detect_run(data_dir: Path, run_id: str, normalize_ids: bool = True, convert_units: bool = True) -> list[dict]:
    d = store.run_dir(data_dir, run_id)
    fs = detect_mismatches(store.load_facts(d), RuleConfig(normalize_ids=normalize_ids, convert_units=convert_units))
    store.save_findings(d, fs)
    return [f.model_dump(mode="json") for f in fs]


def generate_report(data_dir: Path, run_id: str) -> dict:
    d = store.run_dir(data_dir, run_id)
    pages = {k: (rasterize(_pdf(data_dir, d, k), DPI), DPI) for k in _docs(d)}
    w = d / "warnings.json"
    html = build_report(store.load_findings(d), pages, warnings=json.loads(w.read_text()) if w.exists() else [])
    (d / "report.html").write_text(html, encoding="utf-8")
    return {"report": f"runs/{run_id}/report.html", "bytes": len(html)}


def analyze_uploads(data_dir: Path, files: dict[str, bytes], classifier: str = "regex") -> dict:
    """Used by the app: save uploaded PDFs into a new run, analyse them and write the report."""
    run_id, d = store.new_run(data_dir)
    (d / "uploads").mkdir()
    docs = {}
    for name, blob in files.items():
        safe = Path(name).name  # strip any directory part
        if not safe.lower().endswith(".pdf") or not blob.startswith(b"%PDF"):
            raise ValueError(f"{safe!r} is not a PDF file")
        (d / "uploads" / safe).write_bytes(blob)
        docs[safe] = f"runs/{run_id}/uploads/{safe}"
    (d / "docs.json").write_text(json.dumps(docs, indent=1))
    info = extract_facts(data_dir, run_id, classifier)
    rep = generate_report(data_dir, run_id)
    return {"run_id": run_id, "findings": store.load_findings(d), "warnings": info["warnings"],
            "report_html": (Path(data_dir) / rep["report"]).read_text(encoding="utf-8")}


def draft_rfi(data_dir: Path, run_id: str, recipient: str = "Structural Engineer of Record (SEOR)") -> str:
    from .llm.arbitrator import draft_rfi as _draft_rfi
    d = store.run_dir(data_dir, run_id)
    findings = store.load_findings(d)
    return _draft_rfi(findings, project_id=f"RUN-{run_id}", recipient=recipient)


def evaluate_arbitration(data_dir: Path, run_id: str) -> dict:
    from .llm.arbitrator import evaluate_arbitration as _eval_arb
    d = store.run_dir(data_dir, run_id)
    findings = store.load_findings(d)
    return _eval_arb(findings)

"""Canvas image serving, patch cropping, DIQA assessment, and neural restoration forensics routes."""

from __future__ import annotations

import base64
import os
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel

from ... import store
from ... import workflow as W
from ...core.quality import assess_patch_fidelity
from ...core.schemas import BBox
from ...core.security import resolve_inside
from ...ml.patches import CLASSES, letterbox
from ...render.degrade import degrade as apply_degrade
from ...render.raster import crop, rasterize

router = APIRouter(prefix="/api/canvas", tags=["canvas"])

DATA_DIR = Path(os.environ.get("SPECMISMATCH_DATA_DIR", Path(__file__).resolve().parents[4] / "data"))


def _resolve_sheet_pdf(d: Path, doc_id: str) -> Path:
    try:
        return W._pdf(DATA_DIR, d, doc_id)
    except Exception:
        # Allow serving live proposed Auto-Fix PDFs generated inside run_dir
        safe_name = Path(doc_id).name
        cand = resolve_inside(d, safe_name, suffixes={".pdf"})
        if cand.is_file():
            return cand
        raise


@router.get("/meta/{run_id}/{doc_id}")
async def get_sheet_metadata(run_id: str, doc_id: str) -> dict[str, Any]:
    """Return page count and exact PDF-point dimensions per page (A4, A1, ARCH D)."""
    try:
        d = store.run_dir(DATA_DIR, run_id)
        pdf_path = _resolve_sheet_pdf(d, doc_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=f"Sheet not found: {exc}")

    import pymupdf
    doc = pymupdf.open(str(pdf_path))
    try:
        pages = [
            {
                "page_num": i + 1,
                "width_pt": round(float(pg.rect.width), 2),
                "height_pt": round(float(pg.rect.height), 2),
            }
            for i, pg in enumerate(doc)
        ]
    finally:
        doc.close()

    return {"run_id": run_id, "doc_id": doc_id, "page_count": len(pages), "pages": pages}


@router.get("/sheet/{run_id}/{doc_id}")
async def get_sheet_image(
    run_id: str,
    doc_id: str,
    page: int = Query(1, ge=1),
    dpi: int = 150,
    preprocess_method: str = "none",
) -> Response:
    """Render and return high-DPI sheet raster image (PNG) for any page & sheet size."""
    try:
        d = store.run_dir(DATA_DIR, run_id)
        pdf_path = _resolve_sheet_pdf(d, doc_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=f"Sheet not found: {exc}")

    import pymupdf
    doc = pymupdf.open(str(pdf_path))
    try:
        p_idx = min(max(0, page - 1), len(doc) - 1)
        w_pt = float(doc[p_idx].rect.width)
        # Keep A1/ARCH-D rasterization crisp and fast (~2400px wide)
        eff_dpi = min(dpi, 96) if w_pt > 1600 else dpi
    finally:
        doc.close()

    img = rasterize(pdf_path, dpi=eff_dpi, page=p_idx)
    if preprocess_method != "none":
        from ...preprocess import METHODS, preprocess
        if preprocess_method in METHODS:
            img = preprocess(img, preprocess_method)

    success, encoded = cv2.imencode(".png", img)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to encode sheet image")

    return Response(content=encoded.tobytes(), media_type="image/png")


@router.get("/crop/{run_id}/{doc_id}")
async def get_crop_image(
    run_id: str,
    doc_id: str,
    x1: float = Query(...),
    y1: float = Query(...),
    x2: float = Query(...),
    y2: float = Query(...),
    page: int = Query(1, ge=1),
    dpi: int = 200,
) -> Response:
    """Return a cropped, magnified evidence patch for the loupe or side-by-side card."""
    try:
        d = store.run_dir(DATA_DIR, run_id)
        pdf_path = _resolve_sheet_pdf(d, doc_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=f"Sheet not found: {exc}")

    box = BBox(x1=x1, y1=y1, x2=x2, y2=y2)
    img = rasterize(pdf_path, dpi=dpi, page=max(0, page - 1))
    patch = crop(img, box, dpi, pad=4)

    success, encoded = cv2.imencode(".png", patch)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to encode crop")

    return Response(content=encoded.tobytes(), media_type="image/png")


@router.get("/diqa/{run_id}/{doc_id}")
async def get_patch_diqa(
    run_id: str,
    doc_id: str,
    x1: float | None = Query(None),
    y1: float | None = Query(None),
    x2: float | None = Query(None),
    y2: float | None = Query(None),
    dpi: int = 200,
) -> dict[str, Any]:
    """Compute live OpenCV DIQA metrics (VoL blur, contrast, DPI, abstention status) for sheet or crop."""
    try:
        d = store.run_dir(DATA_DIR, run_id)
        pdf_path = _resolve_sheet_pdf(d, doc_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=f"Sheet not found: {exc}")

    img = rasterize(pdf_path, dpi=dpi)
    if x1 is not None and y1 is not None and x2 is not None and y2 is not None and x2 > x1 and y2 > y1:
        patch = crop(img, BBox(x1=x1, y1=y1, x2=x2, y2=y2), dpi, pad=4)
    else:
        patch = img

    rep = assess_patch_fidelity(patch, dpi=float(dpi))
    return {
        "run_id": run_id,
        "doc_id": doc_id,
        **rep.model_dump(),
    }


class ForensicsRequest(BaseModel):
    run_id: str
    doc_id: str
    x1: float
    y1: float
    x2: float
    y2: float
    degrade_kind: str = "none"  # none | blur | noise | lowcontrast
    degrade_severity: int = 2
    restore_method: str = "dae"  # dae | vae | diffusion


def _to_b64_png(img: np.ndarray) -> str:
    ok, buf = cv2.imencode(".png", img)
    if not ok:
        return ""
    return "data:image/png;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


@router.post("/forensics")
async def run_patch_forensics(req: ForensicsRequest) -> dict[str, Any]:
    """Run controlled DIQA stress-test, calibrated CNN region classification, and safe restoration preview."""
    try:
        d = store.run_dir(DATA_DIR, req.run_id)
        pdf_path = _resolve_sheet_pdf(d, req.doc_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=f"Sheet not found: {exc}")

    img = rasterize(pdf_path, dpi=200)
    patch = crop(img, BBox(x1=req.x1, y1=req.y1, x2=req.x2, y2=req.y2), 200, pad=6)

    stressed = patch
    if req.degrade_kind in ("blur", "noise", "lowcontrast") and req.degrade_severity > 0:
        stressed = apply_degrade(patch, req.degrade_kind, int(req.degrade_severity), seed=42)[0]

    diqa = assess_patch_fidelity(stressed, dpi=200.0)

    # Try loading calibrated CNN weights if available
    cnn_probs: dict[str, float] = {}
    cnn_pred = "unavailable"
    cnn_conf = 0.0
    models_dir = Path(DATA_DIR).resolve().parent / "models"
    cnn_path = models_dir / "cnn.pt"
    if cnn_path.is_file():
        try:
            from ...ml import cnn as cnn_mod
            model = cnn_mod.load(cnn_path)
            probs = cnn_mod.predict_proba(model, np.stack([letterbox(stressed)]))[0]
            cnn_probs = {cls: round(float(p), 4) for cls, p in zip(CLASSES, probs)}
            top_idx = int(np.argmax(probs))
            cnn_pred = CLASSES[top_idx]
            cnn_conf = round(float(probs[top_idx]), 4)
        except Exception:
            pass

    # Optional visual-only neural restoration preview (DAE / VAE / DocDiff)
    restored_b64 = ""
    restored_used = "none"
    method = req.restore_method.lower()
    try:
        if method == "diffusion" and (models_dir / "docdiff").is_dir():
            from ...restore.docdiff import DocDiffRestorer
            rest = DocDiffRestorer(str(models_dir / "docdiff"), device="cpu", mode="init").restore(stressed)
            restored_b64 = _to_b64_png(rest)
            restored_used = "docdiff-init"
        elif method in ("dae", "vae") and (models_dir / f"{method}.pt").is_file():
            from ...ml import autoencoder as ae_mod
            fn = ae_mod.make_restorer(ae_mod.load(models_dir / f"{method}.pt"))
            rest = fn(stressed)
            restored_b64 = _to_b64_png(rest)
            restored_used = method
    except Exception:
        pass

    abstention_triggered = diqa.is_blurry or (cnn_conf > 0 and cnn_conf < 0.70)

    return {
        "diqa": diqa.model_dump(),
        "abstention_triggered": abstention_triggered,
        "abstention_reason": (
            f"Zero-Fabrication Guardrail Activated: {'Blur VoL=' + str(diqa.vol_score) + ' < 60' if diqa.is_blurry else 'CNN confidence ' + str(round(cnn_conf*100,1)) + '% < 70%'}"
            if abstention_triggered
            else "Pass: High optical sharpness and calibrated confidence."
        ),
        "cnn_prediction": cnn_pred,
        "cnn_confidence": cnn_conf,
        "cnn_probabilities": cnn_probs,
        "restoration_method": restored_used,
        "restoration_warning": "Visual preview only — neural restoration NEVER feeds deterministic rules (DocDiff broken rate can exceed 80% under blur).",
        "original_crop_b64": _to_b64_png(patch),
        "stressed_crop_b64": _to_b64_png(stressed),
        "restored_crop_b64": restored_b64,
    }

"""Self-contained HTML evidence report (one file, no network). Every finding shows the page crop
with the cited box outlined, the extracted text, the confidence and the document it came from.
The report never approves anything: its job is to put the evidence in front of a person."""

from __future__ import annotations

import base64
import html
from datetime import datetime, timezone

import cv2
import numpy as np

from .core.schemas import Fact, Finding, FindingType
from .render.raster import crop

TITLES = {
    FindingType.DIMENSION_CONFLICT: "Dimensions differ between documents",
    FindingType.UNRESOLVED_REFERENCE: "Beam is referenced but not defined",
    FindingType.REVISION_INCONSISTENCY: "Revision differs from the register",
    FindingType.REVISION_UNVERIFIABLE: "Revision cannot be checked (no register)",
    FindingType.UNRESOLVED_MATCH: "An ID could not be matched",
    FindingType.UNIT_AMBIGUITY: "Unit is missing or unclear",
    FindingType.MATERIAL_CONFLICT: "Material grade differs between documents",
    FindingType.QUANTITY_DISCREPANCY: "Quantity differs between drawing and BOQ",
    FindingType.SPECIFICATION_GAP: "Required specification clause not found",
    FindingType.COMPLETENESS_MISSING: "Required document type is missing",
}
LOW_CONF = 0.6

CSS = """
:root{--ink:#16232b;--mute:#5b6b74;--paper:#fbfcfc;--panel:#fff;--rule:#cfd8dd;--mark:#b3195a;--warn:#8a5a00;--warnbg:#fff4d6}
@media (prefers-color-scheme:dark){:root{--ink:#e6edf0;--mute:#9db0ba;--paper:#10181d;--panel:#16222a;--rule:#2d3e48;--mark:#ff6fa5;--warn:#f2c76b;--warnbg:#3a2f12}}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:62rem;margin:0 auto;padding:2rem 1rem 4rem}
h1{font:600 1.75rem/1.2 Georgia,"Times New Roman",serif;margin:0 0 .25rem}
.sub{color:var(--mute);margin:0 0 1.25rem}
.notice{border-left:4px solid var(--mark);background:var(--panel);padding:.75rem 1rem;margin:1rem 0 2rem;border-radius:0 6px 6px 0}
.sum{display:flex;gap:.5rem;flex-wrap:wrap;margin:0 0 2rem;padding:0;list-style:none}
.sum li{border:1px solid var(--rule);background:var(--panel);padding:.35rem .75rem;border-radius:999px}
.sum b{font-variant-numeric:tabular-nums}
article{border:1px solid var(--rule);background:var(--panel);border-radius:8px;padding:1.25rem;margin:0 0 1.5rem}
article h2{font-size:1.15rem;margin:0 0 .25rem}
.id{color:var(--mute);font-size:.85rem;margin:0 0 .75rem}
.tag{display:inline-block;background:var(--warnbg);color:var(--warn);font-size:.8rem;padding:.1rem .5rem;border-radius:4px;margin-left:.5rem}
.ev{display:grid;grid-template-columns:repeat(auto-fit,minmax(18rem,1fr));gap:1rem;margin-top:1rem}
figure{margin:0;border:1px solid var(--rule);border-radius:6px;overflow:hidden}
figure img{display:block;width:100%;height:auto;background:#fff;image-rendering:auto}
figcaption{padding:.5rem .75rem;font-size:.9rem}
figcaption code{font:600 .95rem ui-monospace,Consolas,monospace}
.meta{color:var(--mute);display:block}
footer{color:var(--mute);font-size:.9rem;margin-top:2rem}
:focus-visible{outline:3px solid var(--mark);outline-offset:2px}
"""


def evidence_png(page: np.ndarray, dpi: int, fact: Fact, pad_pt: float = 24.0) -> str | None:
    """Crop around the cited box, outline the box, return a base64 PNG (or None if no box)."""
    bb = fact.provenance.bbox
    if bb is None:
        return None
    from .core.schemas import BBox
    ctx = BBox(x1=max(bb.x1 - pad_pt * 3, 0), y1=max(bb.y1 - pad_pt, 0), x2=bb.x2 + pad_pt * 3, y2=bb.y2 + pad_pt)
    img = cv2.cvtColor(crop(page, ctx, dpi, 0), cv2.COLOR_GRAY2BGR) if page.ndim == 2 else crop(page, ctx, dpi, 0)
    s = dpi / 72.0
    p1 = (int((bb.x1 - ctx.x1) * s) - 3, int((bb.y1 - ctx.y1) * s) - 3)
    p2 = (int((bb.x2 - ctx.x1) * s) + 3, int((bb.y2 - ctx.y1) * s) + 3)
    cv2.rectangle(img, p1, p2, (90, 25, 179), 2)  # BGR of the report's mark colour
    ok, buf = cv2.imencode(".png", img)
    return base64.b64encode(buf.tobytes()).decode() if ok else None


def _fact_figure(f: Fact, pages: dict[str, tuple[np.ndarray, int]]) -> str:
    e = html.escape
    pv = f.provenance
    png = evidence_png(*pages[pv.doc_id], f) if pv.doc_id in pages else None
    conf = pv.ocr_confidence
    img = f'<img alt="Crop of {e(pv.doc_id)} page {pv.page} with the reading outlined" src="data:image/png;base64,{png}">' if png else ""
    low = ' <span class="tag">low confidence</span>' if conf is not None and conf < LOW_CONF else ""
    what = f"{f.prop.value}" + (f" of {e(str(f.component_id))}" if f.component_id else "")
    val = "" if f.value is None else f" = {e(str(f.value))}{(' ' + e(f.unit)) if f.unit else ''}"
    return (f"<figure>{img}<figcaption><code>{e(f.raw_text or '')}</code>{low}"
            f'<span class="meta">{e(what)}{val}</span>'
            f'<span class="meta">{e(pv.doc_id)}, page {pv.page}'
            f"{'' if conf is None else f', confidence {conf:.2f}'}</span></figcaption></figure>")


def build_report(findings: list[Finding], pages: dict[str, tuple[np.ndarray, int]], title: str = "Consistency review",
                 warnings: list[str] | None = None, project: str = "") -> str:
    """pages: doc_id -> (grayscale page image, dpi). Returns the full HTML document as a string."""
    e = html.escape
    counts: dict[str, int] = {}
    for f in findings:
        counts[f.type.value] = counts.get(f.type.value, 0) + 1
    chips = "".join(f"<li><b>{n}</b> {e(TITLES[FindingType(k)].lower())}</li>" for k, n in counts.items()) \
        or "<li>No potential mismatches were flagged.</li>"
    body = []
    for f in findings:
        figs = "".join(_fact_figure(x, pages) for x in f.evidence)
        low = ' <span class="tag">check the reading</span>' if f.low_confidence else ""
        body.append(f'<article><h2>{e(TITLES[f.type])}{low}</h2><p class="id">{e(f.subject)} &middot; {e(f.finding_id)}</p>'
                    f"<p>{e(f.message)}</p><div class=\"ev\">{figs}</div></article>")
    warn = "".join(f"<li>{e(w)}</li>" for w in (warnings or []))
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><style>{CSS}</style></head><body><main>
<h1>{e(title)}</h1><p class="sub">{e(project)} {'&middot; ' if project else ''}{stamp}</p>
<p class="notice"><strong>For human review.</strong> These are potential inconsistencies found by comparing what was read
from your documents. Nothing here is approved, certified or checked against a design code. A person must open the
source documents and decide.</p>
<ul class="sum">{chips}</ul>
{''.join(body)}
{f'<h2>Limits of this run</h2><ul>{warn}</ul>' if warn else ''}
<footer>Each outlined box is where the value was read. Readings marked low confidence may be wrong: look at the crop.</footer>
</main></body></html>"""


# ---------------------------------------------------------------------------
# Phase 4 — CSV report builder
# ---------------------------------------------------------------------------

def build_csv_report(findings: list[Finding],
                     review_states: dict[str, str] | None = None) -> str:
    """Build a CSV-formatted findings report.

    Args:
        findings: list of Finding objects
        review_states: optional dict mapping finding_id → review_state string

    Returns:
        CSV string (UTF-8, comma-separated with headers).
    """
    import csv
    import io

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "finding_id", "type", "severity", "project_id", "subject", "message",
        "low_confidence", "review_state",
        "evidence_doc_1", "evidence_page_1", "evidence_doc_2", "evidence_page_2",
    ])

    for f in findings:
        ev = f.evidence
        doc1 = ev[0].provenance.doc_id if len(ev) > 0 else ""
        pag1 = ev[0].provenance.page if len(ev) > 0 else ""
        doc2 = ev[1].provenance.doc_id if len(ev) > 1 else ""
        pag2 = ev[1].provenance.page if len(ev) > 1 else ""

        # Severity heuristic
        severity = "high" if f.type in (
            FindingType.DIMENSION_CONFLICT, FindingType.REVISION_INCONSISTENCY,
            FindingType.MATERIAL_CONFLICT
        ) else "medium" if f.type in (
            FindingType.UNRESOLVED_REFERENCE, FindingType.QUANTITY_DISCREPANCY,
            FindingType.SPECIFICATION_GAP
        ) else "low"

        state = (review_states or {}).get(f.finding_id, "needs_human_review")

        writer.writerow([
            f.finding_id, f.type.value, severity, f.project_id, f.subject,
            f.message, f.low_confidence, state, doc1, pag1, doc2, pag2,
        ])

    return output.getvalue()

"""Generate 5 Full-Fledged, Unscanned Born-Digital Vector Blueprint Packages (A1 / ARCH-D, Multi-Page, DXF + PDF).

Suites generated into <out_dir>/<suite_id>/:
  1. MegaBay-A1-Structural    - A1 6x5 column grid, 90-deg N-S girders, 45-deg X-bracing, leader lines, core wall, BOQ
  2. Hybrid-DXF-PDF-Twin      - Paired multi-layer AutoCAD .dxf + plotted .pdf with intentional CAD-vs-PDF plot drift
  3. PermitArch-Egress-Loop   - A1 architectural egress plan with wall polygons, 90-deg door swings & 1040mm corridor pinch
  4. MultiPage-Detail-Set     - 4-page single PDF (1:100 plan, 1:20 enlarged section, 1:50 elevation, multi-section schedule)
  5. Adversarial-Vector-Bench - Dense hatch overlaps, 270-deg text, 1'-8" vs 508mm equivalence, W16x36 AISC & missing units

Run:
    python scripts/generate_full_blueprints.py
"""

from __future__ import annotations

import csv
import json
import math
import os
from pathlib import Path
from typing import Any

import ezdxf
from reportlab.pdfgen.canvas import Canvas

A1_W, A1_H = 2384.0, 1684.0       # ISO A1 Landscape (841 x 594 mm)
ARCH_D_W, ARCH_D_H = 2592.0, 1728.0  # ARCH D Landscape (36" x 24")

FULL_SUITES_META: list[dict[str, Any]] = [
    {
        "suite_id": "MegaBay-A1-Structural",
        "title": "MegaBay A1 Multi-Bay Framing + Leader Lines + 90°/45° Members",
        "sheet_size": "ISO A1 (2384×1684 pt)",
        "challenge": "Rotated 90°/45° callouts, polyline leaders, core opening, 1'-8\"==508mm, & hidden girder depth delta",
        "expected_conflicts": ["B08:depth", "B19:depth", "B24"],
    },
    {
        "suite_id": "Hybrid-DXF-PDF-Twin",
        "title": "Hybrid CAD DXF vs Plotted PDF Synchronization Twin",
        "sheet_size": "ISO A1 (2384×1684 pt)",
        "challenge": "Master .dxf updated B14 to 700mm, but tender .pdf plot was left stale at 550mm (Plot Drift)",
        "expected_conflicts": ["B14:depth", "PLOT_DESYNC:B14"],
    },
    {
        "suite_id": "PermitArch-Egress-Loop",
        "title": "PermitArch Closed-Loop Corridor & Door Swing Egress Plan",
        "sheet_size": "ARCH D (2592×1728 pt)",
        "challenge": "Shapely vector corridor necks to 1040mm (<44\" IBC 1020.2) + 760mm door (<32\" IBC 1010.1.1)",
        "expected_conflicts": ["CORR-NORTH:width", "D-104:width"],
    },
    {
        "suite_id": "MultiPage-Detail-Set",
        "title": "4-Page Multi-Scale Cross-Referenced Structural Set",
        "sheet_size": "ARCH D (4 Pages)",
        "challenge": "Page 1 (1:100) Plan vs Page 2 (1:20) Enlarged Joint Section mismatch on B05 (600mm vs 650mm)",
        "expected_conflicts": ["B05:depth"],
    },
    {
        "suite_id": "Adversarial-Vector-Bench",
        "title": "Adversarial Vector Torture (Hatching, 270°, ft-in, AISC, Missing Unit)",
        "sheet_size": "ISO A1 (2384×1684 pt)",
        "challenge": "Hatching over text, 270° tags, 1'-8\"==508mm equivalence, W16x36 AISC & UNIT_AMBIGUITY on B09",
        "expected_conflicts": ["B09:depth"],
    },
    {
        "suite_id": "ArchLayout-D1-Apartment",
        "title": "Architectural Floorplan (Dual-Unit mm[in], Door Arcs, LEGENDS & Area Rollup)",
        "sheet_size": "ARCH D (2592×1728 pt)",
        "challenge": "Dual-unit 4330 [170 1/2\"] vs 4390 [170 1/2\"], LEGENDS Sill+Win+Drop > Ceiling, Chain Closure & Room Area",
        "expected_conflicts": ["LEGEND_ENVELOPE:CEILING", "CHAIN_CLOSURE:NORTH-WALL", "ROOM_AREA:MASTER BEDROOM"],
    },
]


def _draw_a1_titleblock(c: Canvas, w: float, h: float, proj: str, sheet_no: str, title: str, rev: str, unit_note: str) -> None:
    """Draw a realistic right/bottom engineering titleblock border."""
    m = 36.0
    c.setLineWidth(2.0)
    c.rect(m, m, w - 2 * m, h - 2 * m)
    c.setLineWidth(1.0)
    c.rect(m + 6, m + 6, w - 2 * m - 12, h - 2 * m - 12)

    # Titleblock box bottom-right
    tb_w, tb_h = 540.0, 120.0
    tx, ty = w - m - 6 - tb_w, m + 6
    c.setFillGray(0.96)
    c.rect(tx, ty, tb_w, tb_h, fill=1, stroke=1)
    c.setFillGray(0.0)
    c.line(tx, ty + 40, tx + tb_w, ty + 40)
    c.line(tx, ty + 80, tx + tb_w, ty + 80)
    c.line(tx + 360, ty, tx + 360, ty + 80)

    c.setFont("Helvetica-Bold", 14)
    c.drawString(tx + 14, ty + 94, f"PROJECT: {proj}  |  {title}")
    c.setFont("Helvetica-Bold", 12)
    c.drawString(tx + 14, ty + 54, f"SHEET: {sheet_no}")
    c.drawString(tx + 375, ty + 54, f"REV {rev}")
    c.setFont("Helvetica", 11)
    c.drawString(tx + 14, ty + 16, unit_note)
    c.drawString(tx + 375, ty + 16, "SCALE: AS NOTED")

    # General Notes strip bottom-left
    c.setFont("Helvetica-Bold", 9)
    c.drawString(m + 18, m + 42, "GENERAL STRUCTURAL NOTES (U.N.O.): ALL CONCRETE f'c = 35 MPa. STEEL ASTM A992.")
    c.setFont("Helvetica", 8)
    c.drawString(m + 18, m + 26, "VERIFY ALL DIMENSIONS ON SITE PRIOR TO FABRICATION. TYP. = TYPICAL.")


def _draw_rotated_text(c: Canvas, x: float, y: float, text: str, angle: float = 0.0, font: str = "Helvetica-Bold", size: float = 11.0) -> None:
    c.saveState()
    c.translate(x, y)
    c.rotate(angle)
    c.setFont(font, size)
    c.drawCentredString(0, 0, text)
    c.restoreState()


def _draw_leader_callout(c: Canvas, target_x: float, target_y: float, label_x: float, label_y: float, text: str) -> None:
    """Draw a vector leader polyline with arrowhead connecting a floating label to a member."""
    c.setLineWidth(0.9)
    elbow_x = label_x - 35 if label_x > target_x else label_x + 35
    c.line(target_x, target_y, elbow_x, label_y)
    c.line(elbow_x, label_y, label_x, label_y)
    # Arrowhead at target
    ang = math.atan2(label_y - target_y, elbow_x - target_x)
    ah = 8.0
    c.line(target_x, target_y, target_x + ah * math.cos(ang + 0.35), target_y + ah * math.sin(ang + 0.35))
    c.line(target_x, target_y, target_x + ah * math.cos(ang - 0.35), target_y + ah * math.sin(ang - 0.35))
    c.setFont("Helvetica-Bold", 10)
    c.drawString(label_x + (6 if label_x > target_x else -75), label_y - 3, text)


def _write_schedule_pdf(path: Path, title: str, unit: str, rev: str, rows: list[tuple[str, str, str, str]], pagesize: tuple[float, float] = (841.89, 595.28)) -> None:
    c = Canvas(str(path), pagesize=pagesize, invariant=1)
    w, h = pagesize
    c.setFont("Helvetica-Bold", 15)
    c.drawString(50, h - 50, title)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(w - 150, h - 50, f"REV {rev}")

    headers = ["Beam ID", f"Width ({unit})", f"Depth ({unit})", "Remarks"]
    xs = [60, 180, 320, 460]
    y = h - 90
    c.setFillGray(0.88)
    c.rect(50, y - 6, 620, 22, fill=1, stroke=1)
    c.setFillGray(0.0)
    c.setFont("Helvetica-Bold", 10)
    for hx, htxt in zip(xs, headers):
        c.drawString(hx, y, htxt)

    c.setFont("Helvetica", 10)
    for idx, (bid, bw, bd, rem) in enumerate(rows):
        y -= 20
        if y < 60:
            c.showPage()
            y = h - 70
            c.setFont("Helvetica-Bold", 10)
            for hx, htxt in zip(xs, headers):
                c.drawString(hx, y, htxt)
            y -= 20
            c.setFont("Helvetica", 10)
        c.rect(50, y - 6, 620, 20, fill=0, stroke=1)
        for hx, val in zip(xs, (bid, bw, bd, rem)):
            c.drawString(hx, y, val)
    c.showPage()
    c.save()


def _write_register_pdf(path: Path, entries: list[tuple[str, str]]) -> None:
    c = Canvas(str(path), pagesize=(841.89, 595.28), invariant=1)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(50, 540, "PROJECT DOCUMENT REVISION REGISTER")
    c.setFont("Helvetica-Bold", 10)
    c.drawString(50, 505, "Document")
    c.drawString(300, 505, "Revision")
    c.drawString(420, 505, "Status")
    y = 480
    c.setFont("Helvetica", 10)
    for doc_name, rev in entries:
        c.rect(45, y - 6, 520, 20)
        c.drawString(50, y, doc_name)
        c.drawString(300, y, rev)
        c.drawString(420, y, "APPROVED")
        y -= 22
    c.showPage()
    c.save()


def build_megabay_suite(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    draw_pdf = out_dir / "S-101_Framing_Plan.pdf"
    c = Canvas(str(draw_pdf), pagesize=(A1_W, A1_H), invariant=1)
    _draw_a1_titleblock(c, A1_W, A1_H, "MEGA-TOWER-A1", "S-101", "LEVEL 04 STRUCTURAL FRAMING PLAN", "R1", "DIMENSIONS IN mm")

    # Grid A-F (X) and 1-5 (Y)
    gx = [240 + i * 360 for i in range(6)]
    gy = [260 + j * 290 for j in range(5)]
    c.setDash([10, 4, 2, 4])
    c.setLineWidth(0.5)
    for idx, x in enumerate(gx):
        c.line(x, gy[0] - 50, x, gy[-1] + 70)
        c.setDash()
        c.circle(x, gy[-1] + 92, 18)
        _draw_rotated_text(c, x, gy[-1] + 88, chr(65 + idx), size=12)
        c.setDash([10, 4, 2, 4])
    for jdx, y in enumerate(gy):
        c.line(gx[0] - 50, y, gx[-1] + 50, y)
        c.setDash()
        c.circle(gx[0] - 72, y, 18)
        _draw_rotated_text(c, gx[0] - 72, y - 4, str(jdx + 1), size=12)
        c.setDash([10, 4, 2, 4])
    c.setDash()

    # Column squares + Elevator core wall loop
    c.setLineWidth(1.8)
    for x in gx:
        for y in gy:
            c.rect(x - 10, y - 10, 20, 20, fill=1)
    c.setFillGray(0.82)
    c.rect(gx[2] + 40, gy[1] + 40, 280, 210, fill=1, stroke=1)
    c.setFillGray(0.0)
    _draw_rotated_text(c, gx[2] + 180, gy[1] + 145, "ELEVATOR CORE OPENING", size=11)

    # Horizontal & Vertical Structural Beams (B01..B24)
    sched_rows: list[tuple[str, str, str, str]] = []
    boq_rows: list[list[Any]] = []
    b_idx = 1
    # Horizontal girders
    for j in range(5):
        for i in range(5):
            if j == 1 and i == 2:
                continue  # inside core opening
            bid = f"B{b_idx:02d}"
            w, d = (300, 600) if j % 2 == 0 else (250, 500)
            x1, x2, y = gx[i] + 12, gx[i + 1] - 12, gy[j]
            c.setLineWidth(2.6)
            c.line(x1, y, x2, y)
            mx = (x1 + x2) / 2.0
            if b_idx == 12:
                # Leader-line floating callout test
                _draw_leader_callout(c, mx, y, mx + 30, y + 48, f"{bid} 300 x 600")
            elif b_idx == 14:
                # Imperial compound ft-in positive control (1'-8" = 508mm)
                _draw_rotated_text(c, mx, y + 14, bid, size=10)
                _draw_rotated_text(c, mx, y - 16, "250 x 508", size=9)
            else:
                _draw_rotated_text(c, mx, y + 14, bid, size=10)
                _draw_rotated_text(c, mx, y - 16, f"{w} x {d}", size=9)

            sd = 700 if bid == "B08" else d  # Inject hidden mismatch on B08
            if bid != "B24":  # Omit B24 from schedule
                sched_rows.append((bid, str(w), "1'-8\"" if b_idx == 14 else str(sd), "PRIMARY GIRDER"))
            boq_rows.append([bid, f"Beam {bid}", 1, "ea", 1450.0, 1450.0])
            b_idx += 1

    # 90-degree vertical N-S girders (includes B19 vertical rotated mismatch!)
    for i in range(6):
        bid = f"B{b_idx:02d}"
        w, d = 350, 650
        x, y1, y2 = gx[i], gy[0] + 12, gy[1] - 12
        c.setLineWidth(2.6)
        c.line(x, y1, x, y2)
        my = (y1 + y2) / 2.0
        _draw_rotated_text(c, x - 16, my, bid, angle=90, size=10)
        _draw_rotated_text(c, x + 16, my, f"{w} x {d}", angle=90, size=9)
        sd = 750 if bid == "B19" else d  # Vertical 90-deg depth conflict
        sched_rows.append((bid, str(w), str(sd), "N-S VERTICAL GIRDER"))
        boq_rows.append([bid, f"Girder {bid}", 1, "ea", 1800.0, 1800.0])
        b_idx += 1

    # 45-degree lateral brace callout
    c.setLineWidth(1.4)
    c.line(gx[0], gy[2], gx[1], gy[3])
    _draw_rotated_text(c, (gx[0] + gx[1]) / 2 - 12, (gy[2] + gy[3]) / 2 + 12, "BR-01 200 x 200 (45 DEG)", angle=39, size=9)

    c.showPage()
    c.save()

    _write_schedule_pdf(out_dir / "S-501_Schedules.pdf", "MEGABAY STRUCTURAL BEAM SCHEDULE", "mm", "R1", sched_rows)
    _write_register_pdf(out_dir / "G-001_Register.pdf", [("S-101_Framing_Plan.pdf", "R1"), ("S-501_Schedules.pdf", "R1")])
    with open(out_dir / "BOQ_Structural.csv", "w", newline="", encoding="utf-8") as fh:
        wtr = csv.writer(fh)
        wtr.writerow(["item_code", "description", "quantity", "unit", "unit_rate", "total_amount"])
        wtr.writerows(boq_rows)


def build_hybrid_dxf_pdf_twin(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    # 1. Master CAD DXF updated to B14 = 700mm
    dxf_doc = ezdxf.new("R2010")
    for lname in ("S-GRID", "S-COLS", "S-BEAM", "S-DIMS", "S-ANNO"):
        dxf_doc.layers.add(lname)
    msp = dxf_doc.modelspace()

    beams = [("B11", 300, 500, 100, 300), ("B12", 300, 550, 400, 300), ("B13", 350, 600, 100, 150), ("B14", 350, 700, 400, 150)]
    for bid, w, d, bx, by in beams:
        msp.add_line((bx, by), (bx + 200, by), dxfattribs={"layer": "S-BEAM"})
        msp.add_text(bid, dxfattribs={"layer": "S-ANNO", "height": 10}).set_placement((bx + 90, by + 16))
        msp.add_text(f"{w} x {d}", dxfattribs={"layer": "S-DIMS", "height": 9}).set_placement((bx + 80, by - 16))
    dxf_doc.saveas(out_dir / "S-101_Master.dxf")

    # 2. Plotted PDF left STALE with B14 = 550mm (Plot Drift!)
    c = Canvas(str(out_dir / "S-101_Plot.pdf"), pagesize=(A1_W, A1_H), invariant=1)
    _draw_a1_titleblock(c, A1_W, A1_H, "CAD-TWIN", "S-101", "PLOTTED STRUCTURAL PLAN (STALE PLOT)", "R2", "DIMENSIONS IN mm")
    for bid, w, d, bx, by in beams:
        plot_d = 550 if bid == "B14" else d
        px, py = bx * 3.5 + 150, by * 3.5 + 150
        c.setLineWidth(2.4)
        c.line(px, py, px + 500, py)
        _draw_rotated_text(c, px + 250, py + 18, bid, size=12)
        _draw_rotated_text(c, px + 250, py - 20, f"{w} x {plot_d}", size=11)
    c.showPage()
    c.save()

    sched = [(bid, str(w), str(d), "SYNCED TO DXF") for bid, w, d, _, _ in beams]
    _write_schedule_pdf(out_dir / "S-501_Schedule.pdf", "BEAM SCHEDULE", "mm", "R2", sched)
    _write_register_pdf(out_dir / "G-001_Register.pdf", [("S-101_Plot.pdf", "R2"), ("S-501_Schedule.pdf", "R2")])


def build_permit_egress_loop(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    c = Canvas(str(out_dir / "A-101_Egress_Plan.pdf"), pagesize=(ARCH_D_W, ARCH_D_H), invariant=1)
    _draw_a1_titleblock(c, ARCH_D_W, ARCH_D_H, "EGRESS-ARCH", "A-101", "LEVEL 01 LIFE-SAFETY EGRESS PLAN", "R1", "DIMENSIONS IN mm")

    # Corridor walls loop with necking column shaft (1300mm -> 1040mm pinch!)
    c.setLineWidth(3.0)
    # Outer corridor top & bottom walls (scale: 1 pt = 4 mm roughly)
    c.rect(350, 950, 1400, 325)  # 325pt * 4 = 1300mm nominal corridor
    # Furred column shaft encroaching 65pt (260mm) -> leaves 260pt = 1040mm (< 44" = 1117.6mm IBC 1020.2!)
    c.setFillGray(0.75)
    c.rect(920, 950, 160, 65, fill=1, stroke=1)
    c.setFillGray(0.0)
    _draw_rotated_text(c, 1000, 1120, "CORR-NORTH: 1040 mm CLEAR AT SHAFT", size=12)

    # Door D-104 with 90-deg vector swing arc (760mm < 812.8mm IBC 1010.1.1)
    dx, dy, dr = 600, 950, 190
    c.setLineWidth(2.0)
    c.line(dx, dy, dx, dy - dr)
    c.setDash(4, 3)
    c.arc(dx - dr, dy - dr, dx + dr, dy + dr, startAng=270, extent=90)
    c.setDash()
    _draw_rotated_text(c, dx + 70, dy - 100, "D-104 (760 mm CLEAR)", size=11)

    c.showPage()
    c.save()
    _write_schedule_pdf(out_dir / "A-601_Door_Schedule.pdf", "EGRESS CORRIDOR & DOOR SCHEDULE", "mm", "R1", [
        ("CORR-NORTH", "1040", "2800", "IBC 1020.2 CORRIDOR"),
        ("D-104", "760", "2134", "IBC 1010.1.1 EXIT DOOR"),
    ])
    _write_register_pdf(out_dir / "G-001_Register.pdf", [("A-101_Egress_Plan.pdf", "R1"), ("A-601_Door_Schedule.pdf", "R1")])


def build_multipage_detail_set(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    c = Canvas(str(out_dir / "Structural_Set_Complete.pdf"), pagesize=(ARCH_D_W, ARCH_D_H), invariant=1)

    # Page 1: 1:100 Framing Plan
    _draw_a1_titleblock(c, ARCH_D_W, ARCH_D_H, "MULTI-PAGE", "S-101 (P1/4)", "FRAMING PLAN (SCALE 1:100)", "R1", "DIMENSIONS IN mm")
    for idx in range(1, 7):
        bid = f"B{idx:02d}"
        bx = 320 + (idx - 1) * 320
        by = 900
        c.setLineWidth(2.8)
        c.line(bx, by, bx + 220, by)
        _draw_rotated_text(c, bx + 110, by + 20, bid, size=12)
        _draw_rotated_text(c, bx + 110, by - 22, "300 x 600", size=11)
        if bid == "B05":
            _draw_leader_callout(c, bx + 110, by, bx + 130, by + 80, "SEE SECTION A/P2")
    c.showPage()

    # Page 2: 1:20 Enlarged Joint Section (Shows 300 x 650 for B05!)
    _draw_a1_titleblock(c, ARCH_D_W, ARCH_D_H, "MULTI-PAGE", "S-201 (P2/4)", "SECTION A/P2 ENLARGED BEAM B05 JOINT (1:20)", "R1", "DIMENSIONS IN mm")
    c.setLineWidth(3.0)
    c.rect(900, 650, 300, 650)
    _draw_rotated_text(c, 1050, 1340, "B05", size=16)
    _draw_rotated_text(c, 1050, 600, "300 x 650", size=15)
    c.showPage()

    # Page 3: 1:50 Transfer Elevation
    _draw_a1_titleblock(c, ARCH_D_W, ARCH_D_H, "MULTI-PAGE", "S-301 (P3/4)", "ELEVATION 1/P3 TRANSFER GIRDER (1:50)", "R1", "DIMENSIONS IN mm")
    c.rect(600, 750, 1200, 220)
    _draw_rotated_text(c, 1200, 860, "TYPICAL TRANSFER GIRDER ELEVATION", size=14)
    c.showPage()

    # Page 4: Schedule
    _draw_a1_titleblock(c, ARCH_D_W, ARCH_D_H, "MULTI-PAGE", "S-501 (P4/4)", "BEAM SCHEDULE", "R1", "DIMENSIONS IN mm")
    c.setFont("Helvetica-Bold", 14)
    c.drawString(200, 1400, "BEAM SCHEDULE")
    y = 1340
    for idx in range(1, 7):
        c.rect(200, y - 8, 600, 28)
        c.setFont("Helvetica", 12)
        c.drawString(220, y, f"B{idx:02d}")
        c.drawString(380, y, "300")
        c.drawString(560, y, "600")
        y -= 32
    c.showPage()
    c.save()
    _write_register_pdf(out_dir / "G-001_Register.pdf", [("Structural_Set_Complete.pdf", "R1")])


def build_adversarial_vector_bench(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    c = Canvas(str(out_dir / "S-101_Adversarial.pdf"), pagesize=(A1_W, A1_H), invariant=1)
    _draw_a1_titleblock(c, A1_W, A1_H, "ADVERSARIAL", "S-101", "DENSE HATCH + 270° + AISC + AMBIGUITY", "R1", "DIMENSIONS IN mm")

    # Cross-hatched slab zone overlapping text
    c.setStrokeGray(0.78)
    c.setLineWidth(0.5)
    for k in range(0, 600, 22):
        c.line(300 + k, 400, 300, 400 + k)
    c.setStrokeGray(0.0)

    # Beams B01, B10, B11, W16x36, B09 (missing unit ambiguity)
    c.setLineWidth(2.4)
    c.line(350, 900, 650, 900)
    _draw_rotated_text(c, 500, 920, "B01", size=11)
    _draw_rotated_text(c, 500, 880, "250 x 508", size=10)

    # 270-degree rotated beam B10
    c.line(850, 600, 850, 980)
    _draw_rotated_text(c, 830, 790, "B10", angle=270, size=11)
    _draw_rotated_text(c, 870, 790, "300 x 600", angle=270, size=10)

    # AISC steel beam B11
    c.line(1050, 900, 1380, 900)
    _draw_rotated_text(c, 1215, 920, "B11", size=11)
    _draw_rotated_text(c, 1215, 880, "W16x36", size=10)

    # Missing/ambiguous unit note callout B09
    c.line(1500, 900, 1800, 900)
    _draw_rotated_text(c, 1650, 920, "B09", size=11)
    _draw_rotated_text(c, 1650, 880, "300 x 750", size=10)

    c.showPage()
    c.save()

    _write_schedule_pdf(out_dir / "S-501_Schedule.pdf", "ADVERSARIAL BEAM SCHEDULE", "mm", "R1", [
        ("B01", "250", "1'-8\"", "FT-IN EQUIV TEST"),
        ("B10", "300", "600", "270 DEG MATCH"),
        ("B11", "178", "403", "W16x36 AISC"),
        ("B09", "300", "850", "DEPTH CONFLICT"),
    ])
    _write_register_pdf(out_dir / "G-001_Register.pdf", [("S-101_Adversarial.pdf", "R1"), ("S-501_Schedule.pdf", "R1")])


def build_arch_layout_apartment(out_dir: Path) -> None:
    """Suite 6: Full ARCH-D Residential Apartment Floorplan (hatched walls, door arcs, dual units, LEGENDS)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    w, h = ARCH_D_W, ARCH_D_H
    c = Canvas(str(out_dir / "A-101_ArchLayout_Apartment.pdf"), pagesize=(w, h))

    # Outer & interior double-line hatched concrete walls
    c.setStrokeGray(0.1)
    c.setFillGray(0.92)
    c.setLineWidth(2.4)
    c.rect(120, 220, 1880, 1280, stroke=1, fill=0)
    # Wall partitions
    c.setLineWidth(2.0)
    c.rect(120, 220, 1880, 28, stroke=1, fill=1)
    c.rect(120, 1472, 1880, 28, stroke=1, fill=1)
    c.rect(120, 220, 28, 1280, stroke=1, fill=1)
    c.rect(1972, 220, 28, 1280, stroke=1, fill=1)
    c.rect(980, 248, 22, 1224, stroke=1, fill=1)  # Central spine wall
    c.rect(148, 860, 832, 20, stroke=1, fill=1)   # Bedroom / Living divider
    c.rect(1002, 760, 970, 20, stroke=1, fill=1)  # Kitchen / Master divider

    # Door swing arcs
    c.setFillGray(1.0)
    c.setLineWidth(1.0)
    c.arc(930, 880, 1030, 980, startAng=90, extent=90)
    c.line(980, 880, 980, 930)
    c.arc(930, 580, 1030, 680, startAng=0, extent=90)

    # Furniture blocks (Master Bed, Dining Table, Sofa)
    c.setStrokeGray(0.35)
    c.rect(1320, 1020, 240, 260, stroke=1, fill=0)  # Master Bed
    c.ellipse(380, 1080, 620, 1240, stroke=1, fill=0)  # Dining Table
    c.rect(1240, 360, 320, 110, stroke=1, fill=0)   # Kitchen Island

    # Room Labels & L x W Area Specs
    c.setFillGray(0.05)
    _draw_rotated_text(c, 520, 1180, "LIVING ROOM 6.0 x 5.66 m (33.96 m2)", size=12)
    _draw_rotated_text(c, 520, 560, "STUDY 4.2 x 4.58 m (19.24 m2)", size=12)
    _draw_rotated_text(c, 1460, 1160, "MASTER BEDROOM 5.0 x 4.80 m (21.39 m2)", size=12)  # 24.0 vs 21.39 conflict
    _draw_rotated_text(c, 1460, 520, "KITCHEN / DINING 6.2 x 5.69 m (35.28 m2)", size=12)

    # Dual-unit & chain closure witness dimension lines
    c.setStrokeGray(0.25)
    c.setLineWidth(0.8)
    c.line(120, 1550, 2000, 1550)
    for tx in (120, 620, 1280, 2000):
        c.line(tx, 1538, tx, 1562)
    _draw_rotated_text(c, 370, 1572, '1520 [60"]', size=10)
    _draw_rotated_text(c, 950, 1572, '1405 [55 1/2"]', size=10)
    _draw_rotated_text(c, 1640, 1572, '1405 [55 1/2"]', size=10)
    _draw_rotated_text(c, 1060, 1610, 'CHAIN NORTH-WALL: 1520 + 1405 + 1405 = 4330 | OVERALL = 4450', size=10)

    # Right-hand vertical LEGENDS + Titleblock panel (like uploaded drawing)
    c.setStrokeGray(0.1)
    c.setLineWidth(1.5)
    c.rect(2060, 180, 460, 1420, stroke=1, fill=0)
    _draw_rotated_text(c, 2290, 1560, "LEGENDS & VERTICAL ENVELOPE", size=12)
    c.line(2060, 1535, 2520, 1535)
    c.setFont("Helvetica", 11)
    c.drawString(2085, 1490, "CEILING HEIGHT: 3000mm")
    c.drawString(2085, 1460, "WINDOW SILL HEIGHT: 620mm")
    c.drawString(2085, 1430, "WINDOW HIGHT: 2380mm")
    c.drawString(2085, 1400, "MAX DROP CEILING HEIGHT: 100mm")
    c.drawString(2085, 320, "PROJECT: 21223 CENTRAL PARK APT #53")
    c.drawString(2085, 285, "DRAWING NAME: FURNITURE & PARTITION LAYOUT")
    c.drawString(2085, 250, "SHEET: A-101  |  REV R1  |  DIMENSIONS IN mm")

    c.showPage()
    c.save()

    _write_register_pdf(out_dir / "G-001_Register.pdf", [("A-101_ArchLayout_Apartment.pdf", "R1")])


def generate_all(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    build_megabay_suite(root / "MegaBay-A1-Structural")
    build_hybrid_dxf_pdf_twin(root / "Hybrid-DXF-PDF-Twin")
    build_permit_egress_loop(root / "PermitArch-Egress-Loop")
    build_multipage_detail_set(root / "MultiPage-Detail-Set")
    build_adversarial_vector_bench(root / "Adversarial-Vector-Bench")
    build_arch_layout_apartment(root / "ArchLayout-D1-Apartment")

    (root / "suites_manifest.json").write_text(json.dumps(FULL_SUITES_META, indent=2), encoding="utf-8")
    return root


if __name__ == "__main__":
    data_dir = Path(os.environ.get("SPECMISMATCH_DATA_DIR", Path(__file__).resolve().parents[1] / "data"))
    out = generate_all(data_dir / "full_blueprints")
    print(f"Generated 5 full-fledged vector blueprint packages at: {out}")

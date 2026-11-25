"""Import open-source born-digital SVG vector CAD plans (ArchCAD / FloorPlanCAD) into vector PDF + DXF.

Usage:
    python scripts/import_vector_cad_benchmark.py --svg path/to/plan.svg --out data/external_vector/sample_01
    python scripts/import_vector_cad_benchmark.py --self-test
"""

from __future__ import annotations

import argparse
import xml.etree.ElementTree as ET
from pathlib import Path

import ezdxf
from reportlab.pdfgen.canvas import Canvas


def convert_svg_to_vector_pdf_and_dxf(svg_path: Path, out_dir: Path, doc_stem: str = "Plan") -> tuple[Path, Path]:
    """Parse SVG <line>, <rect>, and <text> primitives directly into born-digital vector PDF and AutoCAD DXF."""
    out_dir.mkdir(parents=True, exist_ok=True)
    tree = ET.parse(str(svg_path))
    root = tree.getroot()

    vb = root.attrib.get("viewBox", "0 0 1200 850").replace(",", " ").split()
    vb_w = float(vb[2]) if len(vb) == 4 else 1200.0
    vb_h = float(vb[3]) if len(vb) == 4 else 850.0

    pdf_path = out_dir / f"{doc_stem}.pdf"
    dxf_path = out_dir / f"{doc_stem}.dxf"

    c = Canvas(str(pdf_path), pagesize=(vb_w, vb_h), invariant=1)
    dxf = ezdxf.new("R2010")
    dxf.layers.add("ARCH-VECTORS")
    dxf.layers.add("ARCH-TEXT")
    msp = dxf.modelspace()

    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag == "line":
            x1, y1 = float(elem.attrib.get("x1", 0)), float(elem.attrib.get("y1", 0))
            x2, y2 = float(elem.attrib.get("x2", 0)), float(elem.attrib.get("y2", 0))
            c.line(x1, vb_h - y1, x2, vb_h - y2)
            msp.add_line((x1, vb_h - y1), (x2, vb_h - y2), dxfattribs={"layer": "ARCH-VECTORS"})
        elif tag == "rect":
            x, y = float(elem.attrib.get("x", 0)), float(elem.attrib.get("y", 0))
            w, h = float(elem.attrib.get("width", 0)), float(elem.attrib.get("height", 0))
            c.rect(x, vb_h - y - h, w, h)
            msp.add_lwpolyline(
                [(x, vb_h - y), (x + w, vb_h - y), (x + w, vb_h - y - h), (x, vb_h - y - h)],
                close=True,
                dxfattribs={"layer": "ARCH-VECTORS"},
            )
        elif tag == "text" and (elem.text or "").strip():
            x, y = float(elem.attrib.get("x", 0)), float(elem.attrib.get("y", 0))
            txt = elem.text.strip()
            c.setFont("Helvetica", 10)
            c.drawString(x, vb_h - y, txt)
            msp.add_text(txt, dxfattribs={"layer": "ARCH-TEXT", "height": 10}).set_placement((x, vb_h - y))

    c.showPage()
    c.save()
    dxf.saveas(str(dxf_path))
    return pdf_path, dxf_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert ArchCAD/FloorPlanCAD SVG into vector PDF + DXF")
    parser.add_argument("--svg", type=Path, help="Path to source SVG CAD file")
    parser.add_argument("--out", type=Path, default=Path("data/external_vector/sample_01"))
    parser.add_argument("--self-test", action="store_true", help="Run built-in SVG conversion test")
    args = parser.parse_args()

    if args.self_test:
        tmp_svg = args.out / "_selftest_floorplan.svg"
        args.out.mkdir(parents=True, exist_ok=True)
        tmp_svg.write_text(
            '<svg viewBox="0 0 1000 700" xmlns="http://www.w3.org/2000/svg">'
            '<rect x="100" y="100" width="800" height="500"/>'
            '<line x1="100" y1="350" x2="900" y2="350"/>'
            '<text x="480" y="340">B01</text>'
            '<text x="465" y="370">300 x 600</text>'
            '</svg>',
            encoding="utf-8",
        )
        pdf_p, dxf_p = convert_svg_to_vector_pdf_and_dxf(tmp_svg, args.out, "Imported_FloorPlan")
        print(f"[PASS] Self-test converted SVG -> PDF ({pdf_p}) & DXF ({dxf_p})")
    elif args.svg:
        pdf_p, dxf_p = convert_svg_to_vector_pdf_and_dxf(args.svg, args.out)
        print(f"Converted {args.svg} -> {pdf_p} and {dxf_p}")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()

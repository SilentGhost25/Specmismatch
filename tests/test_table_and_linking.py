import pytest
from specmismatch.core.schemas import BBox, DocType, Fact, LabelBox, Prop
from specmismatch.extract import _link_id, _link_unit, Read, facts_from_reads
from specmismatch.ocr import OcrResult
from specmismatch.ml.table_parser import parse_table_grid, TableRow


def test_spatial_linker_handles_id_above_and_below():
    # Beam ID centered at (100, 100)
    id_box = LabelBox(bbox=BBox(x1=90, y1=90, x2=110, y2=110), cls="beam_id", doc_id="plan", page=1, text="B101")
    id_read = Read(id_box, OcrResult("B101", 0.95))

    # Dimension just below the beam ID (cy = 130)
    dim_below = LabelBox(bbox=BBox(x1=80, y1=120, x2=120, y2=140), cls="dimension", doc_id="plan", page=1, text="450x200")
    dim_below_read = Read(dim_below, OcrResult("450x200", 0.90))

    owner = _link_id(dim_below_read, [id_read], DocType.DRAWING)
    assert owner is not None
    assert owner.label.text == "B101"

    # Dimension just above the beam ID (cy = 70)
    dim_above = LabelBox(bbox=BBox(x1=80, y1=60, x2=120, y2=80), cls="dimension", doc_id="plan", page=1, text="450x200")
    dim_above_read = Read(dim_above, OcrResult("450x200", 0.90))

    owner_above = _link_id(dim_above_read, [id_read], DocType.DRAWING)
    assert owner_above is not None
    assert owner_above.label.text == "B101"


def test_spatial_linker_schedule_row_overlap():
    id_box = LabelBox(bbox=BBox(x1=20, y1=100, x2=60, y2=120), cls="beam_id", doc_id="sched", page=1, text="B201")
    id_read = Read(id_box, OcrResult("B201", 0.98))

    dim_box = LabelBox(bbox=BBox(x1=100, y1=102, x2=160, y2=118), cls="dimension", doc_id="sched", page=1, text="600x300")
    dim_read = Read(dim_box, OcrResult("600x300", 0.95))

    owner = _link_id(dim_read, [id_read], DocType.SCHEDULE)
    assert owner is not None
    assert owner.label.text == "B201"


def test_table_parser_grid_extraction():
    # Simulated table cells: header row + 2 data rows
    cells = [
        {"bbox": BBox(x1=20, y1=20, x2=80, y2=40), "text": "Beam Mark"},
        {"bbox": BBox(x1=90, y1=20, x2=150, y2=40), "text": "b (mm)"},
        {"bbox": BBox(x1=160, y1=20, x2=220, y2=40), "text": "D (mm)"},

        {"bbox": BBox(x1=20, y1=50, x2=80, y2=70), "text": "B101"},
        {"bbox": BBox(x1=90, y1=50, x2=150, y2=70), "text": "250"},
        {"bbox": BBox(x1=160, y1=50, x2=220, y2=70), "text": "500"},

        {"bbox": BBox(x1=20, y1=80, x2=80, y2=100), "text": "B102"},
        {"bbox": BBox(x1=90, y1=80, x2=150, y2=100), "text": "300"},
        {"bbox": BBox(x1=160, y1=80, x2=220, y2=100), "text": "600"},
    ]

    table = parse_table_grid(cells)
    assert len(table.rows) == 2
    assert table.rows[0].beam_id == "B101"
    assert table.rows[0].width == 250.0
    assert table.rows[0].depth == 500.0
    assert table.rows[0].unit == "mm"

    assert table.rows[1].beam_id == "B102"
    assert table.rows[1].width == 300.0
    assert table.rows[1].depth == 600.0

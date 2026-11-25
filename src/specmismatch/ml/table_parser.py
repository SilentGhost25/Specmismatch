"""Table structure recognition for civil/structural schedules.

Supports deterministic geometric grid parsing for tabular beam schedules and revision registers,
with optional SLANet-ONNX lightweight parser integration.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from ..core.schemas import BBox
from ..parse import parse_beam_id, parse_dimension_pair, parse_number, parse_unit


@dataclass
class TableCell:
    bbox: BBox
    text: str
    conf: float = 1.0


@dataclass
class TableRow:
    row_idx: int
    beam_id: str | None = None
    width: float | None = None
    depth: float | None = None
    unit: str | None = None
    raw_cells: list[str] = field(default_factory=list)
    confidence: float = 1.0


@dataclass
class TableGrid:
    headers: list[str] = field(default_factory=list)
    rows: list[TableRow] = field(default_factory=list)


def _cy(b: BBox) -> float:
    return (b.y1 + b.y2) / 2.0


def _cx(b: BBox) -> float:
    return (b.x1 + b.x2) / 2.0


def parse_table_grid(cells: list[dict[str, Any]]) -> TableGrid:
    """Parse a list of cell dicts (each having 'bbox' and 'text') into a structured TableGrid.

    Identifies table columns, headers (Beam Mark, b, D, width, depth, unit notes),
    and aligns data rows deterministically.
    """
    if not cells:
        return TableGrid()

    # Convert to TableCell objects
    parsed_cells: list[TableCell] = []
    for c in cells:
        b = c["bbox"] if isinstance(c["bbox"], BBox) else BBox(**c["bbox"])
        txt = str(c.get("text", "")).strip()
        conf = float(c.get("conf", 1.0))
        parsed_cells.append(TableCell(bbox=b, text=txt, conf=conf))

    # Sort vertically by y-center
    parsed_cells.sort(key=lambda c: _cy(c.bbox))

    # Group into rows based on vertical proximity (tolerance 15 pts)
    grouped_rows: list[list[TableCell]] = []
    current_row: list[TableCell] = []
    current_y: float | None = None

    for cell in parsed_cells:
        cy = _cy(cell.bbox)
        if current_y is None or abs(cy - current_y) <= 15.0:
            current_row.append(cell)
            current_y = cy if current_y is None else (current_y + cy) / 2.0
        else:
            current_row.sort(key=lambda c: c.bbox.x1)
            grouped_rows.append(current_row)
            current_row = [cell]
            current_y = cy

    if current_row:
        current_row.sort(key=lambda c: c.bbox.x1)
        grouped_rows.append(current_row)

    if not grouped_rows:
        return TableGrid()

    # Find the header row (typically the first row containing keywords like mark, b, d, width, depth)
    header_idx = 0
    header_texts = [c.text for c in grouped_rows[0]]

    # Determine column semantic mapping based on header texts
    col_mapping: dict[int, str] = {}
    col_units: dict[int, str] = {}

    for idx, cell in enumerate(grouped_rows[header_idx]):
        txt = cell.text.lower()
        u = parse_unit(txt)
        if u:
            col_units[idx] = u

        if any(k in txt for k in ("mark", "beam", "id", "no")):
            col_mapping[idx] = "beam_id"
        elif re.search(r"\b(b|width|breadth)\b", txt) or "b (" in txt:
            col_mapping[idx] = "width"
        elif re.search(r"\b(d|depth)\b", txt) or "d (" in txt:
            col_mapping[idx] = "depth"
        elif "dim" in txt or "size" in txt:
            col_mapping[idx] = "dim_pair"

    data_rows: list[TableRow] = []
    default_unit = next(iter(col_units.values()), None)

    for r_idx, row in enumerate(grouped_rows[header_idx + 1:], start=1):
        raw_texts = [c.text for c in row]
        b_id: str | None = None
        w_val: float | None = None
        d_val: float | None = None
        row_unit: str | None = default_unit

        for c_idx, cell in enumerate(row):
            semantic = col_mapping.get(c_idx)
            c_text = cell.text.strip()
            if not c_text:
                continue

            # Check for unit inside cell or column header
            u = parse_unit(c_text) or col_units.get(c_idx)
            if u:
                row_unit = u

            if semantic == "beam_id" or (semantic is None and b_id is None and parse_beam_id(c_text)):
                b_id = parse_beam_id(c_text)
            elif semantic == "width":
                w_val = parse_number(c_text)
            elif semantic == "depth":
                d_val = parse_number(c_text)
            elif semantic == "dim_pair" or (re.search(r"\d+\s*[xX×]\s*\d+", c_text)):
                pair = parse_dimension_pair(c_text)
                if pair:
                    w_val, d_val = pair

        # If not explicitly mapped by header, infer from cells
        if b_id is None:
            for cell in row:
                found_id = parse_beam_id(cell.text)
                if found_id:
                    b_id = found_id
                    break

        # Table-aware prefix recovery for clipped cell text (e.g. '02' instead of 'B02')
        if b_id is not None and b_id.isdigit():
            dom_prefix = "B"
            for dr in data_rows:
                if dr.beam_id and re.match(r"^[A-Za-z]+", dr.beam_id):
                    dom_prefix = re.match(r"^[A-Za-z]+", dr.beam_id).group(0)
                    break
            b_id = f"{dom_prefix}{int(b_id):02d}"

        if b_id is not None or w_val is not None or d_val is not None:
            data_rows.append(TableRow(
                row_idx=r_idx,
                beam_id=b_id,
                width=w_val,
                depth=d_val,
                unit=row_unit,
                raw_cells=raw_texts,
                confidence=float(np.mean([c.conf for c in row])) if row else 1.0,
            ))

    return TableGrid(headers=header_texts, rows=data_rows)

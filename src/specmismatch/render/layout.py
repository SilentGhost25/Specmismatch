"""Layout families. Each family changes fonts, table style, title-block position and column order.

The family named in config `holdout_family` is never used for training (out-of-distribution test).
"""

from __future__ import annotations

from dataclasses import dataclass

PAGE_W, PAGE_H = 841.89, 595.28  # A4 landscape, points


@dataclass(frozen=True)
class Style:
    font: str
    bold: str
    fs: float  # base font size
    grid: bool  # full table grid, else horizontal rules only
    zebra: bool
    shade_header: bool
    tb: str  # title block strip position: "top" or "bottom"
    lw: float  # beam line weight
    extra_cols: bool  # schedule gets distractor columns (span, remarks)
    distract: bool  # drawing gets distractor span text next to each beam
    col_order: tuple[str, ...]


STYLES: dict[str, Style] = {
    "classic": Style("Helvetica", "Helvetica-Bold", 9, True, False, False, "bottom", 1.2, False,
                     False, ("id", "width", "depth")),
    "compact": Style("Helvetica", "Helvetica-Bold", 8, False, True, False, "top", 0.8, False,
                     False, ("id", "width", "depth")),
    "wide_table": Style("Times-Roman", "Times-Bold", 10, True, False, True, "bottom", 1.6, True,
                        False, ("id", "width", "depth")),
    "annotated": Style("Courier", "Courier-Bold", 8, True, False, False, "top", 1.0, False, True,
                       ("id", "width", "depth")),
    # Out-of-distribution family: slanted font, no grid, depth column BEFORE width.
    "ledger": Style("Helvetica-Oblique", "Helvetica-BoldOblique", 9, False, False, True, "top",
                    2.0, False, True, ("id", "depth", "width")),
}

TITLES = {"drawing": "STRUCTURAL FRAMING PLAN", "schedule": "BEAM SCHEDULE",
          "revision_register": "REVISION REGISTER"}

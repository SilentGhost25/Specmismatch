"""Pre-Bid Subcontractor Shark Hunter & BOQ Takeoff Auditor.

Cross-references structural drawing geometry and schedules against contractor Bill of Quantities (BOQ),
flagging scope gaps, omitted quantities, and change-order arbitrage exploits.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..core.entities import normalize_beam_id
from ..core.schemas import Fact, Prop


@dataclass
class BOQItem:
    item_code: str
    description: str
    quantity: float
    unit: str
    unit_rate: float
    total_amount: float


@dataclass
class BudgetDiscrepancy:
    component_id: str
    issue_type: str
    drawing_qty: float
    boq_qty: float
    delta_qty: float
    unit: str
    estimated_cost_delta: float
    message: str


def parse_boq_csv(csv_path: Path | str) -> list[BOQItem]:
    """Parse a contractor Bill of Quantities CSV file."""
    p = Path(csv_path)
    items: list[BOQItem] = []
    if not p.is_file():
        return items

    with open(p, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                code = row.get("item_code") or row.get("code") or row.get("mark") or ""
                desc = row.get("description") or row.get("item") or ""
                qty = float(row.get("quantity") or row.get("qty") or 0.0)
                unit = (row.get("unit") or "ea").strip()
                rate = float(row.get("unit_rate") or row.get("rate") or row.get("unit_price") or 0.0)
                tot = float(row.get("total_amount") or row.get("amount") or (qty * rate))
                items.append(BOQItem(
                    item_code=code.strip(),
                    description=desc.strip(),
                    quantity=qty,
                    unit=unit,
                    unit_rate=rate,
                    total_amount=tot,
                ))
            except Exception:
                continue
    return items


def audit_budget_vs_takeoff(
    facts: list[Fact],
    boq_items: list[BOQItem],
    default_concrete_rate_per_m3: float = 220.0,
) -> list[BudgetDiscrepancy]:
    """Audit drawing takeoff against contractor BOQ to expose scope-gap arbitrage."""
    discrepancies: list[BudgetDiscrepancy] = []

    # 1. Aggregate unique beam counts from drawing facts
    drawing_beams: dict[str, dict[str, float]] = {}
    for f in facts:
        if not f.component_id:
            continue
        canon = normalize_beam_id(f.component_id)
        if not canon:
            continue
        if canon not in drawing_beams:
            drawing_beams[canon] = {"count": 1.0, "width": 230.0, "depth": 450.0}
        if f.prop == Prop.WIDTH and isinstance(f.value, (int, float)):
            drawing_beams[canon]["width"] = float(f.value)
        elif f.prop == Prop.DEPTH and isinstance(f.value, (int, float)):
            drawing_beams[canon]["depth"] = float(f.value)

    # 2. Match against BOQ items
    boq_map = {item.item_code.upper(): item for item in boq_items}

    for beam_id, data in drawing_beams.items():
        boq_match = boq_map.get(beam_id.upper())
        if boq_match is None:
            # Entirely omitted from BOQ - Major Subcontractor Scope Gap!
            # Estimate volume: assumed average 6.0m span * (width * depth in meters)
            vol_m3 = 6.0 * (data["width"] / 1000.0) * (data["depth"] / 1000.0)
            cost_impact = vol_m3 * default_concrete_rate_per_m3
            discrepancies.append(BudgetDiscrepancy(
                component_id=beam_id,
                issue_type="omitted_from_boq",
                drawing_qty=1.0,
                boq_qty=0.0,
                delta_qty=-1.0,
                unit="ea",
                estimated_cost_delta=round(cost_impact, 2),
                message=(
                    f"Structural element '{beam_id}' appears on drawings ({data['depth']:g}x{data['width']:g} mm) "
                    f"but is completely missing from the contractor BOQ. Financial exposure: ${cost_impact:,.2f}."
                ),
            ))
        else:
            if boq_match.quantity < 1.0:
                cost_impact = boq_match.unit_rate * (1.0 - boq_match.quantity)
                discrepancies.append(BudgetDiscrepancy(
                    component_id=beam_id,
                    issue_type="under_budgeted_quantity",
                    drawing_qty=1.0,
                    boq_qty=boq_match.quantity,
                    delta_qty=round(boq_match.quantity - 1.0, 2),
                    unit=boq_match.unit,
                    estimated_cost_delta=round(cost_impact, 2),
                    message=(
                        f"Element '{beam_id}' budgeted quantity ({boq_match.quantity}) is less than "
                        f"drawing requirements (1.0). Risk of subcontractor change order: ${cost_impact:,.2f}."
                    ),
                ))

    return discrepancies

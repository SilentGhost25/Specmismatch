"""PermitShield: Pre-Submission Egress & Municipal Code Auditor.

Audits architectural plans and schedules against International Building Code (IBC Chapter 10)
egress constraints prior to city permit filing, eliminating 3-6 month plan check rejection cycles.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..core.schemas import Fact, Prop


@dataclass
class PermitEgressIssue:
    element_id: str
    issue_type: str
    rule_code: str
    observed_val: float
    required_val: float
    unit: str
    severity: str
    message: str


def check_ibc_egress_compliance(
    door_facts: list[dict[str, Any]],
    corridor_facts: list[dict[str, Any]] | None = None,
) -> list[PermitEgressIssue]:
    """Check door leaves and corridors against IBC 1010.1.1 and 1020.2 minimum width rules."""
    issues: list[PermitEgressIssue] = []

    # IBC 1010.1.1: Minimum clear door width is 32 inches (812.8 mm)
    MIN_DOOR_CLEAR_WIDTH_MM = 812.8

    for d in door_facts:
        d_id = str(d.get("door_id", "D-?"))
        width = float(d.get("width_mm", 0.0))

        if 0 < width < MIN_DOOR_CLEAR_WIDTH_MM:
            issues.append(PermitEgressIssue(
                element_id=d_id,
                issue_type="egress_door_width_violation",
                rule_code="IBC 1010.1.1",
                observed_val=width,
                required_val=MIN_DOOR_CLEAR_WIDTH_MM,
                unit="mm",
                severity="CRITICAL",
                message=(
                    f"Door '{d_id}' clear opening width {width:g} mm is less than IBC 1010.1.1 "
                    f"minimum requirement of {MIN_DOOR_CLEAR_WIDTH_MM:g} mm (32 inches). "
                    "Guaranteed city plan check rejection."
                ),
            ))

    # IBC 1020.2: Minimum corridor width is 44 inches (1,117.6 mm) for occupancy > 50
    MIN_CORRIDOR_WIDTH_MM = 1117.6
    if corridor_facts:
        for c in corridor_facts:
            c_id = str(c.get("corridor_id", "CORR-?"))
            width = float(c.get("width_mm", 0.0))
            if 0 < width < MIN_CORRIDOR_WIDTH_MM:
                issues.append(PermitEgressIssue(
                    element_id=c_id,
                    issue_type="corridor_width_violation",
                    rule_code="IBC 1020.2",
                    observed_val=width,
                    required_val=MIN_CORRIDOR_WIDTH_MM,
                    unit="mm",
                    severity="CRITICAL",
                    message=(
                        f"Corridor '{c_id}' width {width:g} mm violates IBC 1020.2 "
                        f"minimum requirement of {MIN_CORRIDOR_WIDTH_MM:g} mm (44 inches)."
                    ),
                ))

    return issues

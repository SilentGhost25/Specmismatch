"""End-to-End Project Lifecycle Sandbox Simulation Engine.

Simulates a complete building structure from Stage 1 (Tender & Design Intent)
through Stage 5 (Resolution & Handover Readiness) in an isolated sandbox state
without mutating persisted project runs.
"""
from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field

from .building_3d import (
    MATERIAL_CATALOG,
    BuildingComponent3D,
    BuildingModel3D,
    generate_multi_floor_building_3d,
)

FaultType = Literal[
    "dimension_conflict",
    "material_downgrade",
    "omitted_from_schedule",
    "unclouded_revision",
    "site_tolerance_drift",
]

ComponentVisualState = Literal[
    "normal",
    "added",
    "defect",
    "impacted",
    "not_built_yet",
    "resolved",
]


class SandboxFaultInjection(BaseModel):
    fault_id: str
    stage: Literal[2, 3, 4, 5] = 2
    component_id: str
    fault_type: FaultType = "dimension_conflict"
    title: str = ""
    description: str = ""
    proposed_material: str | None = None
    proposed_depth_mm: float | None = None
    rework_exposure_usd: float = 1420.0
    carbon_delta_kg: float = 0.0
    resolved: bool = False


class SandboxStageComponentState(BaseModel):
    component_id: str
    visual_state: ComponentVisualState = "normal"
    active_material: str = "M30"
    material_category: str = "concrete"
    material_visual: dict[str, Any] = Field(default_factory=dict)
    stage_note: str = ""
    has_defect: bool = False
    is_impacted: bool = False


class SandboxStageEvent(BaseModel):
    event_id: str
    component_id: str
    fault_type: str
    severity: Literal["low", "medium", "high", "critical"] = "high"
    title: str
    detail: str
    impacted_components: list[str] = Field(default_factory=list)
    rework_exposure_usd: float = 0.0
    carbon_delta_kg: float = 0.0
    resolved: bool = False


class LifecycleStageSnapshot(BaseModel):
    stage: int
    key: str
    label: str
    subtitle: str
    narrative: str
    active_inconsistencies_count: int = 0
    resolved_count: int = 0
    impacted_components_count: int = 0
    cumulative_rework_exposure_usd: float = 0.0
    cumulative_carbon_delta_kg: float = 0.0
    baseline_boq_cost_usd: float = 0.0
    handover_status: Literal["IN_PROGRESS", "BLOCKED", "CONDITIONAL", "READY"] = "IN_PROGRESS"
    component_states: dict[str, SandboxStageComponentState] = Field(default_factory=dict)
    events: list[SandboxStageEvent] = Field(default_factory=list)


class LifecycleSimulationResult(BaseModel):
    project_id: str
    run_id: str
    preset: str
    building_name: str
    base_model: BuildingModel3D
    faults: list[SandboxFaultInjection] = Field(default_factory=list)
    stages: list[LifecycleStageSnapshot] = Field(default_factory=list)
    disclaimer: str = (
        "ESTIMATE ONLY: Lifecycle sandbox metrics and structural cascades are illustrative "
        "simulations for engineering coordination and do not replace SEOR sign-off."
    )


def default_sandbox_faults(model: BuildingModel3D) -> list[SandboxFaultInjection]:
    """Build sensible default lifecycle inconsistencies grounded in the model's actual IDs."""
    comp_ids = {c.id for c in model.components}

    beam_id = "B107" if "B107" in comp_ids else next((c.id for c in model.components if c.type == "beam"), "B01")
    col_id = "COL-102" if "COL-102" in comp_ids else next((c.id for c in model.components if c.type == "column"), "COL-01")
    wall_id = "WALL-W-L1" if "WALL-W-L1" in comp_ids else next((c.id for c in model.components if c.type == "wall"), "WALL-01")
    upper_beam = "B207" if "B207" in comp_ids else next((c.id for c in reversed(model.components) if c.type == "beam"), beam_id)

    return [
        SandboxFaultInjection(
            fault_id="FLT-DES-01",
            stage=2,
            component_id=beam_id,
            fault_type="dimension_conflict",
            title=f"{beam_id} Beam Depth Mismatch (Drawing vs Schedule)",
            description="Framing plan indicates 450 mm depth vs. 500 mm in Beam Schedule Table 3 (~37% deflection increase).",
            proposed_depth_mm=450.0,
            rework_exposure_usd=1420.0,
            carbon_delta_kg=-48.0,
            resolved=False,
        ),
        SandboxFaultInjection(
            fault_id="FLT-REV-02",
            stage=3,
            component_id=col_id,
            fault_type="unclouded_revision",
            title=f"{col_id} Unclouded Rev B Grade Revision",
            description="Addendum Rev B altered concrete grade from M30 to M25 without a revision cloud or schedule update.",
            proposed_material="M25",
            rework_exposure_usd=3800.0,
            carbon_delta_kg=-110.0,
            resolved=False,
        ),
        SandboxFaultInjection(
            fault_id="FLT-REV-03",
            stage=3,
            component_id=wall_id,
            fault_type="omitted_from_schedule",
            title=f"{wall_id} Added Shear Core Omitted from BOQ",
            description="Added lateral shear core element in Rev B missing corresponding BOQ line item and rebar schedule.",
            rework_exposure_usd=2150.0,
            carbon_delta_kg=640.0,
            resolved=False,
        ),
        SandboxFaultInjection(
            fault_id="FLT-SITE-04",
            stage=4,
            component_id=upper_beam,
            fault_type="material_downgrade",
            title=f"{upper_beam} Site Batch Concrete Substitution (M30 -> M20)",
            description="Site delivery ticket indicates M20 concrete batch delivered instead of specified grade; pour hold triggered.",
            proposed_material="M20",
            rework_exposure_usd=4600.0,
            carbon_delta_kg=-185.0,
            resolved=False,
        ),
    ]


def _connected_neighbors(model: BuildingModel3D, comp_id: str) -> list[str]:
    """Find directly connected components using explicit links or same-floor structural proximity."""
    comp_map = {c.id: c for c in model.components}
    target = comp_map.get(comp_id)
    if not target:
        return []

    neighbors = set(target.connected_element_ids)
    for c in model.components:
        if c.id == comp_id:
            continue
        if comp_id in c.connected_element_ids:
            neighbors.add(c.id)
    if not neighbors:
        # Spatial proximity fallback within same floor
        for c in model.components:
            if c.id != comp_id and c.floor_level == target.floor_level:
                dist = ((c.x - target.x) ** 2 + (c.z - target.z) ** 2) ** 0.5
                if dist <= 6.5:
                    neighbors.add(c.id)
    return sorted(n for n in neighbors if n in comp_map)[:6]


def run_lifecycle_simulation(
    project_id: str,
    run_id: str,
    preset: str = "commercial_3storey",
    base_model: BuildingModel3D | None = None,
    faults: list[SandboxFaultInjection] | None = None,
    resolve_all: bool = False,
) -> LifecycleSimulationResult:
    """Simulate all 5 project lifecycle stages from Design Intent to Handover."""
    model = base_model or generate_multi_floor_building_3d(project_id=project_id, run_id=run_id)
    active_faults = [f.model_copy() for f in (faults if faults is not None else default_sandbox_faults(model))]
    if resolve_all:
        for f in active_faults:
            f.resolved = True

    baseline_boq = float(model.boq_totals.get("total_specified_cost_usd", 0.0))
    if baseline_boq <= 0.0:
        baseline_boq = round(sum(c.boq_total_cost_usd for c in model.components), 2)

    stage_defs = [
        (1, "stage_1_design", "1. Design Intent", "Tender Baseline (Rev A)",
         "Baseline structural and architectural model synthesized from initial tender specifications. All members reflect original design intent with zero detected discrepancies."),
        (2, "stage_2_verification", "2. Cross-Doc Audit", "Drawing vs. Schedule Extraction",
         "Deterministic cross-document verification compares 2D framing plans, schedules, and CSI MasterFormat clauses to surface early dimension and specification conflicts."),
        (3, "stage_3_revision", "3. Rev B Cascade", "Addendum & Impact Propagation",
         "Revision Intelligence tracks added/modified members in Rev B and propagates structural load and specification dependencies to connected beams, columns, and slabs."),
        (4, "stage_4_construction", "4. Site Execution", "4D Erection & Material Verification",
         "Simulates floor-by-floor erection (L0 -> L3), flagging unapproved site material substitutions, procurement holds, and physical rework hotspots prior to pour."),
        (5, "stage_5_handover", "5. Handover Gate", "RFI Closure & Closeout Readiness",
         "Final project governance gate evaluating unresolved blockers, cumulative rework cost exposure, embodied carbon delta, and handover certification readiness."),
    ]

    stages: list[LifecycleStageSnapshot] = []

    for stage_num, key, label, subtitle, narrative in stage_defs:
        comp_states: dict[str, SandboxStageComponentState] = {}
        events: list[SandboxStageEvent] = []
        impacted_set: set[str] = set()
        defect_map: dict[str, SandboxFaultInjection] = {}
        resolved_map: dict[str, SandboxFaultInjection] = {}

        # Faults active by this stage
        stage_faults = [f for f in active_faults if f.stage <= stage_num]

        for flt in stage_faults:
            neighbors = _connected_neighbors(model, flt.component_id)
            is_resolved_now = flt.resolved and stage_num == 5
            severity: Literal["low", "medium", "high", "critical"] = (
                "critical" if flt.fault_type in ("material_downgrade", "unclouded_revision") else "high"
            )
            if is_resolved_now:
                resolved_map[flt.component_id] = flt
            else:
                defect_map[flt.component_id] = flt
                if stage_num >= 3:
                    impacted_set.update(neighbors)

            events.append(
                SandboxStageEvent(
                    event_id=flt.fault_id,
                    component_id=flt.component_id,
                    fault_type=flt.fault_type,
                    severity=severity,
                    title=flt.title or f"{flt.component_id}: {flt.fault_type.replace('_', ' ').title()}",
                    detail=flt.description or "Simulated lifecycle inconsistency.",
                    impacted_components=neighbors if stage_num >= 3 else [],
                    rework_exposure_usd=0.0 if is_resolved_now else flt.rework_exposure_usd,
                    carbon_delta_kg=flt.carbon_delta_kg,
                    resolved=is_resolved_now,
                )
            )

        for comp in model.components:
            vis: ComponentVisualState = "normal"
            active_mat = comp.specified_material
            mat_cat = comp.material_category
            mat_vis = dict(comp.material_visual or {})
            note = f"Specified: {comp.specified_material} ({comp.floor_name})"
            has_def = False
            is_imp = False

            # Stage 4 4D construction phasing: upper roof/L2 slabs shown as upcoming ghost if > floor 1
            if stage_num == 4 and comp.floor_level >= 3:
                vis = "not_built_yet"
                note = f"Scheduled for upcoming erection ({comp.floor_name})"

            if comp.id in resolved_map:
                vis = "resolved"
                flt = resolved_map[comp.id]
                note = f"RESOLVED: {flt.title}"
            elif comp.id in defect_map:
                flt = defect_map[comp.id]
                has_def = True
                if flt.fault_type == "omitted_from_schedule" and stage_num == 3:
                    vis = "added"
                else:
                    vis = "defect"
                if flt.proposed_material and flt.proposed_material in MATERIAL_CATALOG:
                    active_mat = flt.proposed_material
                    m_info = MATERIAL_CATALOG[flt.proposed_material]
                    mat_cat = str(m_info.get("category", mat_cat))
                    mat_vis = dict(m_info.get("visual", mat_vis))
                note = f"INCONSISTENCY ({flt.fault_type}): {flt.description}"
            elif comp.id in impacted_set:
                vis = "impacted"
                is_imp = True
                note = f"Downstream connected member affected by upstream change"

            comp_states[comp.id] = SandboxStageComponentState(
                component_id=comp.id,
                visual_state=vis,
                active_material=active_mat,
                material_category=mat_cat,
                material_visual=mat_vis,
                stage_note=note,
                has_defect=has_def,
                is_impacted=is_imp,
            )

        unresolved_events = [e for e in events if not e.resolved]
        resolved_events = [e for e in events if e.resolved]
        cum_rework = round(sum(e.rework_exposure_usd for e in unresolved_events), 2)
        cum_carbon = round(sum(e.carbon_delta_kg for e in events), 1)

        if stage_num < 5:
            handover: Literal["IN_PROGRESS", "BLOCKED", "CONDITIONAL", "READY"] = "IN_PROGRESS"
        elif len(unresolved_events) == 0:
            handover = "READY"
        elif len(unresolved_events) <= 1:
            handover = "CONDITIONAL"
        else:
            handover = "BLOCKED"

        stages.append(
            LifecycleStageSnapshot(
                stage=stage_num,
                key=key,
                label=label,
                subtitle=subtitle,
                narrative=narrative,
                active_inconsistencies_count=len(unresolved_events),
                resolved_count=len(resolved_events),
                impacted_components_count=len(impacted_set),
                cumulative_rework_exposure_usd=cum_rework,
                cumulative_carbon_delta_kg=cum_carbon,
                baseline_boq_cost_usd=baseline_boq,
                handover_status=handover,
                component_states=comp_states,
                events=events,
            )
        )

    return LifecycleSimulationResult(
        project_id=project_id,
        run_id=run_id,
        preset=preset,
        building_name=model.building_name,
        base_model=model,
        faults=active_faults,
        stages=stages,
    )


# ---------------------------------------------------------------------------
# Versioned 0–10 Year Horizon Scenario Contract (Unresolved vs. Mitigated)
# ---------------------------------------------------------------------------

CoverageState = Literal["source_backed", "approximate_from_2d", "user_supplied", "unavailable"]


class MetricRange(BaseModel):
    low: float
    base: float
    high: float
    unit: str
    basis: Literal["source_derived", "user_assumption", "modeled_estimate", "unavailable"] = "modeled_estimate"
    note: str = ""


class ScenarioCheckpoint(BaseModel):
    year: Literal[0, 1, 3, 5, 10]
    milestone_label: str
    phase_type: Literal["delivery", "operations"]
    unresolved_count: int
    impacted_components_count: int
    cost_exposure_usd: MetricRange
    carbon_delta_kg: MetricRange
    coordination_summary: str
    component_states: dict[str, SandboxStageComponentState] = Field(default_factory=dict)
    events: list[SandboxStageEvent] = Field(default_factory=list)


class YearHorizonScenarioResult(BaseModel):
    scenario_id: str
    scenario_name: str
    model_version: str = "2.0.0-year-horizon"
    project_id: str
    run_id: str
    preset: str
    geometry_coverage: CoverageState
    assumptions: dict[str, Any] = Field(default_factory=dict)
    base_model: BuildingModel3D
    unresolved_path: list[ScenarioCheckpoint] = Field(default_factory=list)
    mitigated_path: list[ScenarioCheckpoint] = Field(default_factory=list)
    disclaimer: str = (
        "ILLUSTRATIVE SCENARIO ONLY: 0-10 year checkpoints model coordination, inspection, and "
        "escalation assumptions from available documents. Does not predict structural failure, "
        "code compliance, or replace SEOR review."
    )


def run_year_horizon_scenario(
    project_id: str,
    run_id: str,
    preset: str = "commercial_3storey",
    scenario_name: str = "Unresolved vs. Mitigated Path",
    base_model: BuildingModel3D | None = None,
    faults: list[SandboxFaultInjection] | None = None,
    annual_escalation_pct: float = 4.5,
    inspection_cost_per_issue_usd: float = 450.0,
) -> YearHorizonScenarioResult:
    """Compute comparable 0, 1, 3, 5, and 10-year checkpoints for Unresolved vs. Mitigated paths."""
    model = base_model or generate_multi_floor_building_3d(project_id=project_id, run_id=run_id)
    active_faults = [f.model_copy() for f in (faults if faults is not None else default_sandbox_faults(model))]

    if preset == "duplex_ifc" or model.model_mode == "extracted":
        coverage: CoverageState = "source_backed"
    elif model.model_mode == "partial":
        coverage = "approximate_from_2d"
    else:
        coverage = "approximate_from_2d"

    checkpoints_years: list[tuple[Literal[0, 1, 3, 5, 10], str, Literal["delivery", "operations"]]] = [
        (0, "Year 0 · Construction & Handover", "delivery"),
        (1, "Year 1 · Defects Liability Period", "operations"),
        (3, "Year 3 · Early Operations Audit", "operations"),
        (5, "Year 5 · Mid-Cycle Inspection", "operations"),
        (10, "Year 10 · Major Capital Review", "operations"),
    ]

    def build_path(mitigated: bool) -> list[ScenarioCheckpoint]:
        path: list[ScenarioCheckpoint] = []
        for yr, m_label, p_type in checkpoints_years:
            comp_states: dict[str, SandboxStageComponentState] = {}
            events: list[SandboxStageEvent] = []
            impacted_set: set[str] = set()
            defect_map: dict[str, SandboxFaultInjection] = {}
            resolved_map: dict[str, SandboxFaultInjection] = {}

            for flt in active_faults:
                neighbors = _connected_neighbors(model, flt.component_id)
                is_resolved = mitigated or flt.resolved
                if is_resolved:
                    resolved_map[flt.component_id] = flt
                else:
                    defect_map[flt.component_id] = flt
                    impacted_set.update(neighbors)

                # Cost compounds over time ONLY for unresolved issues under user escalation assumptions
                esc_factor = (1.0 + annual_escalation_pct / 100.0) ** yr
                base_cost = (0.0 if is_resolved else flt.rework_exposure_usd * esc_factor) + (
                    0.0 if is_resolved or yr == 0 else inspection_cost_per_issue_usd * (1 if yr <= 3 else 2)
                )
                events.append(
                    SandboxStageEvent(
                        event_id=flt.fault_id,
                        component_id=flt.component_id,
                        fault_type=flt.fault_type,
                        severity="low" if is_resolved else "high",
                        title=flt.title or f"{flt.component_id}: {flt.fault_type}",
                        detail=flt.description,
                        impacted_components=[] if is_resolved else neighbors,
                        rework_exposure_usd=round(base_cost, 2),
                        carbon_delta_kg=0.0 if is_resolved else flt.carbon_delta_kg,
                        resolved=is_resolved,
                    )
                )

            for comp in model.components:
                vis: ComponentVisualState = "normal"
                mat_vis = dict(comp.material_visual or {})
                note = f"Source material: {comp.specified_material}"
                has_def = False
                is_imp = False

                if comp.id in resolved_map:
                    vis = "resolved"
                    note = f"Mitigated before Year {yr} ({resolved_map[comp.id].fault_id})"
                elif comp.id in defect_map:
                    vis = "defect"
                    has_def = True
                    note = f"Carried unresolved at Year {yr}: {defect_map[comp.id].title}"
                elif comp.id in impacted_set:
                    vis = "impacted"
                    is_imp = True
                    note = f"Connected member requiring inspection at Year {yr}"

                comp_states[comp.id] = SandboxStageComponentState(
                    component_id=comp.id,
                    visual_state=vis,
                    active_material=comp.specified_material,
                    material_category=comp.material_category,
                    material_visual=mat_vis,
                    stage_note=note,
                    has_defect=has_def,
                    is_impacted=is_imp,
                )

            total_base = round(sum(e.rework_exposure_usd for e in events), 2)
            total_carbon = round(sum(e.carbon_delta_kg for e in events), 1)
            unresolved_cnt = sum(1 for e in events if not e.resolved)

            summary = (
                "All identified issues mitigated prior to handover; routine operations."
                if unresolved_cnt == 0
                else f"{unresolved_cnt} unresolved issue(s) carried into {m_label}; {len(impacted_set)} connected member(s) flagged for periodic inspection."
            )

            path.append(
                ScenarioCheckpoint(
                    year=yr,
                    milestone_label=m_label,
                    phase_type=p_type,
                    unresolved_count=unresolved_cnt,
                    impacted_components_count=len(impacted_set),
                    cost_exposure_usd=MetricRange(
                        low=round(total_base * 0.8, 2),
                        base=total_base,
                        high=round(total_base * 1.35, 2),
                        unit="USD",
                        basis="modeled_estimate",
                        note=f"Includes {annual_escalation_pct}%/yr escalation & ${inspection_cost_per_issue_usd:.0f} inspection assumption",
                    ),
                    carbon_delta_kg=MetricRange(
                        low=round(total_carbon * 0.85, 1),
                        base=total_carbon,
                        high=round(total_carbon * 1.15, 1),
                        unit="kg CO2e",
                        basis="modeled_estimate",
                        note="A1-A3 material delta only; operational energy excluded",
                    ),
                    coordination_summary=summary,
                    component_states=comp_states,
                    events=events,
                )
            )
        return path

    return YearHorizonScenarioResult(
        scenario_id=f"SCN-{project_id[:6]}-{run_id[:6]}",
        scenario_name=scenario_name,
        project_id=project_id,
        run_id=run_id,
        preset=preset,
        geometry_coverage=coverage,
        assumptions={
            "annual_escalation_pct": annual_escalation_pct,
            "inspection_cost_per_issue_usd": inspection_cost_per_issue_usd,
            "carbon_boundary": "A1-A3 Cradle-to-Gate Material Delta",
        },
        base_model=model,
        unresolved_path=build_path(mitigated=False),
        mitigated_path=build_path(mitigated=True),
    )

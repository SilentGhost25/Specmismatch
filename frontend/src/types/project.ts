export type ReviewState =
  | 'needs_human_review'
  | 'under_review'
  | 'confirmed'
  | 'dismissed'
  | 'needs_clarification'
  | 'resolved';

export interface ProjectRecord {
  project_id: string;
  name: string;
  description: string;
  created_ts: number;
  updated_ts: number;
  runs: string[];
  tags: string[];
}

export interface DocumentVersionRecord {
  doc_id: string;
  run_id: string;
  upload_ts: number;
  file_hash: string;
  file_size_bytes: number;
  page_count: number;
  doc_type?: string | null;
  classifier_confidence?: number | null;
  is_duplicate_of?: string | null;
}

export interface RunRecord {
  run_id: string;
  project_id: string;
  created_ts: number;
  label: string;
  documents: DocumentVersionRecord[];
  finding_count: number;
  status: string;
}

export interface ProjectSummary {
  project_id: string;
  name: string;
  description: string;
  tags: string[];
  run_count: number;
  document_count: number;
  total_findings: number;
  open_findings: number;
  confirmed_findings: number;
  dismissed_findings: number;
  consistency_score: number;
  runs: string[];
}

export interface ProjectFinding {
  finding_id: string;
  type: string;
  project_id: string;
  subject: string;
  message: string;
  low_confidence?: boolean;
  status?: string;
  review_state?: ReviewState;
  reviewed_by?: string | null;
  reviewed_at?: number | null;
  resolution_note?: string | null;
  evidence?: Array<{
    fact_id?: string;
    component_id?: string;
    value?: unknown;
    unit?: string;
    raw_text?: string;
    provenance?: {
      doc_id: string;
      doc_type?: string;
      page: number;
      extractor?: string;
      ocr_confidence?: number;
      bbox?: { x1: number; y1: number; x2: number; y2: number } | null;
    };
  }>;
}

export type RevisionStatus = 'unchanged' | 'added' | 'removed' | 'modified' | 'relocated';

export type MaterialCategory = 'concrete' | 'steel' | 'glass' | 'brick' | 'timber' | 'aluminium' | 'insulation' | 'other';
export type MappingConfidence = 'VERIFIED' | 'INFERRED' | 'AMBIGUOUS' | 'UNMAPPED' | 'REQUIRES_REVIEW';

export interface BuildingComponent3D {
  id: string;
  type: 'wall' | 'column' | 'beam' | 'slab' | 'opening' | 'room';
  label: string;
  x: number;
  y: number;
  z: number;
  width: number;
  height: number;
  depth: number;
  rotation_y?: number;
  floor_level: number;
  floor_name: string;
  specified_material: string;
  current_material: string;
  material_category?: MaterialCategory;
  material_id?: string;
  material_visual?: {
    color: number;
    roughness: number;
    metalness: number;
    opacity: number;
  };
  mapping_status?: MappingConfidence;
  requirements?: string[];
  fire_rating_hours?: number;
  dimensions_note: string;
  dimension_source: {
    plan_2d: string;
    height_or_depth_source: string;
    is_assumed: boolean;
  };
  specification_clause: string;
  drawing_refs?: string[];
  boq_item_id?: string;
  boq_quantity_m3?: number;
  rebar_kg?: number;
  boq_unit_rate_usd?: number;
  boq_total_cost_usd?: number;
  embodied_carbon_kg?: number;
  estimated_rework_exposure_usd?: number;
  connected_element_ids: string[];
  has_defect: boolean;
  defect_ids: string[];
  defect_summary: string;
  revision_status?: RevisionStatus;
  revision_change_summary?: string;
  revision_affected_elements?: string[];
}

export interface FloorMeta {
  level: number;
  name: string;
  elevation_m: number;
  component_count: number;
  defect_count: number;
  revision_change_count: number;
  area_sqm: number;
}

export interface BuildingModel3D {
  project_id: string;
  run_id: string;
  building_name: string;
  total_area_sqm: number;
  story_count: number;
  story_height_m: number;
  model_mode?: 'extracted' | 'partial' | 'sample';
  extraction_completeness_pct?: number;
  material_distribution?: Record<string, number>;
  floors?: FloorMeta[];
  components: BuildingComponent3D[];
  defect_count: number;
  boq_totals?: {
    total_concrete_m3: number;
    total_rebar_tonnes: number;
    total_specified_cost_usd: number;
    estimated_rework_exposure_usd: number;
    total_embodied_carbon_kg: number;
    disclaimer: string;
  };
  revision_summary?: {
    rev_a_label: string;
    rev_b_label: string;
    added_count: number;
    removed_count: number;
    modified_count: number;
    impacted_count: number;
    boq_cost_variance_usd: number;
    carbon_variance_kg: number;
    summary: string;
  };
  disclaimer: string;
}

export interface SubstitutionEvaluation {
  component_id: string;
  specified_material: string;
  proposed_material: string;
  strength_delta_percent: number;
  stiffness_delta_percent: number;
  carbon_delta_kg: number;
  cost_delta_usd: number;
  fire_rating_impact: string;
  is_compliant: boolean;
  risk_level: 'low' | 'medium' | 'high' | 'critical';
  potential_concerns: string[];
  affected_connected_components: string[];
  required_approvals: string[];
  disclaimer: string;
}

export interface WhatIfSimulationResult {
  component_id: string;
  scenario_type: string;
  original_state: Record<string, any>;
  proposed_state: Record<string, any>;
  structural_consequences: string[];
  code_compliance_flags: string[];
  affected_components: string[];
  boq_leakage: {
    material_cost_delta_usd: number;
    potential_rework_exposure_usd: number;
    embodied_carbon_delta_kg: number;
    volume_variance_m3: number;
    disclaimer: string;
  };
  required_approvals: string[];
  risk_rating: 'low' | 'medium' | 'high' | 'critical';
  disclaimer: string;
}

export interface RevisionIntelligenceDiff {
  project_id: string;
  run_a_id: string;
  run_b_id: string;
  rev_a_label: string;
  rev_b_label: string;
  total_components_analyzed: number;
  added_components: Array<{
    component_id: string;
    type: string;
    floor: string;
    change_type: string;
    description: string;
    boq_impact_usd: number;
    carbon_impact_kg: number;
    drawing_ref: string;
  }>;
  removed_components: Array<{
    component_id: string;
    type: string;
    floor: string;
    change_type: string;
    description: string;
    boq_impact_usd: number;
    carbon_impact_kg: number;
    drawing_ref: string;
  }>;
  modified_components: Array<{
    component_id: string;
    type: string;
    floor: string;
    change_type: string;
    specified_rev_a: string;
    modified_rev_b: string;
    delta_note: string;
    boq_variance_usd: number;
    rework_exposure_usd: number;
    drawing_ref: string;
    clause: string;
  }>;
  propagated_impacts: Array<{
    target_component: string;
    impact_type: string;
    trigger: string;
    consequence: string;
    affected_drawings: string[];
    affected_boq_items: string[];
    action_required: string;
  }>;
  boq_cost_variance_usd: number;
  carbon_variance_kg: number;
  summary: string;
}

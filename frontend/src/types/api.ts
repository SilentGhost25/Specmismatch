import { BBox, Fact, Finding } from './blueprint';

export interface ProjectHealthResponse {
  project_id: string;
  health_score: number;
  total_documents: number;
  total_components: number;
  conflict_count: number;
  ambiguity_count: number;
  verified_count: number;
  engine_mode: string;
  inference_latency_ms: number;
  estimated_exposure_usd?: number;
  carbon_variance_kg?: number;
  diqa_avg_vol?: number;
  duckdb_facts_count?: number;
}

export interface UploadResponse {
  run_id: string;
  files_uploaded: number;
  documents: Array<{ filename: string; size_bytes: number; doc_id: string; error?: string }>;
  status: string;
}

export interface SectionPhysics {
  area_mm2: number;
  ix_mm4_e6: number;
  section_modulus_cm3: number;
}

export interface TakeoffComponent {
  component_id: string;
  drawing_width_mm: number | null;
  drawing_depth_mm: number | null;
  schedule_width_mm: number | null;
  schedule_depth_mm: number | null;
  drawing_bbox: BBox | null;
  schedule_bbox: BBox | null;
  drawing_doc: string | null;
  schedule_doc: string | null;
  raw_unit_drawing: string | null;
  raw_unit_schedule: string | null;
  drawing_volume_m3: number;
  schedule_volume_m3: number;
  volume_delta_m3: number;
  drawing_cost_usd: number;
  schedule_cost_usd: number;
  cost_delta_usd: number;
  drawing_co2_kg: number;
  schedule_co2_kg: number;
  co2_delta_kg: number;
  drawing_physics: SectionPhysics;
  schedule_physics: SectionPhysics;
  status: 'verified' | 'mismatch' | 'revision_drift' | 'unresolved';
  finding_ids: string[];
}

export interface TakeoffSummary {
  epd_mix: string;
  epd_label: string;
  co2_kg_per_m3: number;
  concrete_rate_per_m3: number;
  assumed_span_m: number;
  components: TakeoffComponent[];
  totals: {
    component_count: number;
    drawing_volume_m3: number;
    schedule_volume_m3: number;
    volume_variance_m3: number;
    drawing_cost_usd: number;
    schedule_cost_usd: number;
    estimated_exposure_usd: number;
    drawing_co2_kg: number;
    schedule_co2_kg: number;
    carbon_variance_kg: number;
    carbon_savings_vs_opc_kg: number;
  };
}

export interface RiskArbitrageItem {
  finding_id: string;
  subject: string;
  type: string;
  risk_owner: string;
  financial_impact_usd: number;
  likelihood_pct: number;
  schedule_delay_days: number;
  contract_clause: string;
}

export interface RegionDecision {
  region_id: string;
  doc_id: string;
  text: string;
  bbox: BBox;
  status: 'flagged_mismatch' | 'verified_match' | 'unsure_abstained' | 'intentionally_excluded';
  reason: string;
  confidence: number | null;
}

export interface PolygonLoop {
  doc_id: string;
  loop_id: string;
  area_pt2: number;
  perimeter_pt: number;
  min_pinch_width_pt: number;
  bbox: BBox;
}

export interface RunTelemetry {
  inference_latency_ms: number;
  tier_used: string;
  facts_count: number;
  findings_count: number;
  duckdb_summary: {
    total_facts?: number;
    total_docs?: number;
    total_components?: number;
    engine?: string;
  };
  diqa_avg_vol: number;
  diqa_by_doc: Record<string, ImageQualityReport>;
  ledger_counts: Record<string, number>;
  closed_loops_detected: number;
  estimated_exposure_usd: number;
  carbon_variance_kg: number;
}

export interface CertificateSummary {
  chain_of_custody_root_sha256: string;
  issued_at_utc: string;
  source_count: number;
}

export interface AuditRunResponse {
  run_id: string;
  facts_count: number;
  findings_count: number;
  findings: Finding[];
  facts: Fact[];
  tier_used: string;
  duckdb_index: Record<string, unknown>;
  takeoff_summary?: TakeoffSummary;
  risk_arbitrage?: RiskArbitrageItem[];
  region_decisions?: RegionDecision[];
  polygon_loops?: { closed_loop_count: number; loops: PolygonLoop[] };
  telemetry?: RunTelemetry;
  certificate_summary?: CertificateSummary;
}

export interface DemoScenario {
  id: string;
  title: string;
  badge: string;
  color: string;
  description: string;
  template_id: string;
}

export interface RemediationOption {
  option_id: string;
  title: string;
  action: string;
  cost_impact: string;
  schedule_impact: string;
  recommended: boolean;
  selected?: boolean;
}

export interface RemediationResponse {
  run_id: string;
  finding_id: string;
  subject: string;
  selected_option?: string;
  root_cause_diagnosis: {
    likely_cause: string;
    engineering_context: string;
    contract_precedence: string;
  };
  remediation_options: RemediationOption[];
  fixed_formats: {
    corrected_schedule_row_csv: string;
    corrected_cad_callout_dxf: string;
    addendum_bulletin_text: string;
    rfi_resolution_clause: string;
  };
  llm_telemetry?: {
    provider_requested: string;
    provider_used: string;
    model_used: string;
    live_llm: boolean;
    fallback_reason: string | null;
    latency_ms: number;
  };
}

export interface ApplyFixResponse {
  run_id: string;
  finding_id: string;
  status: string;
  original_doc_id: string;
  patched_doc_id: string;
  chosen_option: string;
  action_taken: string;
  cloud_label: string;
  patched_bbox: BBox | null;
  closed_loop_verification: {
    before_findings_count: number;
    after_findings_count: number;
    resolved: boolean;
    residual_findings: Finding[];
  };
}

export interface BenchmarkCompareResult {
  run_id: string;
  case_id: string;
  sample_name: string;
  documents: string[];
  facts_count: number;
  findings_count: number;
  findings: Finding[];
  oracle_expected: unknown[];
  delta_metrics: {
    ground_truth_matches: boolean;
    precision: number;
    recall: number;
    macro_f1: number;
    latency_ms: number;
    leakage_checked: boolean;
    sha256_verified: boolean;
  };
  status: string;
}

export interface ImageQualityReport {
  vol_score: number;
  is_blurry: boolean;
  contrast_range: number;
  is_low_contrast: boolean;
  estimated_dpi: number;
  quality_status: 'sharp' | 'acceptable' | 'unreadable';
  rescan_recommendations: string[];
}

export interface ForensicsResponse {
  diqa: ImageQualityReport;
  abstention_triggered: boolean;
  abstention_reason: string;
  cnn_prediction: string;
  cnn_confidence: number;
  cnn_probabilities: Record<string, number>;
  restoration_method: string;
  restoration_warning: string;
  original_crop_b64: string;
  stressed_crop_b64: string;
  restored_crop_b64: string;
}

export interface DuckQueryResponse {
  run_id: string;
  columns: string[];
  rows: Array<Record<string, unknown>>;
  row_count: number;
  execution_ms: number;
}

export interface SheetPageMeta {
  page_num: number;
  width_pt: number;
  height_pt: number;
}

export interface SheetMeta {
  run_id: string;
  doc_id: string;
  page_count: number;
  pages: SheetPageMeta[];
}

export interface FullSuiteMeta {
  suite_id: string;
  title: string;
  sheet_size: string;
  challenge: string;
  expected_conflicts: string[];
}

export interface GauntletSuiteResult {
  suite_id: string;
  title: string;
  sheet_size: string;
  expected_conflicts: string[];
  detected_subjects: string[];
  matched_count: number;
  expected_count: number;
  pass_rate: number;
  latency_ms: number;
  findings_count: number;
  facts_count: number;
  run_id: string;
}

export interface GauntletResponse {
  suites_run: number;
  results: GauntletSuiteResult[];
  overall_pass_rate: number;
  total_matched: number;
  total_expected: number;
  total_latency_ms: number;
}

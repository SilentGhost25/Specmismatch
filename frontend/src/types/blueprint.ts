export type DocType = 'drawing' | 'schedule' | 'revision_register';
export type PropType = 'width' | 'depth' | 'presence' | 'doc_revision' | 'approved_revision';
export type FindingType = 
  | 'dimension_conflict' 
  | 'unresolved_reference' 
  | 'revision_inconsistency' 
  | 'revision_unverifiable' 
  | 'unresolved_match' 
  | 'unit_ambiguity'
  | 'unreadable_callout'
  | 'low_fidelity_scan'
  | 'ibc_egress_violation'
  | 'boq_scope_gap'
  | 'unclouded_revision_change';

export interface BBox {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

export interface Provenance {
  doc_id: string;
  doc_type: DocType;
  page: number;
  bbox?: BBox;
  ocr_confidence?: number;
  extractor: string;
  source_crop?: string;
}

export interface Fact {
  project_id: string;
  prop: PropType;
  component_id?: string;
  value?: number | string | boolean;
  unit?: string;
  subject_doc_id?: string;
  raw_text?: string;
  provenance: Provenance;
}

export interface Finding {
  finding_id: string;
  type: FindingType;
  project_id: string;
  subject: string;
  message: string;
  evidence: Fact[];
  low_confidence: boolean;
  status: 'needs_human_review';
}

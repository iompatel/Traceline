export type RoleName = "admin" | "investigator" | "reviewer" | "viewer";

export interface User {
  id: string;
  full_name: string;
  email: string;
  is_active: boolean;
  roles: RoleName[];
  created_at: string;
}

export interface Case {
  id: string;
  title: string;
  case_number: string;
  description: string | null;
  status: "open" | "closed" | "archived";
  created_by: string;
  created_at: string;
  updated_at: string;
  member_count?: number;
}

export interface EvidenceFile {
  id: string;
  case_id: string;
  original_name: string;
  sha256: string;
  media_type: string;
  size_bytes: number;
  ingestion_status: "pending" | "processing" | "completed" | "failed";
  uploaded_by: string;
  uploaded_at: string;
}

export type TemporalPrecision = "exact" | "approximate" | "partial" | "range" | "unknown";
export type ReviewStatus = "pending" | "accepted" | "rejected" | "corrected";

export interface EventTime {
  id: string;
  original_time_expression: string;
  normalized_start: string | null;
  normalized_end: string | null;
  timezone: string | null;
  precision: TemporalPrecision;
  normalization_status: string;
}

export interface EventSource {
  id: string;
  evidence_id: string;
  page_number: number | null;
  message_identifier: string | null;
  start_offset: number | null;
  end_offset: number | null;
  source_quote: string;
}

export interface EventEntity {
  entity_id: string;
  entity_type: string;
  canonical_label: string;
  relationship: string;
}

export interface TimelineEvent {
  id: string;
  case_id: string;
  event_type: string;
  description: string;
  review_status: ReviewStatus;
  extraction_method: string;
  extraction_version: string;
  created_at: string;
  updated_at: string;
  times: EventTime[];
  sources: EventSource[];
  entities: EventEntity[];
  has_conflict?: boolean;
  conflict_details?: string[];
  potential_duplicate_of?: string[];
}

export interface AuditLog {
  id: string;
  actor_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  before_json: Record<string, any> | null;
  after_json: Record<string, any> | null;
  created_at: string;
}

export interface ReportExport {
  id: string;
  case_id: string;
  format: "pdf" | "csv" | "json";
  report_hash: string | null;
  generated_at: string;
}

export interface NLPEntity {
  label: string;
  text: string;
  start_offset: number;
  end_offset: number;
  confidence: number;
  source: string;
}

export interface NLPTemporalExpression {
  text: string;
  normalized_start: string | null;
  normalized_end: string | null;
  precision: string;
  status: string;
}

export interface NLPCandidateEvent {
  event_type: string;
  description: string;
  action_phrase: string;
  supporting_quote: string;
  start_offset: number;
  end_offset: number;
  precision: string;
  normalized_start: string | null;
  confidence: number;
  entities: string[];
}

export interface NLPSentence {
  text: string;
  start_offset: number;
  end_offset: number;
}

export interface NLPAnalysisResult {
  original_text: string;
  execution_time_ms: number;
  sentences: NLPSentence[];
  entities: NLPEntity[];
  temporal_expressions: NLPTemporalExpression[];
  candidate_events: NLPCandidateEvent[];
}

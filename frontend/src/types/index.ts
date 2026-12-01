export type RoleName = "admin" | "investigator" | "reviewer" | "approver" | "viewer";

export interface User {
  id: string;
  full_name: string;
  email: string;
  is_active: boolean;
  avatar?: string | null;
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
  current_membership_role?: CaseMember["membership_role"] | "admin" | null;
}

export interface CaseMember {
  id: string;
  user_id: string;
  user_name: string;
  user_email: string;
  membership_role: "lead_investigator" | "investigator" | "reviewer" | "approver" | "viewer";
  created_at: string;
}

export interface Role {
  id: number;
  name: RoleName;
  description: string | null;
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
export type ApprovalStatus = "not_ready" | "pending" | "approved" | "rejected" | "changes_requested";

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
  approval_status: ApprovalStatus;
  confidence: number;
  is_inferred: boolean;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  review_comment?: string | null;
  approved_by?: string | null;
  approved_at?: string | null;
  approval_comment?: string | null;
  extraction_method: string;
  extraction_version: string;
  created_at: string;
  updated_at: string;
  times: EventTime[];
  sources: EventSource[];
  entities: EventEntity[];
  starred?: boolean;
  comment_count?: number;
  has_conflict?: boolean;
  conflict_details?: string[];
  potential_duplicate_of?: string[];
}

export interface AuditLog {
  id: string;
  actor_id: string | null;
  actor_name?: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  before_json: Record<string, unknown> | null;
  after_json: Record<string, unknown> | null;
  ip_address?: string | null;
  created_at: string;
}

export interface CaseEntity {
  id: string;
  entity_type: string;
  canonical_label: string;
  metadata: Record<string, unknown> | null;
}

export interface IntegrityResult {
  evidence_id: string;
  original_name: string;
  recorded_sha256: string;
  current_sha256: string;
  integrity_consistent: boolean;
  checked_at: string;
  note: string;
}

export interface ExtractedText {
  evidence_id: string;
  original_name: string;
  extraction_status: string;
  raw_text: string;
  warnings: Record<string, unknown> | null;
  nlp_metadata: DocumentNLPAnalysis | null;
  created_at: string;
}

export interface SearchHit {
  evidence_id: string;
  original_name: string;
  match_quote: string;
  start_offset: number;
  end_offset: number;
  matched_terms: string[];
  relevance: number;
}

export interface Citation {
  evidence_id: string;
  original_name: string;
  quote: string;
}

export interface Correlation {
  canonical_label: string;
  entity_type: string;
  documents_count: number;
  documents: Array<{ id: string; name: string }>;
}

export interface DocumentNLPAnalysis {
  analysis_version: string;
  language: { code: string; label: string; confidence: number; scripts: Record<string, number> };
  document_type: { label: string; confidence: number; scores: Record<string, number> };
  keywords: Array<{ term: string; count: number; score: number }>;
  summary: Array<{ quote: string; start_offset: number; end_offset: number; score: number }>;
  review_signals: Array<{
    signal: string;
    count: number;
    priority: "high" | "review";
    matched_terms: string[];
  }>;
  tone: { label: string; score: number };
  identifiers: Record<string, number>;
  amounts: Array<{
    currency_symbol: string;
    value: number;
    raw: string;
    start_offset: number;
    end_offset: number;
  }>;
  text_quality: {
    characters: number;
    words: number;
    sentences: number;
    replacement_characters: number;
    quality: string;
  };
  disclaimer: string;
}

export interface CaseInsights {
  case: { id: string; case_number: string; title: string; status: string };
  workflow: {
    team: Array<{ user_id: string; name: string; email: string; case_role: string }>;
    lead_investigators: Array<{ user_id: string; name: string; email: string; case_role: string }>;
    reviewers: Array<{ user_id: string; name: string; email: string; case_role: string }>;
    approvers: Array<{ user_id: string; name: string; email: string; case_role: string }>;
    review_counts: Record<string, number>;
    approval_counts: Record<string, number>;
  };
  overview: {
    evidence_files: number;
    events: number;
    entities: number;
    dated_events: number;
    undated_events: number;
    average_event_confidence: number;
    languages: Record<string, number>;
    document_types: Record<string, number>;
  };
  grounded_summary: Array<{
    evidence_id: string;
    original_name: string;
    quote: string;
    start_offset: number;
    end_offset: number;
    score: number;
  }>;
  keywords: Array<{ term: string; score: number; document_count: number }>;
  review_signals: Array<{ signal: string; count: number }>;
  event_patterns: {
    event_types: Record<string, number>;
    temporal_precision: Record<string, number>;
    after_hours_utc_count: number;
    potential_duplicate_pairs: number;
    potential_conflicts: string[];
  };
  entity_network: {
    nodes: Array<{ id: string; label: string; type: string; mention_count: number; aliases: string[] }>;
    edges: Array<{ source: string; target: string; event_count: number }>;
  };
  documents: Array<{
    evidence_id: string;
    original_name: string;
    language: DocumentNLPAnalysis["language"];
    document_type: DocumentNLPAnalysis["document_type"];
    tone: DocumentNLPAnalysis["tone"];
    keywords: DocumentNLPAnalysis["keywords"];
    review_signals: DocumentNLPAnalysis["review_signals"];
    text_quality: DocumentNLPAnalysis["text_quality"];
  }>;
  data_quality: Record<string, number>;
  disclaimer: string;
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
  document_analysis: DocumentNLPAnalysis;
}

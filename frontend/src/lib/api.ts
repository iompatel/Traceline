import { Case, EvidenceFile, ReportExport, TimelineEvent, User } from "@/types";

const API_BASE = "/api/v1";

class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const url = `${API_BASE}${endpoint}`;
  const headers = new Headers(options.headers || {});

  if (!(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(url, {
    ...options,
    headers,
    credentials: "include", // send and receive HttpOnly cookies
  });

  if (response.status === 204) {
    return {} as T;
  }

  const contentType = response.headers.get("content-type");
  let data: any = null;
  if (contentType && contentType.includes("application/json")) {
    data = await response.json();
  }

  if (!response.ok) {
    const message = data?.detail || `API Request failed with status ${response.status}`;
    throw new ApiError(response.status, message);
  }

  return data;
}

export const api = {
  // Auth
  login: (email: string, password: string) =>
    request<User>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  logout: () =>
    request<void>("/auth/logout", {
      method: "POST",
    }),

  getMe: () =>
    request<{ user: User; expires_at: string }>("/auth/me"),

  // Users (Admin)
  getUsers: () =>
    request<{ users: User[]; total: number }>("/users"),

  updateUser: (userId: string, body: { full_name?: string; is_active?: boolean }) =>
    request<User>(`/users/${userId}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),

  // Cases
  getCases: (statusFilter?: string) => {
    const q = statusFilter ? `?status_filter=${statusFilter}` : "";
    return request<{ cases: Case[]; total: number }>(`/cases${q}`);
  },

  getCase: (caseId: string) =>
    request<Case>(`/cases/${caseId}`),

  createCase: (data: { title: string; case_number: string; description?: string }) =>
    request<Case>("/cases", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // Evidence
  getEvidence: (caseId: string) =>
    request<{ evidence: EvidenceFile[]; total: number }>(`/cases/${caseId}/evidence`),

  uploadEvidence: (caseId: string, file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return request<EvidenceFile>(`/cases/${caseId}/evidence`, {
      method: "POST",
      body: formData,
    });
  },

  processEvidence: (evidenceId: string) =>
    request<any>(`/evidence/${evidenceId}/process`, {
      method: "POST",
    }),

  verifyIntegrity: (evidenceId: string) =>
    request<any>(`/evidence/${evidenceId}/verify-integrity`, {
      method: "POST",
    }),

  getExtractedText: (evidenceId: string) =>
    request<{
      evidence_id: string;
      original_name: string;
      raw_text: string;
      warnings: any;
      created_at: string;
    }>(`/evidence/${evidenceId}/text`),

  // Events & Timeline
  getTimeline: (
    caseId: string,
    params: {
      date_from?: string;
      date_to?: string;
      review_status?: string;
      q?: string;
      page?: number;
      page_size?: number;
    } = {}
  ) => {
    const query = new URLSearchParams();
    if (params.date_from) query.set("date_from", params.date_from);
    if (params.date_to) query.set("date_to", params.date_to);
    if (params.review_status) query.set("review_status", params.review_status);
    if (params.q) query.set("q", params.q);
    if (params.page) query.set("page", params.page.toString());
    if (params.page_size) query.set("page_size", params.page_size.toString());

    return request<{
      events: TimelineEvent[];
      total: number;
      page: number;
      page_size: number;
      total_dated: number;
      total_undated: number;
    }>(`/cases/${caseId}/events?${query.toString()}`);
  },

  reviewEvent: (
    eventId: string,
    action: "accept" | "reject" | "correct",
    options: { comment?: string; corrected_description?: string } = {}
  ) =>
    request<any>(`/events/${eventId}/review`, {
      method: "POST",
      body: JSON.stringify({ action, ...options }),
    }),

  // Audit Logs
  getAuditLogs: (caseId: string) =>
    request<{ logs: any[]; total: number }>(`/cases/${caseId}/audit`),

  // Reports
  getReports: (caseId: string) =>
    request<{ reports: ReportExport[]; total: number }>(`/cases/${caseId}/exports`),

  generateReport: (
    caseId: string,
    format: "pdf" | "csv" | "json",
    options: { date_from?: string; date_to?: string } = {}
  ) =>
    request<ReportExport>(`/cases/${caseId}/exports`, {
      method: "POST",
      body: JSON.stringify({ format, include_sources: true, ...options }),
    }),

  // Search & Correlation
  searchEvidence: (caseId: string, query: string) =>
    request<{ query: string; results: any[]; total: number }>(
      `/cases/${caseId}/search?q=${encodeURIComponent(query)}`
    ),

  askQuestion: (caseId: string, question: string) =>
    request<{
      question: string;
      answer: string;
      has_grounded_answer: boolean;
      citations: any[];
    }>(`/cases/${caseId}/qa`, {
      method: "POST",
      body: JSON.stringify({ question }),
    }),

  getCorrelations: (caseId: string) =>
    request<{ correlations: any[]; total: number }>(`/cases/${caseId}/correlations`),

  // Live Interactive NLP Pipeline & Demo
  analyzeNLPText: (text: string) =>
    request<import("@/types").NLPAnalysisResult>("/nlp/analyze", {
      method: "POST",
      body: JSON.stringify({ text }),
    }),

  seedDemoCase: () =>
    request<{ status: string; message: string }>("/cases/seed-demo", {
      method: "POST",
    }),
};

import {
  Case,
  CaseMember,
  CaseInsights,
  CaseEntity,
  Citation,
  Correlation,
  EvidenceFile,
  DocumentNLPAnalysis,
  ExtractedText,
  IntegrityResult,
  ReportExport,
  Role,
  RoleName,
  SearchHit,
  TimelineEvent,
  User,
} from "@/types";

const API_BASE = "/api/v1";
let csrfToken: string | null = null;

export class ApiError extends Error {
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

  const method = (options.method || "GET").toUpperCase();
  if (csrfToken && !["GET", "HEAD", "OPTIONS"].includes(method)) {
    headers.set("X-CSRF-Token", csrfToken);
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
  let data: unknown = null;
  if (contentType && contentType.includes("application/json")) {
    data = await response.json();
  }

  if (!response.ok) {
    if (response.status === 401) csrfToken = null;
    // Next.js returns a bare 500 with a non-JSON body when the backend behind
    // the /api proxy is unreachable — surface an actionable message instead of
    // a generic failure.
    if (!data && response.status >= 500) {
      throw new ApiError(
        response.status,
        "Cannot reach the TraceLine backend. Start it with ./dev.sh, or: cd backend && .venv/bin/uvicorn app.main:app --port 8000"
      );
    }
    const detail =
      data && typeof data === "object" && "detail" in data
        ? String((data as { detail: unknown }).detail)
        : null;
    const message = detail || `API Request failed with status ${response.status}`;
    throw new ApiError(response.status, message);
  }

  if (
    data &&
    typeof data === "object" &&
    "csrf_token" in data &&
    typeof (data as { csrf_token: unknown }).csrf_token === "string"
  ) {
    csrfToken = (data as { csrf_token: string }).csrf_token;
  }

  return data as T;
}

export const api = {
  // Auth
  login: (email: string, password: string) =>
    request<User & { csrf_token: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  register: (
    fullName: string,
    email: string,
    password: string,
    role: "reviewer" | "viewer"
  ) =>
    request<User>("/auth/register", {
      method: "POST",
      body: JSON.stringify({
        full_name: fullName,
        email,
        password,
        role,
      }),
    }),

  updateAvatar: (dataUrl: string) =>
    request<User>("/auth/avatar", {
      method: "PUT",
      body: JSON.stringify({ avatar: dataUrl }),
    }),

  removeAvatar: () =>
    request<User>("/auth/avatar", { method: "DELETE" }),

  changePassword: (currentPassword: string, newPassword: string) =>
    request<void>("/auth/change-password", {
      method: "POST",
      body: JSON.stringify({
        current_password: currentPassword,
        new_password: newPassword,
      }),
    }),

  adminResetPassword: (userId: string, newPassword: string) =>
    request<void>(`/users/${userId}/reset-password`, {
      method: "POST",
      body: JSON.stringify({ new_password: newPassword }),
    }),

  logout: async () => {
    try {
      await request<void>("/auth/logout", { method: "POST" });
    } finally {
      csrfToken = null;
    }
  },

  getMe: () =>
    request<{ user: User; expires_at: string; csrf_token: string }>("/auth/me"),

  // Users (Admin)
  getUsers: () =>
    request<{ users: User[]; total: number }>("/users?limit=200"),

  getUserDirectory: (query = "") =>
    request<{ users: User[]; total: number }>(
      `/users/directory?limit=200${query ? `&q=${encodeURIComponent(query)}` : ""}`
    ),

  getRoles: () => request<Role[]>("/roles"),

  assignRoles: (userId: string, roles: RoleName[]) =>
    request<User>(`/users/${userId}/roles`, {
      method: "PUT",
      body: JSON.stringify({ roles }),
    }),

  updateUser: (userId: string, body: { full_name?: string; is_active?: boolean }) =>
    request<User>(`/users/${userId}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),

  // Cases
  getCases: (statusFilter?: string) => {
    const q = statusFilter ? `?status_filter=${statusFilter}` : "";
    const separator = q ? "&" : "?";
    return request<{ cases: Case[]; total: number }>(`/cases${q}${separator}limit=200`);
  },

  getCase: (caseId: string) =>
    request<Case>(`/cases/${caseId}`),

  getCaseInsights: (caseId: string) =>
    request<CaseInsights>(`/cases/${caseId}/insights`),

  updateCase: (
    caseId: string,
    data: { title?: string; description?: string; status?: Case["status"] }
  ) =>
    request<Case>(`/cases/${caseId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),

  getCaseMembers: (caseId: string) =>
    request<CaseMember[]>(`/cases/${caseId}/members`),

  addCaseMember: (
    caseId: string,
    userId: string,
    membershipRole: CaseMember["membership_role"]
  ) =>
    request<CaseMember>(`/cases/${caseId}/members`, {
      method: "POST",
      body: JSON.stringify({ user_id: userId, membership_role: membershipRole }),
    }),

  updateCaseMember: (
    caseId: string,
    userId: string,
    membershipRole: CaseMember["membership_role"]
  ) =>
    request<CaseMember>(`/cases/${caseId}/members/${userId}`, {
      method: "PATCH",
      body: JSON.stringify({ membership_role: membershipRole }),
    }),

  removeCaseMember: (caseId: string, userId: string) =>
    request<void>(`/cases/${caseId}/members/${userId}`, { method: "DELETE" }),

  createCase: (data: { title: string; case_number: string; description?: string }) =>
    request<Case>("/cases", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // Evidence
  getEvidence: (caseId: string) =>
    request<{ evidence: EvidenceFile[]; total: number }>(`/cases/${caseId}/evidence?limit=200`),

  uploadEvidence: (caseId: string, file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return request<EvidenceFile>(`/cases/${caseId}/evidence`, {
      method: "POST",
      body: formData,
    });
  },

  processEvidence: (evidenceId: string, async = false) =>
    request<{ evidence_id: string; status: string; job_id?: string; events_extracted?: number }>(`/evidence/${evidenceId}/process${async ? "?async=true" : ""}`, {
      method: "POST",
    }),

  getEvidenceStatus: (evidenceId: string) =>
    request<{
      id: string;
      ingestion_status: "pending" | "processing" | "completed" | "failed";
      processing_jobs: Array<{
        id: string;
        job_type: string;
        status: string;
        started_at: string | null;
        completed_at: string | null;
        error_message: string | null;
        created_at: string;
      }>;
    }>(`/evidence/${evidenceId}/status`),

  verifyIntegrity: (evidenceId: string) =>
    request<IntegrityResult>(`/evidence/${evidenceId}/verify-integrity`, {
      method: "POST",
    }),

  getExtractedText: (evidenceId: string) =>
    request<ExtractedText>(`/evidence/${evidenceId}/text`),

  getEvidenceInsights: (evidenceId: string) =>
    request<{ evidence_id: string; original_name: string; analysis: DocumentNLPAnalysis }>(
      `/evidence/${evidenceId}/insights`
    ),

  // Events & Timeline
  getTimeline: (
    caseId: string,
    params: {
      date_from?: string;
      date_to?: string;
      review_status?: string;
      approval_status?: string;
      q?: string;
      starred_only?: boolean;
      page?: number;
      page_size?: number;
    } = {}
  ) => {
    const query = new URLSearchParams();
    if (params.date_from) query.set("date_from", params.date_from);
    if (params.date_to) query.set("date_to", params.date_to);
    if (params.review_status) query.set("review_status", params.review_status);
    if (params.approval_status) query.set("approval_status", params.approval_status);
    if (params.q) query.set("q", params.q);
    if (params.starred_only) query.set("starred_only", "true");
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
    request<{ event_id: string; review_status: string; reviewed_by: string }>(`/events/${eventId}/review`, {
      method: "POST",
      body: JSON.stringify({ action, ...options }),
    }),

  approveEvent: (
    eventId: string,
    action: "approve" | "reject" | "request_changes",
    comment?: string
  ) =>
    request<{
      event_id: string;
      approval_status: string;
      approved_by: string;
      approved_at: string;
    }>(`/events/${eventId}/approval`, {
      method: "POST",
      body: JSON.stringify({ action, comment: comment?.trim() || undefined }),
    }),

  createManualEvent: (
    caseId: string,
    data: { description: string; event_type: string; occurred_at?: string }
  ) =>
    request<TimelineEvent>(`/cases/${caseId}/events`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  getCaseEntities: (caseId: string) =>
    request<CaseEntity[]>(`/cases/${caseId}/entities`),

  deleteEvidence: (evidenceId: string) =>
    request<void>(`/evidence/${evidenceId}`, {
      method: "DELETE",
    }),

  deleteCase: (caseId: string) =>
    request<void>(`/cases/${caseId}`, { method: "DELETE" }),

  deleteEvent: (eventId: string) =>
    request<void>(`/events/${eventId}`, { method: "DELETE" }),

  deleteUser: (userId: string) =>
    request<void>(`/users/${userId}`, { method: "DELETE" }),

  getAdminStats: () =>
    request<{
      generated_at: string;
      users: { total: number; active: number; by_role: Record<string, number> };
      cases: { total: number; open: number; closed: number; archived: number };
      evidence: {
        total: number; pending: number; processing: number;
        completed: number; failed: number; storage_mb: number;
      };
      events: {
        total: number; pending: number; accepted: number;
        rejected: number; corrected: number;
        approval: Record<string, number>;
      };
      entities: number;
      reports: { total: number; by_format: Record<string, number> };
      recent_activity: Array<{
        action: string; actor: string; resource_type: string; created_at: string;
      }>;
    }>("/admin/stats"),

  // Notifications
  getNotifications: (caseId?: string) =>
    request<{
      notifications: Array<{
        id: string;
        title: string;
        message: string;
        type: string;
        case_id: string | null;
        is_read: boolean;
        created_at: string;
      }>;
      unread_count: number;
    }>(`/notifications${caseId ? `?case_id=${caseId}` : ""}`),

  markNotificationRead: (id: string) =>
    request<void>(`/notifications/${id}/read`, { method: "POST" }),

  markAllNotificationsRead: (caseId?: string) =>
    request<{ marked_read: number }>(
      `/notifications/read-all${caseId ? `?case_id=${caseId}` : ""}`,
      { method: "POST" }
    ),

  sendNotification: (data: { title: string; message: string; type: string; case_id: string | null }) =>
    request<{ sent: number }>("/notifications/send", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // Collaborative analysis (stars, comments, histogram)
  toggleEventStar: (eventId: string) =>
    request<{ event_id: string; starred: boolean }>(`/events/${eventId}/star`, {
      method: "POST",
    }),

  getEventComments: (eventId: string) =>
    request<Array<{ id: string; author: string; body: string; created_at: string }>>(
      `/events/${eventId}/comments`
    ),

  addEventComment: (eventId: string, body: string) =>
    request<{ id: string; author: string; body: string; created_at: string }>(
      `/events/${eventId}/comments`,
      { method: "POST", body: JSON.stringify({ body }) }
    ),

  getTimelineHistogram: (caseId: string, bucket: "day" | "month" = "day") =>
    request<{
      bucket: string;
      buckets: Array<{ key: string; count: number }>;
      undated: number;
      total: number;
    }>(`/cases/${caseId}/histogram?bucket=${bucket}`),

  // Audit Logs
  getAuditLogs: (caseId: string) =>
    request<{ logs: import("@/types").AuditLog[]; total: number }>(`/cases/${caseId}/audit?limit=200`),

  // Reports
  getReports: (caseId: string) =>
    request<{ reports: ReportExport[]; total: number }>(`/cases/${caseId}/exports?limit=200`),

  generateReport: (
    caseId: string,
    format: "pdf" | "csv" | "json",
    options: {
      date_from?: string;
      date_to?: string;
      include_sources?: boolean;
      include_review_status?: boolean;
      approved_only?: boolean;
    } = {}
  ) =>
    request<ReportExport>(`/cases/${caseId}/exports`, {
      method: "POST",
      body: JSON.stringify({
        format,
        include_sources: options.include_sources ?? true,
        include_review_status: options.include_review_status ?? true,
        approved_only: options.approved_only ?? false,
        ...options,
      }),
    }),

  // Search & Correlation
  searchEvidence: (caseId: string, query: string) =>
    request<{ query: string; results: SearchHit[]; total: number }>(
      `/cases/${caseId}/search?q=${encodeURIComponent(query)}`
    ),

  askQuestion: (caseId: string, question: string) =>
    request<{
      question: string;
      answer: string;
      has_grounded_answer: boolean;
      citations: Citation[];
    }>(`/cases/${caseId}/qa`, {
      method: "POST",
      body: JSON.stringify({ question }),
    }),

  getCorrelations: (caseId: string) =>
    request<{ correlations: Correlation[]; total: number }>(`/cases/${caseId}/correlations`),

  // Live NLP pipeline analyzer
  analyzeNLPText: (text: string) =>
    request<import("@/types").NLPAnalysisResult>("/nlp/analyze", {
      method: "POST",
      body: JSON.stringify({ text }),
    }),
};

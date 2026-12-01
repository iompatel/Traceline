"use client";

import React, { useEffect, useState, use } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  FileText,
  UploadCloud,
  ShieldCheck,
  Download,
  Eye,
  Play,
  ArrowLeft,
  Loader2,
  PenLine,
  Trash2,
  ChevronDown,
} from "lucide-react";
import Navbar from "@/components/Navbar";
import Timeline from "@/components/Timeline";
import EvidenceUploadModal from "@/components/EvidenceUploadModal";
import ReportExportModal from "@/components/ReportExportModal";
import AuditLogViewer from "@/components/AuditLogViewer";
import CrossDocumentCorrelation from "@/components/CrossDocumentCorrelation";
import EntitiesTab from "@/components/EntitiesTab";
import AddManualEventModal from "@/components/AddManualEventModal";
import CaseMembersTab from "@/components/CaseMembersTab";
import ConfirmDialog from "@/components/ConfirmDialog";
import NoticeToast, { Notice } from "@/components/NoticeToast";
import EditCaseModal from "@/components/EditCaseModal";
import ApprovalQueue from "@/components/ApprovalQueue";
import NLPInsightsTab from "@/components/NLPInsightsTab";
import { useAuth } from "@/context/AuthContext";
import { useI18n } from "@/lib/i18n";
import { api } from "@/lib/api";
import { AuditLog, Case, EvidenceFile, ExtractedText, ReportExport, TimelineEvent } from "@/types";

export default function CaseWorkspacePage({ params }: { params: Promise<{ id: string }> }) {
  const resolvedParams = use(params);
  const caseId = resolvedParams.id;

  const { user, isLoading, sessionError, hasRole } = useAuth();
  const { t } = useI18n();
  const router = useRouter();

  const isAdmin = hasRole("admin");

  const [activeTab, setActiveTab] = useState<
    "timeline" | "insights" | "entities" | "evidence" | "members" | "review" | "approval" | "correlation" | "audit" | "reports"
  >("timeline");

  const [caseData, setCaseData] = useState<Case | null>(null);
  const caseRole = caseData?.current_membership_role;
  const canManageCase = isAdmin || caseRole === "lead_investigator";
  const canUpload =
    isAdmin ||
    caseRole === "lead_investigator" ||
    caseRole === "investigator" ||
    (!caseData && hasRole("investigator"));
  const canReview = isAdmin || caseRole === "reviewer" || (!caseData && hasRole("reviewer"));
  const canApprove = isAdmin || caseRole === "approver" || (!caseData && hasRole("approver"));
  const canAudit =
    isAdmin ||
    ["lead_investigator", "investigator", "reviewer", "approver"].includes(caseRole ?? "") ||
    (!caseData &&
      (hasRole("investigator") || hasRole("reviewer") || hasRole("approver")));
  const canExport = canUpload || canApprove;
  const [events, setEvents] = useState<TimelineEvent[]>([]);
  const [reviewEvents, setReviewEvents] = useState<TimelineEvent[]>([]);
  const [pendingTotal, setPendingTotal] = useState(0);
  const [reviewPage, setReviewPage] = useState(1);
  const [approvalEvents, setApprovalEvents] = useState<TimelineEvent[]>([]);
  const [approvalTotal, setApprovalTotal] = useState(0);
  const [approvalPage, setApprovalPage] = useState(1);
  const [totalDated, setTotalDated] = useState(0);
  const [totalUndated, setTotalUndated] = useState(0);
  const [eventsTotal, setEventsTotal] = useState(0);
  const [eventsPage, setEventsPage] = useState(1);
  const [loadingMore, setLoadingMore] = useState(false);
  const [evidenceList, setEvidenceList] = useState<EvidenceFile[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [reportsList, setReportsList] = useState<ReportExport[]>([]);

  const [loading, setLoading] = useState(true);
  const [workspaceError, setWorkspaceError] = useState<string | null>(null);
  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [reportModalOpen, setReportModalOpen] = useState(false);
  const [addEventOpen, setAddEventOpen] = useState(false);
  const [editCaseOpen, setEditCaseOpen] = useState(false);
  const [extractedViewFile, setExtractedViewFile] = useState<ExtractedText | null>(null);
  const [confirmAction, setConfirmAction] = useState<{
    title: string;
    description: string;
    label: string;
    run: () => Promise<void>;
  } | null>(null);
  const [confirmBusy, setConfirmBusy] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);

  // Filters state
  const [filters, setFilters] = useState<{
    dateFrom?: string;
    dateTo?: string;
    status?: string;
    approvalStatus?: string;
    query?: string;
    starredOnly?: boolean;
  }>({});

  const loadCaseWorkspace = async () => {
    setLoading(true);
    setWorkspaceError(null);
    try {
      // Role-gated endpoints are only requested for roles that may read them,
      // so a viewer never triggers a 403 (which previously ejected them from
      // the workspace) while still receiving the full read-only timeline.
      const auditRequest = canAudit
        ? api.getAuditLogs(caseId).catch(() => null)
        : Promise.resolve(null);
      const reportRequest = canExport
        ? api.getReports(caseId).catch(() => null)
        : Promise.resolve(null);
      const reviewRequest = canReview
        ? api.getTimeline(caseId, { review_status: "pending", page: 1, page_size: 200 })
        : Promise.resolve(null);
      const approvalRequest = canApprove
        ? api.getTimeline(caseId, { approval_status: "pending", page: 1, page_size: 200 })
        : Promise.resolve(null);

      const [c, ev, tl, aud, rep, pending, approvals] = await Promise.all([
        api.getCase(caseId),
        api.getEvidence(caseId),
        api.getTimeline(caseId, {
          date_from: filters.dateFrom,
          date_to: filters.dateTo,
          review_status: filters.status,
          approval_status: filters.approvalStatus,
          q: filters.query,
          starred_only: filters.starredOnly,
        }),
        auditRequest,
        reportRequest,
        reviewRequest,
        approvalRequest,
      ]);

      setCaseData(c);
      setEvidenceList(ev.evidence);
      setEvents(tl.events);
      setEventsTotal(tl.total);
      setEventsPage(1);
      setTotalDated(tl.total_dated);
      setTotalUndated(tl.total_undated);
      setAuditLogs(aud?.logs ?? []);
      setReportsList(rep?.reports ?? []);
      setReviewEvents(pending?.events ?? []);
      setPendingTotal(pending?.total ?? 0);
      setReviewPage(1);
      setApprovalEvents(approvals?.events ?? []);
      setApprovalTotal(approvals?.total ?? 0);
      setApprovalPage(1);
    } catch (err: any) {
      console.error(err);
      if (err.status === 403 || err.status === 401) {
        router.push("/");
      } else {
        setWorkspaceError(err.message || "Could not load this case workspace.");
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isLoading) return;
    if (!user && !sessionError) {
      router.push("/login");
      return;
    }
    if (!user) return;
    if (caseId) {
      loadCaseWorkspace();
    }
  }, [caseId, user, isLoading, filters]);

  // ── Real-time watcher ────────────────────────────────────────
  // While any evidence file is being processed in the background, poll its
  // status; the moment it completes, refresh the whole workspace so new
  // timeline events appear without a manual reload.
  const processingEvidenceIds = evidenceList
    .filter((e) => e.ingestion_status === "processing")
    .map((e) => e.id);
  const processingEvidenceKey = [...processingEvidenceIds].sort().join(",");

  useEffect(() => {
    if (processingEvidenceIds.length === 0) return;

    const interval = setInterval(async () => {
      try {
        const stillProcessing: string[] = [];
        for (const eid of processingEvidenceIds) {
          const status = await api.getEvidenceStatus(eid);
          if (status.ingestion_status === "processing") stillProcessing.push(eid);
        }
        // A job finished (completed or failed) — refresh everything once.
        if (stillProcessing.length !== processingEvidenceIds.length) {
          await loadCaseWorkspace();
        }
      } catch {
        // transient poll failure — retry on next tick
      }
    }, 2000);

    return () => clearInterval(interval);
  }, [processingEvidenceKey]);

  const handleReviewEvent = async (
    eventId: string,
    action: "accept" | "reject" | "correct",
    correctedDesc?: string
  ) => {
    try {
      await api.reviewEvent(eventId, action, {
        corrected_description: correctedDesc,
      });
      await loadCaseWorkspace();
    } catch (e: any) {
      setNotice({ tone: "error", message: e.message || "Review action failed." });
    }
  };

  const handleTriggerProcess = async (evidenceId: string) => {
    try {
      // Real-time mode: queue the background job (202) — the watcher above
      // picks up the processing state and refreshes on completion.
      await api.processEvidence(evidenceId, true);
      await loadCaseWorkspace();
    } catch (e: any) {
      setNotice({ tone: "error", message: e.message || "Failed to start processing." });
    }
  };

  const handleLoadMoreEvents = async () => {
    setLoadingMore(true);
    try {
      const next = eventsPage + 1;
      const tl = await api.getTimeline(caseId, {
        date_from: filters.dateFrom,
        date_to: filters.dateTo,
        review_status: filters.status,
        approval_status: filters.approvalStatus,
        q: filters.query,
        starred_only: filters.starredOnly,
        page: next,
      });
      setEvents((prev) => [...prev, ...tl.events]);
      setEventsPage(next);
      setEventsTotal(tl.total);
    } catch (e: any) {
      setNotice({ tone: "error", message: e.message || "Failed to load more events." });
    } finally {
      setLoadingMore(false);
    }
  };

  const handleLoadMoreReviewEvents = async () => {
    setLoadingMore(true);
    try {
      const nextPage = reviewPage + 1;
      const pending = await api.getTimeline(caseId, {
        review_status: "pending",
        page: nextPage,
        page_size: 200,
      });
      setReviewEvents((current) => [...current, ...pending.events]);
      setPendingTotal(pending.total);
      setReviewPage(nextPage);
    } catch (error) {
      setNotice({
        tone: "error",
        message: error instanceof Error ? error.message : "Could not load more review events.",
      });
    } finally {
      setLoadingMore(false);
    }
  };

  const handleApproval = async (
    eventId: string,
    action: "approve" | "reject" | "request_changes",
    comment?: string
  ) => {
    try {
      await api.approveEvent(eventId, action, comment);
      setNotice({ tone: "success", message: `Final decision recorded: ${action.replace("_", " ")}.` });
      await loadCaseWorkspace();
    } catch (error) {
      setNotice({
        tone: "error",
        message: error instanceof Error ? error.message : "Approval action failed.",
      });
      throw error;
    }
  };

  const handleLoadMoreApprovals = async () => {
    setLoadingMore(true);
    try {
      const nextPage = approvalPage + 1;
      const response = await api.getTimeline(caseId, {
        approval_status: "pending",
        page: nextPage,
        page_size: 200,
      });
      setApprovalEvents((current) => [...current, ...response.events]);
      setApprovalTotal(response.total);
      setApprovalPage(nextPage);
    } finally {
      setLoadingMore(false);
    }
  };

  const handleDeleteEvent = async (eventId: string) => {
    try {
      await api.deleteEvent(eventId);
      await loadCaseWorkspace();
    } catch (e: any) {
      setNotice({ tone: "error", message: e.message || "Failed to delete event." });
      throw e;
    }
  };

  const handleDeleteCase = async () => {
    try {
      await api.deleteCase(caseId);
      router.push("/");
    } catch (e: any) {
      setNotice({ tone: "error", message: e.message || "Failed to delete case." });
      throw e;
    }
  };

  const handleDeleteEvidence = async (evidenceId: string) => {
    try {
      await api.deleteEvidence(evidenceId);
      await loadCaseWorkspace();
    } catch (e: any) {
      setNotice({ tone: "error", message: e.message || "Failed to delete evidence." });
      throw e;
    }
  };

  const handleVerifyIntegrity = async (evidenceId: string) => {
    try {
      const res = await api.verifyIntegrity(evidenceId);
      setNotice({
        tone: res.integrity_consistent ? "success" : "error",
        message: `Integrity ${res.integrity_consistent ? "consistent" : "FAILED"}\nRecorded: ${res.recorded_sha256}\nCurrent: ${res.current_sha256}`,
      });
      await loadCaseWorkspace();
    } catch (e: any) {
      setNotice({ tone: "error", message: e.message || "Integrity verification failed." });
    }
  };

  const handleViewExtractedText = async (evidenceId: string) => {
    try {
      const data = await api.getExtractedText(evidenceId);
      setExtractedViewFile(data);
    } catch (e: any) {
      setNotice({ tone: "error", message: e.message || "No extracted text available." });
    }
  };

  if (sessionError) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6 bg-[#f6f5f1] dark:bg-[#111110]">
        <p role="alert" className="card-premium p-6 text-sm text-red-700 dark:text-red-300">{sessionError}</p>
      </main>
    );
  }

  if (isLoading || (loading && !caseData)) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#f6f5f1] dark:bg-[#111110]">
        <div className="text-[13px] font-medium text-[#97928a] animate-pulse">
          Loading case…
        </div>
      </div>
    );
  }

  if (!caseData) {
    return (
      <div className="min-h-screen bg-[#f6f5f1] dark:bg-[#111110]">
        <Navbar />
        <main className="max-w-xl mx-auto px-6 py-20 text-center space-y-4">
          <h1 className="text-lg font-semibold">Case unavailable</h1>
          <p role="alert" className="text-sm text-[#6d6961] dark:text-[#a5a198]">
            {workspaceError || "The case could not be loaded."}
          </p>
          <Link href="/" className="text-sm font-semibold text-[#0f4c81] dark:text-[#8db4d9]">Return to all cases</Link>
        </main>
      </div>
    );
  }

  const tabs = [
    { id: "timeline", label: t("timeline"), count: events.length },
    { id: "insights", label: "NLP insights" },
    { id: "entities", label: t("entities") },
    { id: "evidence", label: t("evidence"), count: evidenceList.length },
    { id: "members", label: "Members" },
    ...(canReview
      ? [{ id: "review", label: t("reviewQueue"), count: pendingTotal }]
      : []),
    ...(canApprove
      ? [{ id: "approval", label: "Approval queue", count: approvalTotal }]
      : []),
    { id: "correlation", label: t("correlations") },
    ...(canAudit
      ? [{ id: "audit", label: t("auditTrail"), count: auditLogs.length }]
      : []),
    ...(canExport
      ? [{ id: "reports", label: t("exports"), count: reportsList.length }]
      : []),
  ];

  return (
    <div className="min-h-screen flex flex-col bg-[#f6f5f1] dark:bg-[#111110]">
      <Navbar
        activeCaseTitle={`${caseData.case_number} — ${caseData.title}`}
        activeCaseId={caseId}
      />

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
        {/* Back Link & Header */}
        <div className="space-y-5">
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 text-[13px] font-medium text-[#6d6961] dark:text-[#a5a198] hover:text-[#1c1b1a] dark:hover:text-[#ecebe7] transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>{t("allCases")}</span>
          </Link>

          <div className="flex flex-col md:flex-row md:items-end justify-between gap-5 p-6 card-premium">
            <div className="space-y-2">
              <div className="flex items-center gap-3">
                <span className="font-mono text-[12px] text-[#6d6961] dark:text-[#a5a198]">
                  {caseData.case_number}
                </span>
                <span className={`text-[11.5px] font-medium ${
                  caseData.status === "open"
                    ? "text-emerald-800 dark:text-emerald-300"
                    : "text-[#97928a]"
                }`}>
                  {caseData.status}
                </span>
                {caseRole && (
                  <span className="text-[10.5px] font-mono uppercase px-2 py-0.5 rounded bg-[#efede6] dark:bg-[#232220] text-[#6d6961] dark:text-[#a5a198]">
                    {caseRole.replaceAll("_", " ")}
                  </span>
                )}
              </div>
              <h1 className="text-[22px] font-semibold tracking-tight text-[#1c1b1a] dark:text-[#ecebe7] leading-snug">
                {caseData.title}
              </h1>
              {caseData.description && (
                <p className="text-[13.5px] text-[#6d6961] dark:text-[#a5a198] max-w-3xl leading-relaxed">
                  {caseData.description}
                </p>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {canManageCase && (
                <button
                  onClick={() => setEditCaseOpen(true)}
                  className="btn-press min-h-10 px-3 py-2 text-[13px] font-medium text-[#6d6961] dark:text-[#a5a198] border border-[#d8d4ca] dark:border-[#3a3936] rounded-lg inline-flex items-center gap-1.5"
                >
                  <PenLine aria-hidden="true" className="w-4 h-4" />
                  Edit case
                </button>
              )}
              {canUpload && (
                <button
                  onClick={() => setUploadModalOpen(true)}
                  className="btn-press px-4 py-2 text-[13px] font-semibold text-white bg-[#0f4c81] hover:bg-[#0c3d68] dark:text-[#111110] dark:bg-[#8db4d9] dark:hover:bg-[#a3c4e4] rounded-lg transition-colors flex items-center gap-1.5"
                >
                  <UploadCloud className="w-4 h-4" />
                  <span>{t("addEvidence")}</span>
                </button>
              )}

              {canExport && (
                <button
                  onClick={() => setReportModalOpen(true)}
                  className="btn-press px-4 py-2 text-[13px] font-medium text-[#6d6961] dark:text-[#a5a198] bg-transparent border border-[#d8d4ca] dark:border-[#3a3936] hover:border-[#b5b0a6] dark:hover:border-[#4a4945] hover:text-[#1c1b1a] dark:hover:text-[#ecebe7] rounded-lg transition-colors flex items-center gap-1.5"
                >
                  <Download className="w-4 h-4" />
                  <span>{t("exportReport")}</span>
                </button>
              )}

              {isAdmin && (
                <button
                  onClick={() => setConfirmAction({
                    title: "Delete case?",
                    description: `Permanently delete ${caseData.case_number} and all attached evidence, events, entities, and reports?`,
                    label: "Delete case",
                    run: handleDeleteCase,
                  })}
                  title="Delete case (admin only)"
                  className="btn-press px-3 py-2 text-[13px] font-medium text-[#97928a] hover:text-[#8c3434] dark:hover:text-[#e3a6a6] hover:bg-[#fdf2f2] dark:hover:bg-[#2a1a1a] border border-transparent hover:border-[#ecc8c8] dark:hover:border-[#4a2a2a] rounded-lg transition-colors flex items-center gap-1.5"
                >
                  <Trash2 className="w-4 h-4" />
                  <span className="hidden sm:inline">{t("delete")}</span>
                </button>
              )}
            </div>
          </div>
        </div>

        {/* Tab Navigation — editorial underline style */}
        <div role="tablist" aria-label="Case workspace" className="flex flex-wrap items-center gap-x-6 gap-y-2 border-b border-[#e3e0d8] dark:border-[#2c2b28]">
          {tabs.map((tab) => {
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id as any)}
                role="tab"
                aria-selected={isActive}
                className={`tab-link flex items-center gap-1.5 ${isActive ? "tab-link-active" : ""}`}
              >
                <span>{tab.label}</span>
                {tab.count !== undefined && (
                  <span className="text-[11px] font-mono text-[#97928a] tabular-nums">
                    {tab.count}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {/* Tab 1: Timeline Explorer */}
        {activeTab === "timeline" && (
          <div className="space-y-4">
            {canUpload && (
              <div className="flex justify-end">
                <button
                  onClick={() => setAddEventOpen(true)}
                  className="btn-press px-4 py-2 text-xs font-semibold text-[#0f4c81] dark:text-[#8db4d9] bg-[#0f4c81]/[0.07] dark:bg-[#8db4d9]/10 border border-[#0f4c81]/25 dark:border-[#8db4d9]/30 rounded-full flex items-center gap-1.5 hover:bg-[#0f4c81]/[0.12] transition-colors"
                >
                  <PenLine className="w-3.5 h-3.5" />
                  <span>{t("recordEvent")}</span>
                </button>
              </div>
            )}

            <Timeline
              caseId={caseId}
              events={events}
              totalDated={totalDated}
              totalUndated={totalUndated}
              onReview={handleReviewEvent}
              onFilterChange={(f) => setFilters(f)}
              canReview={canReview}
              canCollaborate={canAudit}
              loading={loading}
            />

            {events.length < eventsTotal && (
              <div className="flex justify-center pt-1">
                <button
                  onClick={handleLoadMoreEvents}
                  disabled={loadingMore}
                  className="btn-press px-5 py-2.5 text-xs font-semibold text-gray-700 dark:text-gray-200 bg-[#ffffff] dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936] rounded-full hover:bg-gray-50 dark:hover:bg-gray-800 shadow-subtle disabled:opacity-50 flex items-center gap-1.5"
                >
                  {loadingMore ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <ChevronDown className="w-3.5 h-3.5" />
                  )}
                  <span>
                    {loadingMore
                      ? t("loading")
                      : `${t("loadMore")} (${events.length} / ${eventsTotal})`}
                  </span>
                </button>
              </div>
            )}
          </div>
        )}

        {/* Tab 2: Entities */}
        {activeTab === "entities" && <EntitiesTab caseId={caseId} />}

        {activeTab === "insights" && (
          <NLPInsightsTab
            key={`${eventsTotal}-${evidenceList.filter((item) => item.ingestion_status === "completed").length}`}
            caseId={caseId}
          />
        )}

        {activeTab === "members" && (
          <CaseMembersTab caseId={caseId} canManage={canManageCase} />
        )}

        {/* Tab 2: Evidence Files */}
        {activeTab === "evidence" && (
          <div className="space-y-4">
            <div className="rounded-3xl bg-white dark:bg-[#1b1a19] border border-gray-200/80 dark:border-[#2c2b28] shadow-subtle overflow-hidden">
              <div className="px-4 sm:px-6 py-4 border-b border-gray-100 dark:border-[#2c2b28] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h3 className="text-sm font-semibold text-gray-900 dark:text-gray-100">
                    Ingested Digital Evidence Files
                  </h3>
                  <p className="text-xs text-gray-500">
                    SHA-256 integrity fingerprints & document text extraction
                  </p>
                </div>
                {canUpload && (
                  <button
                    onClick={() => setUploadModalOpen(true)}
                    className="px-3 py-1.5 text-xs font-semibold text-white bg-[#0f4c81] rounded-full hover:bg-[#0c3d68] shadow-sm"
                  >
                    + Intake File
                  </button>
                )}
              </div>

              {evidenceList.length === 0 ? (
                <div className="py-16 text-center text-xs text-gray-400">
                  No evidence files uploaded for this case yet. Click &ldquo;Intake Evidence&rdquo; to begin.
                </div>
              ) : (
                <div className="divide-y divide-gray-100 dark:divide-[#2c2b28]">
                  {evidenceList.map((file) => (
                    <div
                      key={file.id}
                      className="p-4 sm:p-5 flex flex-col xl:flex-row xl:items-center justify-between gap-4 hover:bg-gray-50/50 dark:hover:bg-[#232220]/50 transition-colors"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center space-x-2">
                          <FileText className="w-4 h-4 text-[#0f4c81]" />
                          <span className="text-xs font-semibold text-gray-900 dark:text-gray-100 break-all">
                            {file.original_name}
                          </span>
                          <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded-full bg-gray-100 text-gray-600">
                            {file.media_type}
                          </span>
                          <span
                            className={`text-[10px] font-semibold px-2 py-0.5 rounded-full flex items-center gap-1.5 ${
                              file.ingestion_status === "completed"
                                ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                                : file.ingestion_status === "processing"
                                ? "bg-blue-50 text-blue-700 border border-blue-200"
                                : file.ingestion_status === "failed"
                                ? "bg-red-50 text-red-700 border border-red-200"
                                : "bg-amber-50 text-amber-700 border border-amber-200"
                            }`}
                          >
                            {file.ingestion_status === "processing" && (
                              <span className="live-dot w-1.5 h-1.5 rounded-full bg-blue-500" />
                            )}
                            {file.ingestion_status.toUpperCase()}
                          </span>
                        </div>

                        <div className="font-mono text-[11px] text-gray-400 space-x-4">
                          <span>SHA-256: <b className="text-gray-600">{file.sha256}</b></span>
                          <span>•</span>
                          <span>Size: {(file.size_bytes / 1024).toFixed(1)} KB</span>
                          <span>•</span>
                          <span>Uploaded: {new Date(file.uploaded_at).toLocaleDateString()}</span>
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        <button
                          onClick={() => handleVerifyIntegrity(file.id)}
                          className="px-3 py-1.5 text-xs font-semibold text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-xl transition-colors flex items-center space-x-1"
                        >
                          <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
                          <span>Verify SHA-256</span>
                        </button>

                        {canAudit && (
                          <a
                            href={`/api/v1/evidence/${file.id}/download`}
                            className="min-h-10 px-3 py-1.5 text-xs font-semibold text-gray-700 dark:text-gray-200 bg-gray-100 dark:bg-gray-800 hover:bg-gray-200 dark:hover:bg-gray-700 rounded-xl transition-colors inline-flex items-center gap-1"
                          >
                            <Download aria-hidden="true" className="w-3.5 h-3.5" />
                            Download
                          </a>
                        )}

                        <button
                          onClick={() => handleViewExtractedText(file.id)}
                          className="px-3 py-1.5 text-xs font-semibold text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-xl transition-colors flex items-center space-x-1"
                        >
                          <Eye className="w-3.5 h-3.5" />
                          <span>View Text</span>
                        </button>

                        {canUpload && file.ingestion_status === "processing" && (
                          <span className="px-3 py-1.5 text-xs font-semibold text-[#0f4c81] bg-blue-50 border border-blue-200 rounded-xl flex items-center space-x-1.5">
                            <Loader2 className="w-3.5 h-3.5 animate-spin" />
                            <span>Live NLP…</span>
                          </span>
                        )}

                        {canUpload && file.ingestion_status !== "processing" && (
                          <button
                            onClick={() => handleTriggerProcess(file.id)}
                            className="px-3 py-1.5 text-xs font-semibold text-white bg-[#0f4c81] hover:bg-[#0c3d68] rounded-xl transition-colors flex items-center space-x-1 shadow-sm"
                          >
                            <Play className="w-3.5 h-3.5 fill-white" />
                            <span>Run NLP</span>
                          </button>
                        )}

                        {isAdmin && (
                          <button
                            onClick={() => setConfirmAction({
                              title: "Delete evidence?",
                              description: `Permanently delete “${file.original_name}”, its extracted events, and processing history?`,
                              label: "Delete evidence",
                              run: () => handleDeleteEvidence(file.id),
                            })}
                            title="Delete evidence (admin only — audit logged)"
                            className="p-2 text-gray-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-950/40 rounded-xl transition-colors"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
              {reviewEvents.length < pendingTotal && (
                <button
                  type="button"
                  onClick={() => void handleLoadMoreReviewEvents()}
                  disabled={loadingMore}
                  className="mx-auto min-h-11 px-4 rounded-lg border border-[#d8d4ca] dark:border-[#3a3936] text-xs font-semibold inline-flex items-center gap-2"
                >
                  {loadingMore && <Loader2 aria-hidden="true" className="w-4 h-4 animate-spin" />}
                  Load more pending events ({reviewEvents.length} / {pendingTotal})
                </button>
              )}
            </div>

            {/* Extracted Text Inspector Drawer */}
            {extractedViewFile && (
              <div className="p-6 rounded-3xl bg-white dark:bg-[#1b1a19] border border-gray-200 dark:border-[#2c2b28] shadow-card space-y-3">
                <div className="flex items-center justify-between">
                  <h4 className="text-sm font-semibold text-gray-900 dark:text-gray-100">
                    Normalized Ingestion Text: {extractedViewFile.original_name}
                  </h4>
                  <button
                    onClick={() => setExtractedViewFile(null)}
                    className="text-xs text-gray-400 hover:text-gray-600"
                  >
                    Close Viewer
                  </button>
                </div>
                {extractedViewFile.nlp_metadata && (
                  <div className="flex flex-wrap gap-2 text-[11px]">
                    <span className="px-2 py-1 rounded-full bg-blue-50 dark:bg-blue-950/40 text-blue-800 dark:text-blue-200">
                      {extractedViewFile.nlp_metadata.language.label}
                    </span>
                    <span className="px-2 py-1 rounded-full bg-purple-50 dark:bg-purple-950/40 text-purple-800 dark:text-purple-200 capitalize">
                      {extractedViewFile.nlp_metadata.document_type.label.replaceAll("_", " ")}
                    </span>
                    {extractedViewFile.nlp_metadata.keywords.slice(0, 6).map((keyword) => (
                      <span key={keyword.term} className="px-2 py-1 rounded-full bg-[#f6f5f1] dark:bg-[#232220] border border-[#e3e0d8] dark:border-[#3a3936]">
                        {keyword.term}
                      </span>
                    ))}
                  </div>
                )}
                <div className="p-4 rounded-2xl bg-gray-900 text-gray-300 font-mono text-xs max-h-96 overflow-y-auto whitespace-pre-wrap leading-relaxed">
                  {extractedViewFile.raw_text}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Tab 3: Review Queue */}
        {activeTab === "review" && (
          <div className="space-y-4">
            <div className="rounded-3xl bg-white dark:bg-[#1b1a19] border border-gray-200/80 dark:border-[#2c2b28] shadow-subtle p-4 sm:p-6 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-semibold text-gray-900 dark:text-gray-100">
                    Reviewer Verification Queue
                  </h3>
                  <p className="text-xs text-gray-500">
                    Candidate events awaiting investigator acceptance, rejection, or refinement
                  </p>
                </div>
                <span className="text-xs font-mono font-bold px-3 py-1 rounded-full bg-amber-50 dark:bg-amber-950/40 text-amber-800 dark:text-amber-200 border border-amber-200 dark:border-amber-800">
                  {pendingTotal} Pending Actions
                </span>
              </div>

              {reviewEvents.length === 0 ? (
                <div className="py-12 text-center text-xs text-gray-400">
                  All candidate events have been reviewed!
                </div>
              ) : (
                <div className="divide-y divide-gray-100 dark:divide-[#2c2b28]">
                  {reviewEvents.map((pe) => (
                    <div key={pe.id} className="py-4 space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-mono font-bold text-gray-900 dark:text-gray-100">
                          {pe.times[0]?.normalized_start
                            ? new Date(pe.times[0].normalized_start).toLocaleString()
                            : "[Undated]"}
                        </span>
                        <div className="flex items-center space-x-2">
                          <button
                            onClick={() => handleReviewEvent(pe.id, "accept")}
                            className="px-3 py-1 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded-lg shadow-sm"
                          >
                            Accept
                          </button>
                          <button
                            onClick={() => handleReviewEvent(pe.id, "reject")}
                            className="px-3 py-1 text-xs font-semibold text-red-600 border border-red-200 hover:bg-red-50 rounded-lg"
                          >
                            Reject
                          </button>
                          {isAdmin && (
                            <button
                              onClick={() => setConfirmAction({
                                title: "Delete event?",
                                description: "Permanently remove this event from the timeline? The action is retained in the audit trail.",
                                label: "Delete event",
                                run: () => handleDeleteEvent(pe.id),
                              })}
                              title="Delete permanently (admin only)"
                              className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          )}
                        </div>
                      </div>
                      <p className="text-xs font-medium text-gray-800">{pe.description}</p>
                      {pe.sources[0] && (
                        <p className="font-serif italic text-xs text-gray-500 dark:text-gray-300 bg-gray-50 dark:bg-[#232220] p-2.5 rounded-xl border border-gray-100 dark:border-[#3a3936]">
                          &ldquo;{pe.sources[0].source_quote}&rdquo;
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {activeTab === "approval" && canApprove && (
          <ApprovalQueue
            events={approvalEvents}
            total={approvalTotal}
            loading={loadingMore}
            onAction={handleApproval}
            onLoadMore={handleLoadMoreApprovals}
          />
        )}

        {/* Tab 4: Correlations & Grounded Q&A */}
        {activeTab === "correlation" && <CrossDocumentCorrelation caseId={caseId} />}

        {/* Tab 5: Audit Trail */}
        {activeTab === "audit" && <AuditLogViewer logs={auditLogs} loading={loading} />}

        {/* Tab 6: Report Exports */}
        {activeTab === "reports" && (
          <div className="space-y-4">
            <div className="rounded-3xl bg-white dark:bg-[#1b1a19] border border-gray-200/80 dark:border-[#2c2b28] shadow-subtle p-4 sm:p-6 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-semibold text-gray-900 dark:text-gray-100">
                    Generated Case Reports & Export Dossiers
                  </h3>
                  <p className="text-xs text-gray-500">
                    Historical reports with cryptographic SHA-256 verification hashes
                  </p>
                </div>
                <button
                  onClick={() => setReportModalOpen(true)}
                  className="px-4 py-2 text-xs font-semibold text-white bg-[#0f4c81] hover:bg-[#0c3d68] rounded-full shadow-sm"
                >
                  + Generate New Export
                </button>
              </div>

              {reportsList.length === 0 ? (
                <div className="py-12 text-center text-xs text-gray-400">
                  No reports generated yet. Click &ldquo;Generate New Export&rdquo; to create a PDF, CSV, or JSON dossier.
                </div>
              ) : (
                <div className="divide-y divide-gray-100 dark:divide-[#2c2b28]">
                  {reportsList.map((r) => (
                    <div key={r.id} className="py-4 flex items-center justify-between">
                      <div className="space-y-1">
                        <div className="flex items-center space-x-2">
                          <span className="font-mono text-xs font-bold uppercase px-2.5 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-200">
                            {r.format}
                          </span>
                          <span className="text-xs font-semibold text-gray-900 dark:text-gray-100">
                            Report Export {r.id.substring(0, 8)}
                          </span>
                        </div>
                        <p className="text-[11px] font-mono text-gray-400 break-all">
                          SHA-256: <b className="text-gray-600">{r.report_hash}</b>
                        </p>
                      </div>

                      <a
                        href={`/api/v1/exports/${r.id}/download`}
                        target="_blank"
                        rel="noreferrer"
                        className="px-3.5 py-1.5 text-xs font-semibold text-[#0f4c81] hover:bg-blue-50 border border-blue-200 rounded-xl transition-colors flex items-center space-x-1"
                      >
                        <Download className="w-3.5 h-3.5" />
                        <span>Download</span>
                      </a>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </main>

      {/* Modals */}
      {uploadModalOpen && (
        <EvidenceUploadModal
          caseId={caseId}
          onClose={() => setUploadModalOpen(false)}
          onUploaded={loadCaseWorkspace}
        />
      )}

      {reportModalOpen && canExport && (
        <ReportExportModal
          caseId={caseId}
          onClose={() => setReportModalOpen(false)}
          onGenerated={loadCaseWorkspace}
        />
      )}

      {addEventOpen && (
        <AddManualEventModal
          caseId={caseId}
          onClose={() => setAddEventOpen(false)}
          onCreated={loadCaseWorkspace}
        />
      )}
      {editCaseOpen && (
        <EditCaseModal
          caseData={caseData}
          onClose={() => setEditCaseOpen(false)}
          onSaved={loadCaseWorkspace}
        />
      )}

      {confirmAction && (
        <ConfirmDialog
          title={confirmAction.title}
          description={confirmAction.description}
          confirmLabel={confirmAction.label}
          busy={confirmBusy}
          onCancel={() => setConfirmAction(null)}
          onConfirm={async () => {
            setConfirmBusy(true);
            try {
              await confirmAction.run();
              setConfirmAction(null);
            } finally {
              setConfirmBusy(false);
            }
          }}
        />
      )}
      {notice && <NoticeToast notice={notice} onClose={() => setNotice(null)} />}
    </div>
  );
}

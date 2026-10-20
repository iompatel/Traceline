"use client";

import React, { useEffect, useState, use } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Clock,
  FileText,
  UploadCloud,
  CheckCircle2,
  ShieldCheck,
  History,
  Download,
  Search,
  Network,
  Eye,
  Play,
  ArrowLeft,
  AlertTriangle,
  Folder,
  Layers,
} from "lucide-react";
import Navbar from "@/components/Navbar";
import Timeline from "@/components/Timeline";
import EvidenceUploadModal from "@/components/EvidenceUploadModal";
import ReportExportModal from "@/components/ReportExportModal";
import AuditLogViewer from "@/components/AuditLogViewer";
import CrossDocumentCorrelation from "@/components/CrossDocumentCorrelation";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";
import { AuditLog, Case, EvidenceFile, ReportExport, TimelineEvent } from "@/types";

export default function CaseWorkspacePage({ params }: { params: Promise<{ id: string }> }) {
  const resolvedParams = use(params);
  const caseId = resolvedParams.id;

  const { user, isLoading, hasRole } = useAuth();
  const router = useRouter();

  const [activeTab, setActiveTab] = useState<
    "timeline" | "evidence" | "review" | "correlation" | "audit" | "reports"
  >("timeline");

  const [caseData, setCaseData] = useState<Case | null>(null);
  const [events, setEvents] = useState<TimelineEvent[]>([]);
  const [totalDated, setTotalDated] = useState(0);
  const [totalUndated, setTotalUndated] = useState(0);
  const [evidenceList, setEvidenceList] = useState<EvidenceFile[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [reportsList, setReportsList] = useState<ReportExport[]>([]);

  const [loading, setLoading] = useState(true);
  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [reportModalOpen, setReportModalOpen] = useState(false);
  const [extractedViewFile, setExtractedViewFile] = useState<any | null>(null);

  // Filters state
  const [filters, setFilters] = useState<{
    dateFrom?: string;
    dateTo?: string;
    status?: string;
    query?: string;
  }>({});

  const loadCaseWorkspace = async () => {
    setLoading(true);
    try {
      const c = await api.getCase(caseId);
      setCaseData(c);

      const ev = await api.getEvidence(caseId);
      setEvidenceList(ev.evidence);

      const tl = await api.getTimeline(caseId, {
        date_from: filters.dateFrom,
        date_to: filters.dateTo,
        review_status: filters.status,
        q: filters.query,
      });
      setEvents(tl.events);
      setTotalDated(tl.total_dated);
      setTotalUndated(tl.total_undated);

      const aud = await api.getAuditLogs(caseId);
      setAuditLogs(aud.logs);

      const rep = await api.getReports(caseId);
      setReportsList(rep.reports);
    } catch (err: any) {
      console.error(err);
      if (err.status === 403 || err.status === 401) {
        router.push("/");
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!isLoading && !user) {
      router.push("/login");
      return;
    }
    if (caseId) {
      loadCaseWorkspace();
    }
  }, [caseId, user, isLoading, filters]);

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
      alert(e.message || "Review action failed.");
    }
  };

  const handleTriggerProcess = async (evidenceId: string) => {
    try {
      await api.processEvidence(evidenceId);
      await loadCaseWorkspace();
    } catch (e: any) {
      alert(e.message || "Processing failed.");
    }
  };

  const handleVerifyIntegrity = async (evidenceId: string) => {
    try {
      const res = await api.verifyIntegrity(evidenceId);
      alert(
        `Integrity Check: ${res.integrity_consistent ? "CONSISTENT" : "FAILED"}\nRecorded: ${
          res.recorded_sha256
        }\nCurrent: ${res.current_sha256}`
      );
      await loadCaseWorkspace();
    } catch (e: any) {
      alert(e.message || "Integrity verification failed.");
    }
  };

  const handleViewExtractedText = async (evidenceId: string) => {
    try {
      const data = await api.getExtractedText(evidenceId);
      setExtractedViewFile(data);
    } catch (e: any) {
      alert(e.message || "No extracted text available.");
    }
  };

  if (isLoading || !caseData) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#fbfbfd]">
        <div className="text-xs font-semibold text-gray-400 animate-pulse">
          Loading case workspace...
        </div>
      </div>
    );
  }

  const pendingEvents = events.filter((e) => e.review_status === "pending");
  const canUpload = hasRole("admin") || hasRole("investigator");

  return (
    <div className="min-h-screen flex flex-col bg-[#fbfbfd]">
      <Navbar activeCaseTitle={`${caseData.case_number} — ${caseData.title}`} />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
        {/* Back Link & Header */}
        <div className="space-y-4">
          <Link
            href="/"
            className="inline-flex items-center space-x-1.5 text-xs font-semibold text-gray-500 hover:text-gray-900 transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Back to Cases Dossiers</span>
          </Link>

          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-6 rounded-3xl bg-white border border-gray-200/80 shadow-subtle">
            <div className="space-y-1.5">
              <div className="flex items-center space-x-2">
                <span className="text-[10px] font-mono font-bold px-2.5 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-200">
                  {caseData.case_number}
                </span>
                <span className="text-[10px] uppercase font-semibold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                  {caseData.status}
                </span>
              </div>
              <h1 className="text-xl font-bold tracking-tight text-gray-900">
                {caseData.title}
              </h1>
              {caseData.description && (
                <p className="text-xs text-gray-500 max-w-3xl leading-relaxed">
                  {caseData.description}
                </p>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {canUpload && (
                <button
                  onClick={() => setUploadModalOpen(true)}
                  className="px-4 py-2 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-full transition-colors flex items-center space-x-1.5 shadow-sm"
                >
                  <UploadCloud className="w-4 h-4" />
                  <span>Intake Evidence</span>
                </button>
              )}

              <button
                onClick={() => setReportModalOpen(true)}
                className="px-4 py-2 text-xs font-semibold text-gray-700 bg-white hover:bg-gray-50 border border-gray-200 rounded-full transition-colors flex items-center space-x-1.5 shadow-subtle"
              >
                <Download className="w-4 h-4 text-gray-500" />
                <span>Export Report</span>
              </button>
            </div>
          </div>
        </div>

        {/* Tab Navigation */}
        <div className="flex flex-wrap items-center gap-1 border-b border-gray-200 pb-2">
          {[
            { id: "timeline", label: "Chronological Timeline", count: events.length, icon: Clock },
            { id: "evidence", label: "Evidence Files", count: evidenceList.length, icon: Folder },
            { id: "review", label: "Review Queue", count: pendingEvents.length, icon: CheckCircle2 },
            { id: "correlation", label: "Correlations & Q&A", icon: Network },
            { id: "audit", label: "Audit Trail", count: auditLogs.length, icon: History },
            { id: "reports", label: "Exports History", count: reportsList.length, icon: FileText },
          ].map((tab) => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id as any)}
                className={`flex items-center space-x-2 px-4 py-2 rounded-full text-xs font-semibold transition-all ${
                  isActive
                    ? "bg-gray-900 text-white shadow-sm"
                    : "text-gray-600 hover:bg-gray-100 hover:text-gray-900"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{tab.label}</span>
                {tab.count !== undefined && (
                  <span
                    className={`text-[10px] font-mono px-1.5 py-0.2 rounded-full ${
                      isActive ? "bg-gray-800 text-gray-200" : "bg-gray-200/80 text-gray-700"
                    }`}
                  >
                    {tab.count}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {/* Tab 1: Timeline Explorer */}
        {activeTab === "timeline" && (
          <Timeline
            events={events}
            totalDated={totalDated}
            totalUndated={totalUndated}
            onReview={handleReviewEvent}
            onFilterChange={(f) => setFilters(f)}
            loading={loading}
          />
        )}

        {/* Tab 2: Evidence Files */}
        {activeTab === "evidence" && (
          <div className="space-y-4">
            <div className="rounded-3xl bg-white border border-gray-200/80 shadow-subtle overflow-hidden">
              <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-semibold text-gray-900">
                    Ingested Digital Evidence Files
                  </h3>
                  <p className="text-xs text-gray-500">
                    SHA-256 integrity fingerprints & document text extraction
                  </p>
                </div>
                {canUpload && (
                  <button
                    onClick={() => setUploadModalOpen(true)}
                    className="px-3 py-1.5 text-xs font-semibold text-white bg-blue-600 rounded-full hover:bg-blue-700 shadow-sm"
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
                <div className="divide-y divide-gray-100">
                  {evidenceList.map((file) => (
                    <div
                      key={file.id}
                      className="p-5 flex flex-col md:flex-row md:items-center justify-between gap-4 hover:bg-gray-50/50 transition-colors"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center space-x-2">
                          <FileText className="w-4 h-4 text-blue-500" />
                          <span className="text-xs font-semibold text-gray-900">
                            {file.original_name}
                          </span>
                          <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded-full bg-gray-100 text-gray-600">
                            {file.media_type}
                          </span>
                          <span
                            className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${
                              file.ingestion_status === "completed"
                                ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                                : file.ingestion_status === "processing"
                                ? "bg-blue-50 text-blue-700 border border-blue-200 animate-pulse"
                                : "bg-amber-50 text-amber-700 border border-amber-200"
                            }`}
                          >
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

                      <div className="flex items-center space-x-2">
                        <button
                          onClick={() => handleVerifyIntegrity(file.id)}
                          className="px-3 py-1.5 text-xs font-semibold text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-xl transition-colors flex items-center space-x-1"
                        >
                          <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
                          <span>Verify SHA-256</span>
                        </button>

                        <button
                          onClick={() => handleViewExtractedText(file.id)}
                          className="px-3 py-1.5 text-xs font-semibold text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-xl transition-colors flex items-center space-x-1"
                        >
                          <Eye className="w-3.5 h-3.5" />
                          <span>View Text</span>
                        </button>

                        {canUpload && file.ingestion_status !== "processing" && (
                          <button
                            onClick={() => handleTriggerProcess(file.id)}
                            className="px-3 py-1.5 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-xl transition-colors flex items-center space-x-1 shadow-sm"
                          >
                            <Play className="w-3.5 h-3.5 fill-white" />
                            <span>Run NLP</span>
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Extracted Text Inspector Drawer */}
            {extractedViewFile && (
              <div className="p-6 rounded-3xl bg-white border border-gray-200 shadow-card space-y-3">
                <div className="flex items-center justify-between">
                  <h4 className="text-sm font-semibold text-gray-900">
                    Normalized Ingestion Text: {extractedViewFile.original_name}
                  </h4>
                  <button
                    onClick={() => setExtractedViewFile(null)}
                    className="text-xs text-gray-400 hover:text-gray-600"
                  >
                    Close Viewer
                  </button>
                </div>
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
            <div className="rounded-3xl bg-white border border-gray-200/80 shadow-subtle p-6 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-semibold text-gray-900">
                    Reviewer Verification Queue
                  </h3>
                  <p className="text-xs text-gray-500">
                    Candidate events awaiting investigator acceptance, rejection, or refinement
                  </p>
                </div>
                <span className="text-xs font-mono font-bold px-3 py-1 rounded-full bg-amber-50 text-amber-800 border border-amber-200">
                  {pendingEvents.length} Pending Actions
                </span>
              </div>

              {pendingEvents.length === 0 ? (
                <div className="py-12 text-center text-xs text-gray-400">
                  All candidate events have been reviewed!
                </div>
              ) : (
                <div className="divide-y divide-gray-100">
                  {pendingEvents.map((pe) => (
                    <div key={pe.id} className="py-4 space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-mono font-bold text-gray-900">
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
                        </div>
                      </div>
                      <p className="text-xs font-medium text-gray-800">{pe.description}</p>
                      {pe.sources[0] && (
                        <p className="font-serif italic text-xs text-gray-500 bg-gray-50 p-2.5 rounded-xl border border-gray-100">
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

        {/* Tab 4: Correlations & Grounded Q&A */}
        {activeTab === "correlation" && <CrossDocumentCorrelation caseId={caseId} />}

        {/* Tab 5: Audit Trail */}
        {activeTab === "audit" && <AuditLogViewer logs={auditLogs} loading={loading} />}

        {/* Tab 6: Report Exports */}
        {activeTab === "reports" && (
          <div className="space-y-4">
            <div className="rounded-3xl bg-white border border-gray-200/80 shadow-subtle p-6 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-semibold text-gray-900">
                    Generated Case Reports & Export Dossiers
                  </h3>
                  <p className="text-xs text-gray-500">
                    Historical reports with cryptographic SHA-256 verification hashes
                  </p>
                </div>
                <button
                  onClick={() => setReportModalOpen(true)}
                  className="px-4 py-2 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-full shadow-sm"
                >
                  + Generate New Export
                </button>
              </div>

              {reportsList.length === 0 ? (
                <div className="py-12 text-center text-xs text-gray-400">
                  No reports generated yet. Click &ldquo;Generate New Export&rdquo; to create a PDF, CSV, or JSON dossier.
                </div>
              ) : (
                <div className="divide-y divide-gray-100">
                  {reportsList.map((r) => (
                    <div key={r.id} className="py-4 flex items-center justify-between">
                      <div className="space-y-1">
                        <div className="flex items-center space-x-2">
                          <span className="font-mono text-xs font-bold uppercase px-2.5 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-200">
                            {r.format}
                          </span>
                          <span className="text-xs font-semibold text-gray-900">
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
                        className="px-3.5 py-1.5 text-xs font-semibold text-blue-600 hover:bg-blue-50 border border-blue-200 rounded-xl transition-colors flex items-center space-x-1"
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

      {reportModalOpen && (
        <ReportExportModal caseId={caseId} onClose={() => setReportModalOpen(false)} />
      )}
    </div>
  );
}

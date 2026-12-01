"use client";

import React, { useEffect, useState } from "react";
import {
  Clock,
  Star,
  MessageSquare,
  CheckCircle2,
  XCircle,
  Edit3,
  AlertTriangle,
  Search,
  Users,
  Eye,
} from "lucide-react";
import { TemporalPrecision, TimelineEvent } from "@/types";
import { useI18n } from "@/lib/i18n";
import { api } from "@/lib/api";
import SourceInspectorModal from "./SourceInspectorModal";
import EventCommentsModal from "./EventCommentsModal";

interface TimelineProps {
  caseId: string;
  events: TimelineEvent[];
  totalDated: number;
  totalUndated: number;
  onReview: (eventId: string, action: "accept" | "reject" | "correct", correctedDesc?: string) => Promise<void>;
  onFilterChange: (filters: {
    dateFrom?: string;
    dateTo?: string;
    status?: string;
    approvalStatus?: string;
    query?: string;
    starredOnly?: boolean;
  }) => void;
  canReview: boolean;
  canCollaborate: boolean;
  loading?: boolean;
}

function HistogramStrip({ caseId }: { caseId: string }) {
  const { t } = useI18n();
  const [data, setData] = useState<{ buckets: Array<{ key: string; count: number }>; undated: number } | null>(null);
  const [bucket, setBucket] = useState<"day" | "month">("month");

  useEffect(() => {
    let cancelled = false;
    api.getTimelineHistogram(caseId, bucket)
      .then((d) => !cancelled && setData(d))
      .catch(() => !cancelled && setData(null));
    return () => { cancelled = true; };
  }, [caseId, bucket]);

  if (!data || data.buckets.length === 0) return null;
  const max = Math.max(...data.buckets.map((b) => b.count));
  return (
    <div className="card-premium p-4 space-y-2.5">
      <div className="flex items-center justify-between">
        <p className="small-caps">{t("density")}</p>
        <div className="flex gap-3 text-[12px]">
          {(["month", "day"] as const).map((b) => (
            <button
              key={b}
              onClick={() => setBucket(b)}
              className={`font-medium transition-colors ${bucket === b ? "text-[#0f4c81] dark:text-[#8db4d9] underline underline-offset-4" : "text-[#97928a] hover:text-[#1c1b1a] dark:hover:text-[#ecebe7]"}`}
            >
              {b}
            </button>
          ))}
        </div>
      </div>
      <div className="flex items-end gap-px h-12">
        {data.buckets.map((b) => (
          <div
            key={b.key}
            title={`${b.key}: ${b.count} event${b.count === 1 ? "" : "s"}`}
            role="img"
            aria-label={`${b.key}: ${b.count} event${b.count === 1 ? "" : "s"}`}
            className="flex-1 min-w-[3px] bg-[#0f4c81]/70 dark:bg-[#8db4d9]/70 hover:bg-[#0f4c81] dark:hover:bg-[#8db4d9] rounded-t-sm transition-colors"
            style={{ height: `${Math.max(6, (b.count / max) * 100)}%` }}
          />
        ))}
      </div>
      <p className="text-[11px] text-[#97928a] font-mono">
        {data.buckets.length} {bucket} buckets{data.undated > 0 ? ` · ${data.undated} undated (excluded)` : ""}
      </p>
    </div>
  );
}

export default function Timeline({
  caseId,
  events,
  totalDated,
  totalUndated,
  onReview,
  onFilterChange,
  canReview,
  canCollaborate,
  loading = false,
}: TimelineProps) {
  const { t } = useI18n();
  const [selectedEvent, setSelectedEvent] = useState<TimelineEvent | null>(null);
  const [commentsEvent, setCommentsEvent] = useState<TimelineEvent | null>(null);
  const [starredOnly, setStarredOnly] = useState(false);
  const [editingEventId, setEditingEventId] = useState<string | null>(null);
  const [localEvents, setLocalEvents] = useState<TimelineEvent[]>(events);
  useEffect(() => setLocalEvents(events), [events]);
  const [editDescription, setEditDescription] = useState<string>("");

  // Filters state
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [approvalFilter, setApprovalFilter] = useState("all");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onFilterChange({
      query: searchQuery,
      status: statusFilter === "all" ? undefined : statusFilter,
      approvalStatus: approvalFilter === "all" ? undefined : approvalFilter,
      dateFrom: dateFrom || undefined,
      dateTo: dateTo || undefined,
      starredOnly: starredOnly || undefined,
    });
  };

  const handleToggleStar = async (eventId: string) => {
    try {
      const res = await api.toggleEventStar(eventId);
      setLocalEvents((prev) =>
        prev.map((e) => (e.id === eventId ? { ...e, starred: res.starred } : e))
      );
    } catch {
      /* optimistic change withheld on failure */
    }
  };

  const handleEditSubmit = async (eventId: string) => {
    if (!editDescription.trim()) return;
    await onReview(eventId, "correct", editDescription.trim());
    setEditingEventId(null);
    setEditDescription("");
  };

  const getPrecisionBadge = (precision: TemporalPrecision) => {
    switch (precision) {
      case "exact":
        return {
          bg: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800",
          label: "Exact Time",
        };
      case "approximate":
        return {
          bg: "bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300 border-amber-200 dark:border-amber-800",
          label: "Approximate",
        };
      case "partial":
        return {
          bg: "bg-blue-50 text-blue-700 dark:bg-blue-950/40 dark:text-blue-300 border-blue-200 dark:border-blue-800",
          label: "Partial Date",
        };
      case "range":
        return {
          bg: "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/40 dark:text-indigo-300 border-indigo-200 dark:border-indigo-800",
          label: "Time Range",
        };
      default:
        return {
          bg: "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300 border-[#d8d4ca] dark:border-[#3a3936]",
          label: "Undated",
        };
    }
  };

  const getEventTypeStyle = (type: string) => {
    switch (type.toLowerCase()) {
      case "financial":
        return "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20";
      case "communication":
        return "bg-blue-500/10 text-[#0f4c81] dark:text-[#8db4d9] border-[#0f4c81]/20";
      case "cyber_access":
        return "bg-purple-500/10 text-purple-600 dark:text-purple-400 border-purple-500/20";
      case "incident":
        return "bg-red-500/10 text-red-600 dark:text-red-400 border-red-500/20";
      case "meeting":
        return "bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20";
      default:
        return "bg-gray-500/10 text-gray-600 dark:text-gray-400 border-gray-500/20";
    }
  };

  return (
    <div className="space-y-6">
      {/* Filter and Search Bar */}
      <div className="p-4 rounded-2xl bg-[#ffffff] dark:bg-[#1b1a19] border border-[#e3e0d8] dark:border-[#2c2b28] shadow-subtle space-y-3">
        <form onSubmit={handleSearchSubmit} className="flex flex-col md:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
            <input
              type="text"
              placeholder={t("searchPlaceholder")}
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-9 pr-4 py-2 text-xs rounded-xl bg-[#f6f5f1] dark:bg-[#232220] border border-[#d8d4ca] dark:border-[#3a3936] text-[#1c1b1a] dark:text-[#ecebe7] focus:outline-none focus:ring-2 focus:ring-[#0f4c81]"
            />
          </div>

          <div className="flex flex-wrap gap-2 items-center">
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="px-3 py-1.5 text-xs rounded-xl bg-[#f6f5f1] dark:bg-[#232220] border border-[#d8d4ca] dark:border-[#3a3936] text-gray-700 dark:text-gray-300"
              title="Date From"
            />
            <span className="text-gray-400 text-xs">to</span>
            <input
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="px-3 py-1.5 text-xs rounded-xl bg-[#f6f5f1] dark:bg-[#232220] border border-[#d8d4ca] dark:border-[#3a3936] text-gray-700 dark:text-gray-300"
              title="Date To"
            />

            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="px-3 py-1.5 text-xs rounded-xl bg-[#f6f5f1] dark:bg-[#232220] border border-[#d8d4ca] dark:border-[#3a3936] text-gray-700 dark:text-gray-300 font-medium"
            >
              <option value="all">All Reviews</option>
              <option value="pending">Pending</option>
              <option value="accepted">Accepted</option>
              <option value="corrected">Corrected</option>
              <option value="rejected">Rejected</option>
            </select>

            <select
              aria-label="Approval status"
              value={approvalFilter}
              onChange={(e) => setApprovalFilter(e.target.value)}
              className="px-3 py-1.5 text-xs rounded-xl bg-[#f6f5f1] dark:bg-[#232220] border border-[#d8d4ca] dark:border-[#3a3936] text-gray-700 dark:text-gray-300 font-medium"
            >
              <option value="all">All Approvals</option>
              <option value="not_ready">Not Ready</option>
              <option value="pending">Pending Approval</option>
              <option value="approved">Final Approved</option>
              <option value="rejected">Final Rejected</option>
              <option value="changes_requested">Changes Requested</option>
            </select>

            <button
              type="button"
              onClick={() => setStarredOnly((v) => !v)}
              title="Show only starred key findings"
              className={`px-3 py-1.5 text-xs font-semibold rounded-xl border transition-colors flex items-center gap-1.5 ${
                starredOnly
                  ? "text-[#8a6d1a] bg-[#f5ecd0] dark:bg-[#3a2f14] border-[#d9c37e] dark:border-[#6b5a1e]"
                  : "text-[#6d6961] dark:text-[#a5a198] border-[#d8d4ca] dark:border-[#3a3936] hover:border-[#b5b0a6]"
              }`}
            >
              <Star className={`w-3.5 h-3.5 ${starredOnly ? "fill-current" : ""}`} />
              {t("starred")}
            </button>

            <button
              type="submit"
              className="px-4 py-1.5 text-xs font-semibold text-white bg-[#0f4c81] hover:bg-[#0c3d68] rounded-xl transition-colors shadow-sm"
            >
              {t("applyFilter")}
            </button>
          </div>
        </form>

        {/* Stats summary */}
        <div className="flex items-center justify-between text-[11px] text-[#6d6961] dark:text-[#a5a198] pt-2 border-t border-gray-100 dark:border-gray-800">
          <div className="flex items-center space-x-4">
            <span><b>{localEvents.length}</b> {t("eventsShown")}</span>
            <span>•</span>
            <span><b>{totalDated}</b> {t("dated")}</span>
            <span>•</span>
            <span><b>{totalUndated}</b> {t("undated")}</span>
          </div>
          <span className="font-mono text-[10px] text-gray-400">Timestamps Normalized to UTC</span>
        </div>
      </div>

      {/* Density histogram */}
      <HistogramStrip caseId={caseId} />

      {/* Main Chronological Timeline Stream */}
      {loading ? (
        <div className="py-20 text-center text-sm text-gray-400 animate-pulse">
          Loading chronological timeline...
        </div>
      ) : events.length === 0 ? (
        <div className="py-16 text-center rounded-3xl bg-[#ffffff] dark:bg-[#1b1a19] border border-dashed border-gray-300 dark:border-gray-800">
          <Clock className="w-10 h-10 mx-auto text-gray-300 dark:text-gray-600 mb-3" />
          <h4 className="text-sm font-semibold text-gray-800 dark:text-gray-200">No Events Discovered</h4>
          <p className="text-xs text-gray-400 max-w-sm mx-auto mt-1">
            Upload evidence files and trigger the NLP pipeline to generate candidate chronological events.
          </p>
        </div>
      ) : (
        <div className="relative pl-6 md:pl-8 border-l-2 border-[#e3e0d8] dark:border-[#2c2b28] space-y-6 ml-2">
          {localEvents.map((event) => {
            const timeObj = event.times[0];
            const sourceObj = event.sources[0];
            const precision = timeObj?.precision || "unknown";
            const badge = getPrecisionBadge(precision);
            const isEditing = editingEventId === event.id;

            return (
              <div key={event.id} className="relative group">
                {/* Timeline node circle indicator */}
                <div
                  className={`absolute -left-[31px] md:-left-[39px] top-4 w-4 h-4 rounded-full border-2 bg-white dark:bg-black transition-colors ${
                    event.review_status === "accepted"
                      ? "border-emerald-500"
                      : event.review_status === "rejected"
                      ? "border-red-500"
                      : "border-[#0f4c81]"
                  }`}
                />

                {/* Event Card */}
                <div
                  className={`p-5 rounded-2xl bg-[#ffffff] dark:bg-[#1b1a19] border transition-all duration-150 ${
                    event.has_conflict
                      ? "border-amber-300 dark:border-amber-800 shadow-md"
                      : "border-[#e3e0d8] dark:border-[#2c2b28] shadow-subtle hover:shadow-card"
                  }`}
                >
                  {/* Top Bar: Temporal Anchor & Precision Badge */}
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                    <div className="flex items-center space-x-2">
                      <Clock className="w-4 h-4 text-[#0f4c81]" />
                      <span className="text-xs font-mono font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">
                        {timeObj?.normalized_start
                          ? new Date(timeObj.normalized_start).toLocaleString("en-US", {
                              timeZone: "UTC",
                              dateStyle: "medium",
                              timeStyle: precision === "partial" ? undefined : "medium",
                            }) + " UTC"
                          : "[Undated Record]"}
                      </span>
                      <span
                        className={`text-[10px] px-2 py-0.5 rounded-full font-medium border ${badge.bg}`}
                      >
                        {badge.label}
                      </span>
                    </div>

                    <div className="flex items-center space-x-2">
                      {canCollaborate && (
                        <button
                          onClick={() => handleToggleStar(event.id)}
                          title={event.starred ? "Remove star" : "Mark as key finding"}
                          className={`icon-button btn-press transition-colors ${
                            event.starred
                              ? "text-[#b7891a] hover:text-[#8a6d1a]"
                              : "text-[#b5b0a6] hover:text-[#b7891a]"
                          }`}
                        >
                          <Star className={`w-4 h-4 ${event.starred ? "fill-current" : ""}`} />
                        </button>
                      )}
                      <span
                        className={`text-[10px] px-2 py-0.5 rounded-full uppercase font-mono font-semibold border ${getEventTypeStyle(
                          event.event_type
                        )}`}
                      >
                        {event.event_type}
                      </span>
                      <span
                        className={`text-[10px] px-2 py-0.5 rounded-full font-medium ${
                          event.review_status === "accepted"
                            ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
                            : event.review_status === "rejected"
                            ? "bg-red-100 text-red-700 dark:bg-red-950 dark:text-red-300"
                            : event.review_status === "corrected"
                            ? "bg-blue-100 text-blue-700 dark:bg-blue-950 dark:text-blue-300"
                            : "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300"
                        }`}
                      >
                        {event.review_status.toUpperCase()}
                      </span>
                      <span
                        className={`text-[10px] px-2 py-0.5 rounded-full font-medium ${
                          event.approval_status === "approved"
                            ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200"
                            : event.approval_status === "rejected"
                            ? "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-200"
                            : event.approval_status === "changes_requested"
                            ? "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200"
                            : "bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-300"
                        }`}
                      >
                        {event.approval_status.replaceAll("_", " ").toUpperCase()}
                      </span>
                    </div>
                  </div>

                  {/* Duplicate or Conflict Warnings */}
                  {event.has_conflict && event.conflict_details && (
                    <div className="mb-3 p-3 rounded-xl bg-amber-50/80 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 flex items-start space-x-2 text-xs text-amber-800 dark:text-amber-200">
                      <AlertTriangle className="w-4 h-4 shrink-0 text-amber-600 mt-0.5" />
                      <div>
                        <span className="font-semibold">Competing Accounts / Potential Conflict:</span>
                        <ul className="list-disc list-inside mt-0.5 space-y-0.5">
                          {event.conflict_details.map((c, i) => (
                            <li key={i}>{c}</li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  )}

                  {/* Event Description (or inline edit input) */}
                  {isEditing ? (
                    <div className="space-y-2 mb-3">
                      <textarea
                        value={editDescription}
                        onChange={(e) => setEditDescription(e.target.value)}
                        className="w-full p-3 text-xs rounded-xl bg-[#f6f5f1] dark:bg-[#232220] border border-blue-400 text-[#1c1b1a] dark:text-[#ecebe7] focus:outline-none"
                        rows={2}
                      />
                      <div className="flex justify-end space-x-2">
                        <button
                          onClick={() => setEditingEventId(null)}
                          className="px-3 py-1 text-xs rounded-lg text-gray-500 hover:bg-gray-100 dark:hover:bg-gray-800"
                        >
                          Cancel
                        </button>
                        <button
                          onClick={() => handleEditSubmit(event.id)}
                          className="px-3 py-1 text-xs font-semibold text-white bg-[#0f4c81] rounded-lg hover:bg-[#0c3d68]"
                        >
                          Save Correction
                        </button>
                      </div>
                    </div>
                  ) : (
                    <p className="text-sm font-medium text-[#1c1b1a] dark:text-[#ecebe7] mb-2 leading-relaxed">
                      {event.description}
                    </p>
                  )}

                  {/* Surface Expression & Participants */}
                  <div className="flex flex-wrap items-center gap-2 mb-3 text-xs text-[#6d6961] dark:text-[#a5a198]">
                    {timeObj?.original_time_expression && (
                      <span className="font-mono text-[11px] bg-[#f6f5f1] dark:bg-[#232220] px-2 py-0.5 rounded-md border border-gray-100 dark:border-gray-800">
                        &ldquo;{timeObj.original_time_expression}&rdquo;
                      </span>
                    )}
                    {event.is_inferred && (
                      <span className="text-[10px] uppercase font-semibold text-amber-700 dark:text-amber-300">
                        Context-inferred time
                      </span>
                    )}

                    {event.entities && event.entities.length > 0 && (
                      <div className="flex items-center space-x-1">
                        <Users className="w-3.5 h-3.5 text-gray-400" />
                        <span className="font-medium">
                          {event.entities.map((e) => e.canonical_label).join(", ")}
                        </span>
                      </div>
                    )}
                  </div>

                  {/* Supporting Source Quote Grounding Snippet */}
                  {sourceObj && (
                    <div className="p-3 rounded-xl bg-[#f6f5f1] dark:bg-[#232220]/40 border border-gray-100 dark:border-gray-800 font-serif italic text-xs text-gray-700 dark:text-gray-300 flex items-start justify-between gap-3">
                      <p className="line-clamp-2">&ldquo;{sourceObj.source_quote}&rdquo;</p>
                      <div className="shrink-0 flex items-center gap-2.5">
                        <button
                          onClick={() => setCommentsEvent(event)}
                          title="Discussion"
                          className={`min-h-11 px-2 flex items-center gap-1 text-[11px] font-sans font-semibold hover:underline ${
                            (event.comment_count ?? 0) > 0
                              ? "text-[#0f4c81] dark:text-[#8db4d9]"
                              : "text-[#97928a]"
                          }`}
                        >
                          <MessageSquare className="w-3 h-3" />
                          {(event.comment_count ?? 0) > 0 && <span>{event.comment_count}</span>}
                        </button>
                        <button
                          onClick={() => setSelectedEvent(event)}
                          className="min-h-11 px-2 flex items-center space-x-1 text-[11px] font-sans font-semibold text-[#0f4c81] dark:text-[#8db4d9] hover:underline"
                        >
                          <Eye className="w-3 h-3" />
                          <span>{t("inspect")}</span>
                        </button>
                      </div>
                    </div>
                  )}

                  {/* Review Actions Footer */}
                  {canReview && !["approved", "rejected"].includes(event.approval_status) && (
                    <div className="mt-4 pt-3 border-t border-gray-100 dark:border-gray-800 flex items-center justify-between">
                      <div className="text-[10px] text-gray-400">
                        Extracted via {event.extraction_method} · confidence {Math.round(event.confidence * 100)}%
                      </div>

                      <div className="flex items-center space-x-1.5">
                        <button
                          onClick={() => onReview(event.id, "accept")}
                          title="Accept Event"
                          className="icon-button text-emerald-600 hover:bg-emerald-50 dark:hover:bg-emerald-950/40 transition-colors"
                        >
                          <CheckCircle2 className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => onReview(event.id, "reject")}
                          title="Reject Event"
                          className="icon-button text-red-600 hover:bg-red-50 dark:hover:bg-red-950/40 transition-colors"
                        >
                          <XCircle className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => {
                            setEditingEventId(event.id);
                            setEditDescription(event.description);
                          }}
                          title="Correct Event"
                          className="icon-button text-[#0f4c81] hover:bg-blue-50 dark:hover:bg-blue-950/40 transition-colors"
                        >
                          <Edit3 className="w-4 h-4" />
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Source Inspector Modal */}
      <SourceInspectorModal event={selectedEvent} onClose={() => setSelectedEvent(null)} />

      {/* Event discussion modal */}
      {commentsEvent && (
        <EventCommentsModal event={commentsEvent} onClose={() => setCommentsEvent(null)} />
      )}
    </div>
  );
}

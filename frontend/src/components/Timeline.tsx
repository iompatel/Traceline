"use client";

import React, { useState } from "react";
import {
  Calendar,
  Clock,
  Quote,
  CheckCircle2,
  XCircle,
  Edit3,
  AlertTriangle,
  Copy,
  Search,
  Filter,
  Users,
  Eye,
  ChevronRight,
  ShieldAlert,
} from "lucide-react";
import { ReviewStatus, TemporalPrecision, TimelineEvent } from "@/types";
import { useAuth } from "@/context/AuthContext";
import SourceInspectorModal from "./SourceInspectorModal";

interface TimelineProps {
  events: TimelineEvent[];
  totalDated: number;
  totalUndated: number;
  onReview: (eventId: string, action: "accept" | "reject" | "correct", correctedDesc?: string) => Promise<void>;
  onFilterChange: (filters: { dateFrom?: string; dateTo?: string; status?: string; query?: string }) => void;
  loading?: boolean;
}

export default function Timeline({
  events,
  totalDated,
  totalUndated,
  onReview,
  onFilterChange,
  loading = false,
}: TimelineProps) {
  const { user } = useAuth();
  const [selectedEvent, setSelectedEvent] = useState<TimelineEvent | null>(null);
  const [editingEventId, setEditingEventId] = useState<string | null>(null);
  const [editDescription, setEditDescription] = useState<string>("");

  // Filters state
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onFilterChange({
      query: searchQuery,
      status: statusFilter === "all" ? undefined : statusFilter,
      dateFrom: dateFrom || undefined,
      dateTo: dateTo || undefined,
    });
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
          bg: "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300 border-gray-200 dark:border-gray-700",
          label: "Undated",
        };
    }
  };

  const getEventTypeStyle = (type: string) => {
    switch (type.toLowerCase()) {
      case "financial":
        return "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20";
      case "communication":
        return "bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/20";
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

  const canReview = user?.roles.some((r) => ["admin", "reviewer", "investigator"].includes(r));

  return (
    <div className="space-y-6">
      {/* Filter and Search Bar */}
      <div className="p-4 rounded-2xl bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 shadow-subtle space-y-3">
        <form onSubmit={handleSearchSubmit} className="flex flex-col md:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
            <input
              type="text"
              placeholder="Search narrative, participants, quotes..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-9 pr-4 py-2 text-xs rounded-xl bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          <div className="flex flex-wrap gap-2 items-center">
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="px-3 py-1.5 text-xs rounded-xl bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 text-gray-700 dark:text-gray-300"
              title="Date From"
            />
            <span className="text-gray-400 text-xs">to</span>
            <input
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="px-3 py-1.5 text-xs rounded-xl bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 text-gray-700 dark:text-gray-300"
              title="Date To"
            />

            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="px-3 py-1.5 text-xs rounded-xl bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 text-gray-700 dark:text-gray-300 font-medium"
            >
              <option value="all">All Reviews</option>
              <option value="pending">Pending</option>
              <option value="accepted">Accepted</option>
              <option value="corrected">Corrected</option>
              <option value="rejected">Rejected</option>
            </select>

            <button
              type="submit"
              className="px-4 py-1.5 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-xl transition-colors shadow-sm"
            >
              Apply Filter
            </button>
          </div>
        </form>

        {/* Stats summary */}
        <div className="flex items-center justify-between text-[11px] text-gray-500 dark:text-gray-400 pt-2 border-t border-gray-100 dark:border-gray-800">
          <div className="flex items-center space-x-4">
            <span><b>{events.length}</b> Events Displayed</span>
            <span>•</span>
            <span><b>{totalDated}</b> Dated</span>
            <span>•</span>
            <span><b>{totalUndated}</b> Undated</span>
          </div>
          <span className="font-mono text-[10px] text-gray-400">Timestamps Normalized to UTC</span>
        </div>
      </div>

      {/* Main Chronological Timeline Stream */}
      {loading ? (
        <div className="py-20 text-center text-sm text-gray-400 animate-pulse">
          Loading chronological timeline...
        </div>
      ) : events.length === 0 ? (
        <div className="py-16 text-center rounded-3xl bg-white dark:bg-gray-900 border border-dashed border-gray-300 dark:border-gray-800">
          <Clock className="w-10 h-10 mx-auto text-gray-300 dark:text-gray-600 mb-3" />
          <h4 className="text-sm font-semibold text-gray-800 dark:text-gray-200">No Events Discovered</h4>
          <p className="text-xs text-gray-400 max-w-sm mx-auto mt-1">
            Upload evidence files and trigger the NLP pipeline to generate candidate chronological events.
          </p>
        </div>
      ) : (
        <div className="relative pl-6 md:pl-8 border-l-2 border-gray-200 dark:border-gray-800 space-y-6 ml-2">
          {events.map((event, idx) => {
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
                      : "border-blue-500"
                  }`}
                />

                {/* Event Card */}
                <div
                  className={`p-5 rounded-2xl bg-white dark:bg-gray-900 border transition-all duration-150 ${
                    event.has_conflict
                      ? "border-amber-300 dark:border-amber-800 shadow-md"
                      : "border-gray-200 dark:border-gray-800 shadow-subtle hover:shadow-card"
                  }`}
                >
                  {/* Top Bar: Temporal Anchor & Precision Badge */}
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                    <div className="flex items-center space-x-2">
                      <Clock className="w-4 h-4 text-blue-500" />
                      <span className="text-xs font-mono font-semibold text-gray-900 dark:text-white">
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
                        className="w-full p-3 text-xs rounded-xl bg-gray-50 dark:bg-gray-800 border border-blue-400 text-gray-900 dark:text-white focus:outline-none"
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
                          className="px-3 py-1 text-xs font-semibold text-white bg-blue-600 rounded-lg hover:bg-blue-700"
                        >
                          Save Correction
                        </button>
                      </div>
                    </div>
                  ) : (
                    <p className="text-sm font-medium text-gray-900 dark:text-white mb-2 leading-relaxed">
                      {event.description}
                    </p>
                  )}

                  {/* Surface Expression & Participants */}
                  <div className="flex flex-wrap items-center gap-2 mb-3 text-xs text-gray-500 dark:text-gray-400">
                    {timeObj?.original_time_expression && (
                      <span className="font-mono text-[11px] bg-gray-50 dark:bg-gray-800 px-2 py-0.5 rounded-md border border-gray-100 dark:border-gray-800">
                        &ldquo;{timeObj.original_time_expression}&rdquo;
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
                    <div className="p-3 rounded-xl bg-gray-50 dark:bg-gray-800/40 border border-gray-100 dark:border-gray-800 font-serif italic text-xs text-gray-700 dark:text-gray-300 flex items-start justify-between gap-3">
                      <p className="line-clamp-2">&ldquo;{sourceObj.source_quote}&rdquo;</p>
                      <button
                        onClick={() => setSelectedEvent(event)}
                        className="shrink-0 flex items-center space-x-1 text-[11px] font-sans font-semibold text-blue-600 dark:text-blue-400 hover:underline"
                      >
                        <Eye className="w-3 h-3" />
                        <span>Inspect</span>
                      </button>
                    </div>
                  )}

                  {/* Review Actions Footer */}
                  {canReview && (
                    <div className="mt-4 pt-3 border-t border-gray-100 dark:border-gray-800 flex items-center justify-between">
                      <div className="text-[10px] text-gray-400">
                        Extracted via {event.extraction_method}
                      </div>

                      <div className="flex items-center space-x-1.5">
                        <button
                          onClick={() => onReview(event.id, "accept")}
                          title="Accept Event"
                          className="p-1.5 rounded-lg text-emerald-600 hover:bg-emerald-50 dark:hover:bg-emerald-950/40 transition-colors"
                        >
                          <CheckCircle2 className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => onReview(event.id, "reject")}
                          title="Reject Event"
                          className="p-1.5 rounded-lg text-red-600 hover:bg-red-50 dark:hover:bg-red-950/40 transition-colors"
                        >
                          <XCircle className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => {
                            setEditingEventId(event.id);
                            setEditDescription(event.description);
                          }}
                          title="Correct Event"
                          className="p-1.5 rounded-lg text-blue-600 hover:bg-blue-50 dark:hover:bg-blue-950/40 transition-colors"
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
    </div>
  );
}

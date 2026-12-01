"use client";

import React, { useState } from "react";
import { CheckCircle2, Loader2, RotateCcw, XCircle } from "lucide-react";
import { TimelineEvent } from "@/types";

type ApprovalAction = "approve" | "reject" | "request_changes";

export default function ApprovalQueue({
  events,
  total,
  loading,
  onAction,
  onLoadMore,
}: {
  events: TimelineEvent[];
  total: number;
  loading: boolean;
  onAction: (eventId: string, action: ApprovalAction, comment?: string) => Promise<void>;
  onLoadMore: () => Promise<void>;
}) {
  const [comments, setComments] = useState<Record<string, string>>({});
  const [activeId, setActiveId] = useState<string | null>(null);

  const act = async (eventId: string, action: ApprovalAction) => {
    setActiveId(eventId);
    try {
      await onAction(eventId, action, comments[eventId]);
    } finally {
      setActiveId(null);
    }
  };

  return (
    <section className="card-premium p-4 sm:p-6 space-y-5" aria-labelledby="approval-heading">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h2 id="approval-heading" className="text-sm font-semibold">Final approval queue</h2>
          <p className="text-xs text-[#6d6961] dark:text-[#a5a198]">
            Reviewer-verified events waiting for an assigned supervisor decision.
          </p>
        </div>
        <span className="text-xs font-mono text-amber-800 dark:text-amber-200">
          {total} pending approval
        </span>
      </div>

      {events.length === 0 ? (
        <p className="py-10 text-center text-sm text-[#97928a]">
          No reviewed events are waiting for final approval.
        </p>
      ) : (
        <div className="space-y-4">
          {events.map((event) => (
            <article key={event.id} className="rounded-xl border border-[#e3e0d8] dark:border-[#2c2b28] p-4 space-y-3">
              <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono uppercase">
                <span>{event.event_type}</span>
                <span className="text-blue-700 dark:text-blue-300">review: {event.review_status}</span>
                <span className="text-[#97928a]">confidence {Math.round(event.confidence * 100)}%</span>
              </div>
              <p className="text-sm font-medium leading-relaxed">{event.description}</p>
              {event.sources[0] && (
                <blockquote className="text-xs italic text-[#6d6961] dark:text-[#a5a198] border-l-2 border-[#8db4d9] pl-3">
                  “{event.sources[0].source_quote}”
                </blockquote>
              )}
              <label className="block space-y-1">
                <span className="text-xs font-medium">Supervisor note (optional)</span>
                <textarea
                  rows={2}
                  maxLength={2000}
                  value={comments[event.id] ?? ""}
                  onChange={(input) => setComments((current) => ({ ...current, [event.id]: input.target.value }))}
                  className="w-full px-3 py-2 rounded-lg bg-white dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936] text-sm"
                />
              </label>
              <div className="flex flex-wrap justify-end gap-2">
                <button
                  type="button"
                  disabled={activeId === event.id}
                  onClick={() => void act(event.id, "request_changes")}
                  className="min-h-11 px-3 rounded-lg border border-amber-300 dark:border-amber-800 text-amber-800 dark:text-amber-200 text-xs font-semibold inline-flex items-center gap-1.5"
                >
                  <RotateCcw aria-hidden="true" className="w-4 h-4" /> Request changes
                </button>
                <button
                  type="button"
                  disabled={activeId === event.id}
                  onClick={() => void act(event.id, "reject")}
                  className="min-h-11 px-3 rounded-lg border border-red-300 dark:border-red-800 text-red-700 dark:text-red-300 text-xs font-semibold inline-flex items-center gap-1.5"
                >
                  <XCircle aria-hidden="true" className="w-4 h-4" /> Final reject
                </button>
                <button
                  type="button"
                  disabled={activeId === event.id}
                  onClick={() => void act(event.id, "approve")}
                  className="min-h-11 px-4 rounded-lg bg-emerald-700 text-white text-xs font-semibold inline-flex items-center gap-1.5 disabled:opacity-50"
                >
                  {activeId === event.id ? <Loader2 aria-hidden="true" className="w-4 h-4 animate-spin" /> : <CheckCircle2 aria-hidden="true" className="w-4 h-4" />}
                  Final approve
                </button>
              </div>
            </article>
          ))}
        </div>
      )}

      {events.length < total && (
        <button
          type="button"
          disabled={loading}
          onClick={() => void onLoadMore()}
          className="mx-auto min-h-11 px-4 rounded-lg border border-[#d8d4ca] dark:border-[#3a3936] text-xs font-semibold flex items-center gap-2"
        >
          {loading && <Loader2 aria-hidden="true" className="w-4 h-4 animate-spin" />}
          Load more ({events.length} / {total})
        </button>
      )}
    </section>
  );
}

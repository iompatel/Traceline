"use client";

import React, { useId, useState } from "react";
import { Plus, X, AlertCircle, Loader2, Clock, PenLine } from "lucide-react";
import { api } from "@/lib/api";
import { useModalA11y } from "@/lib/useModalA11y";

interface AddManualEventModalProps {
  caseId: string;
  onClose: () => void;
  onCreated: () => void;
}

const EVENT_TYPES = [
  "communication",
  "financial",
  "cyber_access",
  "meeting",
  "incident",
  "observation",
  "general",
];

export default function AddManualEventModal({
  caseId,
  onClose,
  onCreated,
}: AddManualEventModalProps) {
  const [description, setDescription] = useState("");
  const [eventType, setEventType] = useState("general");
  const [occurredAt, setOccurredAt] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const titleId = useId();
  const dialogRef = useModalA11y<HTMLDivElement>(onClose);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (description.trim().length < 3) {
      setError("Describe the event in at least a few words.");
      return;
    }
    setLoading(true);
    try {
      await api.createManualEvent(caseId, {
        description: description.trim(),
        event_type: eventType,
        occurred_at: occurredAt ? new Date(occurredAt).toISOString() : undefined,
      });
      onCreated();
      onClose();
    } catch (err: any) {
      setError(err.message || "Failed to record the event.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-md animate-in fade-in duration-200">
      <div ref={dialogRef} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1} className="relative w-full max-w-md glass-strong rounded-[28px] overflow-hidden flex flex-col fade-rise">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 hairline-b">
          <div className="flex items-center space-x-3">
            <div className="p-2 rounded-2xl bg-[#0f4c81]/10 text-[#0f4c81] dark:bg-[#8db4d9]/15 dark:text-[#8db4d9]">
              <PenLine className="w-5 h-5" />
            </div>
            <div>
              <h3 id={titleId} className="text-[15px] font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">
                Record Manual Event
              </h3>
              <p className="text-[11px] text-[#6d6961] dark:text-[#a5a198]">
                Investigator-entered — marked accepted &amp; audit-logged
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            aria-label="Close manual event dialog"
            className="btn-press p-1.5 rounded-full text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {error && (
            <div className="p-3 rounded-2xl bg-red-50 dark:bg-red-950/40 border border-red-200/70 dark:border-red-900/60 flex items-start gap-2.5 text-xs text-red-600 dark:text-red-400">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <div className="space-y-1.5">
            <label htmlFor="manual-event-description" className="text-[12px] font-semibold text-gray-700 dark:text-gray-300">
              What happened?
            </label>
            <textarea
              id="manual-event-description"
              required
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="e.g. Phone interview with witness confirming the warehouse meeting…"
              className="w-full px-3.5 py-2.5 text-[13px] rounded-2xl bg-[#f6f5f1] dark:bg-[#232220]/70 border border-[#d8d4ca] dark:border-[#3a3936] text-[#1c1b1a] dark:text-[#ecebe7]"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <label htmlFor="manual-event-category" className="text-[12px] font-semibold text-gray-700 dark:text-gray-300">
                Category
              </label>
              <select
                id="manual-event-category"
                value={eventType}
                onChange={(e) => setEventType(e.target.value)}
                className="w-full px-3 py-2.5 text-[13px] rounded-2xl bg-[#f6f5f1] dark:bg-[#232220]/70 border border-[#d8d4ca] dark:border-[#3a3936] text-[#1c1b1a] dark:text-[#ecebe7]"
              >
                {EVENT_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t.replace("_", " ")}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="manual-event-time" className="text-[12px] font-semibold text-gray-700 dark:text-gray-300 flex items-center gap-1">
                <Clock className="w-3 h-3" />
                When (optional)
              </label>
              <input
                id="manual-event-time"
                type="datetime-local"
                value={occurredAt}
                onChange={(e) => setOccurredAt(e.target.value)}
                className="w-full px-3 py-2.5 text-[13px] rounded-2xl bg-[#f6f5f1] dark:bg-[#232220]/70 border border-[#d8d4ca] dark:border-[#3a3936] text-[#1c1b1a] dark:text-[#ecebe7]"
              />
            </div>
          </div>

          <p className="text-[10.5px] text-gray-400 dark:text-gray-500 leading-relaxed">
            Manual events carry no evidence source and are clearly labeled
            <span className="font-mono"> manual_entry</span> on the timeline. Leave the time empty
            if unknown — it will be preserved as undated, never guessed.
          </p>

          <div className="flex justify-end space-x-2.5 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="btn-press px-4 py-2 text-xs font-semibold text-gray-700 dark:text-gray-300 bg-white dark:bg-gray-800 border border-[#d8d4ca] dark:border-[#3a3936] rounded-full hover:bg-gray-50 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading || description.trim().length < 3}
              className="btn-press px-5 py-2 text-xs font-semibold text-white bg-[#0f4c81] hover:bg-[#0c3d68] dark:bg-[#8db4d9] rounded-full shadow-[0_2px_10px_-2px_rgba(0,113,227,0.5)] disabled:opacity-40 flex items-center gap-1.5"
            >
              {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Plus className="w-3.5 h-3.5" />}
              <span>{loading ? "Recording…" : "Record Event"}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

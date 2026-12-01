"use client";

import React, { useEffect, useId, useState } from "react";
import { X, Quote, AlertCircle } from "lucide-react";
import { TimelineEvent } from "@/types";
import { api } from "@/lib/api";
import { useModalA11y } from "@/lib/useModalA11y";

interface SourceInspectorModalProps {
  event: TimelineEvent | null;
  onClose: () => void;
}

export default function SourceInspectorModal({ event, onClose }: SourceInspectorModalProps) {
  const [extractedDoc, setExtractedDoc] = useState<{
    original_name: string;
    raw_text: string;
  } | null>(null);
  const titleId = useId();
  const dialogRef = useModalA11y<HTMLDivElement>(onClose, Boolean(event));

  useEffect(() => {
    if (!event || !event.sources || event.sources.length === 0) return;
    const source = event.sources[0];

    async function loadText() {
      try {
        const data = await api.getExtractedText(source.evidence_id);
        setExtractedDoc(data);
      } catch {
        setExtractedDoc(null);
      }
    }

    loadText();
  }, [event]);

  if (!event) return null;

  const source = event.sources[0];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm animate-in fade-in duration-150">
      <div ref={dialogRef} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1} className="relative w-full max-w-2xl bg-[#ffffff] dark:bg-[#1b1a19] rounded-3xl shadow-2xl border border-[#e3e0d8] dark:border-[#2c2b28] overflow-hidden flex flex-col max-h-[85vh]">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-900/50">
          <div className="flex items-center space-x-2">
            <div className="p-2 rounded-xl bg-blue-50 text-[#0f4c81] dark:bg-blue-950 dark:text-[#8db4d9]">
              <Quote className="w-5 h-5" />
            </div>
            <div>
              <h3 id={titleId} className="text-base font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">
                Evidence Source Inspector
              </h3>
              <p className="text-xs text-[#6d6961] dark:text-[#a5a198]">
                Verifiable quotation & character offset tracking
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            aria-label="Close source inspector"
            className="p-1.5 rounded-full text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 overflow-y-auto space-y-5">
          {/* Event description & metadata */}
          <div className="p-4 rounded-2xl bg-blue-50/40 dark:bg-blue-950/20 border border-blue-100 dark:border-blue-900/40">
            <span className="text-[10px] font-mono uppercase font-bold tracking-wider text-[#0f4c81] dark:text-[#8db4d9]">
              Derived Candidate Event
            </span>
            <p className="text-sm font-semibold text-[#1c1b1a] dark:text-[#ecebe7] mt-1">
              {event.description}
            </p>
            <div className="flex items-center gap-3 mt-2 text-xs text-[#6d6961] dark:text-[#a5a198]">
              <span><b>Type:</b> {event.event_type.toUpperCase()}</span>
              <span>•</span>
              <span><b>Method:</b> {event.extraction_method}</span>
              <span>•</span>
              <span><b>Status:</b> {event.review_status.toUpperCase()}</span>
            </div>
          </div>

          {/* Supporting Quotation Grounding */}
          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-gray-400 dark:text-gray-500 mb-2">
              Supporting Source Quotation
            </h4>
            <div className="p-4 rounded-2xl bg-[#f6f5f1] dark:bg-[#232220]/60 border border-[#d8d4ca] dark:border-[#3a3936]/80 font-serif italic text-gray-800 dark:text-gray-200 text-sm leading-relaxed relative">
              &ldquo;{source?.source_quote || "No explicit quotation recorded."}&rdquo;
            </div>
          </div>

          {/* Traceability Grid */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="p-3 rounded-xl bg-[#f6f5f1] dark:bg-[#232220]/40 border border-gray-100 dark:border-gray-800">
              <span className="text-[10px] text-gray-400 font-medium">Page Number</span>
              <p className="text-sm font-semibold text-gray-800 dark:text-gray-200 mt-0.5">
                {source?.page_number ? `Page ${source.page_number}` : "N/A"}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-[#f6f5f1] dark:bg-[#232220]/40 border border-gray-100 dark:border-gray-800">
              <span className="text-[10px] text-gray-400 font-medium">Start Offset</span>
              <p className="text-sm font-mono font-semibold text-gray-800 dark:text-gray-200 mt-0.5">
                {source?.start_offset ?? "N/A"}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-[#f6f5f1] dark:bg-[#232220]/40 border border-gray-100 dark:border-gray-800">
              <span className="text-[10px] text-gray-400 font-medium">End Offset</span>
              <p className="text-sm font-mono font-semibold text-gray-800 dark:text-gray-200 mt-0.5">
                {source?.end_offset ?? "N/A"}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-[#f6f5f1] dark:bg-[#232220]/40 border border-gray-100 dark:border-gray-800">
              <span className="text-[10px] text-gray-400 font-medium">Message Ref</span>
              <p className="text-xs font-mono font-semibold text-gray-800 dark:text-gray-200 mt-0.5 truncate">
                {source?.message_identifier || "Document"}
              </p>
            </div>
          </div>

          {/* Full Ingested Text Context */}
          {extractedDoc && (
            <div>
              <div className="flex items-center justify-between mb-2">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-gray-400 dark:text-gray-500">
                  Full Document Context: {extractedDoc.original_name}
                </h4>
              </div>
              <div className="p-4 rounded-2xl bg-gray-900 text-gray-300 font-mono text-xs max-h-48 overflow-y-auto leading-relaxed border border-gray-800 select-text whitespace-pre-wrap">
                {extractedDoc.raw_text}
              </div>
            </div>
          )}

          {/* Disclaimer */}
          <div className="flex items-start space-x-2 text-[11px] text-gray-400 dark:text-gray-500 border-t border-gray-100 dark:border-gray-800 pt-3">
            <AlertCircle className="w-4 h-4 shrink-0 text-amber-500 mt-0.5" />
            <p>
              TraceLine links proposed events directly to source text offsets. Natural language extractions are candidate suggestions that require authorized investigator verification.
            </p>
          </div>
        </div>

        {/* Footer */}
        <div className="px-6 py-3 border-t border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-900/50 flex justify-end">
          <button
            onClick={onClose}
            className="px-4 py-1.5 text-xs font-semibold text-gray-700 dark:text-gray-300 bg-white dark:bg-gray-800 border border-[#d8d4ca] dark:border-[#3a3936] rounded-full hover:bg-gray-50 transition-colors shadow-sm"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}

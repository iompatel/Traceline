"use client";

import React, { useState } from "react";
import { Network, HelpCircle, Search, Quote, FileText, CheckCircle2, AlertCircle, Loader2 } from "lucide-react";
import { api } from "@/lib/api";

interface CrossDocumentCorrelationProps {
  caseId: string;
}

export default function CrossDocumentCorrelation({ caseId }: CrossDocumentCorrelationProps) {
  const [correlations, setCorrelations] = useState<any[]>([]);
  const [loadingCorrelations, setLoadingCorrelations] = useState(false);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [qaResult, setQaResult] = useState<any | null>(null);

  const fetchCorrelations = async () => {
    setLoadingCorrelations(true);
    try {
      const res = await api.getCorrelations(caseId);
      setCorrelations(res.correlations);
    } catch (e) {
      console.error(e);
    } finally {
      setLoadingCorrelations(false);
    }
  };

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;
    setAsking(true);
    setQaResult(null);
    try {
      const res = await api.askQuestion(caseId, question.trim());
      setQaResult(res);
    } catch (e: any) {
      setQaResult({
        answer: "Failed to query case documents.",
        has_grounded_answer: false,
        citations: [],
      });
    } finally {
      setAsking(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Evidence-Grounded Q&A Section */}
      <div className="p-6 rounded-3xl bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 shadow-subtle space-y-4">
        <div className="flex items-center space-x-2">
          <div className="p-2 rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950 dark:text-blue-400">
            <HelpCircle className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-gray-900 dark:text-white">
              Evidence-Grounded Question Answering
            </h3>
            <p className="text-xs text-gray-500 dark:text-gray-400">
              Synthesizes answers backed by quotations; states when evidence is missing
            </p>
          </div>
        </div>

        <form onSubmit={handleAsk} className="flex gap-2">
          <input
            type="text"
            placeholder="Ask a question about this case (e.g. 'What time was the wire transfer sent?')"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            className="flex-1 px-4 py-2.5 text-xs rounded-xl bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <button
            type="submit"
            disabled={asking || !question.trim()}
            className="px-5 py-2.5 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-xl transition-colors shadow-sm disabled:opacity-50 flex items-center space-x-1.5"
          >
            {asking ? <Loader2 className="w-4 h-4 animate-spin" /> : <span>Ask</span>}
          </button>
        </form>

        {qaResult && (
          <div className="p-4 rounded-2xl bg-gray-50 dark:bg-gray-800/60 border border-gray-200 dark:border-gray-700 space-y-3 animate-in fade-in">
            <div className="flex items-start space-x-2 text-xs">
              {qaResult.has_grounded_answer ? (
                <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
              ) : (
                <AlertCircle className="w-4 h-4 text-amber-500 shrink-0 mt-0.5" />
              )}
              <p className="text-gray-800 dark:text-gray-200 leading-relaxed font-medium">
                {qaResult.answer}
              </p>
            </div>

            {qaResult.citations && qaResult.citations.length > 0 && (
              <div className="pt-2 border-t border-gray-200 dark:border-gray-700 space-y-2">
                <span className="text-[10px] font-semibold uppercase tracking-wider text-gray-400">
                  Supporting Document Citations
                </span>
                {qaResult.citations.map((c: any, idx: number) => (
                  <div
                    key={idx}
                    className="p-2.5 rounded-xl bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 text-xs font-serif italic text-gray-700 dark:text-gray-300"
                  >
                    <p>&ldquo;{c.quote}&rdquo;</p>
                    <span className="text-[10px] font-sans font-medium text-gray-400 not-italic block mt-1">
                      Source: {c.original_name}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Cross-Document Correlation Section */}
      <div className="p-6 rounded-3xl bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 shadow-subtle space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <div className="p-2 rounded-xl bg-purple-50 text-purple-600 dark:bg-purple-950 dark:text-purple-400">
              <Network className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-gray-900 dark:text-white">
                Cross-Document Entity Correlation
              </h3>
              <p className="text-xs text-gray-500 dark:text-gray-400">
                Identifies people, organizations, or IPs appearing across multiple evidence files
              </p>
            </div>
          </div>

          <button
            onClick={fetchCorrelations}
            disabled={loadingCorrelations}
            className="px-4 py-1.5 text-xs font-semibold text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-800 hover:bg-gray-200 dark:hover:bg-gray-700 rounded-full transition-colors"
          >
            {loadingCorrelations ? "Scanning..." : "Scan Correlations"}
          </button>
        </div>

        {correlations.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2">
            {correlations.map((c, i) => (
              <div
                key={i}
                className="p-4 rounded-2xl bg-gray-50 dark:bg-gray-800/40 border border-gray-200 dark:border-gray-800 space-y-2"
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-xs text-gray-900 dark:text-white">
                    {c.canonical_label}
                  </span>
                  <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded-full bg-purple-100 text-purple-700 dark:bg-purple-950 dark:text-purple-300 border border-purple-200 dark:border-purple-800">
                    {c.entity_type}
                  </span>
                </div>
                <div className="text-[11px] text-gray-500 dark:text-gray-400">
                  <p className="font-medium text-gray-700 dark:text-gray-300 mb-1">
                    Appears across {c.documents_count} documents:
                  </p>
                  <ul className="list-disc list-inside space-y-0.5">
                    {c.documents.map((d: any, idx: number) => (
                      <li key={idx} className="truncate">
                        {d.name}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="py-8 text-center text-xs text-gray-400">
            Click &ldquo;Scan Correlations&rdquo; to identify entities bridging distinct case evidence files.
          </div>
        )}
      </div>
    </div>
  );
}

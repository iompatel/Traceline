"use client";

import React, { useState } from "react";
import { Download, FileText, CheckCircle2, ShieldCheck, X, Loader2, AlertCircle } from "lucide-react";
import { api } from "@/lib/api";

interface ReportExportModalProps {
  caseId: string;
  onClose: () => void;
}

export default function ReportExportModal({ caseId, onClose }: ReportExportModalProps) {
  const [format, setFormat] = useState<"pdf" | "csv" | "json">("pdf");
  const [generating, setGenerating] = useState(false);
  const [generatedReport, setGeneratedReport] = useState<any | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleGenerate = async () => {
    setGenerating(true);
    setError(null);
    try {
      const res = await api.generateReport(caseId, format);
      setGeneratedReport(res);
    } catch (err: any) {
      setError(err.message || "Failed to generate report export.");
    } finally {
      setGenerating(false);
    }
  };

  const handleDownload = () => {
    if (!generatedReport) return;
    window.open(`/api/v1/exports/${generatedReport.id}/download`, "_blank");
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm animate-in fade-in duration-150">
      <div className="relative w-full max-w-md bg-white dark:bg-gray-900 rounded-3xl shadow-2xl border border-gray-200 dark:border-gray-800 overflow-hidden flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-100 dark:border-gray-800">
          <div className="flex items-center space-x-2">
            <div className="p-2 rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950 dark:text-blue-400">
              <FileText className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-semibold text-gray-900 dark:text-white">
                Export Timeline Report
              </h3>
              <p className="text-xs text-gray-500 dark:text-gray-400">
                Authorized, reproducible evidence manifests
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-full text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-4">
          {error && (
            <div className="p-3 rounded-xl bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-900 flex items-start space-x-2 text-xs text-red-600 dark:text-red-400">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {!generatedReport ? (
            <div className="space-y-4">
              <div>
                <label className="text-xs font-semibold text-gray-700 dark:text-gray-300 block mb-2">
                  Select Output Format
                </label>
                <div className="grid grid-cols-3 gap-2">
                  {[
                    { id: "pdf", title: "PDF Report", desc: "Executive Dossier" },
                    { id: "csv", title: "CSV Table", desc: "Spreadsheet Data" },
                    { id: "json", title: "JSON Graph", desc: "Forensic Manifest" },
                  ].map((f) => (
                    <button
                      key={f.id}
                      type="button"
                      onClick={() => setFormat(f.id as any)}
                      className={`p-3 rounded-2xl border text-left transition-all ${
                        format === f.id
                          ? "border-blue-600 bg-blue-50/50 dark:bg-blue-950/30 text-blue-700 dark:text-blue-300 shadow-sm"
                          : "border-gray-200 dark:border-gray-700 hover:border-gray-300 dark:hover:border-gray-600 bg-gray-50/50 dark:bg-gray-800/40"
                      }`}
                    >
                      <p className="text-xs font-semibold text-gray-900 dark:text-white">{f.title}</p>
                      <p className="text-[10px] text-gray-400 mt-0.5">{f.desc}</p>
                    </button>
                  ))}
                </div>
              </div>

              <div className="p-3 rounded-xl bg-gray-50 dark:bg-gray-800/40 border border-gray-100 dark:border-gray-800 text-[11px] text-gray-500 dark:text-gray-400 space-y-1">
                <p>• Includes evidence manifest with SHA-256 hash digests.</p>
                <p>• Preserves chronological sequence, quotations, and uncertainty labels.</p>
                <p>• Generates an independent SHA-256 digest of the export.</p>
              </div>

              <button
                onClick={handleGenerate}
                disabled={generating}
                className="w-full py-2.5 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-xl transition-colors flex items-center justify-center space-x-1.5 shadow-sm disabled:opacity-50"
              >
                {generating ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Compiling Report & Calculating Hash...</span>
                  </>
                ) : (
                  <span>Generate Report</span>
                )}
              </button>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="p-4 rounded-2xl bg-emerald-50/60 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800 text-xs space-y-2">
                <div className="flex items-center space-x-2 text-emerald-700 dark:text-emerald-300 font-semibold">
                  <CheckCircle2 className="w-4 h-4" />
                  <span>Report Generated & Sealed</span>
                </div>
                <div className="font-mono text-[11px] text-gray-700 dark:text-gray-300 space-y-1">
                  <p><b>Format:</b> {generatedReport.format.toUpperCase()}</p>
                  <p className="break-all"><b>Report SHA-256:</b> {generatedReport.report_hash}</p>
                </div>
              </div>

              <button
                onClick={handleDownload}
                className="w-full py-2.5 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded-xl transition-colors flex items-center justify-center space-x-1.5 shadow-sm"
              >
                <Download className="w-4 h-4" />
                <span>Download Report File</span>
              </button>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-3 border-t border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-900/50 flex justify-end">
          <button
            onClick={onClose}
            className="px-4 py-1.5 text-xs font-semibold text-gray-700 dark:text-gray-300 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-full hover:bg-gray-50 transition-colors shadow-sm"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}

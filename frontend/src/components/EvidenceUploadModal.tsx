"use client";

import React, { useEffect, useId, useRef, useState } from "react";
import {
  UploadCloud,
  AlertCircle,
  CheckCircle2,
  ShieldCheck,
  X,
  Loader2,
  Fingerprint,
  FileSearch,
  BrainCircuit,
  GitBranch,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useModalA11y } from "@/lib/useModalA11y";
import { EvidenceFile } from "@/types";

interface EvidenceUploadModalProps {
  caseId: string;
  onClose: () => void;
  onUploaded: () => void;
}

type Phase =
  | "select"      // choosing a file
  | "uploading"   // streaming to storage + SHA-256
  | "verifying"   // integrity re-check
  | "extracting"  // background job: text extraction
  | "analyzing"   // background job: NLP entities + events
  | "integrating" // background job: timeline persistence
  | "done"
  | "failed";

const STAGES: Array<{ key: Phase; label: string; detail: string; icon: React.ElementType }> = [
  {
    key: "uploading",
    label: "Secure Intake & Fingerprinting",
    detail: "Streaming to private storage, computing SHA-256 digest",
    icon: Fingerprint,
  },
  {
    key: "verifying",
    label: "Integrity Verification",
    detail: "Re-computing digest against recorded manifest",
    icon: ShieldCheck,
  },
  {
    key: "extracting",
    label: "Document Text Extraction",
    detail: "Format-aware ingestion (PDF pages, EML headers, CSV rows)",
    icon: FileSearch,
  },
  {
    key: "analyzing",
    label: "NLP Intelligence Extraction",
    detail: "Language, document type, key topics, entities, times, and grounded events",
    icon: BrainCircuit,
  },
  {
    key: "integrating",
    label: "Timeline Integration",
    detail: "Linking events to sources, entities, and chronological order",
    icon: GitBranch,
  },
];

const PHASE_ORDER: Phase[] = [
  "select",
  "uploading",
  "verifying",
  "extracting",
  "analyzing",
  "integrating",
  "done",
];

const phaseIndex = (p: Phase) => PHASE_ORDER.indexOf(p);

export default function EvidenceUploadModal({
  caseId,
  onClose,
  onUploaded,
}: EvidenceUploadModalProps) {
  const [file, setFile] = useState<File | null>(null);
  const [phase, setPhase] = useState<Phase>("select");
  const [error, setError] = useState<string | null>(null);
  const [uploadedEvidence, setUploadedEvidence] = useState<EvidenceFile | null>(null);
  const [integrity, setIntegrity] = useState<{
    integrity_consistent: boolean;
  } | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const closedRef = useRef(false);

  useEffect(() => {
    return () => {
      closedRef.current = true;
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  const stopPolling = () => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  };

  const finish = (failed = false) => {
    stopPolling();
    setPhase(failed ? "failed" : "done");
    if (!failed) {
      onUploaded();
      // Brief celebration, then auto-close so the user lands on the refreshed timeline.
      setTimeout(() => {
        if (!closedRef.current) onClose();
      }, 1400);
    }
  };

  const startProcessing = async (evidenceId: string) => {
    setPhase("extracting");
    try {
      await api.processEvidence(evidenceId, true); // queue background job, 202
    } catch (error) {
      // Only an active-job conflict should continue polling. A review-safety
      // conflict is actionable and must be shown to the investigator.
      const activeConflict =
        error instanceof ApiError &&
        error.status === 409 &&
        error.message.toLowerCase().includes("already being processed");
      if (!activeConflict) {
        setError(error instanceof Error ? error.message : "Failed to start NLP processing.");
        finish(true);
        return;
      }
    }

    let elapsed = 0;
    pollRef.current = setInterval(async () => {
      elapsed += 1.5;
      try {
        const status = await api.getEvidenceStatus(evidenceId);
        if (status.ingestion_status === "completed") {
          // Advance through the visual stages in sequence for a smooth finish.
          setPhase("analyzing");
          setTimeout(() => !closedRef.current && setPhase("integrating"), 350);
          setTimeout(() => !closedRef.current && finish(), 800);
        } else if (status.ingestion_status === "failed") {
          const job = status.processing_jobs?.[0];
          setError(job?.error_message || "Processing failed.");
          finish(true);
        } else if (elapsed < 90) {
          // Animate stage progression while the background job works.
          if (elapsed > 8) {
            setPhase("analyzing");
          } else if (elapsed > 4) {
            setPhase("extracting");
          }
        } else {
          setError("Processing is taking longer than expected. Check the Evidence tab status.");
          finish(true);
        }
      } catch {
        // Transient poll errors are tolerated; the next tick retries.
      }
    }, 1500);
  };

  const handleUpload = async () => {
    if (!file) return;
    setError(null);
    setPhase("uploading");
    try {
      const res = await api.uploadEvidence(caseId, file);
      setUploadedEvidence(res);
      onUploaded(); // surface the file in the evidence list immediately

      setPhase("verifying");
      try {
        const verify = await api.verifyIntegrity(res.id);
        setIntegrity(verify);
      } catch {
        /* integrity display is best-effort; processing continues */
      }

      await startProcessing(res.id);
    } catch (error) {
      setError(error instanceof Error ? error.message : "Failed to upload evidence file.");
      setPhase("select");
    }
  };

  const handleRerun = async () => {
    if (!uploadedEvidence) return;
    setError(null);
    await startProcessing(uploadedEvidence.id);
  };

  const busy = phase !== "select" && phase !== "done" && phase !== "failed";
  const titleId = useId();
  const dialogRef = useModalA11y<HTMLDivElement>(() => {
    if (!busy) onClose();
  });

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-md animate-in fade-in duration-200">
      <div ref={dialogRef} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1} className="relative w-full max-w-lg glass-strong rounded-[28px] overflow-hidden flex flex-col fade-rise">

        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 hairline-b">
          <div className="flex items-center space-x-3">
            <div className="p-2 rounded-2xl bg-[#0f4c81]/10 text-[#0f4c81] dark:bg-[#8db4d9]/15 dark:text-[#8db4d9]">
              <UploadCloud className="w-5 h-5" />
            </div>
            <div>
              <h3 id={titleId} className="text-[15px] font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">
                Real-Time Evidence Intake
              </h3>
              <p className="text-[11px] text-[#6d6961] dark:text-[#a5a198]">
                Automated pipeline: intake → verify → extract → analyze → timeline
              </p>
            </div>
          </div>
          {!busy && (
            <button
              onClick={onClose}
              aria-label="Close evidence intake dialog"
              className="btn-press p-1.5 rounded-full text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors focus-ring"
            >
              <X className="w-5 h-5" />
            </button>
          )}
        </div>

        {/* Content */}
        <div className="p-6 space-y-4">
          {error && (
            <div className="p-3 rounded-2xl bg-red-50 dark:bg-red-950/40 border border-red-200/70 dark:border-red-900/60 flex items-start space-x-2.5 text-xs text-red-600 dark:text-red-400">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {phase === "select" && (
            <div>
              <label
                htmlFor="file-upload"
                className="flex flex-col items-center justify-center p-9 border-2 border-dashed border-gray-300 dark:border-gray-700 hover:border-[#0f4c81] dark:hover:border-[#8db4d9] rounded-[22px] cursor-pointer bg-gray-50/50 dark:bg-gray-800/30 hover:bg-[#0f4c81]/[0.04] transition-all"
              >
                <UploadCloud className="w-9 h-9 text-gray-400 mb-2.5" />
                <span className="text-[13px] font-semibold text-gray-700 dark:text-gray-300">
                  {file ? file.name : "Choose or drop digital evidence"}
                </span>
                <span className="text-[11px] text-gray-400 mt-1">
                  PDF, TXT, EML, CSV, DOCX — max 20 MB
                </span>
                <input
                  id="file-upload"
                  type="file"
                  onChange={(e) => {
                    if (e.target.files?.[0]) {
                      setFile(e.target.files[0]);
                      setError(null);
                    }
                  }}
                  className="hidden"
                />
              </label>

              {file && (
                <div className="mt-3 flex items-center justify-between text-xs text-gray-600 dark:text-gray-400 p-2.5 rounded-xl bg-gray-100 dark:bg-gray-800">
                  <span className="truncate max-w-xs">{file.name}</span>
                  <span className="font-mono">{(file.size / 1024).toFixed(1)} KB</span>
                </div>
              )}
            </div>
          )}

          {phase !== "select" && (
            <div className="space-y-2">
              {STAGES.map((stage) => {
                const current = phaseIndex(phase);
                const stageIdx = phaseIndex(stage.key);
                const isActive = phase === stage.key;
                const isComplete = current > stageIdx || phase === "done";
                const Icon = stage.icon;
                return (
                  <div
                    key={stage.key}
                    className={`flex items-center gap-3.5 p-3.5 rounded-2xl border transition-all duration-500 ${
                      isActive
                        ? "border-[#0f4c81]/40 dark:border-[#8db4d9]/40 bg-[#0f4c81]/[0.05] dark:bg-[#8db4d9]/10"
                        : isComplete
                        ? "border-emerald-200/60 dark:border-emerald-900/50 bg-emerald-50/40 dark:bg-emerald-950/20"
                        : "border-gray-200/70 dark:border-gray-800 bg-gray-50/40 dark:bg-gray-900/40 opacity-60"
                    }`}
                  >
                    <div
                      className={`w-9 h-9 rounded-lg flex items-center justify-center shrink-0 ${
                        isActive
                          ? "bg-[#0f4c81] dark:bg-[#8db4d9] text-white dark:text-[#111110]"
                          : isComplete
                          ? "bg-emerald-600/90 text-white"
                          : "bg-[#efede6] dark:bg-[#232220] text-[#97928a]"
                      }`}
                    >
                      {isActive ? (
                        <Loader2 className="w-4 h-4 animate-spin" />
                      ) : isComplete ? (
                        <CheckCircle2 className="w-4 h-4" />
                      ) : (
                        <Icon className="w-4 h-4" />
                      )}
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="text-[12.5px] font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">
                        {stage.label}
                      </p>
                      <p className="text-[10.5px] text-[#6d6961] dark:text-[#a5a198] leading-snug truncate">
                        {stage.detail}
                      </p>
                    </div>
                    {isActive && (
                      <span className="live-dot w-2 h-2 rounded-full bg-[#0f4c81] dark:bg-[#8db4d9] shrink-0" />
                    )}
                  </div>
                );
              })}

              {/* Determinate summary bar */}
              <div className="pt-1.5">
                <div className="h-1.5 rounded-full bg-gray-200/80 dark:bg-gray-800 overflow-hidden shimmer-track">
                  <div
                    className="h-full rounded-full bg-[#0f4c81] dark:bg-[#8db4d9] transition-all duration-700"
                    style={{
                      width:
                        phase === "done"
                          ? "100%"
                          : `${Math.min(96, (phaseIndex(phase) / (PHASE_ORDER.length - 1)) * 100)}%`,
                    }}
                  />
                </div>
                <div className="flex justify-between mt-1.5 text-[10px] text-gray-400 font-mono">
                  <span>
                    {uploadedEvidence
                      ? `${uploadedEvidence.original_name} · ${uploadedEvidence.sha256?.slice(0, 12)}…`
                      : file?.name}
                  </span>
                  <span className="uppercase tracking-wider">
                    {phase === "done" ? "Timeline updated" : phase.replace("ing", "…")}
                  </span>
                </div>
              </div>

              {/* Verified integrity chip */}
              {integrity && (
                <div className="flex items-center gap-2 text-[11px] text-emerald-700 dark:text-emerald-300 bg-emerald-50/60 dark:bg-emerald-950/30 border border-emerald-200/60 dark:border-emerald-900/50 rounded-xl px-3 py-2">
                  <ShieldCheck className="w-3.5 h-3.5" />
                  <span>
                    SHA-256 verified {integrity.integrity_consistent ? "consistent" : "MISMATCH"} with recorded digest
                  </span>
                </div>
              )}

              {phase === "done" && (
                <div className="flex items-center gap-2.5 p-3.5 rounded-2xl bg-emerald-50/70 dark:bg-emerald-950/40 border border-emerald-200/70 dark:border-emerald-900/60 text-emerald-700 dark:text-emerald-300 fade-rise">
                  <CheckCircle2 className="w-5 h-5" />
                  <div>
                    <p className="text-[13px] font-semibold">Evidence fully processed</p>
                    <p className="text-[11px] opacity-80">
                      Candidate events are live in the timeline — opening workspace…
                    </p>
                  </div>
                </div>
              )}

              {phase === "failed" && (
                <button
                  onClick={handleRerun}
                  className="btn-press w-full py-2.5 text-[12px] font-semibold text-white bg-[#0f4c81] hover:bg-[#0c3d68] rounded-2xl focus-ring"
                >
                  Retry NLP Extraction
                </button>
              )}
            </div>
          )}
        </div>

        {/* Footer */}
        {phase === "select" && (
          <div className="px-6 py-4 hairline-t bg-gray-50/60 dark:bg-black/20 flex justify-end space-x-2.5">
            <button
              onClick={onClose}
              className="btn-press px-4 py-2 text-xs font-semibold text-gray-700 dark:text-gray-300 bg-white dark:bg-gray-800 border border-[#d8d4ca] dark:border-[#3a3936] rounded-full hover:bg-gray-50 transition-colors focus-ring"
            >
              Cancel
            </button>
            <button
              onClick={handleUpload}
              disabled={!file}
              className="btn-press px-5 py-2 text-xs font-semibold text-white bg-[#0f4c81] hover:bg-[#0c3d68] rounded-full transition-colors shadow-[0_2px_10px_-2px_rgba(0,113,227,0.5)] disabled:opacity-40 flex items-center space-x-1.5 focus-ring"
            >
              <span>Start Intake & Analysis</span>
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

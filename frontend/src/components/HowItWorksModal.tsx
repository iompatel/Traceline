"use client";

import React, { useId, useState } from "react";
import Link from "next/link";
import {
  X,
  Sparkles,
  Cpu,
  FileSearch,
  Fingerprint,
  CheckCircle2,
  AlertTriangle,
  Play,
  ArrowRight,
  Layers,
  ShieldCheck,
  Clock,
  BookOpen,
  Info,
} from "lucide-react";
import { api } from "@/lib/api";
import { NLPAnalysisResult } from "@/types";
import { useModalA11y } from "@/lib/useModalA11y";

interface HowItWorksModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectCase?: (caseNumber: string) => void;
}

const PRESET_EXAMPLES = [
  {
    title: "Wire Transfer Instruction (Financial / EML)",
    text: "On October 15, 2024 at 14:30 UTC, Marcus Vance transferred $500,000 to Zurich Capital via IP 198.51.100.42.",
    category: "Financial & Cyber",
  },
  {
    title: "Server Breach Incident (Security Memo / PDF)",
    text: "On November 4, 2024 at 02:15 AM EST, an unauthorized administrator account logged into the primary gateway and exfiltrated sensitive client databases.",
    category: "Intrusion & Cyber",
  },
  {
    title: "Witness Contradiction (Interview / TXT)",
    text: "During November 2024, Marcus Vance claimed he was out of the state, but badge records show he accessed the server room on November 4, 2024 around 2:00 AM.",
    category: "Conflicting Alibi",
  },
];

export default function HowItWorksModal({ isOpen, onClose }: HowItWorksModalProps) {
  const [activeTab, setActiveTab] = useState<"pipeline" | "interactive" | "case_story">("pipeline");

  // Interactive Live NLP state
  const [inputText, setInputText] = useState(PRESET_EXAMPLES[0].text);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysisResult, setAnalysisResult] = useState<NLPAnalysisResult | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const titleId = useId();
  const dialogRef = useModalA11y<HTMLDivElement>(onClose, isOpen);

  if (!isOpen) return null;

  const handleRunAnalysis = async (textToRun?: string) => {
    const text = (textToRun || inputText).trim();
    if (!text) return;
    setAnalyzing(true);
    setErrorMsg(null);
    try {
      const res = await api.analyzeNLPText(text);
      setAnalysisResult(res);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to analyze text snippet.");
    } finally {
      setAnalyzing(false);
    }
  };

  const getPrecisionBadgeColor = (precision: string) => {
    switch (precision.toLowerCase()) {
      case "exact":
        return "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300";
      case "approximate":
        return "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300";
      case "range":
        return "bg-purple-50 text-purple-700 border-purple-200 dark:bg-purple-950/40 dark:text-purple-300";
      case "partial":
        return "bg-blue-50 text-blue-700 border-blue-200 dark:bg-blue-950/40 dark:text-blue-300";
      default:
        return "bg-gray-100 text-gray-700 border-gray-200 dark:bg-gray-800 dark:text-gray-300";
    }
  };

  const getEntityBadgeColor = (label: string) => {
    switch (label) {
      case "PERSON":
        return "bg-blue-50 text-blue-700 border-blue-200";
      case "ORGANIZATION":
        return "bg-purple-50 text-purple-700 border-purple-200";
      case "LOCATION":
      case "GPE":
        return "bg-emerald-50 text-emerald-700 border-emerald-200";
      case "IDENTIFIER":
        return "bg-amber-50 text-amber-800 border-amber-200";
      default:
        return "bg-gray-100 text-gray-700 border-gray-200";
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm animate-in fade-in duration-150">
      <div ref={dialogRef} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1} className="relative w-full max-w-4xl bg-[#ffffff] dark:bg-[#1b1a19] rounded-3xl shadow-float border border-[#e3e0d8] dark:border-[#2c2b28] overflow-hidden flex flex-col max-h-[90vh]">
        {/* Modal Header */}
        <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-800 flex items-center justify-between bg-gray-50/50 dark:bg-gray-900/50">
          <div className="flex items-center space-x-2.5">
            <div className="w-8 h-8 rounded-xl bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center text-white shadow-sm">
              <Sparkles className="w-4 h-4" />
            </div>
            <div>
              <h2 id={titleId} className="text-sm font-bold text-[#1c1b1a] dark:text-[#ecebe7] flex items-center gap-2">
                TraceLine Forensic Engine — How It Works
                <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-blue-100 dark:bg-blue-900/50 text-blue-700 dark:text-blue-300 font-semibold border border-blue-200">
                  Interactive Guide
                </span>
              </h2>
              <p className="text-[11px] text-[#6d6961] dark:text-[#a5a198]">
                Explore the 6-stage NLP extraction pipeline, test live snippets, and tour the preloaded demo case
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            aria-label="Close how it works dialog"
            className="p-1.5 rounded-full hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-400 hover:text-gray-700 dark:hover:text-gray-200 transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Tab Controls */}
        <div className="flex px-6 pt-3 border-b border-gray-100 dark:border-gray-800 bg-[#ffffff] dark:bg-[#1b1a19] space-x-2">
          <button
            onClick={() => setActiveTab("pipeline")}
            className={`flex items-center space-x-1.5 pb-3 px-3 text-xs font-semibold border-b-2 transition-all ${
              activeTab === "pipeline"
                ? "border-blue-600 text-[#0f4c81] dark:text-[#8db4d9]"
                : "border-transparent text-gray-500 hover:text-gray-900 dark:hover:text-gray-300"
            }`}
          >
            <Cpu className="w-3.5 h-3.5" />
            <span>6-Stage Forensic Pipeline</span>
          </button>

          <button
            onClick={() => {
              setActiveTab("interactive");
              if (!analysisResult) handleRunAnalysis();
            }}
            className={`flex items-center space-x-1.5 pb-3 px-3 text-xs font-semibold border-b-2 transition-all ${
              activeTab === "interactive"
                ? "border-blue-600 text-[#0f4c81] dark:text-[#8db4d9]"
                : "border-transparent text-gray-500 hover:text-gray-900 dark:hover:text-gray-300"
            }`}
          >
            <Play className="w-3.5 h-3.5" />
            <span>Interactive Live NLP Tester</span>
          </button>

          <button
            onClick={() => setActiveTab("case_story")}
            className={`flex items-center space-x-1.5 pb-3 px-3 text-xs font-semibold border-b-2 transition-all ${
              activeTab === "case_story"
                ? "border-blue-600 text-[#0f4c81] dark:text-[#8db4d9]"
                : "border-transparent text-gray-500 hover:text-gray-900 dark:hover:text-gray-300"
            }`}
          >
            <BookOpen className="w-3.5 h-3.5" />
            <span>Preloaded Demo Case Tour</span>
          </button>
        </div>

        {/* Tab Content Area */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {/* TAB 1: 6-STAGE PIPELINE */}
          {activeTab === "pipeline" && (
            <div className="space-y-6">
              <div className="p-4 rounded-2xl bg-blue-50/70 dark:bg-blue-950/30 border border-blue-100 dark:border-blue-900/40 text-xs text-blue-900 dark:text-blue-300 flex items-start gap-3">
                <ShieldCheck className="w-5 h-5 text-[#0f4c81] flex-shrink-0 mt-0.5" />
                <div className="space-y-1">
                  <p className="font-semibold">Academic Prototype & Traceability Guarantee</p>
                  <p className="text-[11px] text-blue-800/80 dark:text-[#8db4d9] leading-relaxed">
                    TraceLine functions strictly as an <strong>investigative decision-support aid</strong>. It never manufactures missing dates, fabricates years, or declares guilt. Every synthesized event retains exact cryptographic evidence bindings and character offsets to its source quotation.
                  </p>
                </div>
              </div>

              {/* Grid of 6 Pipeline Stages */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Stage 1 */}
                <div className="p-4 rounded-2xl border border-[#e3e0d8] dark:border-[#2c2b28] bg-white dark:bg-gray-800/40 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-gray-100 dark:bg-gray-800 text-gray-700 dark:text-gray-300">
                      STAGE 01
                    </span>
                    <Fingerprint className="w-4 h-4 text-indigo-500" />
                  </div>
                  <h4 className="text-xs font-bold text-[#1c1b1a] dark:text-[#ecebe7]">
                    Integrity Intake & SHA-256 Digest
                  </h4>
                  <p className="text-[11px] text-[#6d6961] dark:text-[#a5a198] leading-relaxed">
                    Uploaded evidence files (PDF, EML, CSV, DOCX, TXT) are cryptographically fingerprinted using <strong>SHA-256</strong>. Originals are kept in an immutable, read-only vault separate from extracted text.
                  </p>
                </div>

                {/* Stage 2 */}
                <div className="p-4 rounded-2xl border border-[#e3e0d8] dark:border-[#2c2b28] bg-white dark:bg-gray-800/40 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-gray-100 dark:bg-gray-800 text-gray-700 dark:text-gray-300">
                      STAGE 02
                    </span>
                    <FileSearch className="w-4 h-4 text-[#0f4c81]" />
                  </div>
                  <h4 className="text-xs font-bold text-[#1c1b1a] dark:text-[#ecebe7]">
                    Multi-Format Ingestion & Offset Mapping
                  </h4>
                  <p className="text-[11px] text-[#6d6961] dark:text-[#a5a198] leading-relaxed">
                    Custom modular adapters extract clean plain text while recording absolute character spans <code>[start_offset, end_offset]</code> and page numbers, enabling instant source quote verification.
                  </p>
                </div>

                {/* Stage 3 */}
                <div className="p-4 rounded-2xl border border-[#e3e0d8] dark:border-[#2c2b28] bg-white dark:bg-gray-800/40 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-gray-100 dark:bg-gray-800 text-gray-700 dark:text-gray-300">
                      STAGE 03
                    </span>
                    <Layers className="w-4 h-4 text-purple-500" />
                  </div>
                  <h4 className="text-xs font-bold text-[#1c1b1a] dark:text-[#ecebe7]">
                    NER & Forensic Identifiers
                  </h4>
                  <p className="text-[11px] text-[#6d6961] dark:text-[#a5a198] leading-relaxed">
                    Combines <strong>spaCy</strong> linguistic entity recognition with deterministic regex engines for forensic artifacts: IPv4/IPv6 addresses, RFC-822 email addresses, telephone numbers, and transaction IDs.
                  </p>
                </div>

                {/* Stage 4 */}
                <div className="p-4 rounded-2xl border border-[#e3e0d8] dark:border-[#2c2b28] bg-white dark:bg-gray-800/40 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-gray-100 dark:bg-gray-800 text-gray-700 dark:text-gray-300">
                      STAGE 04
                    </span>
                    <Clock className="w-4 h-4 text-amber-500" />
                  </div>
                  <h4 className="text-xs font-bold text-[#1c1b1a] dark:text-[#ecebe7]">
                    Zero-Hallucination Temporal Normalizer
                  </h4>
                  <p className="text-[11px] text-[#6d6961] dark:text-[#a5a198] leading-relaxed">
                    Converts dates and clock times to UTC with an explicit 5-level precision taxonomy (<code>exact</code>, <code>approximate</code>, <code>range</code>, <code>partial</code>, <code>undated</code>). Never invents missing years.
                  </p>
                </div>

                {/* Stage 5 */}
                <div className="p-4 rounded-2xl border border-[#e3e0d8] dark:border-[#2c2b28] bg-white dark:bg-gray-800/40 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-gray-100 dark:bg-gray-800 text-gray-700 dark:text-gray-300">
                      STAGE 05
                    </span>
                    <AlertTriangle className="w-4 h-4 text-red-500" />
                  </div>
                  <h4 className="text-xs font-bold text-[#1c1b1a] dark:text-[#ecebe7]">
                    Event Synthesis & Contradiction Detection
                  </h4>
                  <p className="text-[11px] text-[#6d6961] dark:text-[#a5a198] leading-relaxed">
                    Extracts action trigger predicates (e.g. <em>transferred</em>, <em>logged in</em>, <em>exfiltrated</em>). Clusters potential duplicates (within 2 hours) and automatically flags contradictory witness/suspect statements.
                  </p>
                </div>

                {/* Stage 6 */}
                <div className="p-4 rounded-2xl border border-[#e3e0d8] dark:border-[#2c2b28] bg-white dark:bg-gray-800/40 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-gray-100 dark:bg-gray-800 text-gray-700 dark:text-gray-300">
                      STAGE 06
                    </span>
                    <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                  </div>
                  <h4 className="text-xs font-bold text-[#1c1b1a] dark:text-[#ecebe7]">
                    Human Review & Cryptographic Export
                  </h4>
                  <p className="text-[11px] text-[#6d6961] dark:text-[#a5a198] leading-relaxed">
                    Investigators and reviewers inspect source quotes, accepting, rejecting, or correcting events with an append-only audit trail. Final dossiers export to PDF, CSV, or JSON with tamper-evident digital digests.
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* TAB 2: INTERACTIVE LIVE TESTER */}
          {activeTab === "interactive" && (
            <div className="space-y-5">
              <div>
                <label className="text-xs font-bold text-gray-700 dark:text-gray-300 block mb-2">
                  Choose a Pre-Engineered Forensic Scenario or Enter Custom Evidence:
                </label>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-2 mb-3">
                  {PRESET_EXAMPLES.map((preset, idx) => (
                    <button
                      key={idx}
                      onClick={() => {
                        setInputText(preset.text);
                        handleRunAnalysis(preset.text);
                      }}
                      className="text-left p-3 rounded-xl border border-[#e3e0d8] dark:border-[#2c2b28] hover:border-blue-400 dark:hover:border-blue-600 bg-gray-50/50 dark:bg-gray-800/30 hover:bg-blue-50/20 transition-all text-xs group"
                    >
                      <span className="text-[9px] font-mono uppercase text-[#0f4c81] dark:text-[#8db4d9] font-bold block mb-1">
                        {preset.category}
                      </span>
                      <p className="font-semibold text-gray-900 dark:text-gray-200 line-clamp-1">
                        {preset.title}
                      </p>
                    </button>
                  ))}
                </div>

                <div className="relative">
                  <textarea
                    rows={3}
                    value={inputText}
                    onChange={(e) => setInputText(e.target.value)}
                    placeholder="Enter evidence sentence (e.g. 'On November 4, 2024 at 14:00, John Doe transferred funds...')"
                    className="w-full p-3 rounded-2xl border border-[#e3e0d8] dark:border-[#2c2b28] bg-[#f6f5f1] dark:bg-[#232220]/50 text-xs font-mono text-[#1c1b1a] dark:text-[#ecebe7] focus:outline-none focus:ring-2 focus:ring-[#0f4c81]"
                  />
                  <button
                    onClick={() => handleRunAnalysis()}
                    disabled={analyzing || !inputText.trim()}
                    className="absolute right-3 bottom-3.5 px-4 py-1.5 text-xs font-semibold text-white bg-[#0f4c81] hover:bg-[#0c3d68] rounded-full transition-all shadow-sm flex items-center space-x-1.5 disabled:opacity-50"
                  >
                    <Play className="w-3.5 h-3.5" />
                    <span>{analyzing ? "Running spaCy..." : "Execute NLP"}</span>
                  </button>
                </div>
              </div>

              {errorMsg && (
                <div className="p-3 rounded-xl bg-red-50 text-xs text-red-600 border border-red-200">
                  {errorMsg}
                </div>
              )}

              {/* Analysis Output Presentation */}
              {analysisResult && (
                <div className="space-y-4 pt-2 border-t border-gray-100 dark:border-gray-800">
                  <div className="flex items-center justify-between text-xs text-[#6d6961] dark:text-[#a5a198]">
                    <span className="font-semibold text-gray-700 dark:text-gray-300">
                      Live Pipeline Output
                    </span>
                    <span className="font-mono text-[11px] px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                      Processed in {analysisResult.execution_time_ms} ms
                    </span>
                  </div>

                  <div className="p-4 rounded-2xl border border-[#d8d4ca] dark:border-[#3a3936] bg-[#f6f5f1] dark:bg-[#232220] space-y-3">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span className="font-semibold">
                        Language: {analysisResult.document_analysis.language.label}
                      </span>
                      <span>·</span>
                      <span className="capitalize">
                        Document: {analysisResult.document_analysis.document_type.label.replaceAll("_", " ")}
                      </span>
                      <span>·</span>
                      <span className="capitalize">
                        Tone signal: {analysisResult.document_analysis.tone.label.replaceAll("_", " ")}
                      </span>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {analysisResult.document_analysis.keywords.slice(0, 8).map((keyword) => (
                        <span key={keyword.term} className="px-2 py-1 rounded-full bg-white dark:bg-[#1b1a19] border border-[#e3e0d8] dark:border-[#2c2b28] text-[10.5px]">
                          {keyword.term}
                        </span>
                      ))}
                    </div>
                    {analysisResult.document_analysis.summary[0] && (
                      <blockquote className="text-xs italic text-[#6d6961] dark:text-[#a5a198]">
                        Grounded summary: “{analysisResult.document_analysis.summary[0].quote}”
                      </blockquote>
                    )}
                  </div>

                  {/* 1. Candidate Events Synthesized */}
                  <div className="p-4 rounded-2xl bg-white dark:bg-gray-800/60 border border-[#e3e0d8] dark:border-[#2c2b28] space-y-3">
                    <h4 className="text-xs font-bold text-[#1c1b1a] dark:text-[#ecebe7] flex items-center gap-1.5">
                      <Sparkles className="w-3.5 h-3.5 text-[#0f4c81]" />
                      Candidate Event Synthesized ({analysisResult.candidate_events.length})
                    </h4>

                    {analysisResult.candidate_events.length === 0 ? (
                      <p className="text-xs text-gray-400 italic">
                        No investigative action predicates detected in this sentence.
                      </p>
                    ) : (
                      analysisResult.candidate_events.map((ev, i) => (
                        <div
                          key={i}
                          className="p-3 rounded-xl bg-gray-50 dark:bg-gray-900 border border-[#e3e0d8] dark:border-[#2c2b28] space-y-2"
                        >
                          <div className="flex items-center justify-between">
                            <span className="text-[10px] font-mono font-bold uppercase px-2 py-0.5 rounded-full bg-blue-100 dark:bg-blue-950 text-blue-700 dark:text-blue-300">
                              {ev.event_type} • Action: "{ev.action_phrase}"
                            </span>
                            <span
                              className={`text-[10px] font-mono px-2 py-0.5 rounded-full border ${getPrecisionBadgeColor(
                                ev.precision
                              )}`}
                            >
                              PRECISION: {ev.precision.toUpperCase()}
                            </span>
                          </div>

                          <p className="text-xs font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">
                            {ev.description}
                          </p>

                          <div className="p-2 rounded-lg bg-white dark:bg-black/40 border border-[#e3e0d8] dark:border-[#2c2b28] text-[11px] font-mono text-gray-600 dark:text-gray-300">
                            <span className="text-gray-400 mr-1.5">Grounded Quote [Offsets {ev.start_offset}:{ev.end_offset}]:</span>
                            "{ev.supporting_quote}"
                          </div>

                          {ev.normalized_start && (
                            <div className="text-[11px] text-gray-500 font-mono flex items-center gap-2">
                              <span>Normalized UTC: <b>{new Date(ev.normalized_start).toUTCString()}</b></span>
                            </div>
                          )}
                        </div>
                      ))
                    )}
                  </div>

                  {/* 2. Detected Entities & Forensic Identifiers */}
                  <div className="p-4 rounded-2xl bg-white dark:bg-gray-800/60 border border-[#e3e0d8] dark:border-[#2c2b28] space-y-2">
                    <h4 className="text-xs font-bold text-[#1c1b1a] dark:text-[#ecebe7] flex items-center gap-1.5">
                      <Layers className="w-3.5 h-3.5 text-purple-600" />
                      Extracted Entities & Forensic Identifiers ({analysisResult.entities.length})
                    </h4>
                    <div className="flex flex-wrap gap-2 pt-1">
                      {analysisResult.entities.length === 0 ? (
                        <p className="text-xs text-gray-400 italic">No named entities detected.</p>
                      ) : (
                        analysisResult.entities.map((ent, idx) => (
                          <span
                            key={idx}
                            className={`inline-flex items-center space-x-1 px-2.5 py-1 rounded-lg text-xs font-medium border ${getEntityBadgeColor(
                              ent.label
                            )}`}
                          >
                            <span className="text-[9px] font-mono uppercase opacity-75 mr-1 font-bold">
                              {ent.label}
                            </span>
                            <span>{ent.text}</span>
                            <span className="text-[9px] font-mono opacity-60 ml-1">
                              [{ent.start_offset}:{ent.end_offset}]
                            </span>
                          </span>
                        ))
                      )}
                    </div>
                  </div>

                  {/* 3. Temporal Expressions Normalized */}
                  <div className="p-4 rounded-2xl bg-white dark:bg-gray-800/60 border border-[#e3e0d8] dark:border-[#2c2b28] space-y-2">
                    <h4 className="text-xs font-bold text-[#1c1b1a] dark:text-[#ecebe7] flex items-center gap-1.5">
                      <Clock className="w-3.5 h-3.5 text-amber-600" />
                      Temporal Normalizations ({analysisResult.temporal_expressions.length})
                    </h4>
                    <div className="space-y-1.5">
                      {analysisResult.temporal_expressions.length === 0 ? (
                        <p className="text-xs text-gray-400 italic">No temporal expressions found.</p>
                      ) : (
                        analysisResult.temporal_expressions.map((t, idx) => (
                          <div
                            key={idx}
                            className="p-2 rounded-xl bg-gray-50 dark:bg-gray-900 border border-gray-100 dark:border-gray-800 flex items-center justify-between text-xs"
                          >
                            <span className="font-mono font-semibold text-gray-800 dark:text-gray-200">
                              "{t.text}"
                            </span>
                            <div className="flex items-center space-x-2">
                              <span className="text-[11px] text-gray-500 font-mono">
                                → {t.normalized_start ? new Date(t.normalized_start).toISOString() : "Unresolved / Undated"}
                              </span>
                              <span
                                className={`text-[9px] uppercase font-mono px-2 py-0.5 rounded-full border ${getPrecisionBadgeColor(
                                  t.precision
                                )}`}
                              >
                                {t.precision}
                              </span>
                            </div>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* TAB 3: PRELOADED DEMO CASE TOUR */}
          {activeTab === "case_story" && (
            <div className="space-y-5">
              <div className="p-5 rounded-2xl bg-gradient-to-br from-blue-50 to-indigo-50/50 dark:from-blue-950/30 dark:to-indigo-950/20 border border-blue-100 dark:border-blue-900/40 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-mono font-bold px-2.5 py-0.5 rounded-full bg-[#0f4c81] text-white shadow-xs">
                    CASE-2024-AEGIS
                  </span>
                  <span className="text-[10px] uppercase font-semibold px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800">
                    PRELOADED DEMO READY
                  </span>
                </div>
                <h3 className="text-sm font-bold text-[#1c1b1a] dark:text-[#ecebe7]">
                  Operation Aegis — Corporate Espionage & Wire Transfer Fraud
                </h3>
                <p className="text-xs text-gray-600 dark:text-gray-300 leading-relaxed">
                  A multi-agency forensic investigation into unauthorized access to Apex Financial Corp's staging servers, the subsequent exfiltration of classified customer accounts, and \$500,000 in wire transfers routed to an offshore account.
                </p>
              </div>

              {/* Evidence Files Included */}
              <div className="space-y-2">
                <h4 className="text-xs font-bold text-gray-700 dark:text-gray-300">
                  Preloaded Multi-Format Evidence Dossier:
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
                  <div className="p-3 rounded-xl border border-[#e3e0d8] dark:border-[#2c2b28] bg-white dark:bg-gray-800/40 space-y-1">
                    <p className="font-semibold text-[#1c1b1a] dark:text-[#ecebe7] flex items-center gap-1.5">
                      <span className="px-1.5 py-0.5 rounded text-[9px] font-mono bg-blue-100 text-blue-700">TXT</span>
                      investigation_report.txt
                    </p>
                    <p className="text-[11px] text-gray-500">
                      Primary incident report summarizing network perimeter logs, compromised gateway IPs, and initial discovery.
                    </p>
                  </div>

                  <div className="p-3 rounded-xl border border-[#e3e0d8] dark:border-[#2c2b28] bg-white dark:bg-gray-800/40 space-y-1">
                    <p className="font-semibold text-[#1c1b1a] dark:text-[#ecebe7] flex items-center gap-1.5">
                      <span className="px-1.5 py-0.5 rounded text-[9px] font-mono bg-purple-100 text-purple-700">EML</span>
                      email_thread.eml
                    </p>
                    <p className="text-[11px] text-gray-500">
                      RFC-822 email thread containing urgent instructions to wipe staging clusters and transfer references.
                    </p>
                  </div>

                  <div className="p-3 rounded-xl border border-[#e3e0d8] dark:border-[#2c2b28] bg-white dark:bg-gray-800/40 space-y-1">
                    <p className="font-semibold text-[#1c1b1a] dark:text-[#ecebe7] flex items-center gap-1.5">
                      <span className="px-1.5 py-0.5 rounded text-[9px] font-mono bg-emerald-100 text-emerald-700">CSV</span>
                      financial_transfers.csv
                    </p>
                    <p className="text-[11px] text-gray-500">
                      Structured tabular ledger logging high-value Swift wires directly connecting offshore beneficiary accounts.
                    </p>
                  </div>

                  <div className="p-3 rounded-xl border border-[#e3e0d8] dark:border-[#2c2b28] bg-white dark:bg-gray-800/40 space-y-1">
                    <p className="font-semibold text-[#1c1b1a] dark:text-[#ecebe7] flex items-center gap-1.5">
                      <span className="px-1.5 py-0.5 rounded text-[9px] font-mono bg-amber-100 text-amber-700">TXT</span>
                      witness_interview.txt
                    </p>
                    <p className="text-[11px] text-gray-500">
                      Interview transcript with suspect Marcus Vance containing conflicting alibi claims.
                    </p>
                  </div>
                </div>
              </div>

              {/* Viva Key Demonstration Highlight */}
              <div className="p-4 rounded-2xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900/40 space-y-2">
                <div className="flex items-center space-x-2 text-amber-800 dark:text-amber-300 font-bold text-xs">
                  <AlertTriangle className="w-4 h-4 text-amber-600" />
                  <span>Demonstration Highlight: Automated Contradiction Detection</span>
                </div>
                <p className="text-[11px] text-amber-900/80 dark:text-amber-400 leading-relaxed">
                  In this case, suspect <strong>Marcus Vance</strong> claimed in his interview that he departed the facility at 14:00. However, the physical badge logs from the security report reveal his credentials were used to enter the server room at <strong>14:15</strong>. TraceLine automatically flags this temporal conflict with an orange warning indicator in the timeline!
                </p>
              </div>

              {/* Direct Link to Case */}
              <div className="pt-2 flex justify-end">
                <Link
                  href="/cases/304b2708-ae15-402e-926a-937cca0a76a2"
                  onClick={onClose}
                  className="px-5 py-2.5 rounded-full text-xs font-semibold text-white bg-[#0f4c81] hover:bg-[#0c3d68] transition-colors shadow-sm flex items-center space-x-1.5"
                >
                  <span>Open Operation Aegis Workspace</span>
                  <ArrowRight className="w-4 h-4" />
                </Link>
              </div>
            </div>
          )}
        </div>

        {/* Modal Footer */}
        <div className="px-6 py-3 border-t border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-900/50 flex items-center justify-between text-xs text-gray-400">
          <span className="flex items-center gap-1.5">
            <Info className="w-3.5 h-3.5 text-[#0f4c81]" />
            Designed for University Project Defense & Viva Examiners
          </span>
          <button
            onClick={onClose}
            className="px-4 py-1.5 rounded-full bg-white dark:bg-gray-800 border border-[#d8d4ca] dark:border-[#3a3936] text-gray-700 dark:text-gray-300 font-semibold hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}

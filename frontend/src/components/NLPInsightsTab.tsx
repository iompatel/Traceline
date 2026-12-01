"use client";

import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  BrainCircuit,
  FileSearch,
  Languages,
  Loader2,
  Network,
  Quote,
  ShieldCheck,
  Tags,
  Users,
} from "lucide-react";
import { api } from "@/lib/api";
import { CaseInsights } from "@/types";

const label = (value: string) => value.replaceAll("_", " ");

function Metric({ title, value, detail }: { title: string; value: React.ReactNode; detail?: string }) {
  return (
    <div className="card-premium p-4">
      <p className="small-caps">{title}</p>
      <p className="mt-2 text-2xl font-semibold tabular-nums">{value}</p>
      {detail && <p className="mt-1 text-xs text-[#6d6961] dark:text-[#a5a198]">{detail}</p>}
    </div>
  );
}

export default function NLPInsightsTab({ caseId }: { caseId: string }) {
  const [insights, setInsights] = useState<CaseInsights | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    api
      .getCaseInsights(caseId)
      .then((data) => !cancelled && setInsights(data))
      .catch((reason) => {
        if (!cancelled) setError(reason instanceof Error ? reason.message : "Could not load NLP insights.");
      })
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [caseId]);

  if (loading) {
    return (
      <div className="card-premium p-16 flex justify-center items-center gap-2 text-sm text-[#97928a]">
        <Loader2 aria-hidden="true" className="w-5 h-5 animate-spin" /> Building grounded case intelligence…
      </div>
    );
  }
  if (error || !insights) {
    return <p role="alert" className="card-premium p-6 text-sm text-red-700 dark:text-red-300">{error || "Insights are unavailable."}</p>;
  }

  const { overview, workflow, event_patterns: patterns } = insights;
  return (
    <div className="space-y-6">
      <section className="card-premium p-5 sm:p-6 flex items-start gap-3">
        <BrainCircuit aria-hidden="true" className="w-6 h-6 text-[#0f4c81] dark:text-[#8db4d9] shrink-0" />
        <div>
          <h2 className="text-base font-semibold">Grounded NLP case intelligence</h2>
          <p className="mt-1 text-sm text-[#6d6961] dark:text-[#a5a198] leading-relaxed">
            Extractive summaries, language and document classification, key topics, entity links,
            workflow status, and deterministic review signals. Nothing below is a finding of guilt or authenticity.
          </p>
        </div>
      </section>

      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
        <Metric title="Evidence" value={overview.evidence_files} detail={Object.entries(overview.document_types).map(([key, count]) => `${count} ${label(key)}`).join(" · ")} />
        <Metric title="Events" value={overview.events} detail={`${overview.dated_events} dated · ${overview.undated_events} undated`} />
        <Metric title="Entities" value={overview.entities} />
        <Metric title="Confidence" value={`${Math.round(overview.average_event_confidence * 100)}%`} detail="Average extraction confidence" />
        <Metric title="Approval" value={workflow.approval_counts.approved ?? 0} detail={`${workflow.approval_counts.pending ?? 0} pending final decision`} />
      </div>

      <section className="card-premium p-5 sm:p-6 space-y-4" aria-labelledby="grounded-summary-heading">
        <div className="flex items-center gap-2">
          <Quote aria-hidden="true" className="w-4 h-4 text-[#0f4c81] dark:text-[#8db4d9]" />
          <h2 id="grounded-summary-heading" className="text-sm font-semibold">Grounded case summary</h2>
        </div>
        {insights.grounded_summary.length === 0 ? (
          <p className="text-sm text-[#97928a]">Process evidence to generate extractive source passages.</p>
        ) : (
          <ol className="space-y-3">
            {insights.grounded_summary.map((item, index) => (
              <li key={`${item.evidence_id}-${item.start_offset}`} className="rounded-xl bg-[#f6f5f1] dark:bg-[#232220] border border-[#e3e0d8] dark:border-[#3a3936] p-4">
                <blockquote className="text-sm leading-relaxed">“{item.quote}”</blockquote>
                <p className="mt-2 text-[11px] font-mono text-[#6d6961] dark:text-[#a5a198]">
                  {index + 1}. {item.original_name} · offsets {item.start_offset}–{item.end_offset}
                </p>
              </li>
            ))}
          </ol>
        )}
      </section>

      <div className="grid lg:grid-cols-2 gap-5">
        <section className="card-premium p-5 sm:p-6 space-y-4">
          <div className="flex items-center gap-2">
            <Tags aria-hidden="true" className="w-4 h-4 text-[#0f4c81] dark:text-[#8db4d9]" />
            <h2 className="text-sm font-semibold">Key topics</h2>
          </div>
          <div className="flex flex-wrap gap-2">
            {insights.keywords.map((keyword) => (
              <span key={keyword.term} title={`Found across ${keyword.document_count} document(s)`} className="px-3 py-1.5 rounded-full border border-[#d8d4ca] dark:border-[#3a3936] text-xs font-medium">
                {keyword.term} <span className="text-[#97928a]">×{keyword.document_count}</span>
              </span>
            ))}
          </div>
        </section>

        <section className="card-premium p-5 sm:p-6 space-y-4">
          <div className="flex items-center gap-2">
            <Languages aria-hidden="true" className="w-4 h-4 text-[#0f4c81] dark:text-[#8db4d9]" />
            <h2 className="text-sm font-semibold">Languages and document types</h2>
          </div>
          <div className="grid grid-cols-2 gap-4 text-sm">
            <div>
              <p className="small-caps mb-2">Languages</p>
              {Object.entries(overview.languages).map(([key, count]) => <p key={key}>{label(key)} <b>{count}</b></p>)}
            </div>
            <div>
              <p className="small-caps mb-2">Document types</p>
              {Object.entries(overview.document_types).map(([key, count]) => <p key={key}>{label(key)} <b>{count}</b></p>)}
            </div>
          </div>
        </section>
      </div>

      <div className="grid lg:grid-cols-2 gap-5">
        <section className="card-premium p-5 sm:p-6 space-y-4">
          <div className="flex items-center gap-2">
            <AlertTriangle aria-hidden="true" className="w-4 h-4 text-amber-600" />
            <h2 className="text-sm font-semibold">Heuristic review signals</h2>
          </div>
          {insights.review_signals.length === 0 ? (
            <p className="text-sm text-[#97928a]">No configured signal phrase was detected.</p>
          ) : (
            <ul className="space-y-2">
              {insights.review_signals.map((signal) => (
                <li key={signal.signal} className="flex justify-between gap-3 text-sm">
                  <span className="capitalize">{label(signal.signal)}</span><b>{signal.count}</b>
                </li>
              ))}
            </ul>
          )}
          <p className="text-[11px] text-[#97928a]">Phrase matches are triage aids only and require source review.</p>
        </section>

        <section className="card-premium p-5 sm:p-6 space-y-4">
          <div className="flex items-center gap-2">
            <FileSearch aria-hidden="true" className="w-4 h-4 text-[#0f4c81] dark:text-[#8db4d9]" />
            <h2 className="text-sm font-semibold">Event and quality patterns</h2>
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs">
            {Object.entries(patterns.event_types).map(([key, count]) => (
              <div key={key} className="rounded-lg bg-[#f6f5f1] dark:bg-[#232220] p-3"><p className="capitalize text-[#6d6961] dark:text-[#a5a198]">{label(key)}</p><b className="text-lg">{count}</b></div>
            ))}
          </div>
          <p className="text-xs text-[#6d6961] dark:text-[#a5a198]">
            {patterns.after_hours_utc_count} events at 00:00–05:59 UTC · {patterns.potential_duplicate_pairs} potential duplicate pairs
          </p>
          {patterns.potential_conflicts.map((conflict) => <p key={conflict} className="text-xs text-amber-800 dark:text-amber-200">• {conflict}</p>)}
        </section>
      </div>

      <section className="card-premium p-5 sm:p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Users aria-hidden="true" className="w-4 h-4 text-[#0f4c81] dark:text-[#8db4d9]" />
          <h2 className="text-sm font-semibold">Case workflow ownership</h2>
        </div>
        <div className="grid sm:grid-cols-3 gap-3">
          {[
            ["Lead investigator", workflow.lead_investigators],
            ["Reviewers", workflow.reviewers],
            ["Final approvers", workflow.approvers],
          ].map(([heading, members]) => (
            <div key={heading as string} className="rounded-xl border border-[#e3e0d8] dark:border-[#2c2b28] p-4">
              <p className="small-caps mb-2">{heading as string}</p>
              {(members as CaseInsights["workflow"]["team"]).length === 0 ? <p className="text-xs text-amber-700 dark:text-amber-300">Not assigned</p> : (members as CaseInsights["workflow"]["team"]).map((member) => <p key={member.user_id} className="text-sm font-medium">{member.name}</p>)}
            </div>
          ))}
        </div>
      </section>

      <section className="card-premium p-5 sm:p-6 space-y-4">
        <div className="flex items-center gap-2"><Network aria-hidden="true" className="w-4 h-4" /><h2 className="text-sm font-semibold">Entity relationship network</h2></div>
        <div className="flex flex-wrap gap-2">
          {insights.entity_network.nodes.slice(0, 24).map((node) => (
            <span key={node.id} title={`${node.type}; aliases: ${node.aliases.join(", ") || "none"}`} className="px-3 py-1.5 rounded-full bg-[#f6f5f1] dark:bg-[#232220] border border-[#d8d4ca] dark:border-[#3a3936] text-xs">
              {node.label} <b>×{node.mention_count}</b>
            </span>
          ))}
        </div>
        {insights.entity_network.edges.slice(0, 12).map((edge) => (
          <p key={`${edge.source}-${edge.target}`} className="text-xs text-[#6d6961] dark:text-[#a5a198]">
            {edge.source} ↔ {edge.target} · {edge.event_count} shared event(s)
          </p>
        ))}
      </section>

      <p className="flex items-start gap-2 text-xs text-[#6d6961] dark:text-[#a5a198]">
        <ShieldCheck aria-hidden="true" className="w-4 h-4 shrink-0" /> {insights.disclaimer}
      </p>
    </div>
  );
}

"use client";

import React, { useState } from "react";
import { History, Clock, ChevronDown } from "lucide-react";
import { AuditLog } from "@/types";

interface AuditLogViewerProps {
  logs: AuditLog[];
  loading?: boolean;
}

export default function AuditLogViewer({ logs, loading = false }: AuditLogViewerProps) {
  const [expandedLogId, setExpandedLogId] = useState<string | null>(null);

  if (loading) {
    return (
      <div className="py-16 text-center text-sm text-gray-400 animate-pulse">
        Loading audit history...
      </div>
    );
  }

  if (logs.length === 0) {
    return (
      <div className="py-16 text-center rounded-3xl bg-[#ffffff] dark:bg-[#1b1a19] border border-dashed border-gray-300 dark:border-gray-800">
        <History className="w-10 h-10 mx-auto text-gray-300 dark:text-gray-600 mb-2" />
        <h4 className="text-sm font-semibold text-gray-800 dark:text-gray-200">No Audit Events Recorded</h4>
        <p className="text-xs text-gray-400 mt-1">
          Actions such as uploads, reviews, edits, and exports will appear here in append-only records.
        </p>
      </div>
    );
  }

  return (
    <div className="rounded-2xl bg-[#ffffff] dark:bg-[#1b1a19] border border-[#e3e0d8] dark:border-[#2c2b28] overflow-hidden shadow-subtle">
      <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-800 flex items-center justify-between">
        <div>
          <h3 className="text-sm font-semibold text-[#1c1b1a] dark:text-[#ecebe7] flex items-center gap-2">
            <History className="w-4 h-4 text-[#0f4c81]" />
            Append-Only Audit Trail
          </h3>
          <p className="text-xs text-[#6d6961] dark:text-[#a5a198]">
            Accountability and historical modification log
          </p>
        </div>
        <span className="text-xs font-mono font-medium text-gray-400">
          {logs.length} Entries
        </span>
      </div>

      <div className="divide-y divide-gray-100 dark:divide-gray-800">
        {logs.map((log) => {
          const isExpanded = expandedLogId === log.id;
          return (
            <div key={log.id} className="p-4 hover:bg-gray-50/50 dark:hover:bg-gray-800/30 transition-colors">
              <div className="flex items-center justify-between text-xs">
                <div className="flex items-center space-x-3">
                  <span className="font-mono uppercase font-bold text-[11px] px-2.5 py-0.5 rounded-full bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-300 border border-blue-200 dark:border-blue-800">
                    {log.action}
                  </span>
                  <span className="text-gray-600 dark:text-gray-300 font-medium">
                    {log.resource_type}
                  </span>
                  <span className="text-[11px] text-gray-400">
                    by {log.actor_name || "System"}
                  </span>
                </div>

                <div className="flex items-center space-x-3 text-gray-400 text-[11px]">
                  <span className="flex items-center gap-1">
                    <Clock className="w-3.5 h-3.5" />
                    {new Date(log.created_at).toLocaleString()}
                  </span>
                  {(log.before_json || log.after_json) && (
                    <button
                      onClick={() => setExpandedLogId(isExpanded ? null : log.id)}
                      className="p-1 rounded text-gray-500 hover:text-gray-800 dark:hover:text-gray-200"
                    >
                      <ChevronDown
                        className={`w-4 h-4 transition-transform ${isExpanded ? "rotate-180" : ""}`}
                      />
                    </button>
                  )}
                </div>
              </div>

              {/* Expanded JSON Diffs */}
              {isExpanded && (
                <div className="mt-3 p-3 rounded-xl bg-[#f6f5f1] dark:bg-[#232220] border border-[#d8d4ca] dark:border-[#3a3936] grid grid-cols-1 md:grid-cols-2 gap-3 text-xs font-mono">
                  {log.before_json && (
                    <div>
                      <span className="text-[10px] font-sans uppercase font-bold text-gray-400 block mb-1">
                        State Before:
                      </span>
                      <pre className="p-2 rounded bg-[#ffffff] dark:bg-[#1b1a19] border border-[#e3e0d8] dark:border-[#2c2b28] text-[11px] overflow-x-auto text-gray-700 dark:text-gray-300">
                        {JSON.stringify(log.before_json, null, 2)}
                      </pre>
                    </div>
                  )}
                  {log.after_json && (
                    <div>
                      <span className="text-[10px] font-sans uppercase font-bold text-gray-400 block mb-1">
                        State After:
                      </span>
                      <pre className="p-2 rounded bg-[#ffffff] dark:bg-[#1b1a19] border border-[#e3e0d8] dark:border-[#2c2b28] text-[11px] overflow-x-auto text-gray-700 dark:text-gray-300">
                        {JSON.stringify(log.after_json, null, 2)}
                      </pre>
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

"use client";

import React, { useEffect, useState } from "react";
import {
  FolderLock,
  FileText,
  Clock,
  Users,
  Layers,
  Download,
  Hash,
  Loader2,
} from "lucide-react";
import { api } from "@/lib/api";

function StatCard({
  label,
  value,
  sub,
  icon: Icon,
}: {
  label: string;
  value: string | number;
  sub?: string;
  icon: React.ElementType;
}) {
  return (
    <div className="card-premium p-5 space-y-2">
      <div className="flex items-center justify-between">
        <p className="small-caps">{label}</p>
        <Icon className="w-4 h-4 text-[#97928a]" />
      </div>
      <p className="text-[26px] font-semibold tracking-tight text-[#1c1b1a] dark:text-[#ecebe7] tabular-nums">
        {value}
      </p>
      {sub && <p className="text-[12px] text-[#6d6961] dark:text-[#a5a198]">{sub}</p>}
    </div>
  );
}

export default function AdminOverview() {
  const [stats, setStats] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getAdminStats()
      .then(setStats)
      .catch((e) => setError(e.message || "Failed to load statistics."));
  }, []);

  if (error) {
    return (
      <div className="card-premium p-6 text-[13px] text-[#8c3434] dark:text-[#e3a6a6]">{error}</div>
    );
  }

  if (!stats) {
    return (
      <div className="card-premium p-16 flex items-center justify-center gap-2 text-[13px] text-[#97928a]">
        <Loader2 className="w-4 h-4 animate-spin" />
        Loading platform statistics…
      </div>
    );
  }

  const roleSummary = Object.entries(stats.users.by_role)
    .map(([role, n]) => `${n} ${role}`)
    .join(" · ");

  return (
    <div className="space-y-5">
      {/* Stat cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
        <StatCard
          label="Cases"
          value={stats.cases.total}
          sub={`${stats.cases.open} open · ${stats.cases.closed} closed`}
          icon={FolderLock}
        />
        <StatCard
          label="Evidence"
          value={stats.evidence.total}
          sub={`${stats.evidence.completed} processed · ${stats.evidence.storage_mb} MB`}
          icon={FileText}
        />
        <StatCard
          label="Events"
          value={stats.events.total}
          sub={`${stats.events.pending} pending review · ${stats.events.approval?.pending ?? 0} pending approval`}
          icon={Clock}
        />
        <StatCard
          label="Entities"
          value={stats.entities}
          sub="people · orgs · identifiers"
          icon={Hash}
        />
        <StatCard
          label="Users"
          value={stats.users.total}
          sub={roleSummary}
          icon={Users}
        />
        <StatCard
          label="Reports"
          value={stats.reports.total}
          sub={Object.entries(stats.reports.by_format)
            .map(([f, n]) => `${n} ${f.toUpperCase()}`)
            .join(" · ") || "none yet"}
          icon={Download}
        />
      </div>

      <div className="grid lg:grid-cols-2 gap-5">
        {/* Review pipeline */}
        <div className="card-premium p-6 space-y-4">
          <div className="flex items-center gap-2">
            <Layers className="w-4 h-4 text-[#0f4c81] dark:text-[#8db4d9]" />
            <h3 className="text-[15px] font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">
              Review pipeline
            </h3>
          </div>
          {[
            { key: "pending", label: "Pending", tone: "bg-amber-500" },
            { key: "accepted", label: "Accepted", tone: "bg-emerald-600" },
            { key: "corrected", label: "Corrected", tone: "bg-[#0f4c81]" },
            { key: "rejected", label: "Rejected", tone: "bg-red-500" },
          ].map((row) => {
            const value = stats.events[row.key] ?? 0;
            const pct = stats.events.total
              ? Math.round((value / stats.events.total) * 100)
              : 0;
            return (
              <div key={row.key} className="space-y-1.5">
                <div className="flex justify-between text-[12.5px]">
                  <span className="text-[#6d6961] dark:text-[#a5a198] font-medium">
                    {row.label}
                  </span>
                  <span className="font-mono text-[#1c1b1a] dark:text-[#ecebe7] tabular-nums">
                    {value} · {pct}%
                  </span>
                </div>
                <div className="h-1.5 rounded-full bg-[#efede6] dark:bg-[#232220] overflow-hidden">
                  <div
                    className={`h-full rounded-full ${row.tone} transition-all duration-500`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>

        {/* Recent activity */}
        <div className="card-premium p-6 space-y-4">
          <h3 className="text-[15px] font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">
            Recent activity
          </h3>
          {stats.recent_activity.length === 0 ? (
            <p className="text-[13px] text-[#97928a]">No recorded activity yet.</p>
          ) : (
            <div className="divide-y divide-[#e9e6de] dark:divide-[#262523]">
              {stats.recent_activity.map((a: any, i: number) => (
                <div key={i} className="py-2.5 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-[13px] font-medium text-[#1c1b1a] dark:text-[#ecebe7] truncate">
                      {a.action.replace(/_/g, " ")}
                    </p>
                    <p className="text-[11.5px] text-[#97928a] truncate">
                      {a.actor} · {a.resource_type}
                    </p>
                  </div>
                  <span className="text-[11px] font-mono text-[#97928a] shrink-0">
                    {new Date(a.created_at).toLocaleString([], {
                      month: "short",
                      day: "numeric",
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

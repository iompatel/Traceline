"use client";

import React, { useEffect, useState } from "react";
import { User, Building2, MapPin, Hash, Users, Loader2, Search } from "lucide-react";
import { api } from "@/lib/api";

interface EntitiesTabProps {
  caseId: string;
}

const TYPE_META: Record<string, { icon: React.ElementType; tone: string }> = {
  PERSON: {
    icon: User,
    tone: "bg-blue-500/10 text-[#0f4c81] dark:text-[#8db4d9] border-[#0f4c81]/20",
  },
  ORGANIZATION: {
    icon: Building2,
    tone: "bg-purple-500/10 text-purple-600 dark:text-purple-400 border-purple-500/20",
  },
  LOCATION: {
    icon: MapPin,
    tone: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20",
  },
  IDENTIFIER: {
    icon: Hash,
    tone: "bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20",
  },
};

export default function EntitiesTab({ caseId }: EntitiesTabProps) {
  const [entities, setEntities] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState("");

  useEffect(() => {
    let cancelled = false;
    api
      .getCaseEntities(caseId)
      .then((res) => !cancelled && setEntities(res))
      .catch(() => !cancelled && setEntities([]))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [caseId]);

  const q = filter.trim().toLowerCase();
  const visible = q
    ? entities.filter((e) => e.canonical_label.toLowerCase().includes(q))
    : entities;

  const grouped = visible.reduce<Record<string, any[]>>((acc, e) => {
    (acc[e.entity_type] ||= []).push(e);
    return acc;
  }, {});

  return (
    <div className="card-premium p-6 space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-[#1c1b1a] dark:text-[#ecebe7] flex items-center gap-2">
            <Users className="w-4 h-4 text-[#0f4c81] dark:text-[#8db4d9]" />
            Discovered Entities ({entities.length})
          </h3>
          <p className="text-xs text-[#6d6961] dark:text-[#a5a198]">
            People, organizations, locations and forensic identifiers extracted across case evidence
          </p>
        </div>
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-gray-400" />
          <input
            type="text"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder="Filter entities…"
            className="pl-9 pr-4 py-2 text-xs rounded-xl bg-[#f6f5f1] dark:bg-[#232220]/70 border border-[#d8d4ca] dark:border-[#3a3936] text-[#1c1b1a] dark:text-[#ecebe7] w-full sm:w-56"
          />
        </div>
      </div>

      {loading ? (
        <div className="py-14 flex items-center justify-center gap-2 text-xs text-gray-400">
          <Loader2 className="w-4 h-4 animate-spin" />
          Loading entities…
        </div>
      ) : visible.length === 0 ? (
        <div className="py-14 text-center text-xs text-gray-400">
          {entities.length === 0
            ? "No entities discovered yet — process evidence files to extract participants and identifiers."
            : "No entities match this filter."}
        </div>
      ) : (
        <div className="space-y-5">
          {Object.entries(grouped).map(([type, items]) => {
            const meta = TYPE_META[type] ?? {
              icon: Hash,
              tone: "bg-gray-500/10 text-gray-600 dark:text-gray-400 border-gray-500/20",
            };
            const Icon = meta.icon;
            return (
              <div key={type} className="space-y-2.5">
                <div className="flex items-center gap-2">
                  <span className={`p-1.5 rounded-lg border ${meta.tone}`}>
                    <Icon className="w-3.5 h-3.5" />
                  </span>
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-[#6d6961] dark:text-[#a5a198]">
                    {type} ({items.length})
                  </span>
                </div>
                <div className="flex flex-wrap gap-2">
                  {items.map((e) => (
                    <div
                      key={e.id}
                      title={e.metadata?.source ? `via ${e.metadata.source}` : undefined}
                      className="px-3 py-1.5 rounded-full bg-[#f6f5f1] dark:bg-[#232220]/60 border border-[#d8d4ca] dark:border-[#3a3936] text-xs text-gray-800 dark:text-gray-200 font-medium hover:border-[#0f4c81]/40 dark:hover:border-[#8db4d9]/40 transition-colors"
                    >
                      {e.canonical_label}
                    </div>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

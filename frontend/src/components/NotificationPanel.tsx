"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Bell, Check, CheckCheck, Loader2 } from "lucide-react";
import { api } from "@/lib/api";

const TYPE_DOT: Record<string, string> = {
  success: "bg-emerald-600",
  error: "bg-red-500",
  warning: "bg-amber-500",
  info: "bg-[#0f4c81] dark:bg-[#8db4d9]",
};

function timeAgo(iso: string): string {
  const s = Math.max(1, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
  if (s < 60) return `${s}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return `${Math.floor(s / 86400)}d ago`;
}

/**
 * Notification bell with unread badge and dropdown panel.
 * Polls every 20 seconds so real-time pipeline completions, review
 * actions and report exports surface without a page refresh.
 */
export default function NotificationPanel({ caseId }: { caseId?: string }) {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<any[]>([]);
  const [unread, setUnread] = useState(0);
  const [loading, setLoading] = useState(false);
  const [caseOnly, setCaseOnly] = useState(Boolean(caseId));
  const ref = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => {
    try {
      const res = await api.getNotifications(caseOnly ? caseId : undefined);
      setItems(res.notifications);
      setUnread(res.unread_count);
    } catch {
      /* transient poll failure — retried on next tick */
    }
  }, [caseId, caseOnly]);

  useEffect(() => {
    load();
    const interval = setInterval(load, 10000);
    const onFocus = () => void load();
    window.addEventListener("focus", onFocus);
    return () => {
      clearInterval(interval);
      window.removeEventListener("focus", onFocus);
    };
  }, [load]);

  // Close on outside click
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  const markOne = async (id: string) => {
    await api.markNotificationRead(id);
    setItems((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
    setUnread((u) => Math.max(0, u - 1));
  };

  const markAll = async () => {
    await api.markAllNotificationsRead(caseOnly ? caseId : undefined);
    setItems((prev) => prev.map((n) => ({ ...n, is_read: true })));
    setUnread(0);
  };

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => {
          setOpen((o) => !o);
          if (!open) {
            setLoading(true);
            void load().finally(() => setLoading(false));
          }
        }}
        aria-label={`Notifications${unread ? ` (${unread} unread)` : ""}`}
        className="icon-button btn-press relative text-[#6d6961] dark:text-[#a5a198] hover:bg-[#f6f5f1] dark:hover:bg-[#232220] hover:text-[#1c1b1a] dark:hover:text-[#ecebe7] transition-colors"
      >
        <Bell className="w-4 h-4" />
        {unread > 0 && (
          <span className="absolute -top-0.5 -right-0.5 min-w-[16px] h-4 px-1 rounded-full bg-[#0f4c81] dark:bg-[#8db4d9] text-white dark:text-[#111110] text-[9.5px] font-bold flex items-center justify-center">
            {unread > 9 ? "9+" : unread}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-[340px] max-w-[calc(100vw-2rem)] glass-strong overflow-hidden z-50 fade-rise">
          {/* Header */}
          <div className="flex items-center justify-between px-4 py-3 hairline-b">
            <p className="text-[13px] font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">
              Notifications
              {unread > 0 && (
                <span className="ml-2 text-[11px] font-normal text-[#6d6961] dark:text-[#a5a198]">
                  {unread} new
                </span>
              )}
            </p>
            {unread > 0 && (
              <button
                onClick={markAll}
                className="btn-press flex items-center gap-1 text-[11.5px] font-medium text-[#0f4c81] dark:text-[#8db4d9] hover:underline"
              >
                <CheckCheck className="w-3.5 h-3.5" />
                Mark all read
              </button>
            )}
          </div>

          {caseId && (
            <div className="px-4 py-2 hairline-b flex gap-4 text-[11.5px]">
              <button
                type="button"
                aria-pressed={!caseOnly}
                onClick={() => setCaseOnly(false)}
                className={!caseOnly ? "font-semibold text-[#0f4c81] dark:text-[#8db4d9]" : "text-[#97928a]"}
              >
                All updates
              </button>
              <button
                type="button"
                aria-pressed={caseOnly}
                onClick={() => setCaseOnly(true)}
                className={caseOnly ? "font-semibold text-[#0f4c81] dark:text-[#8db4d9]" : "text-[#97928a]"}
              >
                This case
              </button>
            </div>
          )}

          {/* List */}
          <div className="max-h-[380px] overflow-y-auto">
            {loading ? (
              <div className="py-10 flex justify-center">
                <Loader2 className="w-4 h-4 animate-spin text-[#97928a]" />
              </div>
            ) : items.length === 0 ? (
              <div className="py-10 text-center text-[13px] text-[#97928a]">
                No notifications yet.
              </div>
            ) : (
              items.map((n) => (
                <div
                  key={n.id}
                  className={`px-4 py-3 hairline-b last:border-b-0 flex gap-3 hover:bg-[#f6f5f1]/70 dark:hover:bg-[#232220]/50 transition-colors ${
                    n.is_read ? "opacity-60" : ""
                  }`}
                >
                  <span
                    className={`mt-1.5 w-2 h-2 rounded-full shrink-0 ${
                      TYPE_DOT[n.type] ?? TYPE_DOT.info
                    }`}
                  />
                  <div className="min-w-0 flex-1">
                    <p className="text-[13px] font-medium text-[#1c1b1a] dark:text-[#ecebe7] leading-snug">
                      {n.title}
                    </p>
                    <p className="text-[12px] text-[#6d6961] dark:text-[#a5a198] leading-snug mt-0.5 break-words">
                      {n.message}
                    </p>
                    <p className="text-[10.5px] font-mono text-[#97928a] mt-1">
                      {timeAgo(n.created_at)}
                    </p>
                  </div>
                  <div className="flex flex-col items-end gap-1 shrink-0">
                    {!n.is_read && (
                      <button
                        onClick={() => markOne(n.id)}
                        title="Mark as read"
                        className="btn-press p-1 rounded-md text-[#97928a] hover:text-[#0f4c81] dark:hover:text-[#8db4d9] hover:bg-[#efede6] dark:hover:bg-[#2c2b28]"
                      >
                        <Check className="w-3.5 h-3.5" />
                      </button>
                    )}
                    {n.case_id && (
                      <Link
                        href={`/cases/${n.case_id}`}
                        onClick={() => setOpen(false)}
                        className="text-[11px] font-medium text-[#0f4c81] dark:text-[#8db4d9] hover:underline"
                      >
                        Open
                      </Link>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}

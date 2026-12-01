"use client";

import React, { useEffect, useId, useRef, useState } from "react";
import { X, Loader2, Send } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { TimelineEvent } from "@/types";
import { useModalA11y } from "@/lib/useModalA11y";

interface EventCommentsModalProps {
  event: TimelineEvent;
  onClose: () => void;
}

export default function EventCommentsModal({ event, onClose }: EventCommentsModalProps) {
  const { hasRole } = useAuth();
  const canComment =
    hasRole("admin") || hasRole("investigator") || hasRole("reviewer");
  const [comments, setComments] = useState<Array<{ id: string; author: string; body: string; created_at: string }>>([]);
  const [loading, setLoading] = useState(true);
  const [body, setBody] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const titleId = useId();
  const dialogRef = useModalA11y<HTMLDivElement>(onClose);

  useEffect(() => {
    api.getEventComments(event.id)
      .then(setComments)
      .catch(() => setError("Could not load the discussion."))
      .finally(() => setLoading(false));
  }, [event.id]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: "nearest" });
  }, [comments.length]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!body.trim()) return;
    setSending(true);
    setError(null);
    try {
      const created = await api.addEventComment(event.id, body.trim());
      setComments((prev) => [...prev, created]);
      setBody("");
    } catch (err: any) {
      setError(err.message || "Could not post the comment.");
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm fade-rise">
      <div ref={dialogRef} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1} className="relative w-full max-w-lg glass-strong overflow-hidden flex flex-col fade-rise max-h-[85vh]">
        {/* Header */}
        <div className="px-5 py-4 hairline-b flex items-start justify-between gap-4">
          <div className="min-w-0">
            <p id={titleId} className="small-caps mb-1">Event discussion</p>
            <p className="text-[13.5px] font-medium text-[#1c1b1a] dark:text-[#ecebe7] leading-snug line-clamp-2">
              {event.description}
            </p>
          </div>
          <button
            onClick={onClose}
            aria-label="Close event discussion"
            className="btn-press p-1.5 rounded-lg text-[#97928a] hover:text-[#1c1b1a] dark:hover:text-[#ecebe7] hover:bg-[#efede6] dark:hover:bg-[#2c2b28] transition-colors shrink-0"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Thread */}
        <div className="flex-1 overflow-y-auto px-5 py-4 space-y-3 min-h-[180px]">
          {loading ? (
            <div className="py-8 flex justify-center">
              <Loader2 className="w-4 h-4 animate-spin text-[#97928a]" />
            </div>
          ) : comments.length === 0 ? (
            <p className="text-[13px] text-[#97928a] py-6 text-center">
              No notes yet. Analysts can discuss findings on this event here.
            </p>
          ) : (
            comments.map((c) => (
              <div key={c.id} className="flex gap-3">
                <div className="w-7 h-7 rounded-md bg-[#efede6] dark:bg-[#2c2b28] text-[#6d6961] dark:text-[#a5a198] text-[10px] font-bold flex items-center justify-center shrink-0">
                  {c.author.split(" ").map((n) => n[0]).slice(0, 2).join("").toUpperCase()}
                </div>
                <div className="min-w-0">
                  <p className="text-[12px] text-[#97928a]">
                    <span className="font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">{c.author}</span>
                    {" · "}
                    {new Date(c.created_at).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}
                  </p>
                  <p className="text-[13.5px] text-[#1c1b1a] dark:text-[#ecebe7] leading-relaxed mt-0.5 break-words">
                    {c.body}
                  </p>
                </div>
              </div>
            ))
          )}
          <div ref={bottomRef} />
        </div>

        {/* Composer — viewers read the thread only */}
        {canComment ? (
          <form onSubmit={submit} className="px-5 py-4 hairline-t space-y-2">
            {error && <p className="text-[12px] text-[#8c3434] dark:text-[#e3a6a6]">{error}</p>}
            <div className="flex gap-2">
              <input
                aria-label="Add an investigative note"
                value={body}
                onChange={(e) => setBody(e.target.value)}
                placeholder="Add an investigative note…"
                maxLength={2000}
                className="flex-1 px-3.5 py-2 text-[13.5px] rounded-lg bg-white dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936] text-[#1c1b1a] dark:text-[#ecebe7]"
              />
              <button
                type="submit"
                disabled={sending || !body.trim()}
                className="btn-press px-3.5 py-2 rounded-lg bg-[#0f4c81] dark:bg-[#8db4d9] text-white dark:text-[#111110] disabled:opacity-40 flex items-center gap-1.5"
              >
                {sending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
              </button>
            </div>
          </form>
        ) : (
          <p className="px-5 py-4 hairline-t text-[12px] text-[#97928a]">
            Read-only access — viewers can read notes but cannot post them.
          </p>
        )}
      </div>
    </div>
  );
}

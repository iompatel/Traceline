"use client";

import React, { useId, useState } from "react";
import { X, Send, Loader2, CheckCircle2, AlertCircle, Megaphone } from "lucide-react";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { Case } from "@/types";
import { useModalA11y } from "@/lib/useModalA11y";

interface SendNotificationModalProps {
  cases: Case[];
  onClose: () => void;
}

const TYPES = [
  { id: "info", tone: "bg-[#0f4c81]" },
  { id: "success", tone: "bg-emerald-600" },
  { id: "warning", tone: "bg-amber-500" },
  { id: "error", tone: "bg-red-500" },
];

export default function SendNotificationModal({ cases, onClose }: SendNotificationModalProps) {
  const { t } = useI18n();
  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");
  const [type, setType] = useState("info");
  const [audience, setAudience] = useState<"all" | "case">("all");
  const [caseId, setCaseId] = useState("");
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const titleId = useId();
  const dialogRef = useModalA11y<HTMLDivElement>(onClose);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (audience === "case" && !caseId) {
      setError(t("selectCase"));
      return;
    }
    setSending(true);
    try {
      const res = await api.sendNotification({
        title: title.trim(),
        message: message.trim(),
        type,
        case_id: audience === "case" ? caseId : null,
      });
      setSent(res.sent);
    } catch (err: any) {
      setError(err.message || "Failed to send.");
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm fade-rise">
      <div ref={dialogRef} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1} className="relative w-full max-w-md glass-strong overflow-hidden flex flex-col fade-rise">
        <div className="flex items-center justify-between px-5 py-4 hairline-b">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-lg bg-[#0f4c81]/10 text-[#0f4c81] dark:bg-[#8db4d9]/15 dark:text-[#8db4d9]">
              <Megaphone className="w-4 h-4" />
            </div>
            <h3 id={titleId} className="text-[15px] font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">
              {t("sendNotification")}
            </h3>
          </div>
          <button
            onClick={onClose}
            aria-label="Close notification dialog"
            className="btn-press p-1.5 rounded-lg text-[#97928a] hover:text-[#1c1b1a] dark:hover:text-[#ecebe7] hover:bg-[#efede6] dark:hover:bg-[#2c2b28] transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {sent !== null ? (
          <div className="p-8 flex flex-col items-center text-center space-y-3 fade-rise">
            <CheckCircle2 className="w-11 h-11 text-emerald-600" />
            <p className="text-[14.5px] font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">
              {t("notifSent")}
            </p>
            <p className="text-[13px] text-[#6d6961] dark:text-[#a5a198]">
              {sent} recipient{sent === 1 ? "" : "s"}
            </p>
            <button
              onClick={onClose}
              className="btn-press mt-2 px-5 py-2 text-[13px] font-semibold rounded-lg bg-[#0f4c81] dark:bg-[#8db4d9] text-white dark:text-[#111110]"
            >
              {t("close")}
            </button>
          </div>
        ) : (
          <form onSubmit={submit} className="p-5 space-y-4">
            {error && (
              <div className="flex items-start gap-2 text-[12.5px] text-[#8c3434] dark:text-[#e3a6a6]">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" /> {error}
              </div>
            )}

            <label className="block space-y-1.5">
              <span className="text-[13px] font-medium text-[#1c1b1a] dark:text-[#ecebe7]">{t("notifTitle")}</span>
              <input
                required
                maxLength={200}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full px-3.5 py-2 text-[14px] rounded-lg bg-white dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936] text-[#1c1b1a] dark:text-[#ecebe7]"
              />
            </label>

            <label className="block space-y-1.5">
              <span className="text-[13px] font-medium text-[#1c1b1a] dark:text-[#ecebe7]">{t("notifMessage")}</span>
              <textarea
                required
                rows={3}
                maxLength={2000}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                className="w-full px-3.5 py-2 text-[14px] rounded-lg bg-white dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936] text-[#1c1b1a] dark:text-[#ecebe7]"
              />
            </label>

            <div className="flex items-center gap-2">
              {TYPES.map((ty) => (
                <button
                  key={ty.id}
                  type="button"
                  onClick={() => setType(ty.id)}
                  title={ty.id}
                  className={`btn-press flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-[12px] font-medium transition-colors ${
                    type === ty.id
                      ? "border-[#0f4c81] dark:border-[#8db4d9] bg-[#0f4c81]/[0.05] dark:bg-[#8db4d9]/10"
                      : "border-[#d8d4ca] dark:border-[#3a3936]"
                  }`}
                >
                  <span className={`w-2 h-2 rounded-full ${ty.tone}`} />
                  {ty.id}
                </button>
              ))}
            </div>

            <div className="space-y-1.5">
              <span className="text-[13px] font-medium text-[#1c1b1a] dark:text-[#ecebe7]">{t("audience")}</span>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => setAudience("all")}
                  className={`btn-press py-2 rounded-lg border text-[13px] font-medium transition-colors ${
                    audience === "all"
                      ? "border-[#0f4c81] dark:border-[#8db4d9] bg-[#0f4c81]/[0.05] dark:bg-[#8db4d9]/10 text-[#1c1b1a] dark:text-[#ecebe7]"
                      : "border-[#d8d4ca] dark:border-[#3a3936] text-[#6d6961] dark:text-[#a5a198]"
                  }`}
                >
                  {t("allUsers")}
                </button>
                <button
                  type="button"
                  onClick={() => setAudience("case")}
                  className={`btn-press py-2 rounded-lg border text-[13px] font-medium transition-colors ${
                    audience === "case"
                      ? "border-[#0f4c81] dark:border-[#8db4d9] bg-[#0f4c81]/[0.05] dark:bg-[#8db4d9]/10 text-[#1c1b1a] dark:text-[#ecebe7]"
                      : "border-[#d8d4ca] dark:border-[#3a3936] text-[#6d6961] dark:text-[#a5a198]"
                  }`}
                >
                  {t("caseMembers")}
                </button>
              </div>
              {audience === "case" && (
                <select
                  value={caseId}
                  onChange={(e) => setCaseId(e.target.value)}
                  className="w-full px-3 py-2 text-[13.5px] rounded-lg bg-white dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936] text-[#1c1b1a] dark:text-[#ecebe7] fade-rise"
                >
                  <option value="">{t("selectCase")}</option>
                  {cases.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.case_number} — {c.title.slice(0, 40)}
                    </option>
                  ))}
                </select>
              )}
            </div>

            <div className="flex justify-end gap-2 pt-1">
              <button
                type="button"
                onClick={onClose}
                className="btn-press px-4 py-2 text-[13px] font-medium rounded-lg border border-[#d8d4ca] dark:border-[#3a3936] text-[#6d6961] dark:text-[#a5a198]"
              >
                {t("cancel")}
              </button>
              <button
                type="submit"
                disabled={sending}
                className="btn-press px-4 py-2 text-[13px] font-semibold rounded-lg bg-[#0f4c81] dark:bg-[#8db4d9] text-white dark:text-[#111110] disabled:opacity-50 flex items-center gap-1.5"
              >
                {sending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
                {sending ? t("sending") : t("send")}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}

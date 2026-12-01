"use client";

import React, { useEffect, useRef } from "react";
import { CheckCircle2, X, XCircle } from "lucide-react";

export interface Notice {
  tone: "success" | "error";
  message: string;
}

export default function NoticeToast({ notice, onClose }: { notice: Notice; onClose: () => void }) {
  const closeRef = useRef(onClose);
  closeRef.current = onClose;
  useEffect(() => {
    const timeout = window.setTimeout(() => closeRef.current(), 6000);
    return () => window.clearTimeout(timeout);
  }, [notice]);

  const success = notice.tone === "success";
  return (
    <div
      role={success ? "status" : "alert"}
      aria-live={success ? "polite" : "assertive"}
      className={`fixed z-[80] bottom-5 left-1/2 -translate-x-1/2 w-[min(92vw,520px)] p-4 rounded-xl border shadow-float flex items-start gap-3 fade-rise ${
        success
          ? "bg-emerald-50 dark:bg-emerald-950 border-emerald-200 dark:border-emerald-800 text-emerald-900 dark:text-emerald-100"
          : "bg-red-50 dark:bg-red-950 border-red-200 dark:border-red-800 text-red-900 dark:text-red-100"
      }`}
    >
      {success ? <CheckCircle2 aria-hidden="true" className="w-5 h-5 shrink-0" /> : <XCircle aria-hidden="true" className="w-5 h-5 shrink-0" />}
      <p className="flex-1 text-sm whitespace-pre-line">{notice.message}</p>
      <button type="button" onClick={onClose} aria-label="Dismiss message" className="icon-button -m-2">
        <X aria-hidden="true" className="w-4 h-4" />
      </button>
    </div>
  );
}

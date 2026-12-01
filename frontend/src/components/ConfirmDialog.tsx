"use client";

import React from "react";
import { AlertTriangle, Loader2 } from "lucide-react";
import { useModalA11y } from "@/lib/useModalA11y";

export interface ConfirmDialogProps {
  title: string;
  description: string;
  confirmLabel?: string;
  busy?: boolean;
  onConfirm: () => void | Promise<void>;
  onCancel: () => void;
}

export default function ConfirmDialog({
  title,
  description,
  confirmLabel = "Confirm",
  busy = false,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const dialogRef = useModalA11y<HTMLDivElement>(onCancel);
  const titleId = "confirm-dialog-title";
  const descriptionId = "confirm-dialog-description";

  return (
    <div className="fixed inset-0 z-[70] flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm">
      <div
        ref={dialogRef}
        role="alertdialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descriptionId}
        tabIndex={-1}
        className="w-full max-w-md glass-strong p-6 space-y-5 fade-rise"
      >
        <div className="flex items-start gap-3">
          <div className="p-2 rounded-lg bg-red-50 dark:bg-red-950/40 text-red-700 dark:text-red-300">
            <AlertTriangle aria-hidden="true" className="w-5 h-5" />
          </div>
          <div>
            <h2 id={titleId} className="text-base font-semibold">{title}</h2>
            <p id={descriptionId} className="mt-1.5 text-sm leading-relaxed text-[#6d6961] dark:text-[#a5a198]">
              {description}
            </p>
          </div>
        </div>
        <div className="flex justify-end gap-2">
          <button
            data-autofocus
            type="button"
            onClick={onCancel}
            disabled={busy}
            className="btn-press min-h-11 px-4 rounded-lg border border-[#d8d4ca] dark:border-[#3a3936] text-sm font-medium"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={() => void Promise.resolve(onConfirm()).catch(() => undefined)}
            disabled={busy}
            className="btn-press min-h-11 px-4 rounded-lg bg-red-700 hover:bg-red-800 text-white text-sm font-semibold disabled:opacity-50 inline-flex items-center gap-2"
          >
            {busy && <Loader2 aria-hidden="true" className="w-4 h-4 animate-spin" />}
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

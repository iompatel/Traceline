"use client";

import React, { useId, useState } from "react";
import { Loader2, X } from "lucide-react";
import { api } from "@/lib/api";
import { useModalA11y } from "@/lib/useModalA11y";
import { Case } from "@/types";

export default function EditCaseModal({
  caseData,
  onClose,
  onSaved,
}: {
  caseData: Case;
  onClose: () => void;
  onSaved: () => void | Promise<void>;
}) {
  const [title, setTitle] = useState(caseData.title);
  const [description, setDescription] = useState(caseData.description ?? "");
  const [status, setStatus] = useState<Case["status"]>(caseData.status);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const titleId = useId();
  const dialogRef = useModalA11y<HTMLDivElement>(onClose);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await api.updateCase(caseData.id, {
        title: title.trim(),
        description: description.trim(),
        status,
      });
      await onSaved();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update the case.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm">
      <div ref={dialogRef} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1} className="w-full max-w-lg glass-strong overflow-hidden fade-rise">
        <div className="px-6 py-4 hairline-b flex items-center justify-between">
          <h2 id={titleId} className="text-base font-semibold">Edit case</h2>
          <button type="button" onClick={onClose} aria-label="Close edit case dialog" className="icon-button -m-2 text-[#97928a]">
            <X aria-hidden="true" className="w-4 h-4" />
          </button>
        </div>
        <form onSubmit={submit} className="p-6 space-y-4">
          {error && <p role="alert" className="text-sm text-red-700 dark:text-red-300">{error}</p>}
          <label className="block space-y-1.5">
            <span className="text-sm font-medium">Title</span>
            <input required maxLength={300} value={title} onChange={(event) => setTitle(event.target.value)} className="w-full px-3.5 py-2.5 rounded-lg bg-white dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936]" />
          </label>
          <label className="block space-y-1.5">
            <span className="text-sm font-medium">Description</span>
            <textarea maxLength={5000} rows={4} value={description} onChange={(event) => setDescription(event.target.value)} className="w-full px-3.5 py-2.5 rounded-lg bg-white dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936]" />
          </label>
          <label className="block space-y-1.5">
            <span className="text-sm font-medium">Status</span>
            <select value={status} onChange={(event) => setStatus(event.target.value as Case["status"])} className="w-full px-3.5 py-2.5 rounded-lg bg-white dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936] capitalize">
              <option value="open">Open</option>
              <option value="closed">Closed</option>
              <option value="archived">Archived</option>
            </select>
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={onClose} className="min-h-11 px-4 rounded-lg border border-[#d8d4ca] dark:border-[#3a3936] text-sm font-medium">Cancel</button>
            <button type="submit" disabled={saving || !title.trim()} className="min-h-11 px-5 rounded-lg bg-[#0f4c81] dark:bg-[#8db4d9] text-white dark:text-[#111110] text-sm font-semibold disabled:opacity-50 inline-flex items-center gap-2">
              {saving && <Loader2 aria-hidden="true" className="w-4 h-4 animate-spin" />}
              Save changes
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

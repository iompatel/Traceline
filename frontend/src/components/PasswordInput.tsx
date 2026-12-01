"use client";

import React, { useState } from "react";
import { Eye, EyeOff, Lock } from "lucide-react";

interface PasswordInputProps
  extends Omit<React.InputHTMLAttributes<HTMLInputElement>, "type"> {
  /** Used for the accessible label of the toggle, e.g. "new password". */
  fieldName?: string;
}

/**
 * Password field with an Apple-style show/hide visibility toggle.
 * Shared by every password entry point in the app: sign-in, registration,
 * and the change-password modal.
 */
export default function PasswordInput({
  fieldName = "password",
  className = "",
  ...props
}: PasswordInputProps) {
  const [visible, setVisible] = useState(false);

  return (
    <div className="relative">
      <Lock className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
      <input
        {...props}
        type={visible ? "text" : "password"}
        className={`w-full pl-10 pr-11 py-2.5 text-[14px] rounded-lg bg-white dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936] text-[#1c1b1a] dark:text-[#ecebe7] placeholder:text-[#b5b0a6] ${className}`}
      />
      <button
        type="button"
        onClick={() => setVisible((v) => !v)}
        aria-label={visible ? `Hide ${fieldName}` : `Show ${fieldName}`}
        aria-pressed={visible}
        title={visible ? `Hide ${fieldName}` : `Show ${fieldName}`}
        className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1.5 rounded-lg text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-700/60 transition-colors"
      >
        {visible ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
      </button>
    </div>
  );
}

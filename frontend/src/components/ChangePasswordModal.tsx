"use client";

import React, { useId, useState } from "react";
import { useRouter } from "next/navigation";
import {
  KeyRound,
  X,
  AlertCircle,
  CheckCircle2,
  Loader2,
  ShieldAlert,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";
import PasswordInput from "./PasswordInput";
import { useModalA11y } from "@/lib/useModalA11y";

interface ChangePasswordModalProps {
  onClose: () => void;
}

export default function ChangePasswordModal({ onClose }: ChangePasswordModalProps) {
  const { logout } = useAuth();
  const router = useRouter();

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [succeeded, setSucceeded] = useState(false);
  const titleId = useId();
  const dialogRef = useModalA11y<HTMLDivElement>(onClose);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (newPassword.length < 12) {
      setError("New password must be at least 12 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("New password and confirmation do not match.");
      return;
    }

    setLoading(true);
    try {
      await api.changePassword(currentPassword, newPassword);
      setSucceeded(true);
      // The server invalidated every session for this user (all devices).
      // Sign out locally, then return to the login screen.
      setTimeout(async () => {
        await logout();
        router.push("/login");
      }, 1800);
    } catch (err: any) {
      setError(err.message || "Failed to change password.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-md animate-in fade-in duration-200">
      <div ref={dialogRef} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1} className="relative w-full max-w-md glass-strong rounded-[28px] overflow-hidden flex flex-col fade-rise">

        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 hairline-b">
          <div className="flex items-center space-x-3">
            <div className="p-2 rounded-2xl bg-[#0f4c81]/10 text-[#0f4c81] dark:bg-[#8db4d9]/15 dark:text-[#8db4d9]">
              <KeyRound className="w-5 h-5" />
            </div>
            <div>
              <h3 id={titleId} className="text-[15px] font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">
                Change Password
              </h3>
              <p className="text-[11px] text-[#6d6961] dark:text-[#a5a198]">
                All sessions on every device will be signed out
              </p>
            </div>
          </div>
          {!succeeded && (
            <button
              onClick={onClose}
              aria-label="Close change password dialog"
              className="btn-press p-1.5 rounded-full text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
            >
              <X className="w-5 h-5" />
            </button>
          )}
        </div>

        {succeeded ? (
          <div className="p-8 flex flex-col items-center text-center space-y-3 fade-rise">
            <CheckCircle2 className="w-12 h-12 text-emerald-500" />
            <p className="text-[15px] font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">
              Password updated
            </p>
            <p className="text-xs text-[#6d6961] dark:text-[#a5a198] max-w-xs leading-relaxed">
              For your security, every session has been signed out. Redirecting
              you to sign in with your new password…
            </p>
            <Loader2 className="w-4 h-4 text-gray-400 animate-spin mt-1" />
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="p-6 space-y-4">
            {error && (
              <div className="p-3 rounded-2xl bg-red-50 dark:bg-red-950/40 border border-red-200/70 dark:border-red-900/60 flex items-start gap-2.5 text-xs text-red-600 dark:text-red-400">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            <div className="space-y-1.5">
              <label htmlFor="current-password" className="text-[12px] font-semibold text-gray-700 dark:text-gray-300">
                Current Password
              </label>
              <PasswordInput
                id="current-password"
                name="current-password"
                autoComplete="current-password"
                fieldName="current password"
                required
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                placeholder="Enter your current password"
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="new-password" className="text-[12px] font-semibold text-gray-700 dark:text-gray-300">
                New Password
              </label>
              <PasswordInput
                id="new-password"
                name="new-password"
                autoComplete="new-password"
                fieldName="new password"
                required
                minLength={12}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="Minimum 12 characters"
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="confirm-new-password" className="text-[12px] font-semibold text-gray-700 dark:text-gray-300">
                Confirm New Password
              </label>
              <PasswordInput
                id="confirm-new-password"
                name="confirm-new-password"
                autoComplete="new-password"
                fieldName="password confirmation"
                required
                minLength={12}
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter the new password"
              />
            </div>

            <div className="flex items-start gap-2 text-[10.5px] text-gray-400 dark:text-gray-500 pt-1">
              <ShieldAlert className="w-3.5 h-3.5 shrink-0 mt-0.5" />
              <span>
                Changing your password invalidates every active session and is
                recorded in the append-only audit trail.
              </span>
            </div>

            <div className="flex justify-end space-x-2.5 pt-2">
              <button
                type="button"
                onClick={onClose}
                className="btn-press px-4 py-2 text-xs font-semibold text-gray-700 dark:text-gray-300 bg-white dark:bg-gray-800 border border-[#d8d4ca] dark:border-[#3a3936] rounded-full hover:bg-gray-50 transition-colors"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={loading || !currentPassword || !newPassword || !confirmPassword}
                className="btn-press px-5 py-2 text-xs font-semibold text-white bg-[#0f4c81] hover:bg-[#0c3d68] rounded-full shadow-[0_2px_10px_-2px_rgba(0,113,227,0.5)] disabled:opacity-40 flex items-center gap-1.5"
              >
                {loading && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                <span>{loading ? "Updating…" : "Update Password"}</span>
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}

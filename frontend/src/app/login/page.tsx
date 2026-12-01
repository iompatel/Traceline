"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, ArrowRight } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";
import PasswordInput from "@/components/PasswordInput";
import { useI18n } from "@/lib/i18n";

type Mode = "signin" | "register";
type RegisterRole = "reviewer" | "viewer";

const ROLE_OPTIONS: Array<{
  id: RegisterRole;
  title: string;
  description: string;
}> = [
  {
    id: "reviewer",
    title: "Reviewer",
    description: "Verifies extracted events — accepts, rejects, or corrects them.",
  },
  {
    id: "viewer",
    title: "Viewer",
    description: "Read-only access to authorized case timelines and event discussions.",
  },
];

export default function LoginPage() {
  const router = useRouter();
  const { t } = useI18n();
  const { login } = useAuth();

  const [mode, setMode] = useState<Mode>("signin");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [role, setRole] = useState<RegisterRole>("reviewer");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (mode === "register" && password !== confirmPassword) {
      setError(t("passwordsDontMatch"));
      return;
    }
    setLoading(true);

    try {
      if (mode === "register") {
        await api.register(fullName.trim(), email.trim(), password, role);
        await login(email.trim(), password);
      } else {
        await login(email.trim(), password);
      }
      router.push("/");
    } catch (err: any) {
      setError(
        err.message ||
          (mode === "register"
            ? "Registration failed. Please check your details."
            : "Sign in failed. Check your credentials.")
      );
    } finally {
      setLoading(false);
    }
  };


  return (
    <div className="min-h-screen min-w-0 overflow-x-hidden grid grid-cols-[minmax(0,1fr)] lg:grid-cols-[5fr_6fr]">
      {/* ── Left: ink panel ────────────────────────────────────── */}
      <div className="hidden lg:flex flex-col justify-between p-12 xl:p-16 text-[#ecebe7] bg-[#191817]">
        {/* Wordmark */}
        <div className="flex items-baseline gap-2.5">
          <span className="text-[17px] font-semibold tracking-tight">TraceLine</span>
          <span className="text-[11px] text-[#8a877f]">{t("tagline")}</span>
        </div>

        {/* Statement */}
        <div className="max-w-md space-y-8">
          <h1 className="text-[40px] leading-[1.1] font-semibold tracking-[-0.02em] text-[#f4f3ef]">
            {t("heroTitle")}
          </h1>
          <p className="text-[15px] leading-relaxed text-[#a5a198]">
            TraceLine reads emails, transcripts, PDFs and transaction logs the way
            an investigator does — keeping every claim attached to the line it
            came from.
          </p>

          <ol className="space-y-4">
            {[t("step1"), t("step2"), t("step3")].map((step, i) => (
              <li key={i} className="flex gap-4 items-baseline">
                <span className="text-[12px] font-mono text-[#7d7a72] tabular-nums">
                  {String(i + 1).padStart(2, "0")}
                </span>
                <span className="text-[13.5px] text-[#cfcdc6] leading-relaxed">{step}</span>
              </li>
            ))}
          </ol>
        </div>

        {/* Footnote */}
        <p className="text-[12px] leading-relaxed text-[#76736b] max-w-sm">
          {t("securityNote")}
        </p>
      </div>

      {/* ── Right: auth form ───────────────────────────────────── */}
      <div className="min-w-0 flex flex-col items-center justify-center px-6 py-12">
        {/* Mobile wordmark */}
        <div className="lg:hidden mb-10 text-center">
          <p className="text-[19px] font-semibold tracking-tight text-[#1c1b1a] dark:text-[#ecebe7]">TraceLine</p>
          <p className="text-[12px] text-[#97928a] mt-0.5">{t("tagline")}</p>
        </div>

        <div className="min-w-0 w-[calc(100vw-3rem)] max-w-[400px]">
          {/* Mode tabs — editorial underline style */}
          <div className="flex gap-7 border-b border-[#e3e0d8] dark:border-[#2c2b28] mb-7">
            {(["signin", "register"] as Mode[]).map((m) => (
              <button
                key={m}
                type="button"
                role="tab"
                aria-selected={mode === m}
                onClick={() => { setMode(m); setError(null); setConfirmPassword(""); }}
                className={`pb-3 text-[14px] font-medium transition-colors border-b-2 -mb-px ${
                  mode === m
                    ? "text-[#1c1b1a] dark:text-[#ecebe7] border-[#0f4c81] dark:border-[#8db4d9] font-semibold"
                    : "text-[#6d6961] dark:text-[#a5a198] border-transparent hover:text-[#1c1b1a] dark:hover:text-[#ecebe7]"
                }`}
              >
                {m === "signin" ? t("signIn") : t("createAccount")}
              </button>
            ))}
          </div>

          <div className="space-y-6">
            <div className="space-y-1">
              <h2 className="text-[22px] font-semibold tracking-tight text-[#1c1b1a] dark:text-[#ecebe7]">
                {mode === "signin" ? t("welcomeBack") : t("joinCase")}
              </h2>
              <p className="text-[13.5px] text-[#6d6961] dark:text-[#a5a198]">
                {mode === "signin"
                  ? t("welcomeBackSub")
                  : t("joinCaseSub")}
              </p>
            </div>

            {error && (
              <div className="flex items-start gap-2.5 px-3.5 py-3 rounded-lg bg-[#fdf2f2] dark:bg-[#2a1a1a] border border-[#ecc8c8] dark:border-[#4a2a2a] text-[13px] text-[#8c3434] dark:text-[#e3a6a6]">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-5">
              {mode === "register" && (
                <label className="block space-y-1.5">
                  <span className="text-[13px] font-medium text-[#1c1b1a] dark:text-[#ecebe7]">{t("fullName")}</span>
                  <input
                    name="name"
                    autoComplete="name"
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Sarah Connor"
                    className="w-full px-3.5 py-2.5 text-[14px] rounded-lg bg-white dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936] text-[#1c1b1a] dark:text-[#ecebe7] placeholder:text-[#b5b0a6]"
                  />
                </label>
              )}

              <label className="block space-y-1.5">
                <span className="text-[13px] font-medium text-[#1c1b1a] dark:text-[#ecebe7]">{t("email")}</span>
                <input
                  name="email"
                  autoComplete="email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@agency.gov"
                  className="w-full px-3.5 py-2.5 text-[14px] rounded-lg bg-white dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936] text-[#1c1b1a] dark:text-[#ecebe7] placeholder:text-[#b5b0a6]"
                />
              </label>

              <label className="block space-y-1.5">
                <span className="text-[13px] font-medium text-[#1c1b1a] dark:text-[#ecebe7]">{t("password")}</span>
                <PasswordInput
                  name="password"
                  autoComplete={mode === "signin" ? "current-password" : "new-password"}
                  required
                  minLength={mode === "register" ? 12 : 8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={mode === "register" ? "At least 12 characters" : "Your password"}
                />
              </label>

              {mode === "register" && (
                <label className="block space-y-1.5 fade-rise">
                  <span className="text-[13px] font-medium text-[#1c1b1a] dark:text-[#ecebe7]">{t("confirmPassword")}</span>
                  <PasswordInput
                    name="password-confirmation"
                    autoComplete="new-password"
                    required
                    minLength={12}
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="At least 12 characters"
                    fieldName="password confirmation"
                  />
                </label>
              )}

              {mode === "register" && (
                <fieldset className="space-y-2">
                  <legend className="text-[13px] font-medium text-[#1c1b1a] dark:text-[#ecebe7] mb-1">Role</legend>
                  {ROLE_OPTIONS.map((opt) => {
                    const selected = role === opt.id;
                    return (
                      <button
                        key={opt.id}
                        type="button"
                        role="radio"
                        aria-checked={selected}
                        onClick={() => setRole(opt.id)}
                        className={`btn-press w-full flex items-start gap-3 p-3.5 rounded-lg border text-left transition-colors ${
                          selected
                            ? "border-[#0f4c81] dark:border-[#8db4d9] bg-[#0f4c81]/[0.05] dark:bg-[#8db4d9]/10"
                            : "border-[#d8d4ca] dark:border-[#3a3936] hover:border-[#b5b0a6]"
                        }`}
                      >
                        <span
                          className={`mt-0.5 w-4 h-4 rounded-full border flex items-center justify-center shrink-0 ${
                            selected
                              ? "border-[#0f4c81] dark:border-[#8db4d9]"
                              : "border-[#b5b0a6]"
                          }`}
                        >
                          {selected && (
                            <span className="w-2 h-2 rounded-full bg-[#0f4c81] dark:bg-[#8db4d9]" />
                          )}
                        </span>
                        <span>
                          <span className="block text-[14px] font-medium text-[#1c1b1a] dark:text-[#ecebe7]">
                            {opt.id === "reviewer" ? t("reviewer") : t("viewer")}
                          </span>
                          <span className="block text-[12.5px] text-[#6d6961] dark:text-[#a5a198] leading-snug mt-0.5">
                            {opt.id === "reviewer" ? t("reviewerDesc") : t("viewerDesc")}
                          </span>
                        </span>
                      </button>
                    );
                  })}
                  <p className="text-[12px] text-[#97928a]">
                    {t("roleNote")}
                  </p>
                </fieldset>
              )}

              <button
                type="submit"
                disabled={loading}
                className="btn-press w-full py-2.5 text-[14px] font-semibold text-white bg-[#0f4c81] hover:bg-[#0c3d68] dark:text-[#111110] dark:bg-[#8db4d9] dark:hover:bg-[#a3c4e4] rounded-lg disabled:opacity-50 flex items-center justify-center gap-2"
              >
                <span>
                  {loading
                    ? mode === "signin" ? t("signingIn") : t("creatingAccount")
                    : mode === "signin"
                    ? t("signInBtn")
                    : t("createRoleAccount")}
                </span>
                {!loading && <ArrowRight className="w-4 h-4" />}
              </button>
            </form>
          </div>

          <p className="mt-8 text-[12px] leading-relaxed text-[#97928a]">
            {t("loginFootnote")}
          </p>
        </div>
      </div>
    </div>
  );
}

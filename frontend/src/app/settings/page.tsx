"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  Sun,
  Moon,
  Globe,
  Info,
  Activity,
  Loader2,
  Camera,
  Trash2,
  CheckCircle2,
} from "lucide-react";
import Navbar from "@/components/Navbar";
import HowItWorksModal from "@/components/HowItWorksModal";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";
import { LANGUAGES, Lang, useI18n } from "@/lib/i18n";

/** Resize an image file to a 128×128 base64 JPEG entirely in the browser. */
function resizeToAvatar(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = () => {
      const canvas = document.createElement("canvas");
      canvas.width = 128;
      canvas.height = 128;
      const ctx = canvas.getContext("2d");
      if (!ctx) { URL.revokeObjectURL(url); reject(new Error("Canvas unavailable")); return; }
      const side = Math.min(img.width, img.height);
      ctx.drawImage(
        img,
        (img.width - side) / 2, (img.height - side) / 2, side, side,
        0, 0, 128, 128
      );
      URL.revokeObjectURL(url);
      resolve(canvas.toDataURL("image/jpeg", 0.85));
    };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("Could not read the image.")); };
    img.src = url;
  });
}

export default function SettingsPage() {
  const { user, isLoading, sessionError } = useAuth();
  const { lang, setLang, t } = useI18n();
  const router = useRouter();

  const [dark, setDark] = useState(false);
  const [health, setHealth] = useState<{ status: string; database: string; version: string } | null>(null);
  const [saving, setSaving] = useState(false);
  const [savedAt, setSavedAt] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!isLoading && !user && !sessionError) router.push("/login");
  }, [user, isLoading, sessionError, router]);

  useEffect(() => {
    setDark(document.documentElement.classList.contains("dark"));
    fetch("/api/health").then(r => r.json()).then(setHealth).catch(() => setHealth(null));
  }, []);

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    try { localStorage.setItem("traceline-theme", next ? "dark" : "light"); } catch { /* ignore */ }
  };

  const handleFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setSaving(true);
    try {
      const dataUrl = await resizeToAvatar(file);
      await api.updateAvatar(dataUrl);
      setSavedAt(Date.now());
      // hard refresh of context user so the navbar updates instantly
      const session = await api.getMe();
      window.dispatchEvent(new CustomEvent("traceline:avatar-updated", { detail: session.user.avatar }));
    } catch (err: any) {
      setError(err.message || "Could not update the photo.");
    } finally {
      setSaving(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const removePhoto = async () => {
    setSaving(true);
    setError(null);
    try {
      await api.removeAvatar();
      setSavedAt(Date.now());
      window.dispatchEvent(new CustomEvent("traceline:avatar-updated", { detail: null }));
    } catch (err: any) {
      setError(err.message || "Could not remove the photo.");
    } finally {
      setSaving(false);
    }
  };

  if (sessionError) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6 bg-[#f6f5f1] dark:bg-[#111110]">
        <p role="alert" className="card-premium p-6 text-sm text-red-700 dark:text-red-300">{sessionError}</p>
      </main>
    );
  }

  if (isLoading || !user) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#f6f5f1] dark:bg-[#111110]">
        <Loader2 className="w-5 h-5 animate-spin text-[#97928a]" />
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col bg-[#f6f5f1] dark:bg-[#111110]">
      <Navbar />
      <main className="flex-1 max-w-3xl w-full mx-auto px-4 sm:px-6 py-8 space-y-6">
        <Link href="/" className="inline-flex items-center gap-1.5 text-[13px] font-medium text-[#6d6961] dark:text-[#a5a198] hover:text-[#1c1b1a] dark:hover:text-[#ecebe7] transition-colors">
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>{t("allCases")}</span>
        </Link>

        <h1 className="text-[24px] font-semibold tracking-tight text-[#1c1b1a] dark:text-[#ecebe7]">
          {t("settings")}
        </h1>

        {/* Profile */}
        <section className="card-premium p-6 space-y-5">
          <p className="small-caps">{t("profile")}</p>
          <div className="flex items-center gap-5">
            {user.avatar ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={user.avatar}
                alt={user.full_name}
                className="w-16 h-16 rounded-xl object-cover border border-[#e3e0d8] dark:border-[#2c2b28]"
              />
            ) : (
              <div className="w-16 h-16 rounded-xl bg-[#0f4c81] dark:bg-[#8db4d9] text-white dark:text-[#111110] text-lg font-bold flex items-center justify-center">
                {user.full_name.split(" ").map(n => n[0]).slice(0, 2).join("").toUpperCase()}
              </div>
            )}
            <div className="min-w-0">
              <p className="text-[15px] font-semibold text-[#1c1b1a] dark:text-[#ecebe7] truncate">{user.full_name}</p>
              <p className="text-[13px] text-[#97928a] font-mono truncate">{user.email}</p>
              <div className="flex gap-2 mt-2.5">
                <button
                  onClick={() => fileRef.current?.click()}
                  disabled={saving}
                  className="btn-press px-3 py-1.5 text-[12.5px] font-semibold rounded-lg bg-[#0f4c81] dark:bg-[#8db4d9] text-white dark:text-[#111110] disabled:opacity-50 flex items-center gap-1.5"
                >
                  {saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Camera className="w-3.5 h-3.5" />}
                  {saving ? t("uploading") : t("changePhoto")}
                </button>
                {user.avatar && (
                  <button
                    onClick={removePhoto}
                    disabled={saving}
                    className="btn-press px-3 py-1.5 text-[12.5px] font-medium rounded-lg border border-[#ecc8c8] dark:border-[#4a2a2a] text-[#8c3434] dark:text-[#e3a6a6] flex items-center gap-1.5"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    {t("removePhoto")}
                  </button>
                )}
                <input ref={fileRef} type="file" accept="image/png,image/jpeg,image/webp" onChange={handleFile} className="hidden" />
              </div>
            </div>
          </div>
          {error && <p className="text-[12.5px] text-[#8c3434] dark:text-[#e3a6a6]">{error}</p>}
          {savedAt && !error && (
            <p className="text-[12.5px] text-emerald-700 dark:text-emerald-300 flex items-center gap-1.5 fade-rise">
              <CheckCircle2 className="w-3.5 h-3.5" /> {t("saved")}
            </p>
          )}
          <p className="text-[11.5px] text-[#97928a]">{t("photoNote")}</p>
        </section>

        {/* Appearance */}
        <section className="card-premium p-6 space-y-4">
          <p className="small-caps">{t("appearance")}</p>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              {dark ? <Moon className="w-4 h-4 text-[#97928a]" /> : <Sun className="w-4 h-4 text-[#97928a]" />}
              <span className="text-[14px] text-[#1c1b1a] dark:text-[#ecebe7]">
                {dark ? t("darkMode") : t("lightMode")}
              </span>
            </div>
            <button
              onClick={toggleTheme}
              role="switch"
              aria-checked={dark}
              className={`btn-press w-11 h-6 rounded-full p-0.5 transition-colors flex ${dark ? "bg-[#0f4c81] dark:bg-[#8db4d9] justify-end" : "bg-[#d8d4ca] dark:bg-[#3a3936] justify-start"}`}
            >
              <span className="w-5 h-5 rounded-full bg-white shadow-sm block" />
            </button>
          </div>
        </section>

        {/* Language */}
        <section className="card-premium p-6 space-y-4">
          <div className="flex items-center gap-2">
            <Globe className="w-4 h-4 text-[#97928a]" />
            <p className="small-caps !mb-0">{t("language")}</p>
          </div>
          <div className="grid grid-cols-3 gap-2">
            {LANGUAGES.map((l) => (
              <button
                key={l.code}
                onClick={() => setLang(l.code as Lang)}
                className={`btn-press py-2.5 rounded-lg border text-center transition-colors ${
                  lang === l.code
                    ? "border-[#0f4c81] dark:border-[#8db4d9] bg-[#0f4c81]/[0.05] dark:bg-[#8db4d9]/10"
                    : "border-[#d8d4ca] dark:border-[#3a3936] hover:border-[#b5b0a6]"
                }`}
              >
                <span className="block text-[14px] font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">{l.native}</span>
                <span className="block text-[11px] text-[#97928a] mt-0.5">{l.label}</span>
              </button>
            ))}
          </div>
        </section>

        {/* About: how it works + system status */}
        <section className="card-premium p-6 space-y-5">
          <div className="flex items-center gap-2">
            <Info className="w-4 h-4 text-[#97928a]" />
            <p className="small-caps !mb-0">{t("about")}</p>
          </div>

          <HowItWorksInline />

          <div className="hairline-t pt-4 space-y-2.5">
            <div className="flex items-center gap-2">
              <Activity className="w-4 h-4 text-[#97928a]" />
              <p className="small-caps !mb-0">{t("systemStatus")}</p>
            </div>
            {health ? (
              <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-[13px] text-[#6d6961] dark:text-[#a5a198] font-mono">
                <span className="flex items-center gap-1.5">
                  <span className={`w-1.5 h-1.5 rounded-full ${health.status === "ok" ? "bg-emerald-600" : "bg-red-500"}`} />
                  {t("database")}: {health.database === "connected" ? t("connected") : health.database}
                </span>
                <span>{t("version")}: v{health.version}</span>
              </div>
            ) : (
              <p className="text-[13px] text-[#97928a]">—</p>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}

/** The how-it-works walkthrough, embedded in settings. */
function HowItWorksInline() {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className="btn-press px-4 py-2 text-[13px] font-medium rounded-lg border border-[#d8d4ca] dark:border-[#3a3936] text-[#6d6961] dark:text-[#a5a198] hover:border-[#0f4c81] dark:hover:border-[#8db4d9] hover:text-[#0f4c81] dark:hover:text-[#8db4d9] transition-colors"
      >
        {t("navHowItWorks")}
      </button>
      <HowItWorksModal isOpen={open} onClose={() => setOpen(false)} />
    </>
  );
}

"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Shield,
  LogOut,
  ChevronDown,
  KeyRound,
  Layers,
  Settings as SettingsIcon,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import ChangePasswordModal from "@/components/ChangePasswordModal";
import ThemeToggle from "@/components/ThemeToggle";
import { useI18n } from "@/lib/i18n";
import NotificationPanel from "@/components/NotificationPanel";

export default function Navbar({
  activeCaseTitle,
  activeCaseId,
}: {
  activeCaseTitle?: string;
  activeCaseId?: string;
}) {
  const { user, logout } = useAuth();
  const { t } = useI18n();
  const router = useRouter();
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [changePasswordOpen, setChangePasswordOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    router.push("/login");
  };

  return (
    <header className="sticky top-0 z-40 w-full border-b border-[#e3e0d8] dark:border-[#2c2b28] bg-[#f6f5f1]/90 dark:bg-[#111110]/90 backdrop-blur-sm">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-14 flex items-center justify-between">
        {/* Left: Brand & Breadcrumb */}
        <div className="flex items-center space-x-4">
          <Link href="/" className="flex items-center gap-2.5 group">
            <div className="w-8 h-8 rounded-lg bg-[#191817] dark:bg-[#ecebe7] flex items-center justify-center shrink-0">
              <Shield className="w-4 h-4 text-[#f4f3ef] dark:text-[#191817]" />
            </div>
            <div className="flex items-baseline gap-2">
              <span className="text-[15px] font-semibold tracking-tight text-[#1c1b1a] dark:text-[#ecebe7]">
                TraceLine
              </span>
              <span className="hidden sm:inline text-[10px] font-mono text-[#97928a] border border-[#e3e0d8] dark:border-[#2c2b28] rounded px-1 py-px">
                v1.0
              </span>
            </div>
          </Link>

          {activeCaseTitle && (
            <div className="hidden md:flex items-center gap-2 text-[13px] text-[#97928a] pl-4 border-l border-[#e3e0d8] dark:border-[#2c2b28]">
              <Layers className="w-3.5 h-3.5" />
              <span className="font-medium text-[#6d6961] dark:text-[#a5a198] truncate max-w-xs">
                {activeCaseTitle}
              </span>
            </div>
          )}
        </div>

        {/* Right: User Profile & Actions */}
        <div className="flex items-center gap-1.5">
          {user && <NotificationPanel caseId={activeCaseId} />}
          <ThemeToggle />

          {user ? (
            <div className="relative">
              <button
                onClick={() => setDropdownOpen(!dropdownOpen)}
                aria-expanded={dropdownOpen}
                aria-haspopup="menu"
                className="btn-press min-h-11 flex items-center gap-2 pl-1.5 pr-2 sm:pr-2.5 py-1 rounded-lg border border-[#e3e0d8] dark:border-[#2c2b28] hover:border-[#b5b0a6] dark:hover:border-[#4a4945] transition-colors"
              >
                {user.avatar ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={user.avatar} alt={user.full_name} className="w-7 h-7 rounded-md object-cover shrink-0" />
                ) : (
                  <div className="w-7 h-7 rounded-md bg-[#0f4c81] dark:bg-[#8db4d9] flex items-center justify-center text-white dark:text-[#111110] text-[10.5px] font-bold shrink-0">
                    {user.full_name.split(" ").map((n) => n[0]).slice(0, 2).join("").toUpperCase()}
                  </div>
                )}
                <div className="hidden md:flex flex-col text-left leading-tight">
                  <span className="text-[13px] font-medium text-[#1c1b1a] dark:text-[#ecebe7]">
                    {user.full_name}
                  </span>
                  <span className="text-[11px] text-[#97928a] capitalize">
                    {user.roles.join(", ")}
                  </span>
                </div>
                <ChevronDown aria-hidden="true" className={`hidden sm:block w-3.5 h-3.5 text-[#97928a] transition-transform duration-200 ${dropdownOpen ? "rotate-180" : ""}`} />
              </button>

              {dropdownOpen && (
                <div className="absolute right-0 mt-2 w-64 rounded-xl bg-[#ffffff] dark:bg-[#1b1a19] border border-[#e3e0d8] dark:border-[#2c2b28] shadow-[0_8px_30px_-8px_rgba(28,27,26,0.2)] py-1.5 z-50 fade-rise">
                  <div className="px-4 py-2.5 border-b border-[#e9e6de] dark:border-[#262523]">
                    <p className="text-[11px] text-[#97928a]">{t("signedInAs")}</p>
                    <p className="text-[13.5px] font-medium text-[#1c1b1a] dark:text-[#ecebe7] truncate mt-0.5">
                      {user.email}
                    </p>
                    <div className="flex flex-wrap gap-1 mt-1.5">
                      {user.roles.map((r) => (
                        <span
                          key={r}
                          className="text-[10px] px-1.5 py-px rounded font-mono uppercase tracking-wide bg-[#efede6] dark:bg-[#232220] text-[#6d6961] dark:text-[#a5a198]"
                        >
                          {r}
                        </span>
                      ))}
                    </div>
                  </div>

                  <div className="py-1">
                    <Link
                      href="/"
                      onClick={() => setDropdownOpen(false)}
                      className="flex items-center gap-2.5 px-4 py-2 text-[13px] text-[#1c1b1a] dark:text-[#ecebe7] hover:bg-[#f6f5f1] dark:hover:bg-[#232220]"
                    >
                      <Layers className="w-4 h-4 text-[#97928a]" />
                      {t("tabCases")}
                    </Link>
                    <Link
                      href="/settings"
                      onClick={() => setDropdownOpen(false)}
                      className="flex items-center gap-2.5 px-4 py-2 text-[13px] text-[#1c1b1a] dark:text-[#ecebe7] hover:bg-[#f6f5f1] dark:hover:bg-[#232220]"
                    >
                      <SettingsIcon className="w-4 h-4 text-[#97928a]" />
                      {t("navSettings")}
                    </Link>
                    <button
                      onClick={() => {
                        setDropdownOpen(false);
                        setChangePasswordOpen(true);
                      }}
                      className="flex items-center gap-2.5 w-full px-4 py-2 text-[13px] text-[#1c1b1a] dark:text-[#ecebe7] hover:bg-[#f6f5f1] dark:hover:bg-[#232220]"
                    >
                      <KeyRound className="w-4 h-4 text-[#97928a]" />
                      {t("navChangePassword")}
                    </button>
                  </div>

                  <div className="border-t border-[#e9e6de] dark:border-[#262523] pt-1">
                    <button
                      onClick={handleLogout}
                      className="flex items-center gap-2.5 w-full px-4 py-2 text-[13px] text-[#8c3434] dark:text-[#e3a6a6] hover:bg-[#fdf2f2] dark:hover:bg-[#2a1a1a]"
                    >
                      <LogOut className="w-4 h-4" />
                      {t("navSignOut")}
                    </button>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <Link
              href="/login"
              className="btn-press px-4 py-1.5 text-[13px] font-semibold text-white bg-[#0f4c81] hover:bg-[#0c3d68] rounded-lg transition-colors"
            >
              Sign in
            </Link>
          )}
        </div>
      </div>

      {changePasswordOpen && (
        <ChangePasswordModal onClose={() => setChangePasswordOpen(false)} />
      )}
    </header>
  );
}

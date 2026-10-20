"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Shield,
  LogOut,
  User as UserIcon,
  ChevronDown,
  Layers,
  FileCheck2,
  Activity,
  Sparkles,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import HowItWorksModal from "@/components/HowItWorksModal";

export default function Navbar({ activeCaseTitle }: { activeCaseTitle?: string }) {
  const { user, logout } = useAuth();
  const router = useRouter();
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [howItWorksOpen, setHowItWorksOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    router.push("/login");
  };

  const getRoleBadgeColor = (role: string) => {
    switch (role) {
      case "admin":
        return "bg-purple-100 text-purple-700 dark:bg-purple-900/40 dark:text-purple-300 border-purple-200 dark:border-purple-800";
      case "investigator":
        return "bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300 border-blue-200 dark:border-blue-800";
      case "reviewer":
        return "bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300 border-amber-200 dark:border-amber-800";
      default:
        return "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300 border-gray-200 dark:border-gray-700";
    }
  };

  return (
    <header className="sticky top-0 z-40 w-full border-b border-gray-200 dark:border-gray-800 bg-white/80 dark:bg-black/80 backdrop-blur-md transition-colors">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        {/* Left: Brand & Breadcrumb */}
        <div className="flex items-center space-x-4">
          <Link href="/" className="flex items-center space-x-2 group">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center text-white shadow-sm group-hover:scale-105 transition-transform">
              <Shield className="w-5 h-5" />
            </div>
            <div className="flex flex-col">
              <span className="font-semibold text-gray-900 dark:text-white tracking-tight flex items-center gap-1.5">
                TraceLine
                <span className="text-[10px] uppercase font-mono px-1.5 py-0.5 rounded-full bg-blue-50 text-blue-600 dark:bg-blue-950 dark:text-blue-400 font-semibold border border-blue-200 dark:border-blue-800">
                  MVP
                </span>
              </span>
              <span className="text-[11px] text-gray-500 dark:text-gray-400 font-medium -mt-0.5">
                Evidence Timeline Generator
              </span>
            </div>
          </Link>

          {activeCaseTitle && (
            <div className="hidden md:flex items-center space-x-2 text-sm text-gray-400 dark:text-gray-600 pl-4 border-l border-gray-200 dark:border-gray-800">
              <Layers className="w-4 h-4" />
              <span className="font-medium text-gray-700 dark:text-gray-300 truncate max-w-xs">
                {activeCaseTitle}
              </span>
            </div>
          )}
        </div>

        {/* Right: User Profile & Actions */}
        <div className="flex items-center space-x-3">
          <button
            onClick={() => setHowItWorksOpen(true)}
            className="flex items-center space-x-1.5 px-3 py-1.5 rounded-full border border-blue-200 dark:border-blue-900 bg-blue-50/70 dark:bg-blue-950/40 text-blue-700 dark:text-blue-300 hover:bg-blue-100 dark:hover:bg-blue-900/60 text-xs font-semibold transition-all shadow-2xs"
          >
            <Sparkles className="w-3.5 h-3.5 text-blue-600 animate-pulse" />
            <span>How It Works & Examples</span>
          </button>

          {user ? (
            <div className="relative">
              <button
                onClick={() => setDropdownOpen(!dropdownOpen)}
                className="flex items-center space-x-3 px-3 py-1.5 rounded-full border border-gray-200 dark:border-gray-800 hover:bg-gray-50 dark:hover:bg-gray-900 transition-colors"
              >
              <div className="w-7 h-7 rounded-full bg-gray-100 dark:bg-gray-800 flex items-center justify-center text-gray-600 dark:text-gray-300">
                <UserIcon className="w-4 h-4" />
              </div>
              <div className="flex flex-col text-left">
                <span className="text-xs font-medium text-gray-900 dark:text-white leading-tight">
                  {user.full_name}
                </span>
                <span className="text-[10px] text-gray-500 dark:text-gray-400">
                  {user.roles.join(", ")}
                </span>
              </div>
              <ChevronDown className="w-3.5 h-3.5 text-gray-400" />
            </button>

            {dropdownOpen && (
              <div className="absolute right-0 mt-2 w-64 rounded-2xl bg-white dark:bg-gray-900 shadow-float border border-gray-200 dark:border-gray-800 py-2 z-50 animate-in fade-in zoom-in-95 duration-100">
                <div className="px-4 py-2 border-b border-gray-100 dark:border-gray-800">
                  <p className="text-xs text-gray-500 dark:text-gray-400">Signed in as</p>
                  <p className="text-sm font-semibold text-gray-900 dark:text-white truncate">
                    {user.email}
                  </p>
                  <div className="flex flex-wrap gap-1 mt-1.5">
                    {user.roles.map((r) => (
                      <span
                        key={r}
                        className={`text-[10px] px-2 py-0.5 rounded-full font-medium border ${getRoleBadgeColor(r)}`}
                      >
                        {r.toUpperCase()}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="py-1">
                  <Link
                    href="/"
                    onClick={() => setDropdownOpen(false)}
                    className="flex items-center px-4 py-2 text-xs text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800"
                  >
                    <Layers className="w-4 h-4 mr-2 text-gray-400" />
                    Cases Workspace
                  </Link>
                </div>

                <div className="border-t border-gray-100 dark:border-gray-800 pt-1">
                  <button
                    onClick={handleLogout}
                    className="flex items-center w-full px-4 py-2 text-xs text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-950/30"
                  >
                    <LogOut className="w-4 h-4 mr-2" />
                    Sign Out
                  </button>
                </div>
              </div>
            )}
          </div>
        ) : (
            <Link
              href="/login"
              className="px-4 py-2 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-full transition-colors shadow-sm"
            >
              Sign In
            </Link>
          )}
        </div>
      </div>

      <HowItWorksModal
        isOpen={howItWorksOpen}
        onClose={() => setHowItWorksOpen(false)}
      />
    </header>
  );
}

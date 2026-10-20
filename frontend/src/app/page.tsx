"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  FolderLock,
  Plus,
  ArrowRight,
  ShieldAlert,
  Clock,
  CheckCircle2,
  Users,
  Search,
  Activity,
  UserCheck,
  UserX,
  FileText,
  Sparkles,
  RefreshCw,
} from "lucide-react";
import Navbar from "@/components/Navbar";
import HowItWorksModal from "@/components/HowItWorksModal";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";
import { Case, User } from "@/types";

export default function DashboardPage() {
  const { user, isLoading, hasRole } = useAuth();
  const router = useRouter();

  const [cases, setCases] = useState<Case[]>([]);
  const [usersList, setUsersList] = useState<User[]>([]);
  const [loadingCases, setLoadingCases] = useState(true);
  const [systemHealth, setSystemHealth] = useState<any>(null);

  // Create Case Modal
  const [createModalOpen, setCreateModalOpen] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newCaseNumber, setNewCaseNumber] = useState("");
  const [newDescription, setNewDescription] = useState("");
  const [createError, setCreateError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  // Tab for Admin
  const [adminTab, setAdminTab] = useState<"cases" | "users">("cases");

  // How It Works / Demo Modal
  const [howItWorksOpen, setHowItWorksOpen] = useState(false);
  const [resettingDemo, setResettingDemo] = useState(false);

  const handleResetDemo = async () => {
    setResettingDemo(true);
    try {
      await api.seedDemoCase();
      await loadData();
      alert("Operation Aegis demo case has been verified / initialized!");
    } catch (err: any) {
      alert(err.message || "Failed to initialize demo case.");
    } finally {
      setResettingDemo(false);
    }
  };

  useEffect(() => {
    if (!isLoading && !user) {
      router.push("/login");
    }
  }, [user, isLoading, router]);

  const loadData = async () => {
    if (!user) return;
    setLoadingCases(true);
    try {
      const res = await api.getCases();
      setCases(res.cases);

      // Check health
      fetch("/api/health")
        .then((r) => r.json())
        .then((data) => setSystemHealth(data))
        .catch(() => setSystemHealth({ status: "offline", database: "unreachable" }));

      if (hasRole("admin")) {
        const uRes = await api.getUsers();
        setUsersList(uRes.users);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setLoadingCases(false);
    }
  };

  useEffect(() => {
    if (user) {
      loadData();
    }
  }, [user]);

  const handleCreateCase = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    setCreateError(null);

    try {
      await api.createCase({
        title: newTitle.trim(),
        case_number: newCaseNumber.trim(),
        description: newDescription.trim() || undefined,
      });
      setCreateModalOpen(false);
      setNewTitle("");
      setNewCaseNumber("");
      setNewDescription("");
      await loadData();
    } catch (err: any) {
      setCreateError(err.message || "Failed to create case.");
    } finally {
      setCreating(false);
    }
  };

  const handleToggleUserActive = async (targetUser: User) => {
    try {
      await api.updateUser(targetUser.id, { is_active: !targetUser.is_active });
      await loadData();
    } catch (err: any) {
      alert(err.message || "Failed to update user.");
    }
  };

  if (isLoading || !user) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#fbfbfd]">
        <div className="text-xs font-semibold text-gray-400 animate-pulse">
          Authenticating session...
        </div>
      </div>
    );
  }

  const isAdmin = hasRole("admin");
  const isInvestigator = hasRole("investigator");
  const isReviewer = hasRole("reviewer");

  return (
    <div className="min-h-screen flex flex-col bg-[#fbfbfd]">
      <Navbar />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
        {/* Welcome Header & Role Notice */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-gray-900">
              Welcome back, {user.full_name}
            </h1>
            <p className="text-xs text-gray-500 mt-1">
              Active Role: <span className="font-semibold text-gray-700 uppercase">{user.roles.join(", ")}</span> | Authorized Workspace
            </p>
          </div>

          <div className="flex items-center space-x-3">
            {systemHealth && (
              <div className="flex items-center space-x-2 px-3 py-1.5 rounded-full bg-white border border-gray-200 text-[11px] text-gray-600 shadow-subtle">
                <span
                  className={`w-2 h-2 rounded-full ${
                    systemHealth.status === "ok" ? "bg-emerald-500 animate-pulse" : "bg-red-500"
                  }`}
                />
                <span>DB: <b>{systemHealth.database}</b></span>
                <span className="text-gray-300">•</span>
                <span>v{systemHealth.version}</span>
              </div>
            )}

            {(isAdmin || isInvestigator) && (
              <button
                onClick={() => {
                  setNewCaseNumber(`CASE-${Math.floor(1000 + Math.random() * 9000)}`);
                  setCreateModalOpen(true);
                }}
                className="px-4 py-2 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-full transition-colors flex items-center space-x-1.5 shadow-sm"
              >
                <Plus className="w-4 h-4" />
                <span>New Case Dossier</span>
              </button>
            )}
          </div>
        </div>

        {/* Viva Presentation & Demonstration Showcase Banner */}
        <div className="p-6 rounded-3xl bg-gradient-to-br from-blue-900 via-indigo-900 to-slate-900 text-white shadow-xl relative overflow-hidden">
          <div className="absolute right-0 top-0 translate-x-12 -translate-y-12 w-64 h-64 bg-blue-500/10 rounded-full blur-3xl pointer-events-none" />
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6 relative z-10">
            <div className="space-y-2 max-w-2xl">
              <div className="flex items-center space-x-2">
                <span className="text-[10px] font-mono uppercase px-2.5 py-0.5 rounded-full bg-blue-500/20 text-blue-300 font-bold border border-blue-400/30">
                  🎓 College Viva & Examiner Demo
                </span>
                <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-400/30 font-semibold">
                  Preloaded Data Ready
                </span>
              </div>
              <h2 className="text-lg font-bold tracking-tight text-white">
                TraceLine NLP Digital Evidence Timeline Generator
              </h2>
              <p className="text-xs text-blue-100/80 leading-relaxed">
                Demonstrates end-to-end evidence intake (SHA-256), multi-format ingestion (PDF, EML, CSV, TXT), spaCy NER, zero-hallucination UTC temporal normalization, grounded event synthesis with source quotations, and automated conflict detection.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              {cases.find((c) => c.case_number === "CASE-2024-AEGIS") ? (
                <Link
                  href={`/cases/${cases.find((c) => c.case_number === "CASE-2024-AEGIS")?.id}`}
                  className="px-4 py-2.5 rounded-full text-xs font-semibold bg-white text-gray-900 hover:bg-gray-100 transition-colors shadow-sm flex items-center space-x-1.5"
                >
                  <ArrowRight className="w-3.5 h-3.5 text-blue-600" />
                  <span>Explore Demo: Operation Aegis</span>
                </Link>
              ) : (
                <button
                  onClick={handleResetDemo}
                  disabled={resettingDemo}
                  className="px-4 py-2.5 rounded-full text-xs font-semibold bg-blue-600 text-white hover:bg-blue-500 transition-colors shadow-sm flex items-center space-x-1.5"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${resettingDemo ? "animate-spin" : ""}`} />
                  <span>Load Preloaded Demo Case</span>
                </button>
              )}

              <button
                onClick={() => setHowItWorksOpen(true)}
                className="px-4 py-2.5 rounded-full text-xs font-semibold bg-blue-800/60 hover:bg-blue-800 border border-blue-700/60 text-white transition-colors flex items-center space-x-1.5"
              >
                <Sparkles className="w-3.5 h-3.5 text-amber-300" />
                <span>How It Works & Live Tester</span>
              </button>
            </div>
          </div>
        </div>

        {/* Admin Navigation Tabs */}
        {isAdmin && (
          <div className="flex space-x-2 border-b border-gray-200 pb-2">
            <button
              onClick={() => setAdminTab("cases")}
              className={`px-4 py-1.5 text-xs font-semibold rounded-full transition-colors ${
                adminTab === "cases"
                  ? "bg-gray-900 text-white"
                  : "text-gray-600 hover:bg-gray-100"
              }`}
            >
              Cases Dossiers ({cases.length})
            </button>
            <button
              onClick={() => setAdminTab("users")}
              className={`px-4 py-1.5 text-xs font-semibold rounded-full transition-colors ${
                adminTab === "users"
                  ? "bg-gray-900 text-white"
                  : "text-gray-600 hover:bg-gray-100"
              }`}
            >
              User Management ({usersList.length})
            </button>
          </div>
        )}

        {/* Content View */}
        {adminTab === "users" && isAdmin ? (
          /* User Administration Table */
          <div className="rounded-3xl bg-white border border-gray-200/80 shadow-subtle overflow-hidden">
            <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-gray-900 flex items-center gap-2">
                  <Users className="w-4 h-4 text-purple-600" />
                  User Accounts & Access Control
                </h3>
                <p className="text-xs text-gray-500">
                  Manage account status and roles (Admin privilege only)
                </p>
              </div>
            </div>

            <div className="divide-y divide-gray-100">
              {usersList.map((u) => (
                <div key={u.id} className="p-4 flex items-center justify-between hover:bg-gray-50/50">
                  <div className="space-y-0.5">
                    <p className="text-xs font-semibold text-gray-900">{u.full_name}</p>
                    <p className="text-[11px] text-gray-400 font-mono">{u.email}</p>
                    <div className="flex gap-1 mt-1">
                      {u.roles.map((r) => (
                        <span key={r} className="text-[9px] uppercase font-mono px-2 py-0.5 rounded-full bg-purple-50 text-purple-700 font-semibold border border-purple-200">
                          {r}
                        </span>
                      ))}
                    </div>
                  </div>

                  <div className="flex items-center space-x-3">
                    <span className={`text-[10px] px-2 py-0.5 rounded-full font-medium ${
                      u.is_active ? "bg-emerald-50 text-emerald-700 border border-emerald-200" : "bg-red-50 text-red-700 border border-red-200"
                    }`}>
                      {u.is_active ? "ACTIVE" : "DEACTIVATED"}
                    </span>

                    {u.id !== user.id && (
                      <button
                        onClick={() => handleToggleUserActive(u)}
                        className={`text-xs px-3 py-1 rounded-lg border font-medium transition-colors ${
                          u.is_active
                            ? "text-red-600 border-red-200 hover:bg-red-50"
                            : "text-emerald-600 border-emerald-200 hover:bg-emerald-50"
                        }`}
                      >
                        {u.is_active ? "Deactivate" : "Activate"}
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : (
          /* Cases Dossiers Grid */
          <div>
            {loadingCases ? (
              <div className="py-20 text-center text-sm text-gray-400 animate-pulse">
                Loading case dossiers...
              </div>
            ) : cases.length === 0 ? (
              <div className="py-20 text-center rounded-3xl bg-white border border-dashed border-gray-300">
                <FolderLock className="w-12 h-12 mx-auto text-gray-300 mb-3" />
                <h3 className="text-base font-semibold text-gray-800">No Authorized Cases Found</h3>
                <p className="text-xs text-gray-400 max-w-sm mx-auto mt-1 mb-4">
                  You are not currently assigned to any active investigation cases.
                </p>
                {(isAdmin || isInvestigator) && (
                  <button
                    onClick={() => {
                      setNewCaseNumber(`CASE-${Math.floor(1000 + Math.random() * 9000)}`);
                      setCreateModalOpen(true);
                    }}
                    className="px-4 py-2 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-full transition-colors shadow-sm"
                  >
                    Create Your First Case
                  </button>
                )}
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
                {cases.map((c) => (
                  <Link
                    key={c.id}
                    href={`/cases/${c.id}`}
                    className="group p-6 rounded-3xl bg-white border border-gray-200/80 shadow-subtle hover:shadow-card hover:border-blue-400/60 transition-all flex flex-col justify-between"
                  >
                    <div className="space-y-3">
                      <div className="flex items-center justify-between">
                        <span className="text-[10px] font-mono font-bold px-2.5 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-200">
                          {c.case_number}
                        </span>
                        <span className={`text-[10px] uppercase font-semibold px-2 py-0.5 rounded-full ${
                          c.status === "open"
                            ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                            : "bg-gray-100 text-gray-600"
                        }`}>
                          {c.status}
                        </span>
                      </div>

                      <div>
                        <h3 className="text-base font-semibold text-gray-900 group-hover:text-blue-600 transition-colors">
                          {c.title}
                        </h3>
                        {c.description && (
                          <p className="text-xs text-gray-500 mt-1 line-clamp-2 leading-relaxed">
                            {c.description}
                          </p>
                        )}
                      </div>
                    </div>

                    <div className="mt-6 pt-4 border-t border-gray-100 flex items-center justify-between text-xs text-gray-400">
                      <span>Created {new Date(c.created_at).toLocaleDateString()}</span>
                      <span className="flex items-center space-x-1 text-blue-600 font-semibold group-hover:translate-x-0.5 transition-transform">
                        <span>Open Workspace</span>
                        <ArrowRight className="w-3.5 h-3.5" />
                      </span>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </div>
        )}
      </main>

      {/* Create Case Modal */}
      {createModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm animate-in fade-in duration-150">
          <div className="relative w-full max-w-md bg-white rounded-3xl shadow-2xl border border-gray-200 overflow-hidden flex flex-col">
            <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between">
              <h3 className="text-base font-semibold text-gray-900">
                Initiate New Investigation Case
              </h3>
            </div>

            <form onSubmit={handleCreateCase} className="p-6 space-y-4">
              {createError && (
                <div className="p-3 rounded-xl bg-red-50 text-xs text-red-600 border border-red-200">
                  {createError}
                </div>
              )}

              <div className="space-y-1">
                <label className="text-xs font-semibold text-gray-700">Case Identifier Number</label>
                <input
                  type="text"
                  required
                  value={newCaseNumber}
                  onChange={(e) => setNewCaseNumber(e.target.value)}
                  className="w-full px-3 py-2 text-xs font-mono rounded-xl bg-gray-50 border border-gray-200 focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>

              <div className="space-y-1">
                <label className="text-xs font-semibold text-gray-700">Investigation Title</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Operation Aegis — Exfiltration"
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-xl bg-gray-50 border border-gray-200 focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>

              <div className="space-y-1">
                <label className="text-xs font-semibold text-gray-700">Scope & Objectives</label>
                <textarea
                  placeholder="Brief summary of allegations or incident scope..."
                  value={newDescription}
                  onChange={(e) => setNewDescription(e.target.value)}
                  rows={3}
                  className="w-full px-3 py-2 text-xs rounded-xl bg-gray-50 border border-gray-200 focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>

              <div className="pt-2 flex justify-end space-x-2">
                <button
                  type="button"
                  onClick={() => setCreateModalOpen(false)}
                  className="px-4 py-2 text-xs font-semibold text-gray-700 bg-white border border-gray-200 rounded-full hover:bg-gray-50 transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating || !newTitle.trim()}
                  className="px-5 py-2 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-full transition-colors shadow-sm disabled:opacity-50"
                >
                  {creating ? "Creating..." : "Initialize Case"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
      {/* How It Works & Demo Modal */}
      <HowItWorksModal
        isOpen={howItWorksOpen}
        onClose={() => setHowItWorksOpen(false)}
      />
    </div>
  );
}

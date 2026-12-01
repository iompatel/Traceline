"use client";

import React, { useEffect, useId, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  FolderLock,
  Plus,
  ArrowRight,
  Trash2,
} from "lucide-react";
import Navbar from "@/components/Navbar";
import ResetPasswordModal from "@/components/ResetPasswordModal";
import AdminOverview from "@/components/AdminOverview";
import SendNotificationModal from "@/components/SendNotificationModal";
import { Megaphone } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useI18n } from "@/lib/i18n";
import { api } from "@/lib/api";
import { Case, RoleName, User } from "@/types";
import { useModalA11y } from "@/lib/useModalA11y";
import ConfirmDialog from "@/components/ConfirmDialog";
import NoticeToast, { Notice } from "@/components/NoticeToast";

export default function DashboardPage() {
  const { user, isLoading, sessionError, hasRole } = useAuth();
  const { t } = useI18n();
  const router = useRouter();

  const [cases, setCases] = useState<Case[]>([]);
  const [usersList, setUsersList] = useState<User[]>([]);
  const [loadingCases, setLoadingCases] = useState(true);
  const [dashboardError, setDashboardError] = useState<string | null>(null);
  const [systemHealth, setSystemHealth] = useState<any>(null);

  // Create Case Modal
  const [createModalOpen, setCreateModalOpen] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newCaseNumber, setNewCaseNumber] = useState("");
  const [newDescription, setNewDescription] = useState("");
  const [createError, setCreateError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  // Tab for Admin
  const [adminTab, setAdminTab] = useState<"overview" | "cases" | "users">("overview");

  // How It Works / Demo Modal

  // Admin: target user for password reset
  const [resetTarget, setResetTarget] = useState<User | null>(null);
  const [broadcastOpen, setBroadcastOpen] = useState(false);
  const [confirmAction, setConfirmAction] = useState<{
    title: string;
    description: string;
    label: string;
    run: () => Promise<void>;
  } | null>(null);
  const [confirmBusy, setConfirmBusy] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);
  const createDialogTitleId = useId();
  const createDialogRef = useModalA11y<HTMLDivElement>(
    () => setCreateModalOpen(false),
    createModalOpen
  );


  useEffect(() => {
    if (!isLoading && !user && !sessionError) {
      router.push("/login");
    }
  }, [user, isLoading, router]);

  const loadData = async () => {
    if (!user) return;
    setLoadingCases(true);
    setDashboardError(null);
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
      setDashboardError(e instanceof Error ? e.message : "Could not load the workspace.");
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

  const handleDeleteUser = async (targetUser: User) => {
    try {
      await api.deleteUser(targetUser.id);
      await loadData();
    } catch (err: any) {
      setNotice({ tone: "error", message: err.message || "Failed to delete user." });
      throw err;
    }
  };

  const handleDeleteCase = async (caseId: string) => {
    try {
      await api.deleteCase(caseId);
      await loadData();
    } catch (err: any) {
      setNotice({ tone: "error", message: err.message || "Failed to delete case." });
      throw err;
    }
  };

  const handleToggleUserActive = async (targetUser: User) => {
    try {
      await api.updateUser(targetUser.id, { is_active: !targetUser.is_active });
      await loadData();
    } catch (err: any) {
      setNotice({ tone: "error", message: err.message || "Failed to update user." });
    }
  };

  const handleAssignRole = async (targetUser: User, role: RoleName) => {
    try {
      await api.assignRoles(targetUser.id, [role]);
      await loadData();
    } catch (err: any) {
      setNotice({ tone: "error", message: err.message || "Failed to update the account role." });
    }
  };

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#f6f5f1] dark:bg-[#111110]">
        <div className="text-[13px] font-medium text-[#97928a] animate-pulse">
          Restoring session…
        </div>
      </div>
    );
  }

  if (!user && sessionError) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6 bg-[#f6f5f1] dark:bg-[#111110]">
        <div className="card-premium max-w-lg p-6 text-center space-y-3">
          <h1 className="text-lg font-semibold">TraceLine is temporarily unavailable</h1>
          <p role="alert" className="text-sm text-[#6d6961] dark:text-[#a5a198]">{sessionError}</p>
          <button type="button" onClick={() => window.location.reload()} className="min-h-11 px-4 rounded-lg bg-[#0f4c81] text-white font-semibold text-sm">Retry connection</button>
        </div>
      </main>
    );
  }

  if (!user) return null;

  const isAdmin = hasRole("admin");
  const isInvestigator = hasRole("investigator");

  return (
    <div className="min-h-screen flex flex-col bg-[#f6f5f1] dark:bg-[#111110]">
      <Navbar />

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-8">
        {dashboardError && (
          <div role="alert" className="p-4 rounded-xl border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950/30 text-sm text-red-800 dark:text-red-200 flex items-center justify-between gap-4">
            <span>{dashboardError}</span>
            <button type="button" onClick={() => void loadData()} className="font-semibold underline underline-offset-2">Retry</button>
          </div>
        )}
        {/* Welcome Header */}
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div>
            <p className="small-caps mb-2">{t("workspace")}</p>
            <h1 className="text-[26px] font-semibold tracking-tight text-[#1c1b1a] dark:text-[#ecebe7]">
              {user.full_name}
            </h1>
            <p className="text-[13.5px] text-[#6d6961] dark:text-[#a5a198] mt-1">
              {t("signedInAsRole")} <span className="font-medium text-[#1c1b1a] dark:text-[#ecebe7] capitalize">{user.roles.join(", ")}</span>
            </p>
          </div>

          <div className="flex items-center gap-3">
            {systemHealth && (
              <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-[#ffffff] dark:bg-[#1b1a19] border border-[#e3e0d8] dark:border-[#2c2b28] text-[12px] text-[#6d6961] dark:text-[#a5a198]">
                <span
                  className={`w-1.5 h-1.5 rounded-full ${
                    systemHealth.status === "ok" ? "bg-emerald-600" : "bg-red-500"
                  }`}
                />
                <span>Database {systemHealth.database} · v{systemHealth.version}</span>
              </div>
            )}

            {(isAdmin || isInvestigator) && (
              <button
                onClick={() => {
                  setNewCaseNumber(`CASE-${Math.floor(1000 + Math.random() * 9000)}`);
                  setCreateModalOpen(true);
                }}
                className="btn-press px-4 py-2 text-[13px] font-semibold text-white bg-[#0f4c81] hover:bg-[#0c3d68] dark:text-[#111110] dark:bg-[#8db4d9] dark:hover:bg-[#a3c4e4] rounded-lg transition-colors flex items-center gap-1.5"
              >
                <Plus className="w-4 h-4" />
                <span>{t("newCase")}</span>
              </button>
            )}
          </div>
        </div>

        {/* Admin Navigation Tabs — editorial underline style */}
        {isAdmin && (
          <div className="flex gap-6 border-b border-[#e3e0d8] dark:border-[#2c2b28]">
            {(["overview", "cases", "users"] as const).map((tabId) => (
              <button
                key={tabId}
                onClick={() => setAdminTab(tabId)}
                className={`tab-link ${adminTab === tabId ? "tab-link-active" : ""}`}
              >
                {tabId === "overview"
                  ? t("tabOverview")
                  : tabId === "cases"
                  ? `${t("tabCases")} (${cases.length})`
                  : `${t("tabUsers")} (${usersList.length})`}
              </button>
            ))}
          </div>
        )}

        {/* Content View */}
        {adminTab === "overview" && isAdmin ? (
          <AdminOverview />
        ) : adminTab === "users" && isAdmin ? (
          <div className="card-premium overflow-hidden">
            <div className="px-6 py-4 hairline-b flex items-center justify-between">
              <div>
                <h3 className="text-[15px] font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">
                  Accounts
                </h3>
                <p className="text-[13px] text-[#6d6961] dark:text-[#a5a198] mt-0.5">
                  {t("accountsSub")}
                </p>
              </div>
              <button
                onClick={() => setBroadcastOpen(true)}
                className="btn-press px-3.5 py-2 text-[12.5px] font-semibold rounded-lg bg-[#0f4c81] dark:bg-[#8db4d9] text-white dark:text-[#111110] flex items-center gap-1.5 shrink-0"
              >
                <Megaphone className="w-3.5 h-3.5" />
                {t("sendNotification")}
              </button>
            </div>

            <div className="divide-y divide-[#e9e6de] dark:divide-[#262523]">
              {usersList.map((u) => (
                <div key={u.id} className="px-4 sm:px-6 py-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4 hover:bg-[#f6f5f1]/60 dark:hover:bg-[#232220]/50 transition-colors">
                  <div className="space-y-1">
                    <p className="text-[14px] font-medium text-[#1c1b1a] dark:text-[#ecebe7]">{u.full_name}</p>
                    <p className="text-[12.5px] text-[#97928a] font-mono">{u.email}</p>
                    <div className="flex gap-1.5 mt-1">
                      {u.roles.map((r) => (
                        <span key={r} className="text-[10px] font-mono uppercase tracking-wide px-1.5 py-px rounded bg-[#efede6] dark:bg-[#232220] text-[#6d6961] dark:text-[#a5a198]">
                          {r}
                        </span>
                      ))}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`text-[11.5px] px-2 py-0.5 rounded font-medium ${
                      u.is_active
                        ? "bg-emerald-50 dark:bg-emerald-950/40 text-emerald-800 dark:text-emerald-300"
                        : "bg-red-50 dark:bg-red-950/40 text-red-800 dark:text-red-300"
                    }`}>
                      {u.is_active ? t("active") : t("deactivated")}
                    </span>

                    <button
                      onClick={() => setResetTarget(u)}
                      className="btn-press text-[12.5px] px-3 py-1.5 rounded-lg border border-[#e3e0d8] dark:border-[#2c2b28] font-medium text-[#6d6961] dark:text-[#a5a198] hover:border-[#0f4c81] dark:hover:border-[#8db4d9] hover:text-[#0f4c81] dark:hover:text-[#8db4d9] transition-colors"
                    >
                      {t("resetPassword")}
                    </button>

                    <select
                      aria-label={`System role for ${u.full_name}`}
                      value={u.roles[0] || "viewer"}
                      disabled={u.id === user.id}
                      onChange={(event) => void handleAssignRole(u, event.target.value as RoleName)}
                      className="min-h-9 px-2.5 rounded-lg border border-[#d8d4ca] dark:border-[#3a3936] bg-white dark:bg-[#1b1a19] text-xs capitalize disabled:opacity-60"
                    >
                      {(["admin", "investigator", "reviewer", "approver", "viewer"] as RoleName[]).map((role) => (
                        <option key={role} value={role}>{role}</option>
                      ))}
                    </select>

                    {u.id !== user.id && (
                      <button
                        onClick={() => setConfirmAction({
                          title: "Delete account?",
                          description: `Permanently delete ${u.full_name} (${u.email})? Accounts with retained investigative records cannot be deleted.`,
                          label: "Delete account",
                          run: () => handleDeleteUser(u),
                        })}
                        title="Delete account (admin only)"
                        className="btn-press p-2 text-[#97928a] hover:text-[#8c3434] dark:hover:text-[#e3a6a6] hover:bg-[#fdf2f2] dark:hover:bg-[#2a1a1a] rounded-lg transition-colors"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}

                    {u.id !== user.id && (
                      <button
                        onClick={() => handleToggleUserActive(u)}
                        className={`btn-press text-[12.5px] px-3 py-1.5 rounded-lg border font-medium transition-colors ${
                          u.is_active
                            ? "text-[#8c3434] dark:text-[#e3a6a6] border-[#ecc8c8] dark:border-[#4a2a2a] hover:bg-[#fdf2f2] dark:hover:bg-[#2a1a1a]"
                            : "text-emerald-800 dark:text-emerald-300 border-[#b9e2cc] dark:border-emerald-900 hover:bg-emerald-50 dark:hover:bg-emerald-950/40"
                        }`}
                      >
                        {u.is_active ? "Deactivate" : t("activate")}
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div>
            {loadingCases ? (
              <div className="py-20 text-center text-[13px] text-[#97928a] animate-pulse">
                {t("loadingCases")}
              </div>
            ) : cases.length === 0 ? (
              <div className="py-20 text-center rounded-xl bg-[#ffffff] dark:bg-[#1b1a19] border border-dashed border-[#d8d4ca] dark:border-[#3a3936]">
                <FolderLock className="w-8 h-8 mx-auto text-[#b5b0a6] mb-3" />
                <h3 className="text-[15px] font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">{t("noAssignedCases")}</h3>
                <p className="text-[13px] text-[#6d6961] dark:text-[#a5a198] max-w-sm mx-auto mt-1 mb-4">
                  {t("noAssignedCasesSub")}
                </p>
                {(isAdmin || isInvestigator) && (
                  <button
                    onClick={() => {
                      setNewCaseNumber(`CASE-${Math.floor(1000 + Math.random() * 9000)}`);
                      setCreateModalOpen(true);
                    }}
                    className="btn-press px-4 py-2 text-[13px] font-semibold text-white bg-[#0f4c81] hover:bg-[#0c3d68] rounded-lg transition-colors"
                  >
                    {t("createFirstCase")}
                  </button>
                )}
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {cases.map((c) => (
                  <Link
                    key={c.id}
                    href={`/cases/${c.id}`}
                    className="card-premium card-premium-hover p-5 flex flex-col justify-between relative"
                  >
                    {isAdmin && (
                      <button
                        onClick={(e) => {
                          e.preventDefault();
                          e.stopPropagation();
                          setConfirmAction({
                            title: "Delete case?",
                            description: `Permanently delete “${c.title}” and its evidence, events, entities, and reports? The action is audit-logged.`,
                            label: "Delete case",
                            run: () => handleDeleteCase(c.id),
                          });
                        }}
                        title="Delete case (admin only)"
                        className="btn-press absolute top-3 right-3 p-1.5 text-[#b5b0a6] hover:text-[#8c3434] dark:hover:text-[#e3a6a6] hover:bg-[#fdf2f2] dark:hover:bg-[#2a1a1a] rounded-lg transition-colors z-10"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                    <div className="space-y-3">
                      <div className={`flex items-center justify-between ${isAdmin ? "pr-7" : ""}`}>
                        <span className="font-mono text-[11.5px] text-[#6d6961] dark:text-[#a5a198]">
                          {c.case_number}
                        </span>
                        <span className={`text-[11px] font-medium ${
                          c.status === "open"
                            ? "text-emerald-800 dark:text-emerald-300"
                            : "text-[#97928a]"
                        }`}>
                          {c.status}
                        </span>
                      </div>

                      <div>
                        <h3 className="text-[15.5px] font-semibold text-[#1c1b1a] dark:text-[#ecebe7] leading-snug">
                          {c.title}
                        </h3>
                        {c.description && (
                          <p className="text-[13px] text-[#6d6961] dark:text-[#a5a198] mt-1.5 line-clamp-2 leading-relaxed">
                            {c.description}
                          </p>
                        )}
                      </div>
                    </div>

                    <div className="mt-6 pt-3.5 hairline-t flex items-center justify-between text-[12.5px] text-[#97928a]">
                      <span>{new Date(c.created_at).toLocaleDateString()}</span>
                      <span className="flex items-center gap-1 text-[#0f4c81] dark:text-[#8db4d9] font-medium">
                        <span>Open</span>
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
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#191817]/40 backdrop-blur-sm fade-rise">
          <div ref={createDialogRef} role="dialog" aria-modal="true" aria-labelledby={createDialogTitleId} tabIndex={-1} className="relative w-full max-w-md glass-strong overflow-hidden flex flex-col fade-rise">
            <div className="px-6 py-4 hairline-b">
              <h3 id={createDialogTitleId} className="text-[16px] font-semibold text-[#1c1b1a] dark:text-[#ecebe7]">
                New investigation case
              </h3>
            </div>

            <form onSubmit={handleCreateCase} className="p-6 space-y-4">
              {createError && (
                <div className="p-3 rounded-lg bg-[#fdf2f2] dark:bg-[#2a1a1a] text-[13px] text-[#8c3434] dark:text-[#e3a6a6] border border-[#ecc8c8] dark:border-[#4a2a2a]">
                  {createError}
                </div>
              )}

              <label className="block space-y-1.5">
                <span className="text-[13px] font-medium text-[#1c1b1a] dark:text-[#ecebe7]">Case number</span>
                <input
                  type="text"
                  required
                  value={newCaseNumber}
                  onChange={(e) => setNewCaseNumber(e.target.value)}
                  className="w-full px-3.5 py-2.5 text-[14px] font-mono rounded-lg bg-white dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936] text-[#1c1b1a] dark:text-[#ecebe7]"
                />
              </label>

              <label className="block space-y-1.5">
                <span className="text-[13px] font-medium text-[#1c1b1a] dark:text-[#ecebe7]">Title</span>
                <input
                  type="text"
                  required
                  placeholder="e.g. Operation Aegis — Exfiltration"
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  className="w-full px-3.5 py-2.5 text-[14px] rounded-lg bg-white dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936] text-[#1c1b1a] dark:text-[#ecebe7]"
                />
              </label>

              <label className="block space-y-1.5">
                <span className="text-[13px] font-medium text-[#1c1b1a] dark:text-[#ecebe7]">Scope</span>
                <textarea
                  placeholder="Brief summary of allegations or incident scope…"
                  value={newDescription}
                  onChange={(e) => setNewDescription(e.target.value)}
                  rows={3}
                  className="w-full px-3.5 py-2.5 text-[14px] rounded-lg bg-white dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936] text-[#1c1b1a] dark:text-[#ecebe7]"
                />
              </label>

              <div className="flex justify-end gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => setCreateModalOpen(false)}
                  className="btn-press px-4 py-2 text-[13px] font-medium text-[#6d6961] dark:text-[#a5a198] bg-transparent border border-[#d8d4ca] dark:border-[#3a3936] rounded-lg hover:border-[#b5b0a6] transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating || !newTitle.trim()}
                  className="btn-press px-5 py-2 text-[13px] font-semibold text-white bg-[#0f4c81] hover:bg-[#0c3d68] rounded-lg transition-colors disabled:opacity-50"
                >
                  {creating ? "Creating…" : "Create case"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Admin password reset modal */}
      {resetTarget && (
        <ResetPasswordModal user={resetTarget} onClose={() => setResetTarget(null)} />
      )}

      {/* Admin broadcast modal */}
      {broadcastOpen && (
        <SendNotificationModal cases={cases} onClose={() => setBroadcastOpen(false)} />
      )}

      {confirmAction && (
        <ConfirmDialog
          title={confirmAction.title}
          description={confirmAction.description}
          confirmLabel={confirmAction.label}
          busy={confirmBusy}
          onCancel={() => setConfirmAction(null)}
          onConfirm={async () => {
            setConfirmBusy(true);
            try {
              await confirmAction.run();
              setConfirmAction(null);
            } finally {
              setConfirmBusy(false);
            }
          }}
        />
      )}
      {notice && <NoticeToast notice={notice} onClose={() => setNotice(null)} />}
    </div>
  );
}

"use client";

import React, { useEffect, useMemo, useState } from "react";
import { Loader2, Trash2, UserPlus, Users } from "lucide-react";
import { api } from "@/lib/api";
import { CaseMember, User } from "@/types";
import ConfirmDialog from "@/components/ConfirmDialog";

type MembershipRole = CaseMember["membership_role"];
const ASSIGNABLE_ROLES: MembershipRole[] = ["investigator", "reviewer", "approver", "viewer"];
const roleLabel = (role: MembershipRole) => role.replaceAll("_", " ");

export default function CaseMembersTab({
  caseId,
  canManage,
}: {
  caseId: string;
  canManage: boolean;
}) {
  const [members, setMembers] = useState<CaseMember[]>([]);
  const [directory, setDirectory] = useState<User[]>([]);
  const [selectedUser, setSelectedUser] = useState("");
  const [selectedRole, setSelectedRole] = useState<MembershipRole>("viewer");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [removeTarget, setRemoveTarget] = useState<CaseMember | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [memberRows, userRows] = await Promise.all([
        api.getCaseMembers(caseId),
        canManage ? api.getUserDirectory() : Promise.resolve({ users: [], total: 0 }),
      ]);
      setMembers(memberRows);
      setDirectory(userRows.users);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load case members.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, [caseId, canManage]);

  const candidates = useMemo(() => {
    const existing = new Set(members.map((member) => member.user_id));
    const requiredGlobalRole =
      selectedRole === "lead_investigator" ? "investigator" : selectedRole;
    return directory.filter(
      (user) =>
        !existing.has(user.id) &&
        (selectedRole === "viewer" || user.roles.includes(requiredGlobalRole))
    );
  }, [directory, members, selectedRole]);

  useEffect(() => {
    if (!candidates.some((user) => user.id === selectedUser)) {
      setSelectedUser(candidates[0]?.id ?? "");
    }
  }, [candidates, selectedUser]);

  const addMember = async () => {
    if (!selectedUser) return;
    setSaving(true);
    setError(null);
    try {
      await api.addCaseMember(caseId, selectedUser, selectedRole);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add the member.");
    } finally {
      setSaving(false);
    }
  };

  const changeRole = async (member: CaseMember, role: MembershipRole) => {
    setSaving(true);
    setError(null);
    try {
      await api.updateCaseMember(caseId, member.user_id, role);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update the member role.");
    } finally {
      setSaving(false);
    }
  };

  const removeMember = async (member: CaseMember) => {
    setSaving(true);
    setError(null);
    try {
      await api.removeCaseMember(caseId, member.user_id);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remove the member.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="card-premium overflow-hidden" aria-labelledby="case-members-heading">
      <div className="px-5 sm:px-6 py-4 hairline-b flex items-center gap-2">
        <Users aria-hidden="true" className="w-4 h-4 text-[#0f4c81] dark:text-[#8db4d9]" />
        <div>
          <h2 id="case-members-heading" className="text-sm font-semibold">
            Case members
          </h2>
          <p className="text-xs text-[#6d6961] dark:text-[#a5a198]">
            Case roles narrow global permissions and are enforced by the API.
          </p>
        </div>
      </div>

      {error && (
        <p role="alert" className="mx-5 sm:mx-6 mt-4 text-xs text-red-700 dark:text-red-300">
          {error}
        </p>
      )}

      <div className="px-5 sm:px-6 py-4 hairline-b grid sm:grid-cols-5 gap-3 text-[11.5px]">
        {[
          ["Lead investigator", "Owns the case and assigns the team"],
          ["Investigator", "Collects and processes evidence"],
          ["Reviewer", "Verifies NLP candidate events"],
          ["Approver", "Gives the final supervisor decision"],
          ["Viewer", "Read-only case access"],
        ].map(([role, detail]) => (
          <div key={role} className="rounded-lg bg-[#f6f5f1] dark:bg-[#232220] p-3">
            <p className="font-semibold">{role}</p>
            <p className="mt-1 text-[#6d6961] dark:text-[#a5a198] leading-snug">{detail}</p>
          </div>
        ))}
      </div>

      {canManage && (
        <div className="p-5 sm:p-6 hairline-b grid gap-3 sm:grid-cols-[1fr_160px_auto]">
          <label className="space-y-1">
            <span className="text-xs font-medium">Account</span>
            <select
              value={selectedUser}
              onChange={(event) => setSelectedUser(event.target.value)}
              className="w-full px-3 py-2.5 rounded-lg bg-white dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936] text-sm"
            >
              {candidates.length === 0 && <option value="">No eligible accounts</option>}
              {candidates.map((user) => (
                <option key={user.id} value={user.id}>
                  {user.full_name} — {user.email}
                </option>
              ))}
            </select>
          </label>
          <label className="space-y-1">
            <span className="text-xs font-medium">Case role</span>
            <select
              value={selectedRole}
              onChange={(event) => setSelectedRole(event.target.value as MembershipRole)}
              className="w-full px-3 py-2.5 rounded-lg bg-white dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936] text-sm capitalize"
            >
              {ASSIGNABLE_ROLES.map((role) => <option key={role} value={role}>{roleLabel(role)}</option>)}
            </select>
          </label>
          <button
            type="button"
            onClick={addMember}
            disabled={saving || !selectedUser}
            className="btn-press sm:self-end min-h-11 px-4 py-2.5 rounded-lg bg-[#0f4c81] dark:bg-[#8db4d9] text-white dark:text-[#111110] text-xs font-semibold disabled:opacity-50 inline-flex items-center justify-center gap-2"
          >
            {saving ? <Loader2 aria-hidden="true" className="w-4 h-4 animate-spin" /> : <UserPlus aria-hidden="true" className="w-4 h-4" />}
            Add member
          </button>
        </div>
      )}

      {loading ? (
        <div className="p-12 flex justify-center"><Loader2 aria-label="Loading members" className="w-5 h-5 animate-spin" /></div>
      ) : (
        <ul className="divide-y divide-[#e9e6de] dark:divide-[#262523]">
          {members.map((member) => (
            <li key={member.id} className="px-5 sm:px-6 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="min-w-0">
                <p className="text-sm font-medium truncate">{member.user_name}</p>
                <p className="text-xs font-mono text-[#97928a] truncate">{member.user_email}</p>
              </div>
              <div className="flex items-center gap-2">
                {canManage ? (
                  <select
                    aria-label={`Case role for ${member.user_name}`}
                    value={member.membership_role}
                    disabled={saving || member.membership_role === "lead_investigator"}
                    onChange={(event) => void changeRole(member, event.target.value as MembershipRole)}
                    className="min-h-10 px-3 rounded-lg bg-white dark:bg-[#1b1a19] border border-[#d8d4ca] dark:border-[#3a3936] text-xs capitalize"
                  >
                    {member.membership_role === "lead_investigator" && (
                      <option value="lead_investigator">lead investigator</option>
                    )}
                    {ASSIGNABLE_ROLES.map((role) => <option key={role} value={role}>{roleLabel(role)}</option>)}
                  </select>
                ) : (
                  <span className="text-xs capitalize text-[#6d6961] dark:text-[#a5a198]">{roleLabel(member.membership_role)}</span>
                )}
                {canManage && member.membership_role !== "lead_investigator" && (
                  <button
                    type="button"
                    onClick={() => setRemoveTarget(member)}
                    disabled={saving}
                    aria-label={`Remove ${member.user_name} from case`}
                    className="icon-button btn-press text-[#97928a] hover:text-red-700 dark:hover:text-red-300"
                  >
                    <Trash2 aria-hidden="true" className="w-4 h-4" />
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
      {removeTarget && (
        <ConfirmDialog
          title="Remove case member?"
          description={`Revoke ${removeTarget.user_name}’s access to this case? Their account and audit history remain intact.`}
          confirmLabel="Remove member"
          busy={saving}
          onCancel={() => setRemoveTarget(null)}
          onConfirm={async () => {
            await removeMember(removeTarget);
            setRemoveTarget(null);
          }}
        />
      )}
    </section>
  );
}

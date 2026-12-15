"use client";

import { useState } from "react";
import {
  Copy,
  Mail,
  ShieldAlert,
  Trash2,
  UserPlus,
  Users,
} from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Badge, Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { Input, Select } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeader";
import { Spinner } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useResource } from "@/lib/useResource";
import {
  cn,
  formatDate,
  getErrorMessage,
  initials,
  MANAGEABLE_ROLES,
  PLAN_LABELS,
  ROLE_LABELS,
} from "@/lib/utils";
import type { Invitation, InvitationCreated, Member, OrgRole, TeamOverview } from "@/types";

const ADMIN_ROLES: OrgRole[] = ["MARKETING_MANAGER", "CONTENT_CREATOR", "ANALYST"];

function roleTone(role: OrgRole): "brand" | "accent" | "success" | "warning" | "neutral" {
  switch (role) {
    case "OWNER":
      return "brand";
    case "ADMIN":
      return "accent";
    case "MARKETING_MANAGER":
      return "success";
    case "CONTENT_CREATOR":
      return "warning";
    default:
      return "neutral";
  }
}

export default function TeamPage() {
  const toast = useToast();
  const { user, selectedOrgId, selectedOrganization } = useAuth();
  const { data, loading, error, refresh } = useResource<TeamOverview>(
    selectedOrgId ? () => apiFetch<TeamOverview>(`/organizations/${selectedOrgId}/team`) : null,
    [selectedOrgId],
  );

  const [inviteOpen, setInviteOpen] = useState(false);
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState<OrgRole>("ANALYST");
  const [inviteError, setInviteError] = useState<string | null>(null);
  const [inviting, setInviting] = useState(false);
  const [inviteLink, setInviteLink] = useState<string | null>(null);

  const [updatingId, setUpdatingId] = useState<string | null>(null);
  const [removeTarget, setRemoveTarget] = useState<Member | null>(null);
  const [removing, setRemoving] = useState(false);
  const [cancelingId, setCancelingId] = useState<string | null>(null);

  const myRole = selectedOrganization?.role ?? null;
  const canManage = myRole === "OWNER" || myRole === "ADMIN";
  const invitableRoles = myRole === "OWNER" ? MANAGEABLE_ROLES : myRole === "ADMIN" ? ADMIN_ROLES : [];
  const memberLimit = data?.member_limit ?? 0;
  const atLimit = data ? data.members.length + data.invitations.length >= memberLimit : false;

  function canManageMember(member: Member): boolean {
    if (!myRole || !canManage) return false;
    if (member.user_id === user?.id) return false;
    if (member.role === "OWNER") return false;
    if (myRole === "OWNER") return true;
    return ADMIN_ROLES.includes(member.role);
  }

  function roleOptionsFor(member: Member): OrgRole[] {
    if (myRole === "OWNER") return MANAGEABLE_ROLES;
    if (myRole === "ADMIN" && ADMIN_ROLES.includes(member.role)) return ADMIN_ROLES;
    return [];
  }

  async function submitInvite(event: React.FormEvent) {
    event.preventDefault();
    if (!selectedOrgId) return;
    setInviteError(null);
    setInviting(true);
    try {
      const invitation = await apiFetch<InvitationCreated>(
        `/organizations/${selectedOrgId}/invitations`,
        { method: "POST", body: { email: inviteEmail, role: inviteRole } },
      );
      toast.success(`Invitation sent to ${invitation.email}.`, "Invitation created");
      setInviteOpen(false);
      setInviteEmail("");
      setInviteRole("ANALYST");
      setInviteLink(invitation.debug_invite_url ?? null);
      refresh();
    } catch (err) {
      setInviteError(getErrorMessage(err));
    } finally {
      setInviting(false);
    }
  }

  async function changeRole(member: Member, role: OrgRole) {
    if (!selectedOrgId) return;
    setUpdatingId(member.id);
    try {
      await apiFetch(`/organizations/${selectedOrgId}/members/${member.id}`, {
        method: "PATCH",
        body: { role },
      });
      toast.success(`${member.full_name} is now ${ROLE_LABELS[role]}.`);
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setUpdatingId(null);
    }
  }

  async function confirmRemove() {
    if (!selectedOrgId || !removeTarget) return;
    setRemoving(true);
    try {
      await apiFetch(`/organizations/${selectedOrgId}/members/${removeTarget.id}`, {
        method: "DELETE",
      });
      toast.success(`${removeTarget.full_name} was removed from the organization.`);
      setRemoveTarget(null);
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setRemoving(false);
    }
  }

  async function cancelInvitation(invitation: Invitation) {
    if (!selectedOrgId) return;
    setCancelingId(invitation.id);
    try {
      await apiFetch(`/organizations/${selectedOrgId}/invitations/${invitation.id}`, {
        method: "DELETE",
      });
      toast.success(`Invitation for ${invitation.email} cancelled.`);
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setCancelingId(null);
    }
  }

  async function copyInviteLink() {
    if (!inviteLink) return;
    try {
      await navigator.clipboard.writeText(inviteLink);
      toast.success("Invitation link copied to your clipboard.");
    } catch {
      toast.info("Select and copy the link manually from the banner.");
    }
  }

  if (!selectedOrgId) {
    return (
      <div>
        <PageHeader title="Team" />
        <Alert kind="info">Select an organization to manage its team.</Alert>
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Team"
        description="Invite teammates and control what each person can do."
        actions={
          canManage && invitableRoles.length > 0 ? (
            <Button
              onClick={() => {
                setInviteError(null);
                setInviteOpen(true);
              }}
              disabled={atLimit}
              title={atLimit ? "Your plan has reached its member limit" : undefined}
            >
              <UserPlus className="h-4 w-4" /> Invite teammate
            </Button>
          ) : null
        }
      />

      {!canManage ? (
        <Alert kind="info" className="mb-5">
          Your role is read-only for team management. Owners and administrators can invite or
          change members.
        </Alert>
      ) : null}

      {atLimit ? (
        <Alert kind="info" className="mb-5" title="Member limit reached">
          Your {data ? PLAN_LABELS[data.plan] : "current"} plan supports {memberLimit} team
          members. Owners can change plans on the Billing page through the labeled mock provider —
          no card is charged.
        </Alert>
      ) : null}

      {inviteLink ? (
        <Card className="mb-5 p-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0">
              <p className="text-sm font-semibold text-ink">Development invitation link</p>
              <p className="truncate text-xs text-ink-faint">{inviteLink}</p>
              <p className="mt-1 text-xs text-ink-muted">
                This is shown because the backend is running with the console email backend.
                Production builds send the link by email only.
              </p>
            </div>
            <div className="flex gap-2">
              <Button variant="secondary" size="sm" onClick={() => void copyInviteLink()}>
                <Copy className="h-3.5 w-3.5" /> Copy
              </Button>
              <Button variant="ghost" size="sm" onClick={() => setInviteLink(null)}>
                Dismiss
              </Button>
            </div>
          </div>
        </Card>
      ) : null}

      {error ? (
        <Alert kind="error" title="Could not load your team">
          {error}
        </Alert>
      ) : null}

      {loading && !data ? (
        <div className="flex justify-center py-16">
          <Spinner className="h-6 w-6 text-brand-400" />
        </div>
      ) : null}

      {data ? (
        <div className="space-y-6">
          <Card>
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-4">
              <div className="flex items-center gap-2">
                <Users className="h-4 w-4 text-ink-faint" />
                <h2 className="text-sm font-semibold text-ink">Members</h2>
                <Badge tone="neutral">
                  {data.members.length} / {memberLimit}
                </Badge>
              </div>
              <Badge tone="brand">{PLAN_LABELS[data.plan]} plan</Badge>
            </div>
            <ul className="divide-y divide-line">
              {data.members.map((member) => {
                const options = roleOptionsFor(member);
                const editable = canManageMember(member) && options.length > 0;
                return (
                  <li
                    key={member.id}
                    className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="flex min-w-0 items-center gap-3">
                      <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-brand-500/80 to-accent-500/80 text-xs font-bold text-white">
                        {initials(member.full_name)}
                      </span>
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <p className="truncate text-sm font-semibold text-ink">
                            {member.full_name}
                          </p>
                          {member.user_id === user?.id ? (
                            <Badge tone="accent">You</Badge>
                          ) : null}
                        </div>
                        <p className="truncate text-xs text-ink-faint">{member.email}</p>
                        <p className="mt-0.5 text-[11px] text-ink-faint">
                          Joined {formatDate(member.joined_at)}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-2 sm:shrink-0">
                      {editable ? (
                        <Select
                          aria-label={`Role for ${member.full_name}`}
                          value={member.role}
                          disabled={updatingId === member.id}
                          onChange={(event) => void changeRole(member, event.target.value as OrgRole)}
                          className="h-9 w-44 py-1.5 text-xs"
                        >
                          {options.map((role) => (
                            <option key={role} value={role}>
                              {ROLE_LABELS[role]}
                            </option>
                          ))}
                        </Select>
                      ) : (
                        <Badge tone={roleTone(member.role)}>{ROLE_LABELS[member.role]}</Badge>
                      )}
                      {canManageMember(member) ? (
                        <button
                          type="button"
                          onClick={() => setRemoveTarget(member)}
                          className="rounded-lg p-2 text-ink-faint transition hover:bg-rose-500/10 hover:text-rose-500"
                          aria-label={`Remove ${member.full_name}`}
                          title="Remove member"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      ) : null}
                    </div>
                  </li>
                );
              })}
            </ul>
          </Card>

          {canManage ? (
            <Card>
              <div className="flex items-center justify-between border-b border-line px-5 py-4">
                <div className="flex items-center gap-2">
                  <Mail className="h-4 w-4 text-ink-faint" />
                  <h2 className="text-sm font-semibold text-ink">Pending invitations</h2>
                  <Badge tone="neutral">{data.invitations.length}</Badge>
                </div>
              </div>
              {data.invitations.length === 0 ? (
                <div className="px-5 py-8">
                  <EmptyState
                    icon={Mail}
                    title="No pending invitations"
                    description="Invite teammates so they can help create and manage marketing content."
                    className="border-none bg-transparent py-4"
                  />
                </div>
              ) : (
                <ul className="divide-y divide-line">
                  {data.invitations.map((invitation) => (
                    <li
                      key={invitation.id}
                      className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div>
                        <p className="text-sm font-medium text-ink">{invitation.email}</p>
                        <p className="text-xs text-ink-faint">
                          {ROLE_LABELS[invitation.role]} · expires{" "}
                          {formatDate(invitation.expires_at)}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge tone="warning">Pending</Badge>
                        <button
                          type="button"
                          onClick={() => void cancelInvitation(invitation)}
                          disabled={cancelingId === invitation.id}
                          className={cn(
                            "rounded-lg px-2.5 py-1.5 text-xs font-semibold text-rose-500 transition hover:bg-rose-500/10",
                            cancelingId === invitation.id && "opacity-60",
                          )}
                        >
                          Cancel
                        </button>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          ) : null}
        </div>
      ) : null}

      <Modal
        open={inviteOpen}
        onClose={() => setInviteOpen(false)}
        title="Invite a teammate"
        description="They will receive an email invitation with an acceptance link."
      >
        {inviteError ? (
          <Alert kind="error" className="mb-4">
            {inviteError}
          </Alert>
        ) : null}
        <form onSubmit={submitInvite} className="space-y-4">
          <Input
            label="Email address"
            type="email"
            placeholder="teammate@company.com"
            value={inviteEmail}
            onChange={(event) => setInviteEmail(event.target.value)}
            required
          />
          <Select
            label="Role"
            value={inviteRole}
            onChange={(event) => setInviteRole(event.target.value as OrgRole)}
          >
            {invitableRoles.map((role) => (
              <option key={role} value={role}>
                {ROLE_LABELS[role]}
              </option>
            ))}
          </Select>
          <div className="flex justify-end gap-3 pt-2">
            <Button type="button" variant="ghost" onClick={() => setInviteOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={inviting}>
              Send invitation
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(removeTarget)}
        onClose={() => setRemoveTarget(null)}
        title="Remove member"
        description="They will lose access to this organization immediately."
      >
        <div className="flex items-start gap-3 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3.5 text-sm text-rose-700 dark:text-rose-200">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
          <p>
            Remove <strong>{removeTarget?.full_name}</strong> ({removeTarget?.email}) from{" "}
            {selectedOrganization?.name}? This cannot be undone.
          </p>
        </div>
        <div className="mt-5 flex justify-end gap-3">
          <Button variant="ghost" onClick={() => setRemoveTarget(null)}>
            Cancel
          </Button>
          <Button variant="danger" loading={removing} onClick={() => void confirmRemove()}>
            Remove member
          </Button>
        </div>
      </Modal>
    </div>
  );
}

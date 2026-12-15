"use client";

import { useState } from "react";
import Link from "next/link";
import {
  Building2,
  Search,
  ShieldCheck,
  Store,
  UserCheck,
  UserX,
  Users,
  X,
} from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Badge, Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Field";
import { PageHeader } from "@/components/ui/PageHeader";
import { Spinner } from "@/components/ui/Spinner";
import { StatCard } from "@/components/ui/StatCard";
import { useToast } from "@/components/ui/Toast";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useResource } from "@/lib/useResource";
import { formatDate, getErrorMessage, PLAN_LABELS } from "@/lib/utils";
import type {
  AdminOrganizationRow,
  AdminStats,
  AdminUserRow,
  Paginated,
} from "@/types";

const PAGE_SIZE = 8;

export default function AdminPage() {
  const toast = useToast();
  const { user, isReady } = useAuth();

  const [orgSearch, setOrgSearch] = useState("");
  const [orgQuery, setOrgQuery] = useState("");
  const [orgOffset, setOrgOffset] = useState(0);
  const [userSearch, setUserSearch] = useState("");
  const [userQuery, setUserQuery] = useState("");
  const [userOffset, setUserOffset] = useState(0);
  const [togglingId, setTogglingId] = useState<string | null>(null);

  const isSuperAdmin = user?.platform_role === "SUPER_ADMIN";

  const stats = useResource<AdminStats>(
    isSuperAdmin ? () => apiFetch<AdminStats>("/admin/stats") : null,
    [isSuperAdmin],
  );

  const organizations = useResource<Paginated<AdminOrganizationRow>>(
    isSuperAdmin
      ? () =>
          apiFetch<Paginated<AdminOrganizationRow>>(
            `/admin/organizations?limit=${PAGE_SIZE}&offset=${orgOffset}${
              orgQuery ? `&search=${encodeURIComponent(orgQuery)}` : ""
            }`,
          )
      : null,
    [isSuperAdmin, orgOffset, orgQuery],
  );

  const users = useResource<Paginated<AdminUserRow>>(
    isSuperAdmin
      ? () =>
          apiFetch<Paginated<AdminUserRow>>(
            `/admin/users?limit=${PAGE_SIZE}&offset=${userOffset}${
              userQuery ? `&search=${encodeURIComponent(userQuery)}` : ""
            }`,
          )
      : null,
    [isSuperAdmin, userOffset, userQuery],
  );

  if (!isReady) {
    return (
      <div className="flex justify-center py-20">
        <Spinner className="h-6 w-6 text-brand-400" />
      </div>
    );
  }

  if (!isSuperAdmin) {
    return (
      <div>
        <PageHeader title="Admin console" />
        <Card className="p-6">
          <div className="flex items-start gap-3">
            <ShieldCheck className="mt-0.5 h-5 w-5 text-rose-500" />
            <div>
              <h2 className="text-base font-semibold text-ink">Platform administrators only</h2>
              <p className="mt-1 text-sm text-ink-muted">
                Your account does not have permission to view the platform administration console.
              </p>
              <Link href="/dashboard" className="mt-4 inline-block">
                <Button variant="secondary" size="sm">
                  Back to dashboard
                </Button>
              </Link>
            </div>
          </div>
        </Card>
      </div>
    );
  }

  async function toggleUser(row: AdminUserRow) {
    setTogglingId(row.id);
    try {
      await apiFetch(`/admin/users/${row.id}/status`, {
        method: "PATCH",
        body: { is_active: !row.is_active },
      });
      toast.success(`${row.email} was ${row.is_active ? "disabled" : "enabled"}.`);
      users.refresh();
      stats.refresh();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setTogglingId(null);
    }
  }

  return (
    <div>
      <PageHeader
        title="Admin console"
        description="Platform-wide oversight for users and organizations."
        actions={<Badge tone="brand">Super administrator</Badge>}
      />

      {stats.error ? (
        <Alert kind="error" className="mb-5">
          {stats.error}
        </Alert>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Total users"
          value={stats.data ? String(stats.data.total_users) : "—"}
          hint={stats.data ? `${stats.data.active_users} active` : undefined}
          icon={Users}
        />
        <StatCard
          label="Organizations"
          value={stats.data ? String(stats.data.total_organizations) : "—"}
          hint={stats.data ? `${stats.data.total_members} memberships` : undefined}
          icon={Building2}
          tone="accent"
        />
        <StatCard
          label="Business profiles"
          value={stats.data ? String(stats.data.total_business_profiles) : "—"}
          icon={Store}
          tone="emerald"
        />
        <StatCard
          label="Active users"
          value={stats.data ? String(stats.data.active_users) : "—"}
          icon={UserCheck}
          tone="amber"
        />
      </div>

      <Card className="mt-6">
        <div className="flex flex-col gap-3 border-b border-line px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="text-sm font-semibold text-ink">Organizations</h2>
          <form
            className="flex w-full items-center gap-2 sm:w-auto"
            onSubmit={(event) => {
              event.preventDefault();
              setOrgOffset(0);
              setOrgQuery(orgSearch.trim());
            }}
          >
            <Input
              aria-label="Search organizations"
              placeholder="Search name or slug"
              value={orgSearch}
              onChange={(event) => setOrgSearch(event.target.value)}
              className="h-9 py-1.5 sm:w-56"
            />
            <Button type="submit" variant="secondary" size="sm">
              <Search className="h-3.5 w-3.5" /> Search
            </Button>
            {orgQuery ? (
              <button
                type="button"
                onClick={() => {
                  setOrgSearch("");
                  setOrgQuery("");
                  setOrgOffset(0);
                }}
                className="rounded-lg p-1.5 text-ink-faint hover:bg-surface-muted"
                aria-label="Clear organization search"
              >
                <X className="h-4 w-4" />
              </button>
            ) : null}
          </form>
        </div>

        {organizations.loading && !organizations.data ? (
          <div className="flex justify-center py-10">
            <Spinner className="h-5 w-5 text-brand-400" />
          </div>
        ) : organizations.error ? (
          <p className="px-5 py-4 text-sm text-rose-500">{organizations.error}</p>
        ) : organizations.data ? (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-left text-sm">
                <thead>
                  <tr className="border-b border-line text-xs uppercase tracking-wider text-ink-faint">
                    <th className="px-5 py-3 font-medium">Organization</th>
                    <th className="px-5 py-3 font-medium">Plan</th>
                    <th className="px-5 py-3 font-medium">Country</th>
                    <th className="px-5 py-3 font-medium">Members</th>
                    <th className="px-5 py-3 font-medium">Profiles</th>
                    <th className="px-5 py-3 font-medium">Created</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {organizations.data.items.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-5 py-8 text-center text-ink-muted">
                        No organizations match this search.
                      </td>
                    </tr>
                  ) : (
                    organizations.data.items.map((row) => (
                      <tr key={row.id}>
                        <td className="px-5 py-3">
                          <p className="font-medium text-ink">{row.name}</p>
                          <p className="text-xs text-ink-faint">{row.slug}</p>
                        </td>
                        <td className="px-5 py-3">
                          <Badge tone="brand">{PLAN_LABELS[row.plan]}</Badge>
                        </td>
                        <td className="px-5 py-3 text-ink-muted">{row.country}</td>
                        <td className="px-5 py-3 text-ink-muted">{row.member_count}</td>
                        <td className="px-5 py-3 text-ink-muted">{row.business_profile_count}</td>
                        <td className="px-5 py-3 text-ink-muted">{formatDate(row.created_at)}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
            <Pagination
              offset={orgOffset}
              total={organizations.data.total}
              onChange={setOrgOffset}
            />
          </>
        ) : null}
      </Card>

      <Card className="mt-6">
        <div className="flex flex-col gap-3 border-b border-line px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="text-sm font-semibold text-ink">Users</h2>
          <form
            className="flex w-full items-center gap-2 sm:w-auto"
            onSubmit={(event) => {
              event.preventDefault();
              setUserOffset(0);
              setUserQuery(userSearch.trim());
            }}
          >
            <Input
              aria-label="Search users"
              placeholder="Search name or email"
              value={userSearch}
              onChange={(event) => setUserSearch(event.target.value)}
              className="h-9 py-1.5 sm:w-56"
            />
            <Button type="submit" variant="secondary" size="sm">
              <Search className="h-3.5 w-3.5" /> Search
            </Button>
            {userQuery ? (
              <button
                type="button"
                onClick={() => {
                  setUserSearch("");
                  setUserQuery("");
                  setUserOffset(0);
                }}
                className="rounded-lg p-1.5 text-ink-faint hover:bg-surface-muted"
                aria-label="Clear user search"
              >
                <X className="h-4 w-4" />
              </button>
            ) : null}
          </form>
        </div>

        {users.loading && !users.data ? (
          <div className="flex justify-center py-10">
            <Spinner className="h-5 w-5 text-brand-400" />
          </div>
        ) : users.error ? (
          <p className="px-5 py-4 text-sm text-rose-500">{users.error}</p>
        ) : users.data ? (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[760px] text-left text-sm">
                <thead>
                  <tr className="border-b border-line text-xs uppercase tracking-wider text-ink-faint">
                    <th className="px-5 py-3 font-medium">User</th>
                    <th className="px-5 py-3 font-medium">Role</th>
                    <th className="px-5 py-3 font-medium">Email</th>
                    <th className="px-5 py-3 font-medium">Status</th>
                    <th className="px-5 py-3 font-medium">Joined</th>
                    <th className="px-5 py-3 text-right font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {users.data.items.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-5 py-8 text-center text-ink-muted">
                        No users match this search.
                      </td>
                    </tr>
                  ) : (
                    users.data.items.map((row) => (
                      <tr key={row.id}>
                        <td className="px-5 py-3">
                          <p className="font-medium text-ink">{row.full_name}</p>
                          <p className="text-xs text-ink-faint">{row.email}</p>
                        </td>
                        <td className="px-5 py-3">
                          <Badge tone={row.platform_role === "SUPER_ADMIN" ? "brand" : "neutral"}>
                            {row.platform_role === "SUPER_ADMIN" ? "Super admin" : "User"}
                          </Badge>
                        </td>
                        <td className="px-5 py-3">
                          {row.email_verified ? (
                            <Badge tone="success">Verified</Badge>
                          ) : (
                            <Badge tone="warning">Unverified</Badge>
                          )}
                        </td>
                        <td className="px-5 py-3">
                          {row.is_active ? (
                            <Badge tone="success">Active</Badge>
                          ) : (
                            <Badge tone="danger">Disabled</Badge>
                          )}
                        </td>
                        <td className="px-5 py-3 text-ink-muted">{formatDate(row.created_at)}</td>
                        <td className="px-5 py-3 text-right">
                          {row.id === user?.id ? (
                            <span className="text-xs text-ink-faint">Current account</span>
                          ) : (
                            <Button
                              variant={row.is_active ? "ghost" : "secondary"}
                              size="sm"
                              loading={togglingId === row.id}
                              onClick={() => void toggleUser(row)}
                            >
                              {row.is_active ? (
                                <>
                                  <UserX className="h-3.5 w-3.5" /> Disable
                                </>
                              ) : (
                                <>
                                  <UserCheck className="h-3.5 w-3.5" /> Enable
                                </>
                              )}
                            </Button>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
            <Pagination
              offset={userOffset}
              total={users.data.total}
              onChange={setUserOffset}
            />
          </>
        ) : null}
      </Card>
    </div>
  );
}

function Pagination({
  offset,
  total,
  onChange,
}: {
  offset: number;
  total: number;
  onChange: (offset: number) => void;
}) {
  const start = total === 0 ? 0 : offset + 1;
  const end = Math.min(offset + PAGE_SIZE, total);
  return (
    <div className="flex items-center justify-between gap-3 border-t border-line px-5 py-3 text-xs text-ink-muted">
      <span>
        Showing {start}–{end} of {total}
      </span>
      <div className="flex gap-2">
        <Button
          variant="secondary"
          size="sm"
          disabled={offset === 0}
          onClick={() => onChange(Math.max(0, offset - PAGE_SIZE))}
        >
          Previous
        </Button>
        <Button
          variant="secondary"
          size="sm"
          disabled={end >= total}
          onClick={() => onChange(offset + PAGE_SIZE)}
        >
          Next
        </Button>
      </div>
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";
import { Building2, Globe2, Save, ShieldCheck } from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Badge, Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Input, Select, Textarea } from "@/components/ui/Field";
import { PageHeader } from "@/components/ui/PageHeader";
import { Spinner } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useResource } from "@/lib/useResource";
import {
  COUNTRIES,
  formatDateTime,
  getErrorMessage,
  humanizeAction,
  PLAN_LABELS,
  PLAN_LIMITS,
  ROLE_LABELS,
  TIMEZONES,
} from "@/lib/utils";
import type { AuditLogEntry, Organization, Paginated } from "@/types";

export default function OrganizationSettingsPage() {
  const toast = useToast();
  const { selectedOrgId, refreshMe } = useAuth();
  const { data, loading, error, refresh } = useResource<Organization>(
    selectedOrgId
      ? () => apiFetch<Organization>(`/organizations/${selectedOrgId}`)
      : null,
    [selectedOrgId],
  );

  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [website, setWebsite] = useState("");
  const [country, setCountry] = useState("RW");
  const [timezone, setTimezone] = useState("Africa/Kigali");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  const canEdit = data ? data.role === "OWNER" || data.role === "ADMIN" : false;
  const canViewAudit = data ? data.role === "OWNER" || data.role === "ADMIN" : false;

  const audit = useResource<Paginated<AuditLogEntry>>(
    selectedOrgId && canViewAudit
      ? () => apiFetch<Paginated<AuditLogEntry>>(`/organizations/${selectedOrgId}/audit-logs?limit=8`)
      : null,
    [selectedOrgId, canViewAudit],
  );

  useEffect(() => {
    if (!data) return;
    setName(data.name);
    setDescription(data.description ?? "");
    setWebsite(data.website ?? "");
    setCountry(data.country);
    setTimezone(data.timezone);
  }, [data]);

  async function handleSave(event: React.FormEvent) {
    event.preventDefault();
    if (!selectedOrgId) return;
    setSaveError(null);
    setSaving(true);
    try {
      await apiFetch<Organization>(`/organizations/${selectedOrgId}`, {
        method: "PATCH",
        body: {
          name,
          description: description || null,
          website: website || null,
          country,
          timezone,
        },
      });
      toast.success("Organization settings updated.");
      refresh();
      await refreshMe().catch(() => undefined);
    } catch (err) {
      setSaveError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  if (!selectedOrgId) {
    return (
      <div>
        <PageHeader title="Organization" />
        <Alert kind="info">Select an organization to manage its settings.</Alert>
      </div>
    );
  }

  if (loading && !data) {
    return (
      <div className="flex justify-center py-20">
        <Spinner className="h-6 w-6 text-brand-400" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <div>
        <PageHeader title="Organization" />
        <Alert kind="error" title="Could not load organization">
          {error ?? "Please try again."}
        </Alert>
      </div>
    );
  }

  const limits = PLAN_LIMITS[data.plan];

  return (
    <div>
      <PageHeader
        title="Organization settings"
        description="Manage the shared identity for this workspace."
        actions={
          <>
            <Badge tone="brand">{PLAN_LABELS[data.plan]} plan</Badge>
            {data.role ? <Badge tone="neutral">{ROLE_LABELS[data.role]}</Badge> : null}
          </>
        }
      />

      {!canEdit ? (
        <Alert kind="info" className="mb-5">
          Only owners and administrators can change organization settings. You have read-only
          access.
        </Alert>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-5 lg:col-span-2">
          <div className="flex items-center gap-2">
            <Building2 className="h-4 w-4 text-ink-faint" />
            <h2 className="text-sm font-semibold text-ink">General information</h2>
          </div>

          {saveError ? (
            <Alert kind="error" className="mt-4">
              {saveError}
            </Alert>
          ) : null}

          <form onSubmit={handleSave} className="mt-4 space-y-4">
            <Input
              label="Organization name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              disabled={!canEdit}
              required
            />
            <Input
              label="Workspace URL slug"
              value={data.slug}
              disabled
              hint="The workspace slug stays fixed so links remain stable."
            />
            <Textarea
              label="Description"
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              disabled={!canEdit}
              placeholder="A short description of this organization."
            />
            <Input
              label="Website"
              type="url"
              value={website}
              onChange={(event) => setWebsite(event.target.value)}
              disabled={!canEdit}
              placeholder="https://company.com"
            />
            <div className="grid gap-4 sm:grid-cols-2">
              <Select
                label="Country"
                value={country}
                onChange={(event) => setCountry(event.target.value)}
                disabled={!canEdit}
              >
                {COUNTRIES.map((item) => (
                  <option key={item.code} value={item.code}>
                    {item.name}
                  </option>
                ))}
              </Select>
              <Select
                label="Timezone"
                value={timezone}
                onChange={(event) => setTimezone(event.target.value)}
                disabled={!canEdit}
              >
                {TIMEZONES.map((zone) => (
                  <option key={zone} value={zone}>
                    {zone}
                  </option>
                ))}
              </Select>
            </div>

            {canEdit ? (
              <div className="flex justify-end pt-2">
                <Button type="submit" loading={saving}>
                  <Save className="h-4 w-4" /> Save changes
                </Button>
              </div>
            ) : null}
          </form>
        </Card>

        <div className="space-y-5">
          <Card className="p-5">
            <div className="flex items-center gap-2">
              <Globe2 className="h-4 w-4 text-ink-faint" />
              <h2 className="text-sm font-semibold text-ink">Plan & usage</h2>
            </div>
            <p className="mt-2 text-2xl font-bold text-ink">{PLAN_LABELS[data.plan]}</p>
            <p className="text-xs text-ink-muted">
              Owners change plans on the Billing page through the labeled mock provider — no card
              is charged.
            </p>
            <ul className="mt-4 space-y-2 text-sm text-ink-muted">
              <li className="flex items-center justify-between rounded-lg bg-surface-muted/50 px-3 py-2">
                <span>Team members</span>
                <span className="font-semibold text-ink">
                  {data.member_count} / {limits.team_members}
                </span>
              </li>
              <li className="flex items-center justify-between rounded-lg bg-surface-muted/50 px-3 py-2">
                <span>Business profiles</span>
                <span className="font-semibold text-ink">
                  {data.business_profile_count} / {limits.business_profiles}
                </span>
              </li>
              <li className="flex items-center justify-between rounded-lg bg-surface-muted/50 px-3 py-2">
                <span>Social accounts</span>
                <span className="font-semibold text-ink">0 / {limits.social_accounts}</span>
              </li>
            </ul>
          </Card>

          <Card className="p-5">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-ink-faint" />
              <h2 className="text-sm font-semibold text-ink">Data isolation</h2>
            </div>
            <p className="mt-2 text-sm leading-6 text-ink-muted">
              Every record in this workspace is scoped to this organization. Members of other
              organizations cannot read or modify your data.
            </p>
          </Card>
        </div>
      </div>

      {canViewAudit ? (
        <Card className="mt-6">
          <div className="flex items-center justify-between border-b border-line px-5 py-4">
            <h2 className="text-sm font-semibold text-ink">Recent activity</h2>
            {audit.loading ? <Spinner className="h-4 w-4 text-brand-400" /> : null}
          </div>
          {audit.error ? (
            <p className="px-5 py-4 text-sm text-rose-500">{audit.error}</p>
          ) : audit.data && audit.data.items.length > 0 ? (
            <ul className="divide-y divide-line">
              {audit.data.items.map((entry) => (
                <li key={entry.id} className="flex items-start justify-between gap-4 px-5 py-3">
                  <div>
                    <p className="text-sm font-medium text-ink">{humanizeAction(entry.action)}</p>
                    <p className="text-xs text-ink-faint">
                      {entry.resource_type ?? "workspace"}
                      {entry.resource_id ? ` · ${entry.resource_id.slice(0, 8)}` : ""}
                    </p>
                  </div>
                  <span className="shrink-0 text-xs text-ink-faint">
                    {formatDateTime(entry.created_at)}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="px-5 py-4 text-sm text-ink-muted">No activity recorded yet.</p>
          )}
        </Card>
      ) : null}
    </div>
  );
}

"use client";

import { useMemo, useState } from "react";
import {
  CheckCircle2,
  ChevronRight,
  Megaphone,
  Pencil,
  Plus,
  Search,
  Trash2,
  X,
} from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Badge, Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { Input, Select, Textarea } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeader";
import { Spinner } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";
import { PLATFORM_LABELS } from "@/lib/ads";
import { formatCompactNumber, formatPercent } from "@/lib/analytics";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  CAMPAIGN_OBJECTIVE_LABELS,
  CAMPAIGN_OBJECTIVES,
  CAMPAIGN_STATUSES,
  CAMPAIGN_STATUS_LABELS,
  CAMPAIGN_STATUS_TONES,
  formatMoney,
} from "@/lib/campaigns";
import { canManageMarketing } from "@/lib/plans";
import { PUBLISHING_STATUS_LABELS } from "@/lib/publishing";
import { useResource } from "@/lib/useResource";
import { formatDate, getErrorMessage } from "@/lib/utils";
import type {
  Campaign,
  CampaignDetail,
  CampaignObjective,
  CampaignStatus,
  PublishingJob,
} from "@/types";

interface CampaignsData {
  campaigns: Campaign[];
  details: CampaignDetail[];
}

interface CampaignFormState {
  name: string;
  objective: CampaignObjective;
  status: CampaignStatus;
  start_date: string;
  end_date: string;
  target_audience: string;
  product_summary: string;
  budget: string;
  currency: string;
  notes: string;
}

function toDateInput(date: Date): string {
  return date.toISOString().slice(0, 10);
}

function emptyForm(): CampaignFormState {
  const today = new Date();
  const end = new Date(Date.now() + 14 * 24 * 60 * 60 * 1000);
  return {
    name: "",
    objective: "AWARENESS",
    status: "DRAFT",
    start_date: toDateInput(today),
    end_date: toDateInput(end),
    target_audience: "",
    product_summary: "",
    budget: "",
    currency: "RWF",
    notes: "",
  };
}

function formFromCampaign(campaign: Campaign): CampaignFormState {
  return {
    name: campaign.name,
    objective: campaign.objective,
    status: campaign.status,
    start_date: campaign.start_date,
    end_date: campaign.end_date,
    target_audience: campaign.target_audience,
    product_summary: campaign.product_summary ?? "",
    budget:
      campaign.budget_cents !== null ? String(campaign.budget_cents / 100) : "",
    currency: campaign.currency,
    notes: campaign.notes ?? "",
  };
}

export default function CampaignsPage() {
  const toast = useToast();
  const { selectedOrgId, selectedOrganization } = useAuth();
  const canManage = canManageMarketing(selectedOrganization?.role);

  const [statusFilter, setStatusFilter] = useState<CampaignStatus | "">("");
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Campaign | null>(null);
  const [form, setForm] = useState<CampaignFormState>(emptyForm);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<CampaignDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [jobs, setJobs] = useState<PublishingJob[] | null>(null);
  const [attachJobId, setAttachJobId] = useState("");
  const [attaching, setAttaching] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const query = useMemo(() => {
    const params = new URLSearchParams();
    if (statusFilter) params.set("status", statusFilter);
    if (search) params.set("q", search);
    return params.toString();
  }, [statusFilter, search]);

  const { data, loading, error, refresh } = useResource<CampaignsData>(
    selectedOrgId
      ? async () => {
          const base = `/organizations/${selectedOrgId}/campaigns`;
          const campaigns = await apiFetch<Campaign[]>(`${base}${query ? `?${query}` : ""}`);
          const details = await Promise.all(
            campaigns.slice(0, 25).map((campaign) =>
              apiFetch<CampaignDetail>(`${base}/${campaign.id}`),
            ),
          );
          return { campaigns, details };
        }
      : null,
    [selectedOrgId, query],
  );

  function openCreate() {
    setEditing(null);
    setForm(emptyForm());
    setFormError(null);
    setFormOpen(true);
  }

  function openEdit(campaign: Campaign) {
    setEditing(campaign);
    setForm(formFromCampaign(campaign));
    setFormError(null);
    setFormOpen(true);
  }

  async function submitForm(event: React.FormEvent) {
    event.preventDefault();
    if (!selectedOrgId) return;
    setFormError(null);
    if (form.end_date < form.start_date) {
      setFormError("The end date must be on or after the start date.");
      return;
    }
    const payload = {
      name: form.name.trim(),
      objective: form.objective,
      status: form.status,
      start_date: form.start_date,
      end_date: form.end_date,
      target_audience: form.target_audience.trim(),
      product_summary: form.product_summary.trim() || null,
      budget_cents: form.budget ? Math.round(Number(form.budget) * 100) : null,
      currency: form.currency.toUpperCase(),
      notes: form.notes.trim() || null,
    };
    setSaving(true);
    try {
      if (editing) {
        await apiFetch<Campaign>(
          `/organizations/${selectedOrgId}/campaigns/${editing.id}`,
          { method: "PATCH", body: payload },
        );
        toast.success("Campaign updated.");
      } else {
        await apiFetch<Campaign>(`/organizations/${selectedOrgId}/campaigns`, {
          method: "POST",
          body: payload,
        });
        toast.success("Campaign created.");
      }
      setFormOpen(false);
      refresh();
    } catch (err) {
      setFormError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  async function openDetail(campaignId: string) {
    if (!selectedOrgId) return;
    setSelectedId(campaignId);
    setDetail(null);
    setAttachJobId("");
    setDetailLoading(true);
    try {
      const [campaignDetail, jobList] = await Promise.all([
        apiFetch<CampaignDetail>(
          `/organizations/${selectedOrgId}/campaigns/${campaignId}`,
        ),
        apiFetch<PublishingJob[]>(
          `/organizations/${selectedOrgId}/publishing-jobs`,
        ),
      ]);
      setDetail(campaignDetail);
      setJobs(jobList);
    } catch (err) {
      toast.error(getErrorMessage(err), "Could not load campaign");
      setSelectedId(null);
    } finally {
      setDetailLoading(false);
    }
  }

  async function attachPost() {
    if (!selectedOrgId || !detail || !attachJobId) return;
    setAttaching(true);
    try {
      const updated = await apiFetch<CampaignDetail>(
        `/organizations/${selectedOrgId}/campaigns/${detail.id}/posts`,
        { method: "POST", body: { publishing_job_id: attachJobId } },
      );
      setDetail(updated);
      setAttachJobId("");
      toast.success("Post attached to campaign.");
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err), "Could not attach post");
    } finally {
      setAttaching(false);
    }
  }

  async function detachPost(jobId: string) {
    if (!selectedOrgId || !detail) return;
    setAttaching(true);
    try {
      const updated = await apiFetch<CampaignDetail>(
        `/organizations/${selectedOrgId}/campaigns/${detail.id}/posts/${jobId}`,
        { method: "DELETE" },
      );
      setDetail(updated);
      toast.success("Post detached from campaign.");
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err), "Could not detach post");
    } finally {
      setAttaching(false);
    }
  }

  async function deleteCampaign() {
    if (!selectedOrgId || !detail) return;
    setDeleting(true);
    try {
      await apiFetch<{ message: string }>(
        `/organizations/${selectedOrgId}/campaigns/${detail.id}`,
        { method: "DELETE" },
      );
      toast.success("Campaign deleted.");
      setDeleteOpen(false);
      setSelectedId(null);
      setDetail(null);
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err), "Could not delete campaign");
    } finally {
      setDeleting(false);
    }
  }

  const availableJobs = (jobs ?? []).filter(
    (job) => !(detail?.posts ?? []).some((post) => post.job_id === job.id),
  );

  if (!selectedOrgId) {
    return (
      <div>
        <PageHeader title="Campaigns" />
        <Alert kind="info">Select an organization to manage campaigns.</Alert>
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Campaign Management"
        description="Plan campaigns with objectives and dates, attach published posts and compare real results."
        actions={
          canManage ? (
            <Button onClick={openCreate}>
              <Plus className="h-4 w-4" /> New campaign
            </Button>
          ) : (
            <Badge tone="neutral">Read-only role</Badge>
          )
        }
      />

      {error ? (
        <Alert kind="error" title="Could not load campaigns">
          {error}
        </Alert>
      ) : null}

      <Card className="mb-6 flex flex-col gap-3 p-4 sm:flex-row sm:items-end">
        <div className="flex-1">
          <Input
            label="Search"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") setSearch(searchInput.trim());
            }}
            placeholder="Campaign name or audience"
          />
        </div>
        <div className="w-full sm:w-44">
          <Select
            label="Status"
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value as CampaignStatus | "")}
          >
            <option value="">All statuses</option>
            {CAMPAIGN_STATUSES.map((item) => (
              <option key={item} value={item}>
                {CAMPAIGN_STATUS_LABELS[item]}
              </option>
            ))}
          </Select>
        </div>
        <Button variant="secondary" onClick={() => setSearch(searchInput.trim())}>
          <Search className="h-4 w-4" /> Filter
        </Button>
      </Card>

      {loading && !data ? (
        <div className="flex justify-center py-16">
          <Spinner className="h-6 w-6 text-brand-400" />
        </div>
      ) : null}

      {data && data.campaigns.length === 0 ? (
        <Card>
          <EmptyState
            icon={Megaphone}
            title="No campaigns yet"
            description="Create a campaign to group related posts, define an objective and track combined performance."
            action={
              canManage ? (
                <Button onClick={openCreate}>
                  <Plus className="h-4 w-4" /> Create campaign
                </Button>
              ) : undefined
            }
            className="border-none bg-transparent"
          />
        </Card>
      ) : null}

      {data && data.campaigns.length > 0 ? (
        <>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {data.campaigns.map((campaign) => {
              const full = data.details.find((item) => item.id === campaign.id);
              return (
                <Card key={campaign.id} className="flex flex-col p-5">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="truncate text-base font-semibold text-ink">{campaign.name}</p>
                      <p className="mt-0.5 text-xs text-ink-muted">
                        {CAMPAIGN_OBJECTIVE_LABELS[campaign.objective]} ·{" "}
                        {formatDate(campaign.start_date)} – {formatDate(campaign.end_date)}
                      </p>
                    </div>
                    <Badge tone={CAMPAIGN_STATUS_TONES[campaign.status]}>
                      {CAMPAIGN_STATUS_LABELS[campaign.status]}
                    </Badge>
                  </div>
                  <p className="mt-3 line-clamp-2 text-sm text-ink-muted">
                    {campaign.product_summary || campaign.target_audience}
                  </p>
                  <div className="mt-3 grid grid-cols-3 gap-2 rounded-xl border border-line bg-surface-muted/30 p-2.5 text-center">
                    <div>
                      <p className="text-[10px] uppercase tracking-wide text-ink-faint">Posts</p>
                      <p className="text-sm font-semibold text-ink">{campaign.post_count}</p>
                    </div>
                    <div>
                      <p className="text-[10px] uppercase tracking-wide text-ink-faint">Reach</p>
                      <p className="text-sm font-semibold text-ink">
                        {formatCompactNumber(full?.results.totals.reach ?? null)}
                      </p>
                    </div>
                    <div>
                      <p className="text-[10px] uppercase tracking-wide text-ink-faint">Rate</p>
                      <p className="text-sm font-semibold text-ink">
                        {formatPercent(full?.results.engagement_rate ?? null)}
                      </p>
                    </div>
                  </div>
                  <div className="mt-4 flex items-center justify-between gap-2">
                    <p className="text-xs text-ink-faint">
                      {campaign.budget_cents !== null
                        ? formatMoney(campaign.budget_cents, campaign.currency)
                        : "No budget set"}
                    </p>
                    <Button size="sm" variant="secondary" onClick={() => void openDetail(campaign.id)}>
                      Open <ChevronRight className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </Card>
              );
            })}
          </div>

          <Card className="mt-6 overflow-hidden">
            <div className="border-b border-line px-5 py-4">
              <h2 className="text-base font-semibold text-ink">Compare performance</h2>
              <p className="text-xs text-ink-muted">
                Results are aggregated from attached posts. Paid ad spend is not included.
              </p>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-sm">
                <thead className="bg-surface-muted/40 text-left text-xs uppercase tracking-wide text-ink-faint">
                  <tr>
                    <th className="px-5 py-2.5 font-semibold">Campaign</th>
                    <th className="px-3 py-2.5 font-semibold">Status</th>
                    <th className="px-3 py-2.5 font-semibold">Posts</th>
                    <th className="px-3 py-2.5 font-semibold">Published</th>
                    <th className="px-3 py-2.5 font-semibold">Reach</th>
                    <th className="px-3 py-2.5 font-semibold">Engagements</th>
                    <th className="px-5 py-2.5 font-semibold">Rate</th>
                  </tr>
                </thead>
                <tbody>
                  {data.details.map((item) => (
                    <tr key={item.id} className="border-t border-line/70">
                      <td className="px-5 py-3">
                        <button
                          type="button"
                          className="font-medium text-ink hover:text-brand-600 dark:hover:text-brand-300"
                          onClick={() => void openDetail(item.id)}
                        >
                          {item.name}
                        </button>
                      </td>
                      <td className="px-3 py-3">
                        <Badge tone={CAMPAIGN_STATUS_TONES[item.status]}>
                          {CAMPAIGN_STATUS_LABELS[item.status]}
                        </Badge>
                      </td>
                      <td className="px-3 py-3 text-ink-muted">{item.results.posts_count}</td>
                      <td className="px-3 py-3 text-ink-muted">{item.results.published_count}</td>
                      <td className="px-3 py-3 text-ink-muted">
                        {formatCompactNumber(item.results.totals.reach)}
                      </td>
                      <td className="px-3 py-3 text-ink-muted">
                        {formatCompactNumber(item.results.totals.engagements)}
                      </td>
                      <td className="px-5 py-3 text-ink-muted">
                        {formatPercent(item.results.engagement_rate)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      ) : null}

      <Modal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editing ? "Edit campaign" : "New campaign"}
        description="Campaigns group posts around one objective and date range."
        widthClassName="max-w-2xl"
        footer={
          <>
            <Button variant="secondary" onClick={() => setFormOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" form="campaign-form" loading={saving}>
              {editing ? "Save changes" : "Create campaign"}
            </Button>
          </>
        }
      >
        <form id="campaign-form" className="space-y-4" onSubmit={submitForm}>
          {formError ? <Alert kind="error">{formError}</Alert> : null}
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Campaign name"
              value={form.name}
              onChange={(event) => setForm((current) => ({ ...current, name: event.target.value }))}
              required
              minLength={2}
              maxLength={200}
            />
            <Select
              label="Objective"
              value={form.objective}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  objective: event.target.value as CampaignObjective,
                }))
              }
            >
              {CAMPAIGN_OBJECTIVES.map((objective) => (
                <option key={objective} value={objective}>
                  {CAMPAIGN_OBJECTIVE_LABELS[objective]}
                </option>
              ))}
            </Select>
            <Input
              label="Start date"
              type="date"
              value={form.start_date}
              onChange={(event) =>
                setForm((current) => ({ ...current, start_date: event.target.value }))
              }
              required
            />
            <Input
              label="End date"
              type="date"
              value={form.end_date}
              onChange={(event) =>
                setForm((current) => ({ ...current, end_date: event.target.value }))
              }
              required
            />
            <Select
              label="Status"
              value={form.status}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  status: event.target.value as CampaignStatus,
                }))
              }
            >
              {CAMPAIGN_STATUSES.map((status) => (
                <option key={status} value={status}>
                  {CAMPAIGN_STATUS_LABELS[status]}
                </option>
              ))}
            </Select>
            <div className="grid grid-cols-[1fr_7rem] gap-2">
              <Input
                label="Budget"
                type="number"
                min="0"
                step="0.01"
                value={form.budget}
                onChange={(event) =>
                  setForm((current) => ({ ...current, budget: event.target.value }))
                }
                placeholder="Optional"
              />
              <Select
                label="Currency"
                value={form.currency}
                onChange={(event) =>
                  setForm((current) => ({ ...current, currency: event.target.value }))
                }
              >
                {["RWF", "USD", "KES", "UGX", "TZS", "EUR"].map((currency) => (
                  <option key={currency} value={currency}>
                    {currency}
                  </option>
                ))}
              </Select>
            </div>
          </div>
          <Input
            label="Target audience"
            value={form.target_audience}
            onChange={(event) =>
              setForm((current) => ({ ...current, target_audience: event.target.value }))
            }
            required
            minLength={2}
            maxLength={300}
          />
          <Textarea
            label="Product summary"
            value={form.product_summary}
            onChange={(event) =>
              setForm((current) => ({ ...current, product_summary: event.target.value }))
            }
            rows={2}
            maxLength={2000}
          />
          <Textarea
            label="Notes"
            value={form.notes}
            onChange={(event) => setForm((current) => ({ ...current, notes: event.target.value }))}
            rows={2}
            maxLength={2000}
          />
        </form>
      </Modal>

      <Modal
        open={Boolean(selectedId)}
        onClose={() => {
          setSelectedId(null);
          setDetail(null);
        }}
        title={detail?.name ?? "Campaign"}
        description={
          detail
            ? `${CAMPAIGN_OBJECTIVE_LABELS[detail.objective]} · ${formatDate(
                detail.start_date,
              )} – ${formatDate(detail.end_date)}`
            : undefined
        }
        widthClassName="max-w-3xl"
        footer={
          detail && canManage ? (
            <>
              <Button variant="danger" onClick={() => setDeleteOpen(true)}>
                <Trash2 className="h-4 w-4" /> Delete
              </Button>
              <Button variant="secondary" onClick={() => openEdit(detail)}>
                <Pencil className="h-4 w-4" /> Edit
              </Button>
            </>
          ) : null
        }
      >
        {detailLoading ? (
          <div className="flex justify-center py-10">
            <Spinner className="h-6 w-6 text-brand-400" />
          </div>
        ) : null}
        {detail ? (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={CAMPAIGN_STATUS_TONES[detail.status]}>
                {CAMPAIGN_STATUS_LABELS[detail.status]}
              </Badge>
              <Badge tone="neutral">{CAMPAIGN_OBJECTIVE_LABELS[detail.objective]}</Badge>
              {detail.budget_cents !== null ? (
                <Badge tone="accent">{formatMoney(detail.budget_cents, detail.currency)} budget</Badge>
              ) : null}
              <Badge tone="neutral">{detail.post_count} posts</Badge>
            </div>

            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              <div className="rounded-xl border border-line bg-surface-muted/30 p-3">
                <p className="text-[10px] uppercase tracking-wide text-ink-faint">Reach</p>
                <p className="text-base font-semibold text-ink">
                  {formatCompactNumber(detail.results.totals.reach)}
                </p>
              </div>
              <div className="rounded-xl border border-line bg-surface-muted/30 p-3">
                <p className="text-[10px] uppercase tracking-wide text-ink-faint">Engagements</p>
                <p className="text-base font-semibold text-ink">
                  {formatCompactNumber(detail.results.totals.engagements)}
                </p>
              </div>
              <div className="rounded-xl border border-line bg-surface-muted/30 p-3">
                <p className="text-[10px] uppercase tracking-wide text-ink-faint">Rate</p>
                <p className="text-base font-semibold text-ink">
                  {formatPercent(detail.results.engagement_rate)}
                </p>
              </div>
              <div className="rounded-xl border border-line bg-surface-muted/30 p-3">
                <p className="text-[10px] uppercase tracking-wide text-ink-faint">Published</p>
                <p className="text-base font-semibold text-ink">
                  {detail.results.published_count}/{detail.results.posts_count}
                </p>
              </div>
            </div>

            <p className="text-xs text-ink-faint">{detail.results.data_note}</p>
            {detail.results.platforms.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {detail.results.platforms.map((item) => (
                  <Badge key={item.platform} tone="brand">
                    {PLATFORM_LABELS[item.platform]} ·{" "}
                    {formatCompactNumber(item.totals.engagements)} engagements
                  </Badge>
                ))}
              </div>
            ) : null}

            <div>
              <h3 className="text-sm font-semibold text-ink">Attached posts</h3>
              <div className="mt-2 space-y-2">
                {detail.posts.length === 0 ? (
                  <p className="rounded-xl border border-dashed border-line p-3 text-sm text-ink-muted">
                    No posts attached yet. Attach scheduled or published jobs to measure results.
                  </p>
                ) : (
                  detail.posts.map((post) => (
                    <div
                      key={post.job_id}
                      className="flex flex-col gap-2 rounded-xl border border-line bg-surface-muted/30 p-3 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-ink">{post.headline}</p>
                        <p className="text-xs text-ink-faint">
                          {PLATFORM_LABELS[post.platform]} ·{" "}
                          {PUBLISHING_STATUS_LABELS[post.status]} ·{" "}
                          {formatDate(post.published_at ?? post.scheduled_for)}
                        </p>
                      </div>
                      {canManage ? (
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={attaching}
                          onClick={() => void detachPost(post.job_id)}
                        >
                          <X className="h-3.5 w-3.5" /> Detach
                        </Button>
                      ) : null}
                    </div>
                  ))
                )}
              </div>
            </div>

            {canManage ? (
              <div className="rounded-xl border border-line p-3">
                <h3 className="text-sm font-semibold text-ink">Attach a post</h3>
                <div className="mt-2 flex flex-col gap-2 sm:flex-row sm:items-end">
                  <div className="flex-1">
                    <Select
                      label="Publishing job"
                      value={attachJobId}
                      onChange={(event) => setAttachJobId(event.target.value)}
                    >
                      <option value="">Select a scheduled or published post</option>
                      {availableJobs.map((job) => (
                        <option key={job.id} value={job.id}>
                          {job.headline} · {PLATFORM_LABELS[job.platform]} ·{" "}
                          {PUBLISHING_STATUS_LABELS[job.status]} ·{" "}
                          {formatDate(job.scheduled_for)}
                        </option>
                      ))}
                    </Select>
                  </div>
                  <Button
                    variant="secondary"
                    loading={attaching}
                    disabled={!attachJobId}
                    onClick={() => void attachPost()}
                  >
                    Attach
                  </Button>
                </div>
                {availableJobs.length === 0 ? (
                  <p className="mt-2 text-xs text-ink-faint">
                    No unattached publishing jobs are available.
                  </p>
                ) : null}
              </div>
            ) : null}

            {detail.notes ? (
              <div>
                <h3 className="text-sm font-semibold text-ink">Notes</h3>
                <p className="mt-1 whitespace-pre-wrap text-sm text-ink-muted">{detail.notes}</p>
              </div>
            ) : null}

            <p className="flex items-start gap-2 text-xs text-ink-faint">
              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5" />
              {detail.paid_disclaimer}
            </p>
          </div>
        ) : null}
      </Modal>

      <Modal
        open={deleteOpen}
        onClose={() => setDeleteOpen(false)}
        title="Delete this campaign?"
        description="The campaign and its post links are removed. Publishing jobs and analytics are not deleted."
        footer={
          <>
            <Button variant="secondary" onClick={() => setDeleteOpen(false)}>
              Cancel
            </Button>
            <Button variant="danger" loading={deleting} onClick={() => void deleteCampaign()}>
              Delete campaign
            </Button>
          </>
        }
      >
        <p className="text-sm text-ink-muted">
          {detail?.name} will be permanently removed from this workspace.
        </p>
      </Modal>
    </div>
  );
}

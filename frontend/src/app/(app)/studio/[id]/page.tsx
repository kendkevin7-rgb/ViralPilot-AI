"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  Download,
  ImageIcon,
  Layers,
  Pencil,
  Plus,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload,
  Wand2,
  XCircle,
} from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Badge, Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Input, Select, Textarea } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeader";
import { Spinner } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";
import { ApiError, apiFetch, apiFetchBlob, downloadBlob } from "@/lib/api";
import {
  AD_STATUS_LABELS,
  AD_STATUS_TONES,
  canApproveAds,
  canDeleteAds,
  canEditAds,
  formatBytes,
  OBJECTIVE_LABELS,
  OBJECTIVES,
  PLATFORM_LABELS,
  PLATFORMS,
} from "@/lib/ads";
import { useAuth } from "@/lib/auth";
import { useResource } from "@/lib/useResource";
import {
  BRAND_TONES,
  cn,
  formatDate,
  formatDateTime,
  getErrorMessage,
  ROLE_LABELS,
} from "@/lib/utils";
import type {
  AdAsset,
  AdObjective,
  AdPlatform,
  AdProjectDetail,
  AdProjectInput,
  AdVariant,
} from "@/types";

interface VariantDraft {
  headline: string;
  caption: string;
  description: string;
  cta: string;
  hashtags: string;
  script: string;
}

interface ProjectFormState {
  product_name: string;
  product_description: string;
  price: string;
  promotion: string;
  target_audience: string;
  objective: AdObjective;
  tone: string;
}

function draftFromVariant(variant: AdVariant): VariantDraft {
  return {
    headline: variant.headline,
    caption: variant.caption,
    description: variant.description,
    cta: variant.cta,
    hashtags: variant.hashtags.join(" "),
    script: variant.script ?? "",
  };
}

function counter(value: string, max: number): { hint?: string; error?: string } {
  return value.length > max
    ? { error: `${value.length} / ${max} characters — over the platform limit.` }
    : { hint: `${value.length} / ${max} characters` };
}

function AssetCard({
  asset,
  orgId,
  projectId,
  canEdit,
  onDelete,
  deleting,
}: {
  asset: AdAsset;
  orgId: string;
  projectId: string;
  canEdit: boolean;
  onDelete: (asset: AdAsset) => void;
  deleting: boolean;
}) {
  const toast = useToast();
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);
  const path = `/organizations/${orgId}/ad-projects/${projectId}/assets/${asset.id}/file`;

  useEffect(() => {
    if (asset.kind !== "IMAGE") return;
    let cancelled = false;
    let objectUrl: string | null = null;
    apiFetchBlob(path)
      .then((blob) => {
        if (cancelled) return;
        objectUrl = URL.createObjectURL(blob);
        setPreviewUrl(objectUrl);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [path, asset.kind]);

  async function download() {
    setDownloading(true);
    try {
      const blob = await apiFetchBlob(path);
      downloadBlob(blob, asset.filename);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setDownloading(false);
    }
  }

  return (
    <div className="flex items-center gap-3 rounded-xl border border-line bg-surface-muted/30 p-3">
      <div className="flex h-12 w-12 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-surface">
        {previewUrl ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={previewUrl} alt={asset.filename} className="h-full w-full object-cover" />
        ) : asset.kind === "IMAGE" ? (
          <ImageIcon className="h-5 w-5 text-ink-faint" />
        ) : (
          <Sparkles className="h-5 w-5 text-ink-faint" />
        )}
      </div>
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-ink">{asset.filename}</p>
        <p className="text-xs text-ink-faint">
          {asset.kind === "IMAGE" ? "Image" : "Video"} · {formatBytes(asset.size_bytes)}
        </p>
      </div>
      <button
        type="button"
        onClick={() => void download()}
        disabled={downloading}
        className="rounded-lg p-2 text-ink-muted transition hover:bg-surface hover:text-ink disabled:opacity-50"
        aria-label={`Download ${asset.filename}`}
        title="Download"
      >
        {downloading ? <Spinner className="h-4 w-4" /> : <Download className="h-4 w-4" />}
      </button>
      {canEdit ? (
        <button
          type="button"
          onClick={() => onDelete(asset)}
          disabled={deleting}
          className="rounded-lg p-2 text-ink-muted transition hover:bg-rose-500/10 hover:text-rose-500 disabled:opacity-50"
          aria-label={`Delete ${asset.filename}`}
          title="Delete"
        >
          <Trash2 className="h-4 w-4" />
        </button>
      ) : null}
    </div>
  );
}

function VariantCard({
  variant,
  canEdit,
  canApprove,
  saving,
  onSave,
  onApprove,
}: {
  variant: AdVariant;
  canEdit: boolean;
  canApprove: boolean;
  saving: boolean;
  onSave: (variant: AdVariant, draft: VariantDraft) => Promise<void>;
  onApprove: (variant: AdVariant, approved: boolean) => Promise<void>;
}) {
  const [draft, setDraft] = useState<VariantDraft>(() => draftFromVariant(variant));
  const [approving, setApproving] = useState(false);

  useEffect(() => {
    setDraft(draftFromVariant(variant));
  }, [variant]);

  const { format } = variant;
  const hashtagList = draft.hashtags.split(/[\s,]+/).filter(Boolean);
  const overLimit =
    draft.headline.length > format.max_headline ||
    draft.caption.length > format.max_caption ||
    draft.description.length > format.max_description ||
    draft.cta.length > format.max_cta ||
    hashtagList.length > format.max_hashtags ||
    draft.script.length > format.max_caption;

  async function handleApprove() {
    setApproving(true);
    try {
      await onApprove(variant, !variant.is_approved);
    } finally {
      setApproving(false);
    }
  }

  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-base font-semibold text-ink">{format.label}</h2>
            {variant.is_approved ? (
              <Badge tone="success">
                <Check className="h-3 w-3" /> Approved
              </Badge>
            ) : null}
            {variant.is_edited ? <Badge tone="neutral">Edited</Badge> : null}
            <Badge tone="neutral">Generation {variant.generation}</Badge>
          </div>
          <p className="mt-1 text-xs text-ink-faint">
            {variant.provider}
            {variant.model ? ` · ${variant.model}` : ""} · {format.style}
          </p>
        </div>
        <span className="text-xs text-ink-faint">Updated {formatDateTime(variant.updated_at)}</span>
      </div>

      <div className="mt-4 space-y-4">
        <Input
          label="Headline"
          value={draft.headline}
          onChange={(event) =>
            setDraft((current) => ({ ...current, headline: event.target.value }))
          }
          disabled={!canEdit}
          {...counter(draft.headline, format.max_headline)}
        />
        <Textarea
          label="Caption / post copy"
          value={draft.caption}
          onChange={(event) =>
            setDraft((current) => ({ ...current, caption: event.target.value }))
          }
          disabled={!canEdit}
          className="min-h-[160px]"
          {...counter(draft.caption, format.max_caption)}
        />
        <Textarea
          label="Description"
          value={draft.description}
          onChange={(event) =>
            setDraft((current) => ({ ...current, description: event.target.value }))
          }
          disabled={!canEdit}
          className="min-h-[90px]"
          {...counter(draft.description, format.max_description)}
        />
        <div className="grid gap-4 sm:grid-cols-2">
          <Input
            label="Call to action"
            value={draft.cta}
            onChange={(event) => setDraft((current) => ({ ...current, cta: event.target.value }))}
            disabled={!canEdit}
            {...counter(draft.cta, format.max_cta)}
          />
          <Input
            label="Hashtags"
            value={draft.hashtags}
            onChange={(event) =>
              setDraft((current) => ({ ...current, hashtags: event.target.value }))
            }
            disabled={!canEdit}
            hint={`${hashtagList.length} / ${format.max_hashtags} hashtags`}
            error={
              hashtagList.length > format.max_hashtags
                ? `Remove ${hashtagList.length - format.max_hashtags} hashtag(s).`
                : undefined
            }
          />
        </div>
        {format.supports_script || draft.script ? (
          <Textarea
            label="Short video script"
            value={draft.script}
            onChange={(event) =>
              setDraft((current) => ({ ...current, script: event.target.value }))
            }
            disabled={!canEdit}
            className="min-h-[110px]"
            {...counter(draft.script, format.max_caption)}
          />
        ) : null}
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
        <p className="text-xs text-ink-faint">
          {variant.is_approved
            ? `Approved ${formatDateTime(variant.approved_at)}`
            : "Edits reset approval and require a manager review."}
        </p>
        <div className="flex flex-wrap gap-2">
          {canEdit ? (
            <Button
              variant="secondary"
              size="sm"
              loading={saving}
              disabled={overLimit}
              onClick={() => void onSave(variant, draft)}
            >
              Save changes
            </Button>
          ) : null}
          {canApprove ? (
            <Button
              variant={variant.is_approved ? "ghost" : "outline"}
              size="sm"
              loading={approving}
              onClick={() => void handleApprove()}
            >
              {variant.is_approved ? (
                <>
                  <XCircle className="h-3.5 w-3.5" /> Withdraw approval
                </>
              ) : (
                <>
                  <Check className="h-3.5 w-3.5" /> Approve
                </>
              )}
            </Button>
          ) : null}
        </div>
      </div>
    </Card>
  );
}

export default function AdProjectPage() {
  const params = useParams<{ id: string }>();
  const projectId = params.id;
  const router = useRouter();
  const toast = useToast();
  const { selectedOrgId, selectedOrganization } = useAuth();
  const canEdit = canEditAds(selectedOrganization?.role);
  const canApprove = canApproveAds(selectedOrganization?.role);
  const canDelete = canDeleteAds(selectedOrganization?.role);

  const { data, loading, error, refresh, setData } = useResource<AdProjectDetail>(
    selectedOrgId
      ? () => apiFetch<AdProjectDetail>(`/organizations/${selectedOrgId}/ad-projects/${projectId}`)
      : null,
    [selectedOrgId, projectId],
  );

  const [selectedPlatforms, setSelectedPlatforms] = useState<AdPlatform[]>([]);
  const [initialisedPlatforms, setInitialisedPlatforms] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [limitError, setLimitError] = useState<string | null>(null);
  const [savingVariantId, setSavingVariantId] = useState<string | null>(null);

  const [editOpen, setEditOpen] = useState(false);
  const [form, setForm] = useState<ProjectFormState | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [savingProject, setSavingProject] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deletingProject, setDeletingProject] = useState(false);

  const [uploading, setUploading] = useState(false);
  const [deletingAssetId, setDeletingAssetId] = useState<string | null>(null);

  useEffect(() => {
    if (!data || initialisedPlatforms) return;
    setSelectedPlatforms(
      data.variants.length > 0
        ? data.variants.map((variant) => variant.platform)
        : ["INSTAGRAM", "FACEBOOK"],
    );
    setInitialisedPlatforms(true);
  }, [data, initialisedPlatforms]);

  function togglePlatform(platform: AdPlatform) {
    setSelectedPlatforms((current) =>
      current.includes(platform)
        ? current.filter((item) => item !== platform)
        : [...current, platform],
    );
  }

  async function generate() {
    if (!selectedOrgId || !data) return;
    if (selectedPlatforms.length === 0) {
      toast.info("Select at least one platform to generate copy.");
      return;
    }
    setGenerating(true);
    setLimitError(null);
    try {
      const updated = await apiFetch<AdProjectDetail>(
        `/organizations/${selectedOrgId}/ad-projects/${projectId}/generate`,
        { method: "POST", body: { platforms: selectedPlatforms } },
      );
      setData(updated);
      toast.success(
        `Generated ${selectedPlatforms.length} platform variant${selectedPlatforms.length > 1 ? "s" : ""}.`,
      );
    } catch (err) {
      if (err instanceof ApiError && err.code === "plan_limit_reached") {
        setLimitError(err.message);
      } else {
        toast.error(getErrorMessage(err));
      }
    } finally {
      setGenerating(false);
    }
  }

  function openEdit() {
    if (!data) return;
    setForm({
      product_name: data.product_name,
      product_description: data.product_description,
      price: data.price ?? "",
      promotion: data.promotion ?? "",
      target_audience: data.target_audience,
      objective: data.objective,
      tone: data.tone,
    });
    setFormError(null);
    setEditOpen(true);
  }

  async function saveProject(event: React.FormEvent) {
    event.preventDefault();
    if (!selectedOrgId || !form) return;
    setSavingProject(true);
    setFormError(null);
    const payload: AdProjectInput = {
      product_name: form.product_name,
      product_description: form.product_description,
      price: form.price || null,
      promotion: form.promotion || null,
      target_audience: form.target_audience,
      objective: form.objective,
      tone: form.tone,
    };
    try {
      const updated = await apiFetch<AdProjectDetail>(
        `/organizations/${selectedOrgId}/ad-projects/${projectId}`,
        { method: "PATCH", body: payload },
      );
      setData(updated);
      setEditOpen(false);
      toast.success("Campaign brief updated.");
    } catch (err) {
      setFormError(getErrorMessage(err));
    } finally {
      setSavingProject(false);
    }
  }

  async function deleteProject() {
    if (!selectedOrgId) return;
    setDeletingProject(true);
    try {
      await apiFetch(`/organizations/${selectedOrgId}/ad-projects/${projectId}`, {
        method: "DELETE",
      });
      toast.success("Campaign deleted.");
      router.push("/studio");
    } catch (err) {
      toast.error(getErrorMessage(err));
      setDeletingProject(false);
    }
  }

  async function saveVariant(variant: AdVariant, draft: VariantDraft) {
    if (!selectedOrgId) return;
    setSavingVariantId(variant.id);
    try {
      const updated = await apiFetch<AdProjectDetail>(
        `/organizations/${selectedOrgId}/ad-projects/${projectId}/variants/${variant.id}`,
        {
          method: "PATCH",
          body: {
            headline: draft.headline,
            caption: draft.caption,
            description: draft.description,
            cta: draft.cta,
            hashtags: draft.hashtags.split(/[\s,]+/).filter(Boolean),
            script: variant.format.supports_script ? draft.script || null : undefined,
          },
        },
      );
      setData(updated);
      toast.success(`${variant.format.label} variation saved.`);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setSavingVariantId(null);
    }
  }

  async function approveVariant(variant: AdVariant, approved: boolean) {
    if (!selectedOrgId) return;
    try {
      const updated = await apiFetch<AdProjectDetail>(
        `/organizations/${selectedOrgId}/ad-projects/${projectId}/variants/${variant.id}/${
          approved ? "approve" : "unapprove"
        }`,
        { method: "POST" },
      );
      setData(updated);
      toast.success(
        approved
          ? `${variant.format.label} variation approved.`
          : `${variant.format.label} approval withdrawn.`,
      );
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  }

  async function uploadAsset(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || !selectedOrgId) return;
    if (file.size > 20 * 1024 * 1024) {
      toast.error("Files must be 20 MB or smaller.");
      return;
    }
    setUploading(true);
    const body = new FormData();
    body.append("file", file);
    try {
      await apiFetch(
        `/organizations/${selectedOrgId}/ad-projects/${projectId}/assets`,
        { method: "POST", formData: body },
      );
      toast.success("Asset uploaded.");
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setUploading(false);
    }
  }

  async function deleteAsset(asset: AdAsset) {
    if (!selectedOrgId) return;
    setDeletingAssetId(asset.id);
    try {
      await apiFetch(
        `/organizations/${selectedOrgId}/ad-projects/${projectId}/assets/${asset.id}`,
        { method: "DELETE" },
      );
      toast.success("Asset deleted.");
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setDeletingAssetId(null);
    }
  }

  if (!selectedOrgId) {
    return (
      <div>
        <PageHeader title="Campaign" />
        <Alert kind="info">Select an organization to view this campaign.</Alert>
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
        <Link
          href="/studio"
          className="mb-4 inline-flex items-center gap-1.5 text-sm font-medium text-ink-muted hover:text-ink"
        >
          <ArrowLeft className="h-4 w-4" /> Back to studio
        </Link>
        <Alert kind="error" title="Could not load this campaign">
          {error ?? "Campaign not found."}
        </Alert>
        <Button variant="secondary" className="mt-4" onClick={refresh}>
          <RefreshCw className="h-4 w-4" /> Retry
        </Button>
      </div>
    );
  }

  const usagePercent = Math.min(
    100,
    Math.round((data.usage.used / Math.max(data.usage.limit, 1)) * 100),
  );
  const atLimit = data.usage.remaining < selectedPlatforms.length;

  return (
    <div>
      <Link
        href="/studio"
        className="mb-4 inline-flex items-center gap-1.5 text-sm font-medium text-ink-muted hover:text-ink"
      >
        <ArrowLeft className="h-4 w-4" /> Back to studio
      </Link>

      <PageHeader
        title={data.product_name}
        description={`${OBJECTIVE_LABELS[data.objective]} · ${data.tone} · ${data.target_audience}`}
        actions={
          <>
            <Badge tone={AD_STATUS_TONES[data.status]}>{AD_STATUS_LABELS[data.status]}</Badge>
            {canEdit ? (
              <Button variant="secondary" size="sm" onClick={openEdit}>
                <Pencil className="h-3.5 w-3.5" /> Edit brief
              </Button>
            ) : null}
            {canDelete ? (
              <Button
                variant="ghost"
                size="sm"
                className="text-rose-500 hover:bg-rose-500/10 hover:text-rose-500"
                onClick={() => setDeleteOpen(true)}
              >
                <Trash2 className="h-3.5 w-3.5" /> Delete
              </Button>
            ) : null}
          </>
        }
      />

      {!canEdit ? (
        <Alert kind="info" className="mb-5">
          Read-only view as {ROLE_LABELS[selectedOrganization?.role ?? "ANALYST"]}. Content
          creators, marketing managers and administrators can edit campaigns.
        </Alert>
      ) : null}

      {limitError ? (
        <Alert kind="error" title="AI generation limit reached" className="mb-5">
          {limitError}
        </Alert>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Card className="p-5">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-base font-semibold text-ink">Campaign brief</h2>
              <span className="text-xs text-ink-faint">
                Created {formatDate(data.created_at)}
              </span>
            </div>
            <p className="mt-3 whitespace-pre-wrap text-sm leading-6 text-ink-muted">
              {data.product_description}
            </p>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl border border-line bg-surface-muted/30 p-3">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-faint">
                  Price
                </p>
                <p className="mt-1 text-sm text-ink">{data.price || "Not specified"}</p>
              </div>
              <div className="rounded-xl border border-line bg-surface-muted/30 p-3">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-faint">
                  Promotion
                </p>
                <p className="mt-1 text-sm text-ink">{data.promotion || "No active offer"}</p>
              </div>
            </div>
          </Card>

          <Card className="p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-ink">Generate platform variants</h2>
                <p className="mt-0.5 text-sm text-ink-muted">
                  Select platforms and generate within each platform&apos;s copy limits.
                </p>
              </div>
              <Badge tone="neutral">
                {data.usage.remaining} generations remaining
              </Badge>
            </div>

            <div className="mt-4 grid gap-2 sm:grid-cols-2">
              {PLATFORMS.map((platform) => {
                const selected = selectedPlatforms.includes(platform);
                const existing = data.variants.find((variant) => variant.platform === platform);
                return (
                  <button
                    key={platform}
                    type="button"
                    onClick={() => togglePlatform(platform)}
                    disabled={!canEdit}
                    aria-pressed={selected}
                    className={cn(
                      "flex items-center justify-between gap-3 rounded-xl border px-3 py-2.5 text-left text-sm transition disabled:cursor-not-allowed disabled:opacity-70",
                      selected
                        ? "border-brand-400/60 bg-brand-500/10 text-ink"
                        : "border-line bg-surface-muted/30 text-ink-muted hover:border-brand-400/40 hover:text-ink",
                    )}
                  >
                    <span className="flex items-center gap-2">
                      <span
                        className={cn(
                          "flex h-4 w-4 items-center justify-center rounded border",
                          selected
                            ? "border-brand-500 bg-brand-500 text-white"
                            : "border-line bg-surface",
                        )}
                      >
                        {selected ? <Check className="h-3 w-3" /> : null}
                      </span>
                      {PLATFORM_LABELS[platform]}
                    </span>
                    {existing ? (
                      <span className="text-xs text-ink-faint">v{existing.generation}</span>
                    ) : null}
                  </button>
                );
              })}
            </div>

            <div className="mt-4 flex flex-col gap-3 border-t border-line pt-4 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-xs text-ink-muted">
                {selectedPlatforms.length === 0
                  ? "No platforms selected."
                  : `${selectedPlatforms.length} platform${selectedPlatforms.length > 1 ? "s" : ""} selected · consumes ${selectedPlatforms.length} generation${selectedPlatforms.length > 1 ? "s" : ""}.`}
              </p>
              <Button
                onClick={() => void generate()}
                loading={generating}
                disabled={!canEdit || selectedPlatforms.length === 0 || atLimit}
              >
                <Wand2 className="h-4 w-4" />
                {data.variants.length > 0 ? "Generate selected" : "Generate ads"}
              </Button>
            </div>
            {atLimit && canEdit ? (
              <p className="mt-2 text-xs text-rose-500">
                Your selection needs {selectedPlatforms.length} generation
                {selectedPlatforms.length > 1 ? "s" : ""}, but only {data.usage.remaining} remain
                this month.
              </p>
            ) : null}
          </Card>

          <div>
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-ink">Platform variations</h2>
                <p className="text-sm text-ink-muted">
                  {data.variants.length === 0
                    ? "Generate copy to see editable variations here."
                    : "Edit copy, then have a manager approve what is ready."}
                </p>
              </div>
              <Badge tone="neutral">
                <Layers className="h-3 w-3" /> {data.variants.length} variants
              </Badge>
            </div>

            {data.variants.length === 0 ? (
              <Card className="border-dashed bg-surface-muted/20 p-8 text-center text-sm text-ink-muted">
                No variations yet. Choose platforms above and generate your first set of ads.
              </Card>
            ) : (
              <div className="space-y-5">
                {data.variants.map((variant) => (
                  <VariantCard
                    key={variant.id}
                    variant={variant}
                    canEdit={canEdit}
                    canApprove={canApprove}
                    saving={savingVariantId === variant.id}
                    onSave={saveVariant}
                    onApprove={approveVariant}
                  />
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="space-y-5">
          <Card className="p-5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base font-semibold text-ink">AI usage</h2>
              <Badge tone={data.usage.provider_is_mock ? "warning" : "success"}>
                {data.usage.provider_is_mock ? "Template" : "Model"}
              </Badge>
            </div>
            <p className="mt-1 text-xs text-ink-faint">
              {data.usage.provider_is_mock ? (
                <span className="inline-flex items-center gap-1.5">
                  <Wand2 className="h-3.5 w-3.5" /> {data.usage.provider}
                </span>
              ) : (
                <span className="inline-flex items-center gap-1.5">
                  <Sparkles className="h-3.5 w-3.5" /> {data.usage.provider_model}
                </span>
              )}
            </p>
            <div className="mt-4 flex items-end justify-between">
              <p className="text-2xl font-bold text-ink">{data.usage.remaining}</p>
              <p className="text-xs text-ink-muted">of {data.usage.limit} left</p>
            </div>
            <div className="mt-2 h-2 overflow-hidden rounded-full bg-surface-muted">
              <div
                className={cn(
                  "h-full rounded-full",
                  data.usage.remaining === 0
                    ? "bg-rose-500"
                    : "bg-gradient-to-r from-brand-500 to-accent-500",
                )}
                style={{ width: `${usagePercent}%` }}
              />
            </div>
            <p className="mt-2 text-xs text-ink-faint">
              Resets {formatDate(data.usage.resets_at)}
            </p>
            {data.usage.provider_is_mock ? (
              <p className="mt-4 rounded-xl border border-amber-500/25 bg-amber-500/10 p-3 text-xs leading-5 text-amber-800 dark:text-amber-200">
                Template mode creates structured copy from your brief and platform rules. It is not
                an LLM. Configure an OpenAI-compatible provider to generate with a model.
              </p>
            ) : null}
          </Card>

          <Card className="p-5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base font-semibold text-ink">Creative assets</h2>
              <Badge tone="neutral">{data.assets.length}</Badge>
            </div>
            <p className="mt-1 text-xs text-ink-faint">
              JPEG, PNG, WebP, MP4, WebM or MOV. Maximum 20 MB per file.
            </p>

            {data.assets.length > 0 ? (
              <div className="mt-3 space-y-2">
                {data.assets.map((asset) => (
                  <AssetCard
                    key={asset.id}
                    asset={asset}
                    orgId={selectedOrgId}
                    projectId={projectId}
                    canEdit={canEdit}
                    onDelete={(target) => void deleteAsset(target)}
                    deleting={deletingAssetId === asset.id}
                  />
                ))}
              </div>
            ) : (
              <p className="mt-3 rounded-xl border border-dashed border-line p-4 text-center text-xs text-ink-faint">
                No assets uploaded yet.
              </p>
            )}

            {canEdit ? (
              <label
                className={cn(
                  "mt-3 flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-brand-400/40 bg-brand-500/5 px-3 py-2.5 text-sm font-semibold text-brand-600 transition hover:bg-brand-500/10 dark:text-brand-200",
                  uploading && "pointer-events-none opacity-60",
                )}
              >
                {uploading ? <Spinner className="h-4 w-4" /> : <Upload className="h-4 w-4" />}
                {uploading ? "Uploading…" : "Upload asset"}
                <input
                  type="file"
                  className="sr-only"
                  accept="image/jpeg,image/png,image/webp,video/mp4,video/webm,video/quicktime"
                  onChange={(event) => void uploadAsset(event)}
                  disabled={uploading}
                />
              </label>
            ) : null}
          </Card>

          <Card className="p-5">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-ink-faint" />
              <h2 className="text-base font-semibold text-ink">Review workflow</h2>
            </div>
            <p className="mt-2 text-xs leading-5 text-ink-muted">
              Content creators write and edit copy. Marketing managers, administrators and owners
              approve variations. Once every variation is approved, the campaign is marked
              approved. Editing copy or the brief clears approvals.
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              {data.variants.map((variant) => (
                <Badge
                  key={variant.id}
                  tone={variant.is_approved ? "success" : "neutral"}
                >
                  {variant.is_approved ? <Check className="h-3 w-3" /> : null}
                  {PLATFORM_LABELS[variant.platform]}
                </Badge>
              ))}
              {data.variants.length === 0 ? (
                <span className="text-xs text-ink-faint">Nothing to review yet.</span>
              ) : null}
            </div>
            {!canApprove ? (
              <p className="mt-3 rounded-xl bg-surface-muted/50 p-3 text-xs text-ink-muted">
                Your role can prepare copy but cannot approve it.
              </p>
            ) : null}
          </Card>
        </div>
      </div>

      <Modal
        open={editOpen}
        onClose={() => setEditOpen(false)}
        title="Edit campaign brief"
        description="Updating the brief clears any existing approvals so the new context can be reviewed."
        widthClassName="max-w-2xl"
      >
        {formError ? (
          <Alert kind="error" className="mb-4">
            {formError}
          </Alert>
        ) : null}
        {form ? (
          <form onSubmit={saveProject} className="space-y-4">
            <Input
              label="Product or service name"
              value={form.product_name}
              onChange={(event) =>
                setForm((current) =>
                  current ? { ...current, product_name: event.target.value } : current,
                )
              }
              minLength={2}
              maxLength={200}
              required
            />
            <Textarea
              label="What are you promoting?"
              value={form.product_description}
              onChange={(event) =>
                setForm((current) =>
                  current ? { ...current, product_description: event.target.value } : current,
                )
              }
              minLength={10}
              maxLength={4000}
              required
            />
            <div className="grid gap-4 sm:grid-cols-2">
              <Input
                label="Price (optional)"
                value={form.price}
                onChange={(event) =>
                  setForm((current) =>
                    current ? { ...current, price: event.target.value } : current,
                  )
                }
                maxLength={50}
              />
              <Input
                label="Offer or promotion (optional)"
                value={form.promotion}
                onChange={(event) =>
                  setForm((current) =>
                    current ? { ...current, promotion: event.target.value } : current,
                  )
                }
                maxLength={300}
              />
            </div>
            <Input
              label="Target audience"
              value={form.target_audience}
              onChange={(event) =>
                setForm((current) =>
                  current ? { ...current, target_audience: event.target.value } : current,
                )
              }
              minLength={2}
              maxLength={300}
              required
            />
            <div className="grid gap-4 sm:grid-cols-2">
              <Select
                label="Campaign objective"
                value={form.objective}
                onChange={(event) =>
                  setForm((current) =>
                    current
                      ? { ...current, objective: event.target.value as AdObjective }
                      : current,
                  )
                }
              >
                {OBJECTIVES.map((objective) => (
                  <option key={objective} value={objective}>
                    {OBJECTIVE_LABELS[objective]}
                  </option>
                ))}
              </Select>
              <Select
                label="Tone"
                value={form.tone}
                onChange={(event) =>
                  setForm((current) =>
                    current ? { ...current, tone: event.target.value } : current,
                  )
                }
              >
                {BRAND_TONES.map((tone) => (
                  <option key={tone.value} value={tone.value}>
                    {tone.label}
                  </option>
                ))}
              </Select>
            </div>
            <div className="flex justify-end gap-3 pt-2">
              <Button type="button" variant="ghost" onClick={() => setEditOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" loading={savingProject}>
                Save brief
              </Button>
            </div>
          </form>
        ) : null}
      </Modal>

      <Modal
        open={deleteOpen}
        onClose={() => setDeleteOpen(false)}
        title="Delete campaign"
        description="This permanently deletes the brief, generated variations and uploaded assets."
      >
        <p className="text-sm text-ink-muted">
          Delete <strong className="text-ink">{data.product_name}</strong>? Approval history for this
          campaign will be removed. AI usage already recorded on your plan is not restored.
        </p>
        <div className="mt-5 flex justify-end gap-3">
          <Button variant="ghost" onClick={() => setDeleteOpen(false)}>
            Cancel
          </Button>
          <Button variant="danger" loading={deletingProject} onClick={() => void deleteProject()}>
            Delete campaign
          </Button>
        </div>
      </Modal>

      <div className="mt-6 flex flex-wrap items-center gap-2 text-xs text-ink-faint">
        <Plus className="h-3.5 w-3.5" /> Tip: edit campaign copy per platform before requesting
        approval.
        <ArrowRight className="ml-2 h-3.5 w-3.5" />
        <Link href="/studio" className="font-semibold text-brand-600 dark:text-brand-300">
          View all campaigns
        </Link>
      </div>
    </div>
  );
}

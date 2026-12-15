"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  Clapperboard,
  Clock3,
  ImageIcon,
  Layers,
  PenLine,
  Plus,
  ShieldCheck,
  Sparkles,
  Wand2,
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
import { apiFetch } from "@/lib/api";
import {
  AD_STATUS_LABELS,
  AD_STATUS_TONES,
  canEditAds,
  OBJECTIVE_LABELS,
  OBJECTIVES,
  PLATFORM_LABELS,
} from "@/lib/ads";
import { useAuth } from "@/lib/auth";
import { useResource } from "@/lib/useResource";
import {
  BRAND_TONES,
  cn,
  formatDate,
  getErrorMessage,
  PLAN_LABELS,
  ROLE_LABELS,
} from "@/lib/utils";
import type {
  AdObjective,
  AdProjectInput,
  AdProjectSummary,
  AIProvider,
  AIUsage,
} from "@/types";

interface StudioOverview {
  projects: AdProjectSummary[];
  usage: AIUsage;
  provider: AIProvider;
}

const emptyForm = {
  product_name: "",
  product_description: "",
  price: "",
  promotion: "",
  target_audience: "",
  objective: "SALES" as AdObjective,
  tone: "promotional",
};

export default function StudioPage() {
  const router = useRouter();
  const toast = useToast();
  const { selectedOrgId, selectedOrganization } = useAuth();
  const canEdit = canEditAds(selectedOrganization?.role);

  const { data, loading, error } = useResource<StudioOverview>(
    selectedOrgId
      ? async () => {
          const [projects, usage, provider] = await Promise.all([
            apiFetch<AdProjectSummary[]>(`/organizations/${selectedOrgId}/ad-projects`),
            apiFetch<AIUsage>(`/organizations/${selectedOrgId}/ai/usage`),
            apiFetch<AIProvider>(`/organizations/${selectedOrgId}/ai/provider`),
          ]);
          return { projects, usage, provider };
        }
      : null,
    [selectedOrgId],
  );

  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState(emptyForm);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  function update<K extends keyof typeof emptyForm>(field: K, value: (typeof emptyForm)[K]) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function openCreate() {
    setForm(emptyForm);
    setFormError(null);
    setModalOpen(true);
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!selectedOrgId) return;
    setSaving(true);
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
      const project = await apiFetch<{ id: string }>(
        `/organizations/${selectedOrgId}/ad-projects`,
        { method: "POST", body: payload },
      );
      toast.success("Campaign brief saved. Select platforms to generate ads.");
      setModalOpen(false);
      router.push(`/studio/${project.id}`);
    } catch (err) {
      setFormError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  if (!selectedOrgId) {
    return (
      <div>
        <PageHeader title="AI Ad Studio" />
        <Alert kind="info">Select an organization to start creating ads.</Alert>
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="AI Ad Studio"
        description="Turn one product brief into platform-ready copy for Instagram, Facebook, TikTok, X, LinkedIn and WhatsApp."
        actions={
          canEdit ? (
            <Button onClick={openCreate}>
              <Plus className="h-4 w-4" /> New campaign
            </Button>
          ) : (
            <Badge tone="neutral">{ROLE_LABELS[selectedOrganization?.role ?? "ANALYST"]}</Badge>
          )
        }
      />

      {error ? (
        <Alert kind="error" title="Could not load the studio">
          {error}
        </Alert>
      ) : null}

      {loading && !data ? (
        <div className="flex justify-center py-16">
          <Spinner className="h-6 w-6 text-brand-400" />
        </div>
      ) : null}

      {data ? (
        <>
          <Card className="mb-6 p-5">
            <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
              <div className="flex items-start gap-3">
                <span
                  className={cn(
                    "flex h-10 w-10 shrink-0 items-center justify-center rounded-xl",
                    data.provider.is_mock
                      ? "bg-amber-500/10 text-amber-500"
                      : "bg-emerald-500/10 text-emerald-500",
                  )}
                >
                  {data.provider.is_mock ? (
                    <Wand2 className="h-5 w-5" />
                  ) : (
                    <Sparkles className="h-5 w-5" />
                  )}
                </span>
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-semibold text-ink">
                      {data.provider.is_mock ? "Built-in template engine" : "AI provider connected"}
                    </p>
                    <Badge tone={data.provider.is_mock ? "warning" : "success"}>
                      {data.provider.is_mock ? "Template mode" : "Model mode"}
                    </Badge>
                    <Badge tone="neutral">{PLAN_LABELS[selectedOrganization?.plan ?? "FREE"]}</Badge>
                  </div>
                  <p className="mt-1 max-w-2xl text-xs leading-5 text-ink-muted">
                    {data.provider.is_mock ? (
                      <>
                        Generates structured copy with platform limits and your brief. This is a
                        deterministic template engine, not an LLM. Connect an OpenAI-compatible
                        provider with <code className="font-mono">AI_PROVIDER</code> to use a model.
                      </>
                    ) : (
                      <>Copy is generated by {data.provider.model} through your configured provider.</>
                    )}
                  </p>
                </div>
              </div>

              <div className="w-full max-w-sm shrink-0">
                <div className="flex items-center justify-between text-xs text-ink-muted">
                  <span className="font-medium">AI generations this month</span>
                  <span>
                    {data.usage.used} / {data.usage.limit}
                  </span>
                </div>
                <div className="mt-2 h-2 overflow-hidden rounded-full bg-surface-muted">
                  <div
                    className={cn(
                      "h-full rounded-full",
                      data.usage.remaining === 0
                        ? "bg-rose-500"
                        : "bg-gradient-to-r from-brand-500 to-accent-500",
                    )}
                    style={{
                      width: `${Math.min(100, Math.round((data.usage.used / data.usage.limit) * 100))}%`,
                    }}
                  />
                </div>
                <p className="mt-1.5 text-xs text-ink-faint">
                  {data.usage.remaining} remaining · resets {formatDate(data.usage.resets_at)}
                </p>
              </div>
            </div>
          </Card>

          {data.projects.length === 0 ? (
            <Card>
              <EmptyState
                icon={PenLine}
                title="No campaigns yet"
                description="Create a brief with your product, audience and offer. Then generate tailored copy for each platform in seconds."
                action={
                  canEdit ? (
                    <Button onClick={openCreate}>
                      <Plus className="h-4 w-4" /> Create your first campaign
                    </Button>
                  ) : (
                    <p className="text-xs text-ink-faint">
                      Ask a content creator, marketing manager or administrator to start a campaign.
                    </p>
                  )
                }
                className="border-none bg-transparent"
              />
            </Card>
          ) : (
            <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
              {data.projects.map((project) => (
                <Link key={project.id} href={`/studio/${project.id}`} className="group">
                  <Card className="flex h-full flex-col p-5 transition group-hover:border-brand-400/50 group-hover:shadow-glow">
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <h2 className="text-base font-semibold text-ink group-hover:text-brand-600 dark:group-hover:text-brand-300">
                          {project.product_name}
                        </h2>
                        <p className="mt-0.5 text-xs text-ink-faint">
                          {OBJECTIVE_LABELS[project.objective]} · {project.tone}
                        </p>
                      </div>
                      <Badge tone={AD_STATUS_TONES[project.status]}>
                        {AD_STATUS_LABELS[project.status]}
                      </Badge>
                    </div>

                    <p className="mt-3 line-clamp-2 text-sm text-ink-muted">
                      {project.target_audience}
                    </p>

                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {project.platforms.length > 0 ? (
                        project.platforms.map((platform) => (
                          <Badge key={platform} tone="neutral">
                            {PLATFORM_LABELS[platform]}
                          </Badge>
                        ))
                      ) : (
                        <span className="text-xs text-ink-faint">No variants generated yet</span>
                      )}
                    </div>

                    <div className="mt-auto flex items-center justify-between gap-2 pt-5 text-xs text-ink-faint">
                      <span className="inline-flex items-center gap-3">
                        <span className="inline-flex items-center gap-1">
                          <Layers className="h-3.5 w-3.5" /> {project.variant_count}
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <ImageIcon className="h-3.5 w-3.5" /> {project.asset_count}
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <Clock3 className="h-3.5 w-3.5" /> {formatDate(project.updated_at)}
                        </span>
                      </span>
                      <ArrowRight className="h-4 w-4 transition group-hover:translate-x-0.5 group-hover:text-brand-500" />
                    </div>
                  </Card>
                </Link>
              ))}
            </div>
          )}

          <div className="mt-6 flex flex-wrap items-center gap-2 text-xs text-ink-faint">
            <ShieldCheck className="h-4 w-4" />
            <span>
              Drafts stay private to your organization. A marketing manager or administrator must
              approve copy before it is ready to publish.
            </span>
            <Clapperboard className="ml-2 h-4 w-4" />
            <span>Each platform generation counts once against your monthly plan.</span>
          </div>
        </>
      ) : null}

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title="New campaign brief"
        description="The more specific your brief, the more useful the generated copy will be."
        widthClassName="max-w-2xl"
      >
        {formError ? (
          <Alert kind="error" className="mb-4">
            {formError}
          </Alert>
        ) : null}
        <form onSubmit={submit} className="space-y-4">
          <Input
            label="Product or service name"
            value={form.product_name}
            onChange={(event) => update("product_name", event.target.value)}
            minLength={2}
            maxLength={200}
            required
          />
          <Textarea
            label="What are you promoting?"
            hint="Describe the product, its benefits and what makes it different."
            value={form.product_description}
            onChange={(event) => update("product_description", event.target.value)}
            minLength={10}
            maxLength={4000}
            required
          />
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Price (optional)"
              placeholder="e.g. RWF 12,000 / 500g"
              value={form.price}
              onChange={(event) => update("price", event.target.value)}
              maxLength={50}
            />
            <Input
              label="Offer or promotion (optional)"
              placeholder="e.g. Free delivery this week"
              value={form.promotion}
              onChange={(event) => update("promotion", event.target.value)}
              maxLength={300}
            />
          </div>
          <Input
            label="Target audience"
            value={form.target_audience}
            onChange={(event) => update("target_audience", event.target.value)}
            placeholder="e.g. Coffee lovers and office managers in Kigali"
            minLength={2}
            maxLength={300}
            required
          />
          <div className="grid gap-4 sm:grid-cols-2">
            <Select
              label="Campaign objective"
              value={form.objective}
              onChange={(event) => update("objective", event.target.value as AdObjective)}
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
              onChange={(event) => update("tone", event.target.value)}
            >
              {BRAND_TONES.map((tone) => (
                <option key={tone.value} value={tone.value}>
                  {tone.label}
                </option>
              ))}
            </Select>
          </div>
          <div className="flex justify-end gap-3 pt-2">
            <Button type="button" variant="ghost" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              Create campaign
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

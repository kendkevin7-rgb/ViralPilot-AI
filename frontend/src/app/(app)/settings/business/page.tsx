"use client";

import { useState } from "react";
import { MapPin, Pencil, Plus, Sparkles, Star, Store, Trash2 } from "lucide-react";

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
import { useAuth } from "@/lib/auth";
import { useResource } from "@/lib/useResource";
import {
  BRAND_TONES,
  COUNTRIES,
  countryName,
  getErrorMessage,
  INDUSTRIES,
  PLAN_LABELS,
  ROLE_LABELS,
} from "@/lib/utils";
import type { BusinessProfile, BusinessProfileInput, DashboardSummary } from "@/types";

interface ProfileFormState {
  name: string;
  industry: string;
  country: string;
  city: string;
  website: string;
  brand_tone: string;
  target_audience: string;
  description: string;
}

const emptyForm: ProfileFormState = {
  name: "",
  industry: "",
  country: "RW",
  city: "",
  website: "",
  brand_tone: "professional",
  target_audience: "",
  description: "",
};

export default function BusinessSettingsPage() {
  const toast = useToast();
  const { selectedOrgId, refreshMe } = useAuth();
  const { data, loading, error, refresh } = useResource<DashboardSummary>(
    selectedOrgId
      ? () => apiFetch<DashboardSummary>(`/organizations/${selectedOrgId}/dashboard`)
      : null,
    [selectedOrgId],
  );

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<BusinessProfile | null>(null);
  const [form, setForm] = useState<ProfileFormState>(emptyForm);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<BusinessProfile | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [primaryUpdatingId, setPrimaryUpdatingId] = useState<string | null>(null);

  const canEdit = data ? ["OWNER", "ADMIN", "MARKETING_MANAGER"].includes(data.role) : false;
  const atLimit = data ? data.business_profile_count >= data.limits.business_profiles : false;

  function update<K extends keyof ProfileFormState>(field: K, value: ProfileFormState[K]) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function openCreate() {
    setEditing(null);
    setForm({ ...emptyForm, country: "RW" });
    setFormError(null);
    setModalOpen(true);
  }

  function openEdit(profile: BusinessProfile) {
    setEditing(profile);
    setForm({
      name: profile.name,
      industry: profile.industry,
      country: profile.country,
      city: profile.city ?? "",
      website: profile.website ?? "",
      brand_tone: profile.brand_tone ?? "professional",
      target_audience: profile.target_audience ?? "",
      description: profile.description ?? "",
    });
    setFormError(null);
    setModalOpen(true);
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!selectedOrgId) return;
    setFormError(null);
    setSaving(true);
    const payload: BusinessProfileInput = {
      name: form.name,
      industry: form.industry,
      country: form.country,
      city: form.city || null,
      website: form.website || null,
      brand_tone: form.brand_tone || null,
      target_audience: form.target_audience || null,
      description: form.description || null,
    };
    try {
      if (editing) {
        await apiFetch<BusinessProfile>(
          `/organizations/${selectedOrgId}/business-profiles/${editing.id}`,
          { method: "PATCH", body: payload },
        );
        toast.success("Business profile updated.");
      } else {
        await apiFetch<BusinessProfile>(
          `/organizations/${selectedOrgId}/business-profiles`,
          { method: "POST", body: payload },
        );
        toast.success("Business profile created.");
      }
      setModalOpen(false);
      refresh();
      await refreshMe().catch(() => undefined);
    } catch (err) {
      setFormError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  async function setPrimary(profile: BusinessProfile) {
    if (!selectedOrgId || profile.is_primary) return;
    setPrimaryUpdatingId(profile.id);
    try {
      await apiFetch(
        `/organizations/${selectedOrgId}/business-profiles/${profile.id}`,
        { method: "PATCH", body: { is_primary: true } },
      );
      toast.success(`${profile.name} is now your primary profile.`);
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setPrimaryUpdatingId(null);
    }
  }

  async function confirmDelete() {
    if (!selectedOrgId || !deleteTarget) return;
    setDeleting(true);
    try {
      await apiFetch(
        `/organizations/${selectedOrgId}/business-profiles/${deleteTarget.id}`,
        { method: "DELETE" },
      );
      toast.success("Business profile deleted.");
      setDeleteTarget(null);
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setDeleting(false);
    }
  }

  if (!selectedOrgId) {
    return (
      <div>
        <PageHeader title="Business Profile" />
        <Alert kind="info">Select an organization to manage its business profiles.</Alert>
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Business profiles"
        description="The context your future AI content, trends and recommendations will be built on."
        actions={
          canEdit ? (
            <Button onClick={openCreate} disabled={atLimit}>
              <Plus className="h-4 w-4" /> Add profile
            </Button>
          ) : null
        }
      />

      {!canEdit ? (
        <Alert kind="info" className="mb-5">
          You have read-only access as {data ? ROLE_LABELS[data.role] : "a member"}. Owners,
          administrators and marketing managers can edit profiles.
        </Alert>
      ) : null}

      {error ? (
        <Alert kind="error" title="Could not load profiles">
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
          <Card className="mb-6 flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap items-center gap-2 text-sm text-ink-muted">
              <Badge tone="brand">{PLAN_LABELS[data.plan]} plan</Badge>
              <span>
                {data.business_profile_count} of {data.limits.business_profiles} business profiles
                used
              </span>
            </div>
            {atLimit ? (
              <p className="text-xs text-ink-faint">
                Plan limit reached. Additional profiles unlock on higher plans when billing
                launches.
              </p>
            ) : null}
          </Card>

          {data.profiles.length === 0 ? (
            <Card>
              <EmptyState
                icon={Store}
                title="No business profile yet"
                description="Add your products, audience and brand tone so ViralPilot can tailor future AI work to your business."
                action={
                  canEdit ? (
                    <Button onClick={openCreate}>
                      <Plus className="h-4 w-4" /> Create profile
                    </Button>
                  ) : null
                }
                className="border-none bg-transparent"
              />
            </Card>
          ) : (
            <div className="grid gap-5 lg:grid-cols-2">
              {data.profiles.map((profile) => (
                <Card key={profile.id} className="flex flex-col p-5">
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-start gap-3">
                      <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-500/10 text-brand-500 dark:text-brand-300">
                        <Store className="h-5 w-5" />
                      </span>
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <h2 className="text-lg font-semibold text-ink">{profile.name}</h2>
                          {profile.is_primary ? (
                            <Badge tone="brand">
                              <Star className="h-3 w-3" /> Primary
                            </Badge>
                          ) : null}
                        </div>
                        <p className="text-sm text-ink-muted">{profile.industry}</p>
                      </div>
                    </div>
                  </div>

                  <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-faint">
                    <span className="inline-flex items-center gap-1">
                      <MapPin className="h-3.5 w-3.5" />
                      {profile.city ? `${profile.city}, ` : ""}
                      {countryName(profile.country)}
                    </span>
                    {profile.brand_tone ? (
                      <span className="inline-flex items-center gap-1">
                        <Sparkles className="h-3.5 w-3.5" />
                        {profile.brand_tone}
                      </span>
                    ) : null}
                  </div>

                  {profile.description ? (
                    <p className="mt-3 line-clamp-3 text-sm leading-6 text-ink-muted">
                      {profile.description}
                    </p>
                  ) : null}

                  {profile.target_audience ? (
                    <p className="mt-2 line-clamp-2 text-xs text-ink-faint">
                      <span className="font-medium text-ink-muted">Audience:</span>{" "}
                      {profile.target_audience}
                    </p>
                  ) : null}

                  {canEdit ? (
                    <div className="mt-auto flex flex-wrap items-center gap-2 pt-5">
                      <Button variant="secondary" size="sm" onClick={() => openEdit(profile)}>
                        <Pencil className="h-3.5 w-3.5" /> Edit
                      </Button>
                      {!profile.is_primary ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          loading={primaryUpdatingId === profile.id}
                          onClick={() => void setPrimary(profile)}
                        >
                          <Star className="h-3.5 w-3.5" /> Set primary
                        </Button>
                      ) : null}
                      <Button
                        variant="ghost"
                        size="sm"
                        className="text-rose-500 hover:bg-rose-500/10 hover:text-rose-500"
                        onClick={() => setDeleteTarget(profile)}
                      >
                        <Trash2 className="h-3.5 w-3.5" /> Delete
                      </Button>
                    </div>
                  ) : null}
                </Card>
              ))}
            </div>
          )}
        </>
      ) : null}

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? "Edit business profile" : "New business profile"}
        description="This information helps shape future AI-generated content and recommendations."
        widthClassName="max-w-2xl"
      >
        {formError ? (
          <Alert kind="error" className="mb-4">
            {formError}
          </Alert>
        ) : null}
        <form onSubmit={submit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Business name"
              value={form.name}
              onChange={(event) => update("name", event.target.value)}
              required
            />
            <Select
              label="Industry"
              value={form.industry}
              onChange={(event) => update("industry", event.target.value)}
              required
            >
              <option value="">Select an industry</option>
              {INDUSTRIES.map((industry) => (
                <option key={industry} value={industry}>
                  {industry}
                </option>
              ))}
            </Select>
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <Select
              label="Country"
              value={form.country}
              onChange={(event) => update("country", event.target.value)}
            >
              {COUNTRIES.map((country) => (
                <option key={country.code} value={country.code}>
                  {country.name}
                </option>
              ))}
            </Select>
            <Input
              label="City"
              value={form.city}
              onChange={(event) => update("city", event.target.value)}
            />
            <Select
              label="Brand tone"
              value={form.brand_tone}
              onChange={(event) => update("brand_tone", event.target.value)}
            >
              {BRAND_TONES.map((tone) => (
                <option key={tone.value} value={tone.value}>
                  {tone.label}
                </option>
              ))}
            </Select>
          </div>
          <Input
            label="Website"
            type="url"
            placeholder="https://yourbusiness.com"
            value={form.website}
            onChange={(event) => update("website", event.target.value)}
          />
          <Textarea
            label="What does your business offer?"
            value={form.description}
            onChange={(event) => update("description", event.target.value)}
            placeholder="Describe your products, services and what makes you different."
          />
          <Textarea
            label="Target audience"
            value={form.target_audience}
            onChange={(event) => update("target_audience", event.target.value)}
            placeholder="Who are your ideal customers?"
          />
          <div className="flex justify-end gap-3 pt-2">
            <Button type="button" variant="ghost" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              {editing ? "Save changes" : "Create profile"}
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Delete business profile"
        description="This action cannot be undone."
      >
        <p className="text-sm text-ink-muted">
          Delete <strong className="text-ink">{deleteTarget?.name}</strong>? If it is your primary
          profile, another profile will be promoted automatically.
        </p>
        <div className="mt-5 flex justify-end gap-3">
          <Button variant="ghost" onClick={() => setDeleteTarget(null)}>
            Cancel
          </Button>
          <Button variant="danger" loading={deleting} onClick={() => void confirmDelete()}>
            Delete profile
          </Button>
        </div>
      </Modal>
    </div>
  );
}

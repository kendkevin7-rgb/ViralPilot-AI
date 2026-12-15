"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, ArrowRight, Check, PartyPopper, Sparkles } from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input, Select, Textarea } from "@/components/ui/Field";
import { PageHeader } from "@/components/ui/PageHeader";
import { Spinner } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  BRAND_TONES,
  cn,
  COUNTRIES,
  getErrorMessage,
  INDUSTRIES,
} from "@/lib/utils";
import type { BusinessProfile, DashboardSummary } from "@/types";

const steps = ["Welcome", "Business profile", "Ready"];

const emptyForm = {
  name: "",
  industry: "",
  description: "",
  country: "RW",
  city: "",
  website: "",
  target_audience: "",
  brand_tone: "professional",
};

export default function OnboardingPage() {
  const router = useRouter();
  const toast = useToast();
  const { user, selectedOrgId, selectedOrganization, refreshMe } = useAuth();
  const [step, setStep] = useState(0);
  const [checking, setChecking] = useState(true);
  const [existingProfile, setExistingProfile] = useState<BusinessProfile | null>(null);
  const [form, setForm] = useState(emptyForm);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (selectedOrganization) {
      setForm((current) => ({ ...current, name: selectedOrganization.name }));
    }
  }, [selectedOrganization]);

  useEffect(() => {
    let cancelled = false;
    if (!selectedOrgId) {
      setChecking(false);
      return;
    }
    apiFetch<DashboardSummary>(`/organizations/${selectedOrgId}/dashboard`)
      .then((summary) => {
        if (cancelled) return;
        const primary = summary.primary_profile ?? summary.profiles[0] ?? null;
        if (primary) {
          setExistingProfile(primary);
          setStep(2);
        }
      })
      .catch(() => undefined)
      .finally(() => {
        if (!cancelled) setChecking(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedOrgId]);

  function update(field: keyof typeof form, value: string) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function submitProfile(event: React.FormEvent) {
    event.preventDefault();
    if (!selectedOrgId) return;
    setError(null);
    setSaving(true);
    try {
      const profile = await apiFetch<BusinessProfile>(
        `/organizations/${selectedOrgId}/business-profiles`,
        {
          method: "POST",
          body: {
            name: form.name,
            industry: form.industry,
            description: form.description || null,
            country: form.country,
            city: form.city || null,
            website: form.website || null,
            target_audience: form.target_audience || null,
            brand_tone: form.brand_tone || null,
          },
        },
      );
      setExistingProfile(profile);
      await refreshMe().catch(() => undefined);
      toast.success("Your business profile was created.", "Profile ready");
      setStep(2);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  if (!selectedOrgId) {
    return (
      <div>
        <PageHeader title="Onboarding" />
        <Alert kind="info" title="No workspace selected">
          You are not a member of an organization yet. Visit the dashboard for next steps.
        </Alert>
        <Link href="/dashboard" className="mt-4 inline-block">
          <Button variant="secondary">Back to dashboard</Button>
        </Link>
      </div>
    );
  }

  if (checking) {
    return (
      <div className="flex justify-center py-20">
        <Spinner className="h-6 w-6 text-brand-400" />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader
        title={step === 2 ? "You're all set" : "Set up your workspace"}
        description={
          selectedOrganization
            ? `${selectedOrganization.name} is ready. Let's make the workspace yours.`
            : "Let's make the workspace yours."
        }
      />

      <div className="mb-6 flex items-center gap-2">
        {steps.map((label, index) => (
          <div key={label} className="flex flex-1 items-center gap-2">
            <div className="flex items-center gap-2">
              <span
                className={cn(
                  "flex h-7 w-7 items-center justify-center rounded-full text-xs font-bold",
                  index < step
                    ? "bg-emerald-500/15 text-emerald-500"
                    : index === step
                      ? "bg-brand-500 text-white"
                      : "bg-surface-muted text-ink-faint",
                )}
              >
                {index < step ? <Check className="h-3.5 w-3.5" /> : index + 1}
              </span>
              <span
                className={cn(
                  "hidden text-xs font-medium sm:block",
                  index === step ? "text-ink" : "text-ink-faint",
                )}
              >
                {label}
              </span>
            </div>
            {index < steps.length - 1 ? <div className="h-px flex-1 bg-line" /> : null}
          </div>
        ))}
      </div>

      {step === 0 ? (
        <Card className="p-6 sm:p-8">
          <span className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-500/10 text-brand-500">
            <Sparkles className="h-6 w-6" />
          </span>
          <h2 className="mt-4 text-xl font-semibold text-ink">Welcome to ViralPilot AI</h2>
          <p className="mt-2 text-sm leading-6 text-ink-muted">
            Your organization workspace has been created with you as the owner. Next, add a
            business profile so every future caption, campaign and recommendation is tailored to
            your brand.
          </p>
          <ul className="mt-5 space-y-2 text-sm text-ink-muted">
            <li className="flex items-center gap-2">
              <Check className="h-4 w-4 text-emerald-500" /> Owner access confirmed
            </li>
            <li className="flex items-center gap-2">
              <Check className="h-4 w-4 text-emerald-500" /> Free plan workspace created
            </li>
            <li className="flex items-center gap-2">
              {user?.email_verified ? (
                <Check className="h-4 w-4 text-emerald-500" />
              ) : (
                <span className="h-4 w-4 rounded-full border border-line" />
              )}
              Email verification {user?.email_verified ? "complete" : "pending"}
            </li>
          </ul>
          <div className="mt-7 flex flex-wrap items-center gap-3">
            <Button onClick={() => setStep(1)}>
              Add business profile <ArrowRight className="h-4 w-4" />
            </Button>
            <Link href="/dashboard">
              <Button variant="ghost">Skip for now</Button>
            </Link>
          </div>
        </Card>
      ) : null}

      {step === 1 ? (
        <Card className="p-6 sm:p-8">
          <div className="flex items-center justify-between gap-3">
            <div>
              <h2 className="text-xl font-semibold text-ink">Business profile</h2>
              <p className="mt-1 text-sm text-ink-muted">
                This context powers your future AI content and recommendations.
              </p>
            </div>
            <Button variant="ghost" onClick={() => setStep(0)} size="sm">
              <ArrowLeft className="h-4 w-4" /> Back
            </Button>
          </div>

          {error ? (
            <Alert kind="error" className="mt-5">
              {error}
            </Alert>
          ) : null}

          <form onSubmit={submitProfile} className="mt-5 space-y-4">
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
                placeholder="Kigali"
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
              value={form.website}
              onChange={(event) => update("website", event.target.value)}
              placeholder="https://yourbusiness.com"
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

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Button type="submit" loading={saving}>
                Save profile <ArrowRight className="h-4 w-4" />
              </Button>
              <Link href="/dashboard">
                <Button type="button" variant="ghost">
                  Skip for now
                </Button>
              </Link>
            </div>
          </form>
        </Card>
      ) : null}

      {step === 2 ? (
        <Card className="p-6 text-center sm:p-8">
          <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-500/10 text-emerald-500">
            <PartyPopper className="h-7 w-7" />
          </span>
          <h2 className="mt-4 text-xl font-semibold text-ink">Your workspace is ready</h2>
          <p className="mx-auto mt-2 max-w-md text-sm text-ink-muted">
            {existingProfile
              ? `${existingProfile.name} is set as your primary business profile.`
              : "You can add a business profile at any time from the settings page."}
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Button onClick={() => router.push("/dashboard")}>
              Go to dashboard <ArrowRight className="h-4 w-4" />
            </Button>
            <Button variant="secondary" onClick={() => router.push("/team")}>
              Invite your team
            </Button>
            <Link href="/settings/business">
              <Button variant="ghost">Review profile</Button>
            </Link>
          </div>
        </Card>
      ) : null}
    </div>
  );
}

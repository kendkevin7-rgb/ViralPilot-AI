"use client";

import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  Bell,
  Bot,
  Building2,
  Check,
  Circle,
  Clock3,
  CreditCard,
  Megaphone,
  PenLine,
  Sparkles,
  Store,
  TrendingUp,
  Users,
} from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Badge, Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageHeader } from "@/components/ui/PageHeader";
import { Spinner } from "@/components/ui/Spinner";
import { StatCard } from "@/components/ui/StatCard";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useResource } from "@/lib/useResource";
import { cn, firstName, PLAN_LABELS, ROLE_LABELS } from "@/lib/utils";
import type { DashboardSummary } from "@/types";

const roadmap = [
  {
    icon: BarChart3,
    title: "Cross-platform Analytics",
    description: "Reach, engagement, best-time windows and audience activity with visible data coverage.",
    phase: "Available",
    href: "/analytics",
  },
  {
    icon: Bot,
    title: "AI Marketing Assistant",
    description: "Evidence-backed recommendations grounded in your own workspace data.",
    phase: "Available",
    href: "/assistant",
  },
  {
    icon: Megaphone,
    title: "Campaign Management",
    description: "Group posts by objective, attach publishing jobs and compare results.",
    phase: "Available",
    href: "/campaigns",
  },
  {
    icon: CreditCard,
    title: "Billing & Subscription",
    description: "Plan limits, usage, invoices and mock checkout for local development.",
    phase: "Available",
    href: "/billing",
  },
  {
    icon: Bell,
    title: "Notifications",
    description: "Publishing outcomes, account issues, trends and milestones in one inbox.",
    phase: "Available",
    href: "/notifications",
  },
];

export default function DashboardPage() {
  const { user, selectedOrgId } = useAuth();

  const { data, loading, error, refresh } = useResource<DashboardSummary>(
    selectedOrgId
      ? () => apiFetch<DashboardSummary>(`/organizations/${selectedOrgId}/dashboard`)
      : null,
    [selectedOrgId],
  );

  if (!selectedOrgId) {
    return (
      <div>
        <PageHeader
          title={`Welcome, ${user ? firstName(user.full_name) : "there"}`}
          description="Your account is ready. Join an organization or create one to start using the workspace."
        />
        <Card>
          <EmptyState
            icon={Building2}
            title="No workspace assigned"
            description={
              user?.platform_role === "SUPER_ADMIN"
                ? "You are signed in as a platform administrator. Use the Admin Console to review organizations and users."
                : "Ask an organization administrator to invite you, or create a new workspace from the registration page."
            }
            action={
              user?.platform_role === "SUPER_ADMIN" ? (
                <Link href="/admin">
                  <span className="inline-flex items-center gap-2 font-semibold text-brand-600 dark:text-brand-300">
                    Open Admin Console <ArrowRight className="h-4 w-4" />
                  </span>
                </Link>
              ) : null
            }
          />
        </Card>
      </div>
    );
  }

  if (loading && !data) {
    return (
      <div>
        <PageHeader title="Dashboard" description="Loading your workspace summary…" />
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[0, 1, 2, 3].map((item) => (
            <div key={item} className="card h-28 animate-pulse bg-surface-muted/50" />
          ))}
        </div>
        <div className="mt-4 flex justify-center py-10">
          <Spinner className="h-5 w-5 text-brand-400" />
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div>
        <PageHeader title="Dashboard" />
        <Alert kind="error" title="Could not load your dashboard">
          {error ?? "Please try again."}
        </Alert>
        <button
          type="button"
          onClick={refresh}
          className="mt-4 text-sm font-semibold text-brand-600 dark:text-brand-300"
        >
          Retry
        </button>
      </div>
    );
  }

  const setupItems = [
    {
      label: "Verify your email address",
      description: "Confirm your email to secure your account.",
      done: data.setup.email_verified,
      href: "/settings/account",
      cta: "Verify email",
    },
    {
      label: "Create your business profile",
      description: "Tell the AI about your products, audience and tone.",
      done: data.setup.business_profile_created,
      href: "/settings/business",
      cta: "Add profile",
    },
    {
      label: "Choose a primary brand profile",
      description: "The primary profile powers future recommendations.",
      done: data.setup.primary_profile_set,
      href: "/settings/business",
      cta: "Set primary",
    },
    {
      label: "Invite a teammate",
      description: "Bring in marketers, creators or analysts.",
      done: data.setup.team_invited,
      href: "/team",
      cta: "Invite team",
    },
  ];
  const completed = setupItems.filter((item) => item.done).length;
  const progress = Math.round((completed / setupItems.length) * 100);

  return (
    <div>
      <PageHeader
        title={`Welcome back, ${user ? firstName(user.full_name) : "there"}`}
        description={`Here is the current state of ${data.organization_name}.`}
        actions={
          <>
            <Badge tone="brand">{PLAN_LABELS[data.plan]} plan</Badge>
            <Badge tone="neutral">{ROLE_LABELS[data.role]}</Badge>
          </>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Team members"
          value={String(data.member_count)}
          hint={`${data.limits.team_members} included in your plan`}
          icon={Users}
        />
        <StatCard
          label="Business profiles"
          value={String(data.business_profile_count)}
          hint={`${data.limits.business_profiles} available on your plan`}
          icon={Store}
          tone="accent"
        />
        <StatCard
          label="Pending invitations"
          value={String(data.active_invitation_count)}
          hint="Awaiting acceptance"
          icon={Sparkles}
          tone="amber"
        />
        <StatCard
          label="AI generations"
          value={`${data.ai_usage.used} / ${data.ai_usage.limit}`}
          hint={`${data.ai_usage.remaining} remaining this month · ${data.ai_usage.provider_is_mock ? "template mode" : data.ai_usage.provider_model}`}
          icon={PenLine}
          tone="emerald"
        />
      </div>

      <Card className="mt-6 flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-accent-500 text-white">
            <PenLine className="h-5 w-5" />
          </span>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-semibold text-ink">AI Ad Studio is live</h2>
              <Badge tone="success">Live</Badge>
            </div>
            <p className="mt-1 max-w-2xl text-sm text-ink-muted">
              Turn a product brief into platform-ready copy for Instagram, Facebook, TikTok, X,
              LinkedIn and WhatsApp — with approval controls.
            </p>
          </div>
        </div>
        <Link
          href="/studio"
          className="inline-flex h-10 shrink-0 items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-brand-500 to-accent-500 px-4 text-sm font-semibold text-white shadow-lg shadow-brand-500/25 transition hover:from-brand-400 hover:to-accent-400"
        >
          Open studio <ArrowRight className="h-4 w-4" />
        </Link>
      </Card>

      <div className="mt-6 grid gap-6 lg:grid-cols-5">
        <Card className="p-5 lg:col-span-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold text-ink">Workspace setup</h2>
              <p className="mt-0.5 text-sm text-ink-muted">
                {completed} of {setupItems.length} steps completed
              </p>
            </div>
            <span className="text-sm font-semibold text-brand-600 dark:text-brand-300">
              {progress}%
            </span>
          </div>
          <div className="mt-3 h-2 overflow-hidden rounded-full bg-surface-muted">
            <div
              className="h-full rounded-full bg-gradient-to-r from-brand-500 to-accent-500 transition-all"
              style={{ width: `${progress}%` }}
            />
          </div>

          <ul className="mt-5 space-y-2.5">
            {setupItems.map((item) => (
              <li
                key={item.label}
                className="flex items-center gap-3 rounded-xl border border-line bg-surface-muted/30 p-3"
              >
                <span
                  className={cn(
                    "flex h-7 w-7 shrink-0 items-center justify-center rounded-full",
                    item.done
                      ? "bg-emerald-500/15 text-emerald-500"
                      : "bg-surface text-ink-faint",
                  )}
                >
                  {item.done ? <Check className="h-4 w-4" /> : <Circle className="h-4 w-4" />}
                </span>
                <div className="min-w-0 flex-1">
                  <p
                    className={cn(
                      "text-sm font-medium",
                      item.done ? "text-ink-muted line-through" : "text-ink",
                    )}
                  >
                    {item.label}
                  </p>
                  <p className="text-xs text-ink-faint">{item.description}</p>
                </div>
                {!item.done ? (
                  <Link
                    href={item.href}
                    className="shrink-0 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-brand-600 transition hover:bg-brand-500/10 dark:text-brand-300"
                  >
                    {item.cta}
                  </Link>
                ) : (
                  <Check className="h-4 w-4 shrink-0 text-emerald-500" aria-label="Completed" />
                )}
              </li>
            ))}
          </ul>
        </Card>

        <div className="space-y-4 lg:col-span-2">
          <Card className="p-5">
            <h2 className="text-base font-semibold text-ink">Primary brand profile</h2>
            {data.primary_profile ? (
              <div className="mt-3">
                <p className="text-lg font-semibold text-ink">{data.primary_profile.name}</p>
                <p className="text-sm text-ink-muted">{data.primary_profile.industry}</p>
                {data.primary_profile.description ? (
                  <p className="mt-2 line-clamp-3 text-sm text-ink-muted">
                    {data.primary_profile.description}
                  </p>
                ) : null}
                <div className="mt-3 flex flex-wrap gap-2">
                  {data.primary_profile.city ? (
                    <Badge tone="neutral">{data.primary_profile.city}</Badge>
                  ) : null}
                  {data.primary_profile.brand_tone ? (
                    <Badge tone="accent">{data.primary_profile.brand_tone}</Badge>
                  ) : null}
                </div>
                <Link
                  href="/settings/business"
                  className="mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-brand-600 dark:text-brand-300"
                >
                  Manage profile <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            ) : (
              <div className="mt-3 rounded-xl border border-dashed border-line p-4 text-sm text-ink-muted">
                Add a business profile so future AI features understand your brand.
                <Link
                  href="/settings/business"
                  className="mt-2 flex items-center gap-1.5 font-semibold text-brand-600 dark:text-brand-300"
                >
                  Create business profile <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            )}
          </Card>

          <Card className="p-5">
            <h2 className="text-base font-semibold text-ink">Quick actions</h2>
            <div className="mt-3 space-y-2">
              <Link
                href="/studio"
                className="flex items-center justify-between rounded-xl border border-line px-3 py-2.5 text-sm font-medium text-ink transition hover:border-brand-400/50 hover:bg-surface-muted"
              >
                Create an ad campaign <PenLine className="h-4 w-4 text-ink-faint" />
              </Link>
              <Link
                href="/trends"
                className="flex items-center justify-between rounded-xl border border-line px-3 py-2.5 text-sm font-medium text-ink transition hover:border-brand-400/50 hover:bg-surface-muted"
              >
                Review trend signals <TrendingUp className="h-4 w-4 text-ink-faint" />
              </Link>
              <Link
                href="/analytics"
                className="flex items-center justify-between rounded-xl border border-line px-3 py-2.5 text-sm font-medium text-ink transition hover:border-brand-400/50 hover:bg-surface-muted"
              >
                Open analytics <BarChart3 className="h-4 w-4 text-ink-faint" />
              </Link>
              <Link
                href="/campaigns"
                className="flex items-center justify-between rounded-xl border border-line px-3 py-2.5 text-sm font-medium text-ink transition hover:border-brand-400/50 hover:bg-surface-muted"
              >
                Manage campaigns <Megaphone className="h-4 w-4 text-ink-faint" />
              </Link>
              <Link
                href="/assistant"
                className="flex items-center justify-between rounded-xl border border-line px-3 py-2.5 text-sm font-medium text-ink transition hover:border-brand-400/50 hover:bg-surface-muted"
              >
                Ask the AI assistant <Bot className="h-4 w-4 text-ink-faint" />
              </Link>
              <Link
                href="/billing"
                className="flex items-center justify-between rounded-xl border border-line px-3 py-2.5 text-sm font-medium text-ink transition hover:border-brand-400/50 hover:bg-surface-muted"
              >
                Review plan and usage <CreditCard className="h-4 w-4 text-ink-faint" />
              </Link>
              <Link
                href="/team"
                className="flex items-center justify-between rounded-xl border border-line px-3 py-2.5 text-sm font-medium text-ink transition hover:border-brand-400/50 hover:bg-surface-muted"
              >
                Invite a teammate <Users className="h-4 w-4 text-ink-faint" />
              </Link>
              <Link
                href="/settings/business"
                className="flex items-center justify-between rounded-xl border border-line px-3 py-2.5 text-sm font-medium text-ink transition hover:border-brand-400/50 hover:bg-surface-muted"
              >
                Update your brand profile <Store className="h-4 w-4 text-ink-faint" />
              </Link>
              <Link
                href="/settings/organization"
                className="flex items-center justify-between rounded-xl border border-line px-3 py-2.5 text-sm font-medium text-ink transition hover:border-brand-400/50 hover:bg-surface-muted"
              >
                Organization settings <Building2 className="h-4 w-4 text-ink-faint" />
              </Link>
            </div>
          </Card>
        </div>
      </div>

      <div className="mt-6">
        <div className="mb-3 flex items-center gap-2">
          <Clock3 className="h-4 w-4 text-ink-faint" />
          <h2 className="text-sm font-semibold text-ink">Modules available now</h2>
          <Badge tone="success">Live</Badge>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {roadmap.map((item) => {
            const Icon = item.icon;
            return (
              <Link key={item.title} href={item.href}>
                <Card className="h-full p-4 transition hover:border-brand-400/50">
                  <div className="flex items-center justify-between">
                    <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-500/10 text-brand-500 dark:text-brand-300">
                      <Icon className="h-4 w-4" />
                    </span>
                    <Badge tone="success">{item.phase}</Badge>
                  </div>
                  <h3 className="mt-3 text-sm font-semibold text-ink">{item.title}</h3>
                  <p className="mt-1 text-xs leading-5 text-ink-muted">{item.description}</p>
                </Card>
              </Link>
            );
          })}
        </div>
      </div>
    </div>
  );
}

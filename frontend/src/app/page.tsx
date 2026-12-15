"use client";

import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  Check,
  CalendarClock,
  Layers,
  PenLine,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  Users,
} from "lucide-react";

import { Badge } from "@/components/ui/Card";
import { Logo } from "@/components/ui/Logo";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { useAuth } from "@/lib/auth";
import { PLAN_LIMITS, PLAN_LABELS } from "@/lib/utils";
import type { PlanTier } from "@/types";

const FEATURES = [
  {
    icon: TrendingUp,
    title: "Trend intelligence",
    description:
      "Discover emerging hashtags, topics and content formats with transparent momentum scoring and confidence — never unsupported virality promises. The built-in mock provider demonstrates the workflow until a licensed data source is connected.",
    badge: "Live",
    live: true,
  },
  {
    icon: PenLine,
    title: "AI advertisement studio",
    description:
      "Turn a product brief into captions, headlines, CTAs and platform-specific variations you can edit and approve. The built-in template engine works today; connect a provider for model-generated copy.",
    badge: "Live",
    live: true,
  },
  {
    icon: CalendarClock,
    title: "Smart scheduling",
    description:
      "Plan in a timezone-aware calendar with status tracking, retries and honest failure states. Publishing runs through a provider abstraction; the local mock provider is live and labeled as simulation.",
    badge: "Live · mock",
    live: true,
  },
  {
    icon: Layers,
    title: "Multi-platform publishing",
    description:
      "One provider abstraction for Instagram, Facebook, TikTok, X, LinkedIn and WhatsApp Business. Real network adapters require approved platform apps; nothing is reported as published until a real API confirms it.",
    badge: "Live · mock",
    live: true,
  },
  {
    icon: BarChart3,
    title: "Cross-platform analytics",
    description:
      "Reach, engagement and audience activity in one dashboard. Unavailable metrics are marked clearly, never shown as zero.",
    badge: "Live · mock",
    live: true,
  },
  {
    icon: Users,
    title: "Team workspace & roles",
    description:
      "Owners, administrators, marketing managers, creators and analysts work together with tenant isolation built in.",
    badge: "Live",
    live: true,
  },
];

const WORKFLOW = [
  { step: "01", title: "Set up your brand", description: "Create a business profile with your products, audience and tone." },
  { step: "02", title: "Find the opportunity", description: "Review trend momentum and choose what deserves your budget today." },
  { step: "03", title: "Create and approve", description: "Generate platform-ready content, edit it, and approve before anything publishes." },
  { step: "04", title: "Publish and learn", description: "Schedule across networks, track every status, and compare performance honestly." },
];

const ROLES = [
  { role: "Owner", description: "Controls billing, ownership and every workspace setting." },
  { role: "Administrator", description: "Manages members, profiles and day-to-day configuration." },
  { role: "Marketing Manager", description: "Owns brand profiles, campaigns and content strategy." },
  { role: "Content Creator", description: "Creates and drafts content within approved guardrails." },
  { role: "Analyst", description: "Reads performance data and reports without editing assets." },
];

export default function LandingPage() {
  const { user, isReady } = useAuth();
  const primaryHref = isReady && user ? "/dashboard" : "/register";
  const primaryLabel = isReady && user ? "Open dashboard" : "Start free";

  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-40 border-b border-line bg-background/80 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <Link href="/" aria-label="ViralPilot AI home">
            <Logo />
          </Link>
          <nav className="hidden items-center gap-7 text-sm font-medium text-ink-muted md:flex">
            <a href="#features" className="transition hover:text-ink">Features</a>
            <a href="#workflow" className="transition hover:text-ink">Workflow</a>
            <a href="#roles" className="transition hover:text-ink">Roles</a>
            <a href="#plans" className="transition hover:text-ink">Plans</a>
          </nav>
          <div className="flex items-center gap-2">
            <ThemeToggle />
            {isReady && user ? (
              <Link
                href="/dashboard"
                className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-gradient-to-r from-brand-500 to-accent-500 px-3.5 text-sm font-semibold text-white shadow-lg shadow-brand-500/25"
              >
                Dashboard <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            ) : (
              <>
                <Link
                  href="/login"
                  className="hidden h-9 items-center rounded-xl px-3 text-sm font-semibold text-ink-muted transition hover:bg-surface-muted hover:text-ink sm:inline-flex"
                >
                  Sign in
                </Link>
                <Link
                  href="/register"
                  className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-gradient-to-r from-brand-500 to-accent-500 px-3.5 text-sm font-semibold text-white shadow-lg shadow-brand-500/25"
                >
                  Get started
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main>
        <section className="relative overflow-hidden">
          <div className="absolute inset-x-0 top-0 h-[560px] grid-glow" aria-hidden="true" />
          <div
            className="absolute left-1/2 top-16 h-72 w-72 -translate-x-1/2 rounded-full bg-brand-500/20 blur-3xl"
            aria-hidden="true"
          />
          <div className="relative mx-auto max-w-6xl px-4 pb-20 pt-16 sm:px-6 lg:px-8 lg:pt-24">
            <div className="grid items-center gap-12 lg:grid-cols-2">
              <div className="animate-fade-up">
                <p className="inline-flex items-center gap-2 rounded-full border border-brand-500/25 bg-brand-500/10 px-3 py-1 text-xs font-semibold text-brand-600 dark:text-brand-200">
                  <Sparkles className="h-3.5 w-3.5" />
                  Phase 1–7 complete · Mock providers labeled, nothing faked
                </p>
                <h1 className="mt-5 text-4xl font-bold leading-[1.1] tracking-tight text-ink sm:text-5xl">
                  Run your social marketing from{" "}
                  <span className="text-gradient">one intelligent workspace.</span>
                </h1>
                <p className="mt-5 max-w-xl text-base leading-7 text-ink-muted">
                  ViralPilot AI brings trend discovery, AI content creation, scheduling,
                  multi-platform publishing and analytics together — built for real businesses,
                  with real controls over what gets published.
                </p>
                <div className="mt-7 flex flex-wrap items-center gap-3">
                  <Link
                    href={primaryHref}
                    className="inline-flex h-12 items-center gap-2 rounded-xl bg-gradient-to-r from-brand-500 to-accent-500 px-5 text-sm font-semibold text-white shadow-lg shadow-brand-500/30 transition hover:from-brand-400 hover:to-accent-400"
                  >
                    {primaryLabel} <ArrowRight className="h-4 w-4" />
                  </Link>
                  <Link
                    href="/login"
                    className="inline-flex h-12 items-center rounded-xl border border-line bg-surface px-5 text-sm font-semibold text-ink transition hover:bg-surface-muted"
                  >
                    Sign in
                  </Link>
                </div>
                <ul className="mt-6 flex flex-wrap gap-x-5 gap-y-2 text-xs font-medium text-ink-muted">
                  <li className="inline-flex items-center gap-1.5">
                    <Check className="h-3.5 w-3.5 text-emerald-500" /> No card required
                  </li>
                  <li className="inline-flex items-center gap-1.5">
                    <Check className="h-3.5 w-3.5 text-emerald-500" /> Tenant-isolated data
                  </li>
                  <li className="inline-flex items-center gap-1.5">
                    <Check className="h-3.5 w-3.5 text-emerald-500" /> Role-based access
                  </li>
                </ul>
              </div>

              <div className="relative animate-fade-up">
                <div className="absolute -inset-6 rounded-[2rem] bg-gradient-to-tr from-brand-500/20 via-transparent to-accent-500/20 blur-2xl" aria-hidden="true" />
                <div className="card relative overflow-hidden p-3 sm:p-4">
                  <div className="mb-3 flex items-center justify-between px-1">
                    <div className="flex items-center gap-1.5">
                      <span className="h-2.5 w-2.5 rounded-full bg-rose-400/80" />
                      <span className="h-2.5 w-2.5 rounded-full bg-amber-400/80" />
                      <span className="h-2.5 w-2.5 rounded-full bg-emerald-400/80" />
                    </div>
                    <span className="rounded-md border border-line bg-surface-muted px-2 py-0.5 text-[10px] font-medium text-ink-faint">
                      Product preview
                    </span>
                  </div>
                  <div className="flex gap-3 rounded-xl bg-surface-muted/40 p-3">
                    <div className="hidden w-24 shrink-0 flex-col gap-2 rounded-lg border border-line bg-surface p-2 sm:flex">
                      <div className="flex items-center gap-1.5">
                        <span className="h-5 w-5 rounded-md bg-gradient-to-br from-brand-500 to-accent-500" />
                        <span className="h-2 w-10 rounded bg-ink-faint/30" />
                      </div>
                      <div className="mt-1 h-6 rounded-md bg-brand-500/15" />
                      <div className="h-6 rounded-md bg-surface-muted" />
                      <div className="h-6 rounded-md bg-surface-muted" />
                      <div className="h-6 rounded-md bg-surface-muted" />
                      <div className="mt-auto h-6 rounded-md bg-surface-muted" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <div>
                          <p className="text-xs font-semibold text-ink">Your workspace</p>
                          <p className="text-[10px] text-ink-faint">Owner · Free plan</p>
                        </div>
                        <span className="rounded-md border border-brand-500/25 bg-brand-500/10 px-1.5 py-0.5 text-[9px] font-semibold text-brand-600 dark:text-brand-200">
                          Full platform
                        </span>
                      </div>
                      <div className="mt-3 rounded-lg border border-line bg-surface p-2.5">
                        <p className="text-[10px] font-semibold text-ink">Workspace setup</p>
                        <div className="mt-2 space-y-1.5">
                          <div className="flex items-center gap-1.5 text-[9px] text-ink-muted">
                            <Check className="h-3 w-3 text-emerald-500" /> Account created
                          </div>
                          <div className="flex items-center gap-1.5 text-[9px] text-ink-muted">
                            <Check className="h-3 w-3 text-emerald-500" /> Organization and owner role
                          </div>
                          <div className="flex items-center gap-1.5 text-[9px] text-ink-faint">
                            <span className="h-3 w-3 rounded-full border border-line" /> Add business profile
                          </div>
                          <div className="flex items-center gap-1.5 text-[9px] text-ink-faint">
                            <span className="h-3 w-3 rounded-full border border-line" /> Invite your team
                          </div>
                        </div>
                      </div>
                      <div className="mt-2 grid grid-cols-3 gap-2">
                        {[
                          { label: "Trends", icon: TrendingUp, status: "Live", live: true },
                          { label: "Studio", icon: PenLine, status: "Live", live: true },
                          { label: "Calendar", icon: CalendarClock, status: "Live", live: true },
                        ].map((item) => {
                          const Icon = item.icon;
                          return (
                            <div key={item.label} className="rounded-lg border border-line bg-surface p-2 text-center">
                              <Icon className="mx-auto h-3.5 w-3.5 text-brand-400" />
                              <p className="mt-1 text-[8px] font-medium text-ink-faint">{item.label}</p>
                              <p className={item.live ? "text-[7px] font-semibold text-emerald-500" : "text-[7px] text-ink-faint/80"}>
                                {item.status}
                              </p>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  </div>
                </div>
                <div className="absolute -right-3 top-8 hidden rounded-xl border border-line bg-surface px-3 py-2 shadow-glow sm:block">
                  <p className="flex items-center gap-1.5 text-[11px] font-semibold text-ink">
                    <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" /> Tenant isolated
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section className="border-y border-line bg-surface/50">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-6 px-4 py-6 text-xs font-medium text-ink-muted sm:px-6 lg:px-8">
            <span className="text-ink-faint">Built for growing businesses and agencies:</span>
            {["Retail", "Restaurants", "Fashion & beauty", "Creators", "Agencies", "Multi-brand teams"].map((industry) => (
              <span key={industry} className="inline-flex items-center gap-1.5">
                <span className="h-1.5 w-1.5 rounded-full bg-brand-500" />
                {industry}
              </span>
            ))}
          </div>
        </section>

        <section id="features" className="mx-auto max-w-6xl px-4 py-20 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-widest text-brand-600 dark:text-brand-300">
              The platform
            </p>
            <h2 className="mt-2 text-3xl font-bold tracking-tight text-ink sm:text-4xl">
              One ecosystem instead of six disconnected tools
            </h2>
            <p className="mt-3 text-sm leading-6 text-ink-muted">
              Every module shares the same organization, brand profiles and permissions. Modules
              marked with a phase are on the published roadmap and will be enabled only after they
              are tested against real provider APIs.
            </p>
          </div>
          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((feature) => {
              const Icon = feature.icon;
              return (
                <div key={feature.title} className="card p-5">
                  <div className="flex items-center justify-between">
                    <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-500/10 text-brand-500 dark:text-brand-300">
                      <Icon className="h-5 w-5" />
                    </span>
                    <Badge tone={feature.live ? "success" : "neutral"}>{feature.badge}</Badge>
                  </div>
                  <h3 className="mt-4 text-base font-semibold text-ink">{feature.title}</h3>
                  <p className="mt-2 text-sm leading-6 text-ink-muted">{feature.description}</p>
                </div>
              );
            })}
          </div>
        </section>

        <section id="workflow" className="border-y border-line bg-surface/40">
          <div className="mx-auto max-w-6xl px-4 py-20 sm:px-6 lg:px-8">
            <div className="grid gap-10 lg:grid-cols-2">
              <div>
                <p className="text-xs font-semibold uppercase tracking-widest text-brand-600 dark:text-brand-300">
                  How it works
                </p>
                <h2 className="mt-2 text-3xl font-bold tracking-tight text-ink">
                  From opportunity to evidence, in one loop
                </h2>
                <p className="mt-3 max-w-md text-sm leading-6 text-ink-muted">
                  Publishing never fakes success: the mock provider is labeled as simulation, and a
                  real provider failure surfaces the error and retry history. AI content is only
                  published after your configured authorization.
                </p>
                <div className="mt-6 flex items-center gap-3 rounded-xl border border-line bg-surface p-4">
                  <ShieldCheck className="h-5 w-5 shrink-0 text-emerald-500" />
                  <p className="text-xs leading-5 text-ink-muted">
                    Human approval stays in the loop. ViralPilot respects platform developer
                    policies and never bypasses access controls.
                  </p>
                </div>
              </div>
              <div className="space-y-4">
                {WORKFLOW.map((item) => (
                  <div key={item.step} className="flex gap-4 rounded-2xl border border-line bg-surface p-4">
                    <span className="text-sm font-bold text-brand-500 dark:text-brand-300">{item.step}</span>
                    <div>
                      <h3 className="text-sm font-semibold text-ink">{item.title}</h3>
                      <p className="mt-1 text-sm leading-6 text-ink-muted">{item.description}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        <section id="roles" className="mx-auto max-w-6xl px-4 py-20 sm:px-6 lg:px-8">
          <div className="grid gap-10 lg:grid-cols-5">
            <div className="lg:col-span-2">
              <p className="text-xs font-semibold uppercase tracking-widest text-brand-600 dark:text-brand-300">
                Team ready
              </p>
              <h2 className="mt-2 text-3xl font-bold tracking-tight text-ink">
                The right access for every role
              </h2>
              <p className="mt-3 text-sm leading-6 text-ink-muted">
                Invite your team with scoped roles today. Organization data is isolated per tenant,
                and last-owner protections prevent accidental lockouts.
              </p>
              <Link
                href="/register"
                className="mt-6 inline-flex items-center gap-2 text-sm font-semibold text-brand-600 dark:text-brand-300"
              >
                Create your workspace <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
            <div className="space-y-3 lg:col-span-3">
              {ROLES.map((item) => (
                <div key={item.role} className="flex items-start gap-3 rounded-xl border border-line bg-surface p-4">
                  <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand-500/10">
                    <Users className="h-4 w-4 text-brand-500 dark:text-brand-300" />
                  </span>
                  <div>
                    <p className="text-sm font-semibold text-ink">{item.role}</p>
                    <p className="text-xs leading-5 text-ink-muted">{item.description}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id="plans" className="border-y border-line bg-surface/40">
          <div className="mx-auto max-w-6xl px-4 py-20 sm:px-6 lg:px-8">
            <div className="max-w-2xl">
              <p className="text-xs font-semibold uppercase tracking-widest text-brand-600 dark:text-brand-300">
                Plans
              </p>
              <h2 className="mt-2 text-3xl font-bold tracking-tight text-ink">
                Start free, scale when you need to
              </h2>
              <p className="mt-3 text-sm leading-6 text-ink-muted">
                Quotas are enforced by the backend today. Billing runs on a clearly labeled mock
                provider: plan changes activate immediately and record mock invoices. Live payment
                providers for Rwanda and East Africa are not enabled yet and no card is charged.
              </p>
            </div>
            <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
              {(Object.keys(PLAN_LIMITS) as PlanTier[]).map((plan) => {
                const limits = PLAN_LIMITS[plan];
                return (
                  <div
                    key={plan}
                    className={
                      plan === "FREE"
                        ? "card relative border-brand-500/50 p-5 ring-1 ring-brand-500/30"
                        : "card p-5"
                    }
                  >
                    {plan === "FREE" ? (
                      <span className="absolute -top-2.5 left-4 rounded-full bg-brand-500 px-2 py-0.5 text-[10px] font-semibold text-white">
                        Available now
                      </span>
                    ) : null}
                    <h3 className="text-base font-semibold text-ink">{PLAN_LABELS[plan]}</h3>
                    <p className="mt-1 text-xs text-ink-faint">
                      {plan === "FREE" ? "Explore the platform" : "Roadmap plan"}
                    </p>
                    <ul className="mt-4 space-y-2 text-xs text-ink-muted">
                      <li className="flex items-center gap-1.5">
                        <Check className="h-3.5 w-3.5 text-emerald-500" /> {limits.business_profiles}{" "}
                        business profile{limits.business_profiles > 1 ? "s" : ""}
                      </li>
                      <li className="flex items-center gap-1.5">
                        <Check className="h-3.5 w-3.5 text-emerald-500" /> {limits.team_members} team
                        members
                      </li>
                      <li className="flex items-center gap-1.5">
                        <Check className="h-3.5 w-3.5 text-emerald-500" /> {limits.social_accounts}{" "}
                        social account{limits.social_accounts > 1 ? "s" : ""}
                      </li>
                      <li className="flex items-center gap-1.5">
                        <Check className="h-3.5 w-3.5 text-emerald-500" />{" "}
                        {limits.ai_generations_per_month.toLocaleString()} AI generations / month
                      </li>
                    </ul>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        <section className="relative overflow-hidden">
          <div className="absolute inset-0 grid-glow opacity-60" aria-hidden="true" />
          <div className="relative mx-auto max-w-6xl px-4 py-20 sm:px-6 lg:px-8">
            <div className="card overflow-hidden bg-gradient-to-br from-slate-950 via-slate-900 to-brand-950 p-8 text-center sm:p-12">
              <p className="text-xs font-semibold uppercase tracking-widest text-brand-300">
                Ready when you are
              </p>
              <h2 className="mx-auto mt-3 max-w-2xl text-3xl font-bold tracking-tight text-white sm:text-4xl">
                Give your business a marketing department that never loses context.
              </h2>
              <p className="mx-auto mt-3 max-w-xl text-sm leading-6 text-slate-300">
                Start with a secure workspace, invite your team, and build the brand profile that
                powers everything next.
              </p>
              <div className="mt-7 flex flex-wrap justify-center gap-3">
                <Link
                  href={primaryHref}
                  className="inline-flex h-12 items-center gap-2 rounded-xl bg-gradient-to-r from-brand-500 to-accent-500 px-6 text-sm font-semibold text-white shadow-lg shadow-brand-500/30 transition hover:from-brand-400 hover:to-accent-400"
                >
                  {primaryLabel} <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  href="/login"
                  className="inline-flex h-12 items-center rounded-xl border border-white/15 bg-white/5 px-6 text-sm font-semibold text-white transition hover:bg-white/10"
                >
                  Sign in
                </Link>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-4 py-8 text-xs text-ink-faint sm:flex-row sm:px-6 lg:px-8">
          <Logo />
          <p>© {new Date().getFullYear()} ViralPilot AI. Built for real businesses.</p>
          <nav className="flex gap-5">
            <a href="#features" className="transition hover:text-ink">Features</a>
            <a href="#plans" className="transition hover:text-ink">Plans</a>
            <Link href="/login" className="transition hover:text-ink">Sign in</Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}

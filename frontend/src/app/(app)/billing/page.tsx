"use client";

import { useState } from "react";
import Link from "next/link";
import {
  ArrowUpRight,
  BadgeDollarSign,
  Check,
  CreditCard,
  ReceiptText,
  Sparkles,
  Users,
} from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Badge, Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { Spinner } from "@/components/ui/Spinner";
import { Modal } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { canManageBilling } from "@/lib/plans";
import { formatMoney } from "@/lib/campaigns";
import { useResource } from "@/lib/useResource";
import { cn, formatDate, getErrorMessage, PLAN_LABELS } from "@/lib/utils";
import type { BillingCheckoutResponse, BillingOverview, BillingPlan, InvoiceStatus } from "@/types";

const INVOICE_TONES: Record<InvoiceStatus, "success" | "warning" | "neutral" | "danger"> = {
  DRAFT: "neutral",
  OPEN: "warning",
  PAID: "success",
  VOID: "neutral",
  UNCOLLECTIBLE: "danger",
};

function UsageBar({
  label,
  used,
  limit,
  hint,
}: {
  label: string;
  used: number;
  limit: number;
  hint?: string;
}) {
  const percent = limit > 0 ? Math.min(100, Math.round((used / limit) * 100)) : 0;
  return (
    <div>
      <div className="flex items-center justify-between gap-2 text-sm">
        <span className="text-ink-muted">{label}</span>
        <span className="font-medium text-ink">
          {used.toLocaleString()} / {limit.toLocaleString()}
        </span>
      </div>
      <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-surface-muted">
        <div
          className={cn(
            "h-full rounded-full transition",
            percent >= 90
              ? "bg-rose-500"
              : percent >= 70
                ? "bg-amber-500"
                : "bg-gradient-to-r from-brand-500 to-accent-500",
          )}
          style={{ width: `${percent}%` }}
        />
      </div>
      {hint ? <p className="mt-1 text-[11px] text-ink-faint">{hint}</p> : null}
    </div>
  );
}

function PlanCard({
  plan,
  onSelect,
  canManage,
  busy,
}: {
  plan: BillingPlan;
  onSelect: (plan: BillingPlan) => void;
  canManage: boolean;
  busy: boolean;
}) {
  const features = [
    `${plan.business_profiles} business profile(s)`,
    `${plan.team_members} team member(s)`,
    `${plan.social_accounts} social account(s)`,
    `${plan.ai_generations_per_month.toLocaleString()} AI generations / month`,
    plan.trend_intelligence ? "Trend intelligence" : null,
    plan.advanced_analytics ? "Advanced analytics" : null,
    plan.report_export ? "CSV report exports" : null,
    plan.ai_assistant ? "AI marketing assistant" : null,
  ].filter(Boolean) as string[];

  return (
    <Card
      className={cn(
        "flex flex-col p-5",
        plan.is_current && "border-brand-400/60 ring-2 ring-brand-500/20",
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-ink">{plan.label}</p>
          <p className="mt-1 text-2xl font-bold text-ink">
            {plan.price_cents === 0 ? "Free" : formatMoney(plan.price_cents, plan.currency)}
            {plan.price_cents > 0 ? (
              <span className="text-xs font-normal text-ink-faint"> / month</span>
            ) : null}
          </p>
        </div>
        {plan.is_current ? <Badge tone="brand">Current plan</Badge> : null}
      </div>
      <ul className="mt-4 flex-1 space-y-1.5">
        {features.map((feature) => (
          <li key={feature} className="flex items-start gap-2 text-xs text-ink-muted">
            <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-500" />
            {feature}
          </li>
        ))}
      </ul>
      <Button
        className="mt-5 w-full"
        variant={plan.is_current ? "secondary" : "outline"}
        disabled={plan.is_current || !canManage || busy}
        onClick={() => onSelect(plan)}
        title={!canManage ? "Only the workspace owner can change the plan." : undefined}
      >
        {plan.is_current ? "Current plan" : canManage ? "Choose plan" : "Owner only"}
      </Button>
    </Card>
  );
}

export default function BillingPage() {
  const toast = useToast();
  const { selectedOrgId, selectedOrganization } = useAuth();
  const canManage = canManageBilling(selectedOrganization?.role);
  const [selectedPlan, setSelectedPlan] = useState<BillingPlan | null>(null);
  const [checkingOut, setCheckingOut] = useState(false);

  const { data, loading, error, refresh } = useResource<BillingOverview>(
    selectedOrgId ? () => apiFetch<BillingOverview>(`/organizations/${selectedOrgId}/billing`) : null,
    [selectedOrgId],
  );

  async function checkout() {
    if (!selectedOrgId || !selectedPlan) return;
    setCheckingOut(true);
    try {
      const result = await apiFetch<BillingCheckoutResponse>(
        `/organizations/${selectedOrgId}/billing/checkout`,
        { method: "POST", body: { plan: selectedPlan.plan } },
      );
      if (result.checkout_url) {
        window.location.assign(result.checkout_url);
        return;
      }
      toast.success(result.message, result.activated ? "Plan updated" : "Checkout started");
      setSelectedPlan(null);
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err), "Could not change plan");
    } finally {
      setCheckingOut(false);
    }
  }

  if (!selectedOrgId) {
    return (
      <div>
        <PageHeader title="Billing & Subscription" />
        <Alert kind="info">Select an organization to view billing.</Alert>
      </div>
    );
  }

  if (loading && !data) {
    return (
      <div className="flex justify-center py-16">
        <Spinner className="h-6 w-6 text-brand-400" />
      </div>
    );
  }

  if (error) {
    return (
      <div>
        <PageHeader title="Billing & Subscription" />
        <Alert kind="error" title="Could not load billing">
          {error}
        </Alert>
      </div>
    );
  }

  if (!data) return null;

  return (
    <div>
      <PageHeader
        title="Billing & Subscription"
        description="Manage your plan, review usage against limits and keep track of invoices."
        actions={
          <Badge tone="brand">{data.plan_label} plan</Badge>
        }
      />

      {data.is_mock ? (
        <Alert kind="info" title="Mock billing mode" className="mb-6">
          {data.data_note} {data.payment_note}
        </Alert>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-[1.2fr_1fr]">
        <Card className="p-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-ink-faint">
                Current subscription
              </p>
              <h2 className="mt-1 text-xl font-bold text-ink">{data.plan_label}</h2>
              <p className="mt-1 text-sm text-ink-muted">
                {data.subscription_status.replace("_", " ").toLowerCase()} ·{" "}
                {data.provider_name}
              </p>
            </div>
            <BadgeDollarSign className="h-8 w-8 text-brand-500" />
          </div>

          <div className="mt-4 grid gap-2 rounded-xl border border-line bg-surface-muted/30 p-3 text-xs text-ink-muted sm:grid-cols-2">
            <p>Period start: {formatDate(data.current_period_start)}</p>
            <p>
              Period end: {data.current_period_end ? formatDate(data.current_period_end) : "No end"}
            </p>
            {data.cancel_at_period_end ? (
              <p className="text-amber-600 dark:text-amber-300 sm:col-span-2">
                Cancellation scheduled at the end of the current period.
              </p>
            ) : null}
          </div>

          <div className="mt-5 space-y-4">
            <UsageBar
              label="Business profiles"
              used={data.usage.business_profiles.used}
              limit={data.usage.business_profiles.limit}
            />
            <UsageBar
              label="Team members"
              used={data.usage.team_members.used}
              limit={data.usage.team_members.limit}
            />
            <UsageBar
              label="Social accounts"
              used={data.usage.social_accounts.used}
              limit={data.usage.social_accounts.limit}
            />
            <UsageBar
              label="AI generations this month"
              used={data.usage.ai_generations.used}
              limit={data.usage.ai_generations.limit}
              hint={`Resets ${formatDate(data.usage.ai_generations.resets_at)}`}
            />
          </div>

          <div className="mt-5 flex flex-wrap gap-2">
            <Link href="/team">
              <Button variant="secondary" size="sm">
                <Users className="h-4 w-4" /> Manage team
              </Button>
            </Link>
            <Link href="/analytics">
              <Button variant="secondary" size="sm">
                <ArrowUpRight className="h-4 w-4" /> View usage in analytics
              </Button>
            </Link>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center gap-2">
            <ReceiptText className="h-4 w-4 text-brand-500" />
            <h2 className="text-base font-semibold text-ink">Invoices</h2>
          </div>
          <p className="mt-1 text-xs text-ink-muted">
            {data.invoice_count} invoice(s) · {data.provider_mode} mode
          </p>
          <div className="mt-4 space-y-2.5">
            {data.invoices.length === 0 ? (
              <p className="rounded-xl border border-dashed border-line p-4 text-sm text-ink-muted">
                No invoices yet. Paid plan changes will appear here.
              </p>
            ) : (
              data.invoices.map((invoice) => (
                <div
                  key={invoice.id}
                  className="rounded-xl border border-line bg-surface-muted/30 p-3"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="text-sm font-medium text-ink">
                        {invoice.number} · {PLAN_LABELS[invoice.plan]}
                      </p>
                      <p className="text-xs text-ink-faint">
                        {formatDate(invoice.created_at)}
                        {invoice.paid_at ? ` · paid ${formatDate(invoice.paid_at)}` : ""}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="text-sm font-semibold text-ink">
                        {formatMoney(invoice.amount_cents, invoice.currency)}
                      </p>
                      <Badge tone={INVOICE_TONES[invoice.status]}>{invoice.status}</Badge>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
          {data.is_mock ? (
            <p className="mt-4 flex items-start gap-2 text-xs text-ink-faint">
              <CreditCard className="mt-0.5 h-3.5 w-3.5" />
              Mock invoices do not represent real charges.
            </p>
          ) : null}
        </Card>
      </div>

      <div className="mt-8">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-ink">Plans</h2>
            <p className="text-xs text-ink-muted">
              {canManage
                ? "Upgrades and downgrades apply immediately in mock mode."
                : "Only the workspace owner can change plans."}
            </p>
          </div>
          <Badge tone="neutral">Prices in {data.plans[0]?.currency ?? "USD"}</Badge>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
          {data.plans.map((plan) => (
            <PlanCard
              key={plan.plan}
              plan={plan}
              canManage={canManage}
              busy={checkingOut}
              onSelect={setSelectedPlan}
            />
          ))}
        </div>
      </div>

      {!data.is_mock ? (
        <Alert kind="info" className="mt-6">
          Live payments are not enabled in this build. The billing provider requires merchant
          credentials, and a Rwanda-compatible gateway must be approved before production checkout
          can run.
        </Alert>
      ) : null}

      <Modal
        open={Boolean(selectedPlan)}
        onClose={() => setSelectedPlan(null)}
        title={`Switch to ${selectedPlan?.label ?? "plan"}?`}
        description={
          selectedPlan
            ? `${formatMoney(selectedPlan.price_cents, selectedPlan.currency)} per month. ${
                data.is_mock ? "Mock billing activates immediately and records a mock invoice." : ""
              }`
            : undefined
        }
        footer={
          <>
            <Button variant="secondary" onClick={() => setSelectedPlan(null)}>
              Cancel
            </Button>
            <Button loading={checkingOut} onClick={() => void checkout()}>
              <Sparkles className="h-4 w-4" /> Confirm plan
            </Button>
          </>
        }
      >
        <p className="text-sm text-ink-muted">
          Lowering your plan is blocked when current usage exceeds the lower limits. You will be
          asked to remove members, profiles or social accounts first.
        </p>
      </Modal>
    </div>
  );
}

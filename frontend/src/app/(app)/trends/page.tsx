"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Compass,
  PenLine,
  RefreshCw,
  Search,
  Sparkles,
  Wand2,
} from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Badge, Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { Input, Select } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeader";
import { Spinner } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";
import { PLATFORM_LABELS, PLATFORMS } from "@/lib/ads";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  canRefreshTrends,
  formatConfidence,
  formatGrowth,
  formatScore,
  formatTrendTimestamp,
  searchInterestLabel,
  trendIntelligenceIncluded,
  TREND_CATEGORIES,
  TREND_CATEGORY_LABELS,
  TREND_DIRECTION_LABELS,
  TREND_DIRECTION_TONES,
  TREND_DIRECTIONS,
} from "@/lib/trends";
import { useResource } from "@/lib/useResource";
import { cn, getErrorMessage, PLAN_LABELS } from "@/lib/utils";
import type {
  AdPlatform,
  TrendCategory,
  TrendDetail,
  TrendDirection,
  TrendOverview,
  TrendRecord,
  TrendRecommendationsResponse,
} from "@/types";

export default function TrendsPage() {
  const toast = useToast();
  const { selectedOrgId, selectedOrganization } = useAuth();
  const canRefresh = canRefreshTrends(selectedOrganization?.role);
  const planIncluded = trendIntelligenceIncluded(selectedOrganization?.plan);

  const [platform, setPlatform] = useState<AdPlatform | "">("");
  const [category, setCategory] = useState<TrendCategory | "">("");
  const [direction, setDirection] = useState<TrendDirection | "">("");
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<TrendDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);

  const query = useMemo(() => {
    const params = new URLSearchParams();
    if (platform) params.set("platform", platform);
    if (category) params.set("category", category);
    if (direction) params.set("direction", direction);
    if (search) params.set("q", search);
    const value = params.toString();
    return value ? `?${value}` : "";
  }, [platform, category, direction, search]);

  const overview = useResource<TrendOverview>(
    selectedOrgId && planIncluded
      ? () => apiFetch<TrendOverview>(`/organizations/${selectedOrgId}/trends${query}`)
      : null,
    [selectedOrgId, planIncluded, query],
  );

  const recommendations = useResource<TrendRecommendationsResponse>(
    selectedOrgId && planIncluded
      ? () =>
          apiFetch<TrendRecommendationsResponse>(
            `/organizations/${selectedOrgId}/trends/recommendations?limit=6`,
          )
      : null,
    [selectedOrgId, planIncluded],
  );

  const hasFilters = Boolean(platform || category || direction || search);

  async function refreshTrends() {
    if (!selectedOrgId) return;
    setRefreshing(true);
    try {
      const result = await apiFetch<TrendOverview>(
        `/organizations/${selectedOrgId}/trends/refresh`,
        { method: "POST", body: {} },
      );
      toast.success(
        `${result.total} signal${result.total === 1 ? "" : "s"} updated. ${
          result.provider_mode === "mock"
            ? "Mock mode generated synthetic signals only."
            : "Signals come from the configured provider."
        }`,
        "Trends refreshed",
      );
      overview.refresh();
      recommendations.refresh();
    } catch (err) {
      toast.error(getErrorMessage(err), "Could not refresh trends");
    } finally {
      setRefreshing(false);
    }
  }

  async function openDetail(trend: TrendRecord) {
    if (!selectedOrgId) return;
    setDetailOpen(true);
    setDetail(null);
    setDetailError(null);
    setDetailLoading(true);
    try {
      const value = await apiFetch<TrendDetail>(
        `/organizations/${selectedOrgId}/trends/${trend.id}`,
      );
      setDetail(value);
    } catch (err) {
      setDetailError(getErrorMessage(err));
    } finally {
      setDetailLoading(false);
    }
  }

  function resetFilters() {
    setPlatform("");
    setCategory("");
    setDirection("");
    setSearchInput("");
    setSearch("");
  }

  if (!selectedOrgId) {
    return (
      <div>
        <PageHeader title="Trend Intelligence" />
        <Alert kind="info">Select an organization to review trend signals.</Alert>
      </div>
    );
  }

  if (!planIncluded) {
    return (
      <div>
        <PageHeader
          title="Trend Intelligence"
          actions={<Badge tone="neutral">{PLAN_LABELS[selectedOrganization?.plan ?? "FREE"]} plan</Badge>}
        />
        <Card className="p-6">
          <EmptyState
            icon={Sparkles}
            title="Trend intelligence is available on Professional and above"
            description="Your current plan does not include trend signals. The backend enforces this limit, and plan changes are not self-service yet. Nothing is simulated to fill the gap."
            action={
              <Link
                href="/#plans"
                className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-600 hover:underline dark:text-brand-300"
              >
                Compare plans <ArrowRight className="h-4 w-4" />
              </Link>
            }
          />
        </Card>
      </div>
    );
  }

  const data = overview.data;
  const recommended = recommendations.data?.items ?? [];

  return (
    <div>
      <PageHeader
        title="Trend Intelligence"
        description="Momentum scoring with visible confidence and data coverage. Signals never promise guaranteed virality."
        actions={
          <>
            <Badge tone="neutral">
              {PLAN_LABELS[selectedOrganization?.plan ?? "FREE"]} plan
            </Badge>
            {canRefresh ? (
              <Button loading={refreshing} onClick={() => void refreshTrends()}>
                <RefreshCw className="h-4 w-4" /> Refresh trends
              </Button>
            ) : null}
          </>
        }
      />

      {overview.error ? (
        <Alert kind="error" title="Could not load trend signals">
          {overview.error}
        </Alert>
      ) : null}

      {data ? (
        <Card className="mb-6 p-5">
          <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex items-start gap-3">
              <span
                className={cn(
                  "flex h-10 w-10 shrink-0 items-center justify-center rounded-xl",
                  data.provider_mode === "mock"
                    ? "bg-amber-500/10 text-amber-500"
                    : "bg-emerald-500/10 text-emerald-500",
                )}
              >
                <Wand2 className="h-5 w-5" />
              </span>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-sm font-semibold text-ink">
                    {data.provider_mode === "mock"
                      ? "Mock trend provider"
                      : "Live trend provider"}
                  </p>
                  <Badge tone={data.provider_mode === "mock" ? "warning" : "success"}>
                    {data.provider_mode === "mock" ? "Simulation only" : "Live"}
                  </Badge>
                </div>
                <p className="mt-1 max-w-2xl text-xs leading-5 text-ink-muted">
                  {data.data_note}
                </p>
              </div>
            </div>
            <div className="shrink-0 text-left lg:text-right">
              <p className="text-xs text-ink-faint">Last signal update</p>
              <p className="mt-1 text-sm font-semibold text-ink">
                {data.last_refreshed_at
                  ? formatTrendTimestamp(data.last_refreshed_at)
                  : "Never refreshed"}
              </p>
              <p className="mt-1 text-xs text-ink-faint">
                {data.total} normalized signal{data.total === 1 ? "" : "s"} stored
              </p>
            </div>
          </div>
        </Card>
      ) : null}

      <Card className="mb-6 p-5">
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <Select
            label="Platform"
            value={platform}
            onChange={(event) => setPlatform(event.target.value as AdPlatform | "")}
          >
            <option value="">All platforms</option>
            {PLATFORMS.map((value) => (
              <option key={value} value={value}>
                {PLATFORM_LABELS[value]}
              </option>
            ))}
          </Select>
          <Select
            label="Category"
            value={category}
            onChange={(event) => setCategory(event.target.value as TrendCategory | "")}
          >
            <option value="">All categories</option>
            {TREND_CATEGORIES.map((value) => (
              <option key={value} value={value}>
                {TREND_CATEGORY_LABELS[value]}
              </option>
            ))}
          </Select>
          <Select
            label="Direction"
            value={direction}
            onChange={(event) => setDirection(event.target.value as TrendDirection | "")}
          >
            <option value="">All directions</option>
            {TREND_DIRECTIONS.map((value) => (
              <option key={value} value={value}>
                {TREND_DIRECTION_LABELS[value]}
              </option>
            ))}
          </Select>
          <form
            onSubmit={(event) => {
              event.preventDefault();
              setSearch(searchInput.trim());
            }}
            className="flex items-end gap-2"
          >
            <div className="flex-1">
              <Input
                label="Search"
                placeholder="Hashtag, topic or product"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
              />
            </div>
            <Button type="submit" variant="secondary" className="h-10">
              <Search className="h-4 w-4" /> Search
            </Button>
          </form>
        </div>
        {hasFilters ? (
          <button
            type="button"
            onClick={resetFilters}
            className="mt-3 text-xs font-semibold text-brand-600 hover:underline dark:text-brand-300"
          >
            Clear filters
          </button>
        ) : null}
      </Card>

      {recommended.length > 0 ? (
        <section className="mb-8">
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <Sparkles className="h-4 w-4 text-brand-500" />
            <h2 className="text-sm font-semibold text-ink">Recommended for your business</h2>
            <Badge tone="brand">Relevance weighted</Badge>
          </div>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {recommended.slice(0, 6).map((item) => (
              <Card key={item.trend.id} className="flex h-full flex-col p-4">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="neutral">{PLATFORM_LABELS[item.trend.platform]}</Badge>
                  <Badge tone={TREND_DIRECTION_TONES[item.trend.direction]}>
                    {TREND_DIRECTION_LABELS[item.trend.direction]}
                  </Badge>
                  {item.platform_connected ? (
                    <Badge tone="success">Connected</Badge>
                  ) : (
                    <Badge tone="neutral">Platform not connected</Badge>
                  )}
                </div>
                <h3 className="mt-2 text-sm font-semibold text-ink">{item.trend.name}</h3>
                <p className="mt-1 flex-1 text-xs leading-5 text-ink-muted">{item.reason}</p>
                <div className="mt-3 flex items-center justify-between text-xs text-ink-faint">
                  <span>Relevance {formatScore(item.relevance_score)}</span>
                  <span>Score {formatScore(item.trend.score)}</span>
                </div>
                <Link
                  href="/studio"
                  className="mt-3 inline-flex items-center gap-1.5 text-xs font-semibold text-brand-600 dark:text-brand-300"
                >
                  <PenLine className="h-3.5 w-3.5" /> Turn into a campaign brief
                </Link>
              </Card>
            ))}
          </div>
        </section>
      ) : recommendations.data ? (
        <Card className="mb-8 flex items-center gap-3 p-4 text-sm text-ink-muted">
          <Sparkles className="h-4 w-4 text-ink-faint" />
          Recommendations appear once trend signals exist. Refresh trends to ingest signals.
        </Card>
      ) : null}

      <section>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-ink">Trend signals</h2>
            <p className="mt-0.5 text-xs text-ink-faint">
              {data
                ? `${data.total} signal${data.total === 1 ? "" : "s"} match the current filters.`
                : "Loading normalized trend records."}
            </p>
          </div>
          {recommendations.error ? (
            <span className="text-xs text-rose-500">{recommendations.error}</span>
          ) : null}
        </div>

        {overview.loading && !data ? (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {[0, 1, 2, 3, 4, 5].map((item) => (
              <div key={item} className="card h-48 animate-pulse bg-surface-muted/50" />
            ))}
          </div>
        ) : null}

        {data && data.items.length === 0 ? (
          <EmptyState
            icon={Compass}
            title="No trend signals yet"
            description={
              hasFilters
                ? "No stored signals match these filters. Clear the filters or refresh to ingest new signals."
                : "Refresh to ingest trend signals for your country, industry, city and connected platforms. With the mock provider, signals are synthetic and labeled as simulation."
            }
            action={
              canRefresh ? (
                <Button loading={refreshing} onClick={() => void refreshTrends()}>
                  <RefreshCw className="h-4 w-4" /> Refresh trends
                </Button>
              ) : (
                <p className="text-xs text-ink-faint">
                  Ask an owner, administrator or marketing manager to refresh trends.
                </p>
              )
            }
          />
        ) : null}

        {data && data.items.length > 0 ? (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {data.items.map((trend) => (
              <Card key={trend.id} className="flex h-full flex-col p-5">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex flex-wrap gap-1.5">
                    <Badge tone="accent">{TREND_CATEGORY_LABELS[trend.category]}</Badge>
                    <Badge tone="neutral">{PLATFORM_LABELS[trend.platform]}</Badge>
                    <Badge tone={TREND_DIRECTION_TONES[trend.direction]}>
                      {TREND_DIRECTION_LABELS[trend.direction]}
                    </Badge>
                  </div>
                  <div className="text-right">
                    <p className="text-2xl font-bold leading-none text-ink">
                      {formatScore(trend.score)}
                    </p>
                    <p className="mt-1 text-[10px] font-medium uppercase tracking-wider text-ink-faint">
                      Score
                    </p>
                  </div>
                </div>

                <h3 className="mt-3 text-base font-semibold leading-snug text-ink">{trend.name}</h3>
                <p className="mt-1 text-xs text-ink-faint">
                  {trend.country}
                  {trend.region ? ` · ${trend.region}` : ""} · {trend.age_days} day
                  {trend.age_days === 1 ? "" : "s"} of signal history
                </p>

                <dl className="mt-4 grid grid-cols-3 gap-2 rounded-xl border border-line bg-surface-muted/40 p-3 text-center">
                  <div>
                    <dt className="text-[10px] uppercase tracking-wider text-ink-faint">Growth</dt>
                    <dd
                      className={cn(
                        "mt-0.5 text-sm font-semibold",
                        trend.growth_rate > 0
                          ? "text-emerald-500"
                          : trend.growth_rate < 0
                            ? "text-rose-500"
                            : "text-ink",
                      )}
                    >
                      {formatGrowth(trend.growth_rate)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[10px] uppercase tracking-wider text-ink-faint">
                      Confidence
                    </dt>
                    <dd className="mt-0.5 text-sm font-semibold text-ink">
                      {formatConfidence(trend.confidence)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[10px] uppercase tracking-wider text-ink-faint">
                      Relevance
                    </dt>
                    <dd className="mt-0.5 text-sm font-semibold text-ink">
                      {formatScore(trend.relevance)}
                    </dd>
                  </div>
                </dl>

                <div className="mt-auto flex items-center justify-between gap-2 pt-4">
                  <span className="text-[11px] text-ink-faint">
                    {trend.is_mock ? "Mock signal" : `Source: ${trend.source}`}
                  </span>
                  <Button variant="secondary" size="sm" onClick={() => void openDetail(trend)}>
                    View details
                  </Button>
                </div>
              </Card>
            ))}
          </div>
        ) : null}
      </section>

      <Modal
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        title={detail?.name ?? "Trend details"}
        description={
          detail
            ? `${PLATFORM_LABELS[detail.platform]} · ${TREND_CATEGORY_LABELS[detail.category]}`
            : undefined
        }
        widthClassName="max-w-2xl"
        footer={
          <>
            <Link
              href="/studio"
              className="inline-flex h-10 items-center justify-center gap-2 rounded-xl border border-line bg-surface px-4 text-sm font-semibold text-ink transition hover:border-brand-400/60 hover:text-brand-600 dark:hover:text-brand-300"
            >
              <PenLine className="h-4 w-4" /> Create campaign brief
            </Link>
            <Button variant="ghost" onClick={() => setDetailOpen(false)}>
              Close
            </Button>
          </>
        }
      >
        {detailLoading ? (
          <div className="flex justify-center py-10">
            <Spinner className="h-6 w-6 text-brand-400" />
          </div>
        ) : null}

        {detailError ? (
          <Alert kind="error" title="Could not load trend details">
            {detailError}
          </Alert>
        ) : null}

        {detail ? (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={TREND_DIRECTION_TONES[detail.direction]}>
                {TREND_DIRECTION_LABELS[detail.direction]}
              </Badge>
              <Badge tone={detail.is_mock ? "warning" : "success"}>
                {detail.is_mock ? "Mock signal · synthetic" : "Live signal"}
              </Badge>
              <Badge tone="neutral">
                {detail.country}
                {detail.region ? ` · ${detail.region}` : ""}
              </Badge>
            </div>

            <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                { label: "Momentum score", value: formatScore(detail.score) },
                { label: "Growth", value: formatGrowth(detail.growth_rate) },
                { label: "Confidence", value: formatConfidence(detail.confidence) },
                { label: "Relevance", value: formatScore(detail.relevance) },
                { label: "Engagement", value: formatScore(detail.engagement_signal) },
                { label: "Search interest", value: searchInterestLabel(detail.search_interest) },
                { label: "Data points", value: String(detail.data_points) },
                { label: "Signal age", value: `${detail.age_days}d` },
              ].map((metric) => (
                <div
                  key={metric.label}
                  className="rounded-xl border border-line bg-surface-muted/40 p-3"
                >
                  <dt className="text-[10px] uppercase tracking-wider text-ink-faint">
                    {metric.label}
                  </dt>
                  <dd className="mt-1 text-sm font-semibold text-ink">{metric.value}</dd>
                </div>
              ))}
            </dl>

            <div>
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-sm font-semibold text-ink">Momentum history</h3>
                <span className="text-xs text-ink-faint">
                  {detail.observations.length} recorded observation
                  {detail.observations.length === 1 ? "" : "s"}
                </span>
              </div>
              {detail.observations.length > 0 ? (
                <>
                  <div className="flex h-24 items-end gap-1.5 rounded-xl border border-line bg-surface-muted/30 p-3">
                    {detail.observations.slice(-14).map((observation, index) => (
                      <div
                        key={`${observation.observed_at}-${index}`}
                        className="flex h-full flex-1 items-end"
                        title={`${formatTrendTimestamp(
                          observation.observed_at,
                        )} · score ${formatScore(observation.score)}`}
                      >
                        <div
                          className="w-full rounded-t bg-gradient-to-t from-brand-500/60 to-accent-500"
                          style={{
                            height: `${Math.max(6, Math.min(100, observation.score))}%`,
                          }}
                        />
                      </div>
                    ))}
                  </div>
                  <p className="mt-2 text-xs text-ink-faint">
                    First seen {formatTrendTimestamp(detail.first_seen_at)} · Last seen{" "}
                    {formatTrendTimestamp(detail.last_seen_at)}
                  </p>
                </>
              ) : (
                <p className="rounded-xl border border-dashed border-line p-4 text-sm text-ink-muted">
                  No observations recorded yet.
                </p>
              )}
            </div>

            <p className="text-xs leading-5 text-ink-faint">
              Momentum combines growth, engagement, consistency, freshness and relevance. Search
              interest is shown as unavailable when the provider does not supply it. A high score is
              not a guarantee of virality.
            </p>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}

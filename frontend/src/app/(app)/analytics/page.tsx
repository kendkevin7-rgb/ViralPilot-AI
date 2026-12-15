"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import {
  Activity,
  BarChart3,
  CalendarClock,
  Download,
  Eye,
  RefreshCw,
  Sparkles,
  TrendingUp,
  Users,
} from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Badge, Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { Select } from "@/components/ui/Field";
import { PageHeader } from "@/components/ui/PageHeader";
import { Spinner } from "@/components/ui/Spinner";
import { StatCard } from "@/components/ui/StatCard";
import { useToast } from "@/components/ui/Toast";
import { PLATFORM_LABELS, PLATFORMS } from "@/lib/ads";
import {
  BEST_TIME_BASIS_LABELS,
  DAY_LABELS,
  formatCompactNumber,
  formatDelta,
  formatHour,
  formatPercent,
  METRIC_LABELS,
} from "@/lib/analytics";
import { apiFetch, apiFetchBlob, downloadBlob } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  advancedAnalyticsIncluded,
  canManageMarketing,
  reportExportIncluded,
} from "@/lib/plans";
import { useResource } from "@/lib/useResource";
import { formatDate, getErrorMessage, PLAN_LABELS } from "@/lib/utils";
import type {
  AdPlatform,
  AnalyticsIngestResult,
  AnalyticsOverview,
  AudienceActivityResponse,
  BestTimesResponse,
  PostPerformanceList,
} from "@/types";

interface AnalyticsData {
  overview: AnalyticsOverview;
  top: PostPerformanceList;
  bottom: PostPerformanceList;
  bestTimes: BestTimesResponse;
  audience: AudienceActivityResponse;
}

type ChartMetric = "reach" | "impressions" | "engagements" | "clicks";

const CHART_METRICS: Array<{ value: ChartMetric; label: string }> = [
  { value: "reach", label: "Reach" },
  { value: "impressions", label: "Impressions" },
  { value: "engagements", label: "Engagements" },
  { value: "clicks", label: "Clicks" },
];

export default function AnalyticsPage() {
  const toast = useToast();
  const { selectedOrgId, selectedOrganization } = useAuth();
  const planIncluded = advancedAnalyticsIncluded(selectedOrganization?.plan);
  const canExport = reportExportIncluded(selectedOrganization?.plan);
  const canIngest = canManageMarketing(selectedOrganization?.role);

  const [days, setDays] = useState(30);
  const [platform, setPlatform] = useState<AdPlatform | "">("");
  const [chartMetric, setChartMetric] = useState<ChartMetric>("reach");
  const [postOrder, setPostOrder] = useState<"top" | "bottom">("top");
  const [busy, setBusy] = useState(false);

  const query = useMemo(() => {
    const params = new URLSearchParams({ days: String(days) });
    if (platform) params.set("platform", platform);
    return params.toString();
  }, [days, platform]);

  const { data, loading, error, refresh } = useResource<AnalyticsData>(
    selectedOrgId && planIncluded
      ? async () => {
          const base = `/organizations/${selectedOrgId}/analytics`;
          const platformQuery = platform ? `?platform=${platform}` : "";
          const [overview, top, bottom, bestTimes, audience] = await Promise.all([
            apiFetch<AnalyticsOverview>(`${base}/overview?${query}`),
            apiFetch<PostPerformanceList>(`${base}/posts?days=${days}&order=top&limit=6`),
            apiFetch<PostPerformanceList>(`${base}/posts?days=${days}&order=bottom&limit=6`),
            apiFetch<BestTimesResponse>(`${base}/best-times?days=90&limit=8`),
            apiFetch<AudienceActivityResponse>(`${base}/audience${platformQuery}`),
          ]);
          return { overview, top, bottom, bestTimes, audience };
        }
      : null,
    [selectedOrgId, planIncluded, query, days, platform],
  );

  async function ingest() {
    if (!selectedOrgId) return;
    setBusy(true);
    try {
      const result = await apiFetch<AnalyticsIngestResult>(
        `/organizations/${selectedOrgId}/analytics/ingest`,
        { method: "POST" },
      );
      toast.success(
        `${result.snapshots_upserted} daily snapshot(s) and ${result.metrics_upserted} post metric(s) updated. ${result.data_note}`,
        result.is_mock ? "Mock analytics refreshed" : "Analytics refreshed",
      );
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err), "Could not refresh analytics");
    } finally {
      setBusy(false);
    }
  }

  async function exportCsv() {
    if (!selectedOrgId) return;
    setBusy(true);
    try {
      const blob = await apiFetchBlob(
        `/organizations/${selectedOrgId}/analytics/report.csv?days=${days}`,
      );
      downloadBlob(blob, `viralpilot-analytics-${days}d.csv`);
      toast.success("Analytics CSV downloaded.");
    } catch (err) {
      toast.error(getErrorMessage(err), "Could not export report");
    } finally {
      setBusy(false);
    }
  }

  if (!selectedOrgId) {
    return (
      <div>
        <PageHeader title="Analytics" />
        <Alert kind="info">Select an organization to view analytics.</Alert>
      </div>
    );
  }

  if (!planIncluded) {
    return (
      <div>
        <PageHeader
          title="Analytics & Performance"
          description="Track reach, engagement and the posting windows that work for your audience."
        />
        <Card>
          <EmptyState
            icon={BarChart3}
            title="Advanced analytics is a Professional feature"
            description={`Your workspace is on the ${
              PLAN_LABELS[selectedOrganization?.plan ?? "FREE"]
            } plan. Upgrade to Professional to unlock platform analytics, best-time recommendations and post performance.`}
            action={
              <Link href="/billing">
                <Button>
                  <Sparkles className="h-4 w-4" /> Compare plans
                </Button>
              </Link>
            }
            className="border-none bg-transparent"
          />
        </Card>
      </div>
    );
  }

  const overview = data?.overview;
  const totals = overview?.totals;
  const engagementRate =
    totals?.engagements != null && totals.reach != null && totals.reach > 0
      ? (totals.engagements / totals.reach) * 100
      : null;
  const chartPoints = (overview?.daily ?? []).slice(-days);
  const chartMax = Math.max(
    1,
    ...chartPoints.map((point) => {
      const value = point.values[chartMetric];
      return typeof value === "number" ? value : 0;
    }),
  );
  const activePosts = postOrder === "top" ? data?.top : data?.bottom;
  const audiencePlatform =
    platform ||
    overview?.platforms[0]?.platform ||
    data?.audience.slots[0]?.platform ||
    null;
  const audienceSlots = (data?.audience.slots ?? []).filter(
    (slot) => slot.platform === audiencePlatform,
  );
  const heatmapMax = Math.max(0.1, ...audienceSlots.map((slot) => slot.score));

  return (
    <div>
      <PageHeader
        title="Analytics & Performance"
        description="Platform-level reach, engagement, best-time windows and post performance for your connected accounts."
        actions={
          <>
            <Select
              value={platform}
              onChange={(event) => setPlatform(event.target.value as AdPlatform | "")}
              aria-label="Filter by platform"
              className="w-40"
            >
              <option value="">All platforms</option>
              {PLATFORMS.map((item) => (
                <option key={item} value={item}>
                  {PLATFORM_LABELS[item]}
                </option>
              ))}
            </Select>
            <Select
              value={String(days)}
              onChange={(event) => setDays(Number(event.target.value))}
              aria-label="Date range"
              className="w-32"
            >
              {[7, 30, 90].map((option) => (
                <option key={option} value={option}>
                  {option} days
                </option>
              ))}
            </Select>
            {canIngest ? (
              <Button variant="secondary" onClick={() => void ingest()} loading={busy}>
                <RefreshCw className="h-4 w-4" /> Refresh data
              </Button>
            ) : null}
            {canExport ? (
              <Button variant="outline" onClick={() => void exportCsv()} loading={busy}>
                <Download className="h-4 w-4" /> CSV
              </Button>
            ) : null}
          </>
        }
      />

      {error ? (
        <Alert kind="error" title="Could not load analytics">
          {error}
        </Alert>
      ) : null}

      {overview?.is_mock ? (
        <Alert kind="info" title="Mock analytics mode" className="mb-6">
          {overview.data_note} Metrics marked unavailable are hidden instead of being shown as
          zero.
        </Alert>
      ) : null}

      {loading && !data ? (
        <div className="flex justify-center py-16">
          <Spinner className="h-6 w-6 text-brand-400" />
        </div>
      ) : null}

      {overview && totals ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Reach"
              value={formatCompactNumber(totals.reach)}
              hint={`${formatDelta(overview.deltas.reach)} vs previous ${days} days`}
              icon={Eye}
              tone="brand"
            />
            <StatCard
              label="Engagements"
              value={formatCompactNumber(totals.engagements)}
              hint={`${formatDelta(overview.deltas.engagements)} vs previous period`}
              icon={Activity}
              tone="accent"
            />
            <StatCard
              label="Engagement rate"
              value={formatPercent(engagementRate)}
              hint="Engagements divided by reach"
              icon={TrendingUp}
              tone="emerald"
            />
            <StatCard
              label="Followers"
              value={formatCompactNumber(totals.followers)}
              hint={`+${formatCompactNumber(totals.audience_gained)} new in period`}
              icon={Users}
              tone="amber"
            />
          </div>

          <div className="mt-6 grid gap-6 lg:grid-cols-[2fr_1fr]">
            <Card className="p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-semibold text-ink">Daily performance</h2>
                  <p className="text-xs text-ink-muted">
                    {chartPoints[0] ? formatDate(chartPoints[0].date) : "—"} to{" "}
                    {chartPoints[chartPoints.length - 1]
                      ? formatDate(chartPoints[chartPoints.length - 1].date)
                      : "—"}
                  </p>
                </div>
                <Select
                  value={chartMetric}
                  onChange={(event) => setChartMetric(event.target.value as ChartMetric)}
                  aria-label="Chart metric"
                  className="w-40"
                >
                  {CHART_METRICS.map((metric) => (
                    <option key={metric.value} value={metric.value}>
                      {metric.label}
                    </option>
                  ))}
                </Select>
              </div>

              {chartPoints.some((point) => point.values[chartMetric] !== null) ? (
                <div className="mt-6 flex h-44 items-end gap-1" role="img" aria-label="Daily chart">
                  {chartPoints.map((point) => {
                    const value = point.values[chartMetric];
                    const height =
                      typeof value === "number" ? Math.max(4, (value / chartMax) * 100) : 4;
                    return (
                      <div
                        key={point.date}
                        className={
                          typeof value === "number"
                            ? "flex-1 rounded-t-md bg-gradient-to-t from-brand-500/50 to-accent-400/80 transition hover:from-brand-500 hover:to-accent-400"
                            : "flex-1 rounded-t-md bg-surface-muted"
                        }
                        style={{ height: `${height}%` }}
                        title={`${formatDate(point.date)}: ${
                          typeof value === "number" ? value.toLocaleString() : "Not available"
                        }`}
                      />
                    );
                  })}
                </div>
              ) : (
                <div className="mt-6 rounded-xl border border-dashed border-line px-4 py-10 text-center text-sm text-ink-muted">
                  No {CHART_METRICS.find((item) => item.value === chartMetric)?.label.toLowerCase()}{" "}
                  data for this period.
                </div>
              )}

              <div className="mt-4 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-faint">
                {overview.metric_availability.map((availability) => (
                  <span key={availability.metric}>
                    {METRIC_LABELS[availability.metric]}:{" "}
                    {availability.available ? "available" : "unavailable"}
                  </span>
                ))}
              </div>
            </Card>

            <Card className="p-5">
              <h2 className="text-base font-semibold text-ink">By platform</h2>
              <p className="text-xs text-ink-muted">
                {overview.connected_accounts} connected account(s) · {overview.published_posts}{" "}
                published post(s)
              </p>
              <div className="mt-4 space-y-3">
                {overview.platforms.length === 0 ? (
                  <p className="rounded-xl border border-dashed border-line p-4 text-sm text-ink-muted">
                    No platform snapshots yet. Connect an account and refresh analytics.
                  </p>
                ) : (
                  overview.platforms.map((item) => (
                    <div
                      key={item.platform}
                      className="rounded-xl border border-line bg-surface-muted/40 p-3"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-sm font-semibold text-ink">
                          {PLATFORM_LABELS[item.platform]}
                        </p>
                        <Badge tone="neutral">{formatPercent(item.engagement_rate)} rate</Badge>
                      </div>
                      <p className="mt-1 text-xs text-ink-muted">
                        Reach {formatCompactNumber(item.totals.reach)} · Engagements{" "}
                        {formatCompactNumber(item.totals.engagements)} · {item.post_count} post(s)
                      </p>
                    </div>
                  ))
                )}
              </div>
              <p className="mt-4 text-xs text-ink-faint">
                Last ingested:{" "}
                {overview.last_ingested_at ? formatDate(overview.last_ingested_at) : "Never"}
              </p>
            </Card>
          </div>

          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            <Card className="p-5">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-semibold text-ink">Post performance</h2>
                  <p className="text-xs text-ink-muted">{activePosts?.data_note}</p>
                </div>
                <Select
                  value={postOrder}
                  onChange={(event) => setPostOrder(event.target.value as "top" | "bottom")}
                  aria-label="Post ranking"
                  className="w-40"
                >
                  <option value="top">Top performers</option>
                  <option value="bottom">Needs attention</option>
                </Select>
              </div>
              <div className="mt-4 space-y-2.5">
                {(activePosts?.items ?? []).length === 0 ? (
                  <p className="rounded-xl border border-dashed border-line p-4 text-sm text-ink-muted">
                    Publish content to start collecting post-level metrics.
                  </p>
                ) : (
                  activePosts?.items.map((post) => (
                    <div
                      key={post.job_id}
                      className="rounded-xl border border-line bg-surface-muted/30 p-3"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium text-ink">{post.headline}</p>
                          <p className="text-xs text-ink-faint">
                            {PLATFORM_LABELS[post.platform]} · {post.account_name} ·{" "}
                            {formatDate(post.published_at)}
                          </p>
                        </div>
                        <Badge tone={post.engagement_rate !== null ? "brand" : "neutral"}>
                          {formatPercent(post.engagement_rate)}
                        </Badge>
                      </div>
                      <p className="mt-2 text-xs text-ink-muted">
                        Reach {formatCompactNumber(post.reach)} · Impressions{" "}
                        {formatCompactNumber(post.impressions)} · Engagements{" "}
                        {formatCompactNumber(post.engagements)}
                      </p>
                    </div>
                  ))
                )}
              </div>
            </Card>

            <Card className="p-5">
              <div className="flex items-center gap-2">
                <CalendarClock className="h-4 w-4 text-brand-500" />
                <h2 className="text-base font-semibold text-ink">Best times to post</h2>
              </div>
              <p className="mt-1 text-xs text-ink-muted">{data?.bestTimes.disclaimer}</p>
              {data && !data.bestTimes.data_sufficient ? (
                <Alert kind="info" className="mt-3">
                  Not enough published-post history yet. These windows blend audience activity and
                  general best practice until more data arrives.
                </Alert>
              ) : null}
              <div className="mt-4 grid gap-2 sm:grid-cols-2">
                {(data?.bestTimes.slots ?? []).map((slot) => (
                  <div
                    key={`${slot.platform}-${slot.day_of_week}-${slot.hour}`}
                    className="rounded-xl border border-line bg-surface-muted/40 p-3"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-sm font-semibold text-ink">
                        {DAY_LABELS[slot.day_of_week]} · {formatHour(slot.hour)}
                      </p>
                      <Badge tone="brand">{Math.round(slot.confidence * 100)}%</Badge>
                    </div>
                    <p className="mt-1 text-xs text-ink-muted">
                      {PLATFORM_LABELS[slot.platform]} · {BEST_TIME_BASIS_LABELS[slot.basis]}
                    </p>
                    <p className="text-xs text-ink-faint">
                      Score {slot.score.toFixed(2)} · sample {slot.sample_size}
                    </p>
                  </div>
                ))}
              </div>
            </Card>
          </div>

          <Card className="mt-6 p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-ink">Audience activity</h2>
                <p className="text-xs text-ink-muted">{data?.audience.data_note}</p>
              </div>
              {audiencePlatform ? (
                <Badge tone="accent">{PLATFORM_LABELS[audiencePlatform]}</Badge>
              ) : null}
            </div>

            {audienceSlots.length === 0 ? (
              <p className="mt-4 rounded-xl border border-dashed border-line p-4 text-sm text-ink-muted">
                Audience activity requires historical analytics. Refresh data or connect more
                accounts.
              </p>
            ) : (
              <div className="mt-4 overflow-x-auto">
                <div className="min-w-[760px]">
                  <div className="ml-14 flex gap-1 text-[10px] text-ink-faint">
                    {Array.from({ length: 24 }).map((_, hour) => (
                      <span key={hour} className="flex-1 text-center">
                        {hour % 4 === 0 ? hour : ""}
                      </span>
                    ))}
                  </div>
                  {DAY_LABELS.map((day, dayIndex) => (
                    <div key={day} className="mt-1 flex items-center gap-1">
                      <span className="w-12 shrink-0 text-xs text-ink-muted">
                        {day.slice(0, 3)}
                      </span>
                      <div className="flex flex-1 gap-1">
                        {Array.from({ length: 24 }).map((_, hour) => {
                          const slot = audienceSlots.find(
                            (item) => item.day_of_week === dayIndex && item.hour === hour,
                          );
                          const intensity = slot ? Math.max(0.12, slot.score / heatmapMax) : 0.05;
                          return (
                            <div
                              key={hour}
                              className="h-5 flex-1 rounded-sm bg-brand-500"
                              style={{ opacity: intensity }}
                              title={`${day} ${formatHour(hour)} · ${
                                slot ? slot.score.toFixed(2) : "no data"
                              }`}
                            />
                          );
                        })}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {(data?.audience.peaks ?? []).length > 0 ? (
              <div className="mt-4 flex flex-wrap gap-2">
                {data?.audience.peaks.map((peak) => (
                  <Badge key={`${peak.platform}-${peak.day_of_week}-${peak.hour}`} tone="brand">
                    {PLATFORM_LABELS[peak.platform]} · {DAY_LABELS[peak.day_of_week]} ·{" "}
                    {formatHour(peak.hour)}
                  </Badge>
                ))}
              </div>
            ) : null}
          </Card>
        </>
      ) : null}

      {!loading && !error && !overview ? (
        <Card>
          <EmptyState
            icon={BarChart3}
            title="No analytics yet"
            description="Connect a social account, publish content, then refresh analytics to populate this dashboard."
            action={
              <Link href="/social">
                <Button>Connect accounts</Button>
              </Link>
            }
            className="border-none bg-transparent"
          />
        </Card>
      ) : null}
    </div>
  );
}

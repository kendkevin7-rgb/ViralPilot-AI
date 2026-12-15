"use client";

import { useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock3,
  Plus,
  Send,
  Share2,
  TriangleAlert,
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
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  canSchedulePosts,
  deviceTimezone,
  formatMonthYear,
  formatTime,
  isSameDay,
  parseServerDate,
  PUBLISHING_STATUS_LABELS,
  PUBLISHING_STATUS_TONES,
  toLocalInputValue,
} from "@/lib/publishing";
import { useResource } from "@/lib/useResource";
import { cn, formatDateTime, getErrorMessage } from "@/lib/utils";
import type {
  PublishingJob,
  PublishingJobDetail,
  PublishingJobInput,
  PublishingOptions,
} from "@/types";

interface PublishingData {
  options: PublishingOptions;
  jobs: PublishingJob[];
}

function dayKey(date: Date): string {
  return `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`;
}

function newIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `schedule-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export default function PublishingPage() {
  const toast = useToast();
  const { selectedOrgId, selectedOrganization } = useAuth();
  const canSchedule = canSchedulePosts(selectedOrganization?.role);

  const { data, loading, error, refresh } = useResource<PublishingData>(
    selectedOrgId
      ? async () => {
          const [options, jobs] = await Promise.all([
            apiFetch<PublishingOptions>(
              `/organizations/${selectedOrgId}/publishing-jobs/options`,
            ),
            apiFetch<PublishingJob[]>(`/organizations/${selectedOrgId}/publishing-jobs`),
          ]);
          return { options, jobs };
        }
      : null,
    [selectedOrgId],
  );

  const [cursor, setCursor] = useState(() => {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), 1);
  });
  const [view, setView] = useState<"month" | "week" | "day">("month");
  const [scheduleOpen, setScheduleOpen] = useState(false);
  const [bulkOpen, setBulkOpen] = useState(false);
  const [bulkTimes, setBulkTimes] = useState("");
  const [bulkError, setBulkError] = useState<string | null>(null);
  const [bulkSaving, setBulkSaving] = useState(false);
  const [selectedVariantId, setSelectedVariantId] = useState("");
  const [selectedAccountIds, setSelectedAccountIds] = useState<string[]>([]);
  const [scheduleAt, setScheduleAt] = useState(() =>
    toLocalInputValue(new Date(Date.now() + 60 * 60 * 1000)),
  );
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [busyJobId, setBusyJobId] = useState<string | null>(null);
  const [detail, setDetail] = useState<PublishingJobDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const detailRequestRef = useRef(0);

  const timezone = useMemo(() => deviceTimezone(), []);

  const calendar = useMemo(() => {
    const year = cursor.getFullYear();
    const month = cursor.getMonth();
    const first = new Date(year, month, 1);
    const leading = (first.getDay() + 6) % 7;
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const cells: Array<Date | null> = [];
    for (let index = 0; index < leading; index += 1) cells.push(null);
    for (let day = 1; day <= daysInMonth; day += 1) {
      cells.push(new Date(year, month, day));
    }
    while (cells.length % 7 !== 0) cells.push(null);
    return cells;
  }, [cursor]);

  const jobsByDay = useMemo(() => {
    const map = new Map<string, PublishingJob[]>();
    for (const job of data?.jobs ?? []) {
      const date = parseServerDate(job.scheduled_for);
      const key = dayKey(date);
      const existing = map.get(key) ?? [];
      existing.push(job);
      map.set(key, existing);
    }
    return map;
  }, [data]);

  const variantOptions = data?.options.variants ?? [];
  const connectedAccounts = (data?.options.accounts ?? []).filter(
    (account) => account.status === "CONNECTED",
  );
  const selectedVariant =
    variantOptions.find((variant) => variant.variant_id === selectedVariantId) ?? null;
  const matchingAccounts = selectedVariant
    ? connectedAccounts.filter((account) => account.platform === selectedVariant.platform)
    : [];

  const weekDays = useMemo(() => {
    const base = new Date(cursor);
    const offset = (base.getDay() + 6) % 7;
    const monday = new Date(base.getFullYear(), base.getMonth(), base.getDate() - offset);
    return Array.from({ length: 7 }, (_, index) => {
      const date = new Date(monday);
      date.setDate(monday.getDate() + index);
      return date;
    });
  }, [cursor]);

  const dayJobs = jobsByDay.get(dayKey(cursor)) ?? [];

  function movePeriod(delta: number) {
    if (view === "month") {
      setCursor((current) => new Date(current.getFullYear(), current.getMonth() + delta, 1));
    } else if (view === "week") {
      setCursor((current) => {
        const next = new Date(current);
        next.setDate(next.getDate() + delta * 7);
        return next;
      });
    } else {
      setCursor((current) => {
        const next = new Date(current);
        next.setDate(next.getDate() + delta);
        return next;
      });
    }
  }

  function goToday() {
    const now = new Date();
    setCursor(view === "month" ? new Date(now.getFullYear(), now.getMonth(), 1) : now);
  }

  function switchView(next: "month" | "week" | "day") {
    setView(next);
    if (next === "month") {
      setCursor((current) => new Date(current.getFullYear(), current.getMonth(), 1));
    }
  }

  function openDay(date: Date) {
    setCursor(date);
    setView("day");
  }

  function defaultBulkTimes(): string {
    const base = new Date(Date.now() + 24 * 60 * 60 * 1000);
    base.setHours(9, 0, 0, 0);
    return Array.from({ length: 3 }, (_, index) => {
      const date = new Date(base);
      date.setDate(base.getDate() + index);
      return toLocalInputValue(date);
    }).join("\n");
  }

  function openBulk() {
    setBulkError(null);
    const firstVariant = variantOptions[0];
    setSelectedVariantId(firstVariant?.variant_id ?? "");
    setSelectedAccountIds(
      firstVariant
        ? connectedAccounts
            .filter((account) => account.platform === firstVariant.platform)
            .map((account) => account.id)
        : [],
    );
    setBulkTimes(defaultBulkTimes());
    setBulkOpen(true);
  }

  async function submitBulk(event: React.FormEvent) {
    event.preventDefault();
    if (!selectedOrgId) return;
    setBulkError(null);
    if (!selectedVariant) {
      setBulkError("Select an approved ad variation to schedule.");
      return;
    }
    if (selectedAccountIds.length === 0) {
      setBulkError("Select at least one connected account for this platform.");
      return;
    }
    const lines = bulkTimes
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);
    if (lines.length === 0 || lines.length > 20) {
      setBulkError("Enter between 1 and 20 publish times, one per line.");
      return;
    }
    const dates = lines.map((line) => new Date(line));
    if (dates.some((date) => Number.isNaN(date.getTime()))) {
      setBulkError("Every line must be a valid local date and time.");
      return;
    }
    setBulkSaving(true);
    try {
      const jobs = await apiFetch<PublishingJob[]>(
        `/organizations/${selectedOrgId}/publishing-jobs/bulk`,
        {
          method: "POST",
          body: {
            variant_id: selectedVariant.variant_id,
            social_account_ids: selectedAccountIds,
            scheduled_times: dates.map((date) => date.toISOString()),
            timezone,
            idempotency_key: newIdempotencyKey(),
          },
        },
      );
      toast.success(
        `${jobs.length} publishing job(s) queued across ${lines.length} time slot(s).`,
        "Bulk schedule created",
      );
      setBulkOpen(false);
      refresh();
    } catch (err) {
      setBulkError(getErrorMessage(err));
    } finally {
      setBulkSaving(false);
    }
  }

  function openSchedule() {
    setFormError(null);
    const firstVariant = variantOptions[0];
    setSelectedVariantId(firstVariant?.variant_id ?? "");
    setSelectedAccountIds(
      firstVariant
        ? connectedAccounts
            .filter((account) => account.platform === firstVariant.platform)
            .map((account) => account.id)
        : [],
    );
    setScheduleAt(toLocalInputValue(new Date(Date.now() + 60 * 60 * 1000)));
    setScheduleOpen(true);
  }

  function chooseVariant(variantId: string) {
    setSelectedVariantId(variantId);
    const variant = variantOptions.find((item) => item.variant_id === variantId);
    setSelectedAccountIds(
      variant
        ? connectedAccounts
            .filter((account) => account.platform === variant.platform)
            .map((account) => account.id)
        : [],
    );
  }

  function toggleAccount(accountId: string) {
    setSelectedAccountIds((current) =>
      current.includes(accountId)
        ? current.filter((id) => id !== accountId)
        : [...current, accountId],
    );
  }

  async function submitSchedule(event: React.FormEvent) {
    event.preventDefault();
    if (!selectedOrgId) return;
    setFormError(null);
    if (!selectedVariant) {
      setFormError("Select an approved ad variation to schedule.");
      return;
    }
    if (selectedAccountIds.length === 0) {
      setFormError("Select at least one connected account for this platform.");
      return;
    }
    const parsed = new Date(scheduleAt);
    if (Number.isNaN(parsed.getTime())) {
      setFormError("Enter a valid date and time.");
      return;
    }
    const payload: PublishingJobInput = {
      variant_id: selectedVariant.variant_id,
      social_account_ids: selectedAccountIds,
      scheduled_for: parsed.toISOString(),
      timezone,
      idempotency_key: newIdempotencyKey(),
    };
    setSaving(true);
    try {
      await apiFetch<PublishingJob[]>(
        `/organizations/${selectedOrgId}/publishing-jobs`,
        { method: "POST", body: payload },
      );
      toast.success(
        "Content queued. In mock mode publishing is simulated when the scheduled time arrives.",
        "Publishing scheduled",
      );
      setScheduleOpen(false);
      refresh();
    } catch (err) {
      setFormError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  async function openDetail(jobId: string) {
    if (!selectedOrgId) return;
    const requestId = detailRequestRef.current + 1;
    detailRequestRef.current = requestId;
    setDetailLoading(true);
    try {
      const job = await apiFetch<PublishingJobDetail>(
        `/organizations/${selectedOrgId}/publishing-jobs/${jobId}`,
      );
      if (detailRequestRef.current === requestId) setDetail(job);
    } catch (err) {
      if (detailRequestRef.current === requestId) {
        toast.error(getErrorMessage(err), "Could not load job");
      }
    } finally {
      if (detailRequestRef.current === requestId) setDetailLoading(false);
    }
  }

  function closeDetail() {
    detailRequestRef.current += 1;
    setDetailLoading(false);
    setDetail(null);
  }

  async function jobAction(jobId: string, action: "cancel" | "retry") {
    if (!selectedOrgId) return;
    setBusyJobId(jobId);
    try {
      const updated = await apiFetch<PublishingJobDetail>(
        `/organizations/${selectedOrgId}/publishing-jobs/${jobId}/${action}`,
        { method: "POST" },
      );
      setDetail(updated);
      toast.success(
        action === "cancel" ? "Scheduled post cancelled." : "Job queued for another attempt.",
      );
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err), "Action failed");
    } finally {
      setBusyJobId(null);
    }
  }

  if (!selectedOrgId) {
    return (
      <div>
        <PageHeader title="Publishing" />
        <Alert kind="info">Select an organization to manage scheduled content.</Alert>
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Publishing Calendar"
        description="Schedule approved ad variations to connected accounts, track publishing status and retry failures."
        actions={
          <>
            <Link
              href="/social"
              className="inline-flex h-10 items-center justify-center gap-2 rounded-xl border border-line bg-surface px-4 text-sm font-semibold text-ink transition hover:border-brand-400/60 hover:text-brand-600 dark:hover:text-brand-300"
            >
              <Share2 className="h-4 w-4" /> Manage accounts
            </Link>
            {canSchedule ? (
              <>
                <Button variant="secondary" onClick={openBulk}>
                  <CalendarDays className="h-4 w-4" /> Bulk schedule
                </Button>
                <Button onClick={openSchedule}>
                  <Plus className="h-4 w-4" /> Schedule content
                </Button>
              </>
            ) : (
              <Badge tone="neutral">Read-only role</Badge>
            )}
          </>
        }
      />

      {error ? (
        <Alert kind="error" title="Could not load the publishing calendar">
          {error}
        </Alert>
      ) : null}

      {data?.options.provider_mode === "mock" ? (
        <Alert kind="info" title="Mock publishing mode" className="mb-6">
          Publishing is simulated locally when a job becomes due. Nothing is sent to Instagram,
          Facebook, TikTok, X, LinkedIn or WhatsApp.
        </Alert>
      ) : null}

      {loading && !data ? (
        <div className="flex justify-center py-16">
          <Spinner className="h-6 w-6 text-brand-400" />
        </div>
      ) : null}

      {data ? (
        <>
          <div className="mb-3 flex flex-wrap items-center gap-2">
            {([
              ["month", "Month"],
              ["week", "Week"],
              ["day", "Day"],
            ] as const).map(([value, label]) => (
              <Button
                key={value}
                size="sm"
                variant={view === value ? "primary" : "secondary"}
                onClick={() => switchView(value)}
              >
                {label}
              </Button>
            ))}
            <p className="ml-auto text-xs text-ink-faint">
              Click a day in month or week view to open it.
            </p>
          </div>

          {view === "month" ? (
          <Card className="overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-4">
              <div className="flex items-center gap-2">
                <Button variant="ghost" size="sm" onClick={() => movePeriod(-1)} aria-label="Previous period">
                  <ChevronLeft className="h-4 w-4" />
                </Button>
                <p className="min-w-[9rem] text-center text-sm font-semibold text-ink">
                  {formatMonthYear(cursor)}
                </p>
                <Button variant="ghost" size="sm" onClick={() => movePeriod(1)} aria-label="Next period">
                  <ChevronRight className="h-4 w-4" />
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={goToday}
                >
                  Today
                </Button>
              </div>
              <p className="text-xs text-ink-faint">
                Times shown in your device timezone ({timezone})
              </p>
            </div>

            <div className="grid grid-cols-7 border-b border-line bg-surface-muted/40 text-center text-[11px] font-semibold uppercase tracking-wide text-ink-faint">
              {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((day) => (
                <div key={day} className="px-1 py-2">
                  {day}
                </div>
              ))}
            </div>

            <div className="grid grid-cols-7">
              {calendar.map((date, index) => {
                if (!date) {
                  return (
                    <div
                      key={`empty-${index}`}
                      className="min-h-[6.5rem] border-b border-r border-line/60 bg-surface-muted/20"
                    />
                  );
                }
                const jobs = jobsByDay.get(dayKey(date)) ?? [];
                const today = isSameDay(date, new Date());
                return (
                  <div
                    key={dayKey(date)}
                    className={cn(
                      "min-h-[6.5rem] border-b border-r border-line/60 p-1.5",
                      today && "bg-brand-500/5",
                    )}
                  >
                    <div className="flex items-center justify-between px-0.5">
                      <button
                        type="button"
                        onClick={() => openDay(date)}
                        className={cn(
                          "text-xs font-medium hover:text-brand-600 dark:hover:text-brand-300",
                          today ? "text-brand-600 dark:text-brand-300" : "text-ink-faint",
                        )}
                        title="Open day view"
                      >
                        {date.getDate()}
                      </button>
                      {jobs.length > 0 ? (
                        <span className="text-[10px] text-ink-faint">{jobs.length}</span>
                      ) : null}
                    </div>
                    <div className="mt-1 space-y-1">
                      {jobs.slice(0, 3).map((job) => (
                        <button
                          key={job.id}
                          type="button"
                          onClick={() => void openDetail(job.id)}
                          className="w-full rounded-md border border-line bg-surface px-1.5 py-1 text-left text-[11px] leading-tight text-ink shadow-sm transition hover:border-brand-400/60"
                          title={`${job.headline} · ${job.account.account_name}`}
                        >
                          <span className="flex items-center justify-between gap-1">
                            <span className="truncate font-medium">{job.headline}</span>
                            <span
                              className={cn(
                                "h-1.5 w-1.5 shrink-0 rounded-full",
                                job.status === "PUBLISHED" && "bg-emerald-500",
                                job.status === "SCHEDULED" && "bg-brand-500",
                                job.status === "PUBLISHING" && "bg-amber-500",
                                job.status === "FAILED" && "bg-rose-500",
                                job.status === "CANCELLED" && "bg-slate-400",
                              )}
                            />
                          </span>
                          <span className="truncate text-ink-faint">
                            {formatTime(parseServerDate(job.scheduled_for).toISOString())} ·{" "}
                            {PLATFORM_LABELS[job.platform]}
                          </span>
                        </button>
                      ))}
                      {jobs.length > 3 ? (
                        <button
                          type="button"
                          onClick={() => void openDetail(jobs[3].id)}
                          className="w-full text-left text-[10px] font-medium text-brand-600 hover:underline dark:text-brand-300"
                        >
                          +{jobs.length - 3} more
                        </button>
                      ) : null}
                    </div>
                  </div>
                );
              })}
            </div>
          </Card>
          ) : null}

          {view === "week" ? (
            <Card className="overflow-hidden">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-4">
                <div className="flex items-center gap-2">
                  <Button variant="ghost" size="sm" onClick={() => movePeriod(-1)} aria-label="Previous week">
                    <ChevronLeft className="h-4 w-4" />
                  </Button>
                  <p className="min-w-[12rem] text-center text-sm font-semibold text-ink">
                    Week of{" "}
                    {weekDays[0].toLocaleDateString(undefined, {
                      month: "short",
                      day: "numeric",
                      year: "numeric",
                    })}
                  </p>
                  <Button variant="ghost" size="sm" onClick={() => movePeriod(1)} aria-label="Next week">
                    <ChevronRight className="h-4 w-4" />
                  </Button>
                  <Button variant="secondary" size="sm" onClick={goToday}>
                    Today
                  </Button>
                </div>
                <p className="text-xs text-ink-faint">
                  Times shown in your device timezone ({timezone})
                </p>
              </div>
              <div className="grid grid-cols-1 divide-y divide-line sm:grid-cols-7 sm:divide-x sm:divide-y-0">
                {weekDays.map((date) => {
                  const jobs = jobsByDay.get(dayKey(date)) ?? [];
                  const today = isSameDay(date, new Date());
                  return (
                    <div key={dayKey(date)} className={cn("min-h-[18rem] p-3", today && "bg-brand-500/5")}>
                      <button
                        type="button"
                        onClick={() => openDay(date)}
                        className={cn(
                          "text-xs font-semibold hover:text-brand-600 dark:hover:text-brand-300",
                          today ? "text-brand-600 dark:text-brand-300" : "text-ink-muted",
                        )}
                      >
                        {date.toLocaleDateString(undefined, {
                          weekday: "short",
                          day: "numeric",
                        })}
                      </button>
                      <div className="mt-2 space-y-2">
                        {jobs.length === 0 ? (
                          <p className="text-[11px] text-ink-faint">No posts</p>
                        ) : (
                          jobs.map((job) => (
                            <button
                              key={job.id}
                              type="button"
                              onClick={() => void openDetail(job.id)}
                              className="w-full rounded-lg border border-line bg-surface px-2 py-1.5 text-left text-[11px] leading-tight text-ink shadow-sm transition hover:border-brand-400/60"
                            >
                              <span className="block truncate font-medium">{job.headline}</span>
                              <span className="block text-ink-faint">
                                {formatTime(parseServerDate(job.scheduled_for).toISOString())} ·{" "}
                                {PLATFORM_LABELS[job.platform]}
                              </span>
                              <span className="mt-1 block">
                                <Badge tone={PUBLISHING_STATUS_TONES[job.status]}>
                                  {PUBLISHING_STATUS_LABELS[job.status]}
                                </Badge>
                              </span>
                            </button>
                          ))
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </Card>
          ) : null}

          {view === "day" ? (
            <Card className="overflow-hidden">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-4">
                <div className="flex items-center gap-2">
                  <Button variant="ghost" size="sm" onClick={() => movePeriod(-1)} aria-label="Previous day">
                    <ChevronLeft className="h-4 w-4" />
                  </Button>
                  <p className="min-w-[12rem] text-center text-sm font-semibold text-ink">
                    {cursor.toLocaleDateString(undefined, {
                      weekday: "long",
                      month: "long",
                      day: "numeric",
                      year: "numeric",
                    })}
                  </p>
                  <Button variant="ghost" size="sm" onClick={() => movePeriod(1)} aria-label="Next day">
                    <ChevronRight className="h-4 w-4" />
                  </Button>
                  <Button variant="secondary" size="sm" onClick={goToday}>
                    Today
                  </Button>
                </div>
                <p className="text-xs text-ink-faint">
                  Times shown in your device timezone ({timezone})
                </p>
              </div>
              <div className="p-5">
                {dayJobs.length === 0 ? (
                  <EmptyState
                    icon={CalendarDays}
                    title="Nothing scheduled this day"
                    description="Use Month or Week view to find a slot, or schedule content for this date."
                    action={
                      canSchedule ? (
                        <Button onClick={openSchedule}>
                          <Plus className="h-4 w-4" /> Schedule content
                        </Button>
                      ) : undefined
                    }
                    className="border-none bg-transparent"
                  />
                ) : (
                  <div className="space-y-2.5">
                    {dayJobs.map((job) => (
                      <button
                        key={job.id}
                        type="button"
                        onClick={() => void openDetail(job.id)}
                        className="flex w-full flex-col gap-2 rounded-xl border border-line bg-surface-muted/30 p-3 text-left transition hover:border-brand-400/60 sm:flex-row sm:items-center sm:justify-between"
                      >
                        <div className="min-w-0">
                          <p className="truncate text-sm font-semibold text-ink">{job.headline}</p>
                          <p className="text-xs text-ink-muted">
                            {formatTime(parseServerDate(job.scheduled_for).toISOString())} ·{" "}
                            {PLATFORM_LABELS[job.platform]} · {job.account.account_name}
                          </p>
                        </div>
                        <Badge tone={PUBLISHING_STATUS_TONES[job.status]}>
                          {PUBLISHING_STATUS_LABELS[job.status]}
                        </Badge>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </Card>
          ) : null}

          <div className="mt-8">
            <div className="mb-3 flex items-center justify-between gap-3">
              <h2 className="text-base font-semibold text-ink">All publishing jobs</h2>
              <span className="text-xs text-ink-faint">{data.jobs.length} total</span>
            </div>

            {data.jobs.length === 0 ? (
              <Card>
                <EmptyState
                  icon={CalendarDays}
                  title="Nothing scheduled yet"
                  description="Approve a platform variation in the AI Ad Studio, connect an account, then schedule it here."
                  action={
                    canSchedule ? (
                      <Button onClick={openSchedule}>
                        <Plus className="h-4 w-4" /> Schedule content
                      </Button>
                    ) : (
                      <Link
                        href="/studio"
                        className="text-sm font-medium text-brand-600 hover:underline dark:text-brand-300"
                      >
                        Open the AI Ad Studio
                      </Link>
                    )
                  }
                  className="border-none bg-transparent"
                />
              </Card>
            ) : (
              <div className="space-y-2.5">
                {data.jobs.map((job) => (
                  <Card
                    key={job.id}
                    className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <button
                      type="button"
                      onClick={() => void openDetail(job.id)}
                      className="min-w-0 flex-1 text-left"
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="truncate text-sm font-semibold text-ink">{job.headline}</p>
                        <Badge tone={PUBLISHING_STATUS_TONES[job.status]}>
                          {PUBLISHING_STATUS_LABELS[job.status]}
                        </Badge>
                        {job.account.is_mock ? <Badge tone="warning">Mock</Badge> : null}
                      </div>
                      <p className="mt-1 text-xs text-ink-muted">
                        {PLATFORM_LABELS[job.platform]} · {job.account.account_name} ·{" "}
                        {formatDateTime(job.scheduled_for)}
                      </p>
                      {job.status === "FAILED" && job.last_error ? (
                        <p className="mt-1 line-clamp-1 text-xs text-rose-600 dark:text-rose-300">
                          {job.last_error}
                        </p>
                      ) : null}
                      {job.status === "PUBLISHED" && job.external_post_id ? (
                        <p className="mt-1 flex items-center gap-1 text-xs text-emerald-600 dark:text-emerald-300">
                          <CheckCircle2 className="h-3.5 w-3.5" /> External post{" "}
                          {job.external_post_id}
                        </p>
                      ) : null}
                      {job.next_retry_at ? (
                        <p className="mt-1 flex items-center gap-1 text-xs text-amber-600 dark:text-amber-300">
                          <Clock3 className="h-3.5 w-3.5" /> Retry at{" "}
                          {formatDateTime(job.next_retry_at)}
                        </p>
                      ) : null}
                    </button>
                    <div className="flex shrink-0 gap-2">
                      {canSchedule && job.status === "SCHEDULED" ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          loading={busyJobId === job.id}
                          onClick={() => void jobAction(job.id, "cancel")}
                        >
                          Cancel
                        </Button>
                      ) : null}
                      {canSchedule && job.status === "FAILED" ? (
                        <Button
                          variant="secondary"
                          size="sm"
                          loading={busyJobId === job.id}
                          onClick={() => void jobAction(job.id, "retry")}
                        >
                          Retry
                        </Button>
                      ) : null}
                      <Button variant="ghost" size="sm" onClick={() => void openDetail(job.id)}>
                        View <ArrowRight className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  </Card>
                ))}
              </div>
            )}
          </div>

          <p className="mt-6 flex items-center gap-2 text-xs text-ink-faint">
            <TriangleAlert className="h-4 w-4" />
            Scheduled times are stored in UTC with the originating timezone. Changing a scheduled
            job time is not supported yet; cancel and reschedule instead.
          </p>
        </>
      ) : null}

      <Modal
        open={scheduleOpen}
        onClose={() => setScheduleOpen(false)}
        title="Schedule approved content"
        description="One publishing job is created per selected account. Content is a snapshot of the approved variation."
        widthClassName="max-w-2xl"
      >
        {variantOptions.length === 0 ? (
          <div className="space-y-4">
            <Alert kind="info">
              No approved ad variations are available. Generate and approve a variation in the AI
              Ad Studio first.
            </Alert>
            <Link
              href="/studio"
              className="inline-flex items-center gap-2 text-sm font-medium text-brand-600 hover:underline dark:text-brand-300"
            >
              Open the AI Ad Studio <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        ) : connectedAccounts.length === 0 ? (
          <div className="space-y-4">
            <Alert kind="info">
              Connect at least one social account before scheduling content.
            </Alert>
            <Link
              href="/social"
              className="inline-flex items-center gap-2 text-sm font-medium text-brand-600 hover:underline dark:text-brand-300"
            >
              Manage social accounts <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        ) : (
          <form onSubmit={submitSchedule} className="space-y-4">
            {formError ? <Alert kind="error">{formError}</Alert> : null}
            <Select
              label="Approved variation"
              value={selectedVariantId}
              onChange={(event) => chooseVariant(event.target.value)}
              required
            >
              {variantOptions.map((variant) => (
                <option key={variant.variant_id} value={variant.variant_id}>
                  {variant.product_name} · {PLATFORM_LABELS[variant.platform]} ·{" "}
                  {variant.headline}
                </option>
              ))}
            </Select>

            <div>
              <p className="label-base">Destination accounts</p>
              {matchingAccounts.length === 0 ? (
                <p className="rounded-xl border border-dashed border-line bg-surface-muted/30 p-3 text-xs text-ink-muted">
                  No connected {selectedVariant ? PLATFORM_LABELS[selectedVariant.platform] : ""}{" "}
                  accounts. Connect one on the Social Accounts page, then return here.
                </p>
              ) : (
                <div className="space-y-2">
                  {matchingAccounts.map((account) => (
                    <label
                      key={account.id}
                      className="flex cursor-pointer items-center gap-3 rounded-xl border border-line bg-surface-muted/30 px-3 py-2.5 text-sm text-ink"
                    >
                      <input
                        type="checkbox"
                        checked={selectedAccountIds.includes(account.id)}
                        onChange={() => toggleAccount(account.id)}
                        className="h-4 w-4 rounded border-line text-brand-500 focus:ring-brand-400"
                      />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate font-medium">{account.account_name}</span>
                        <span className="block text-xs text-ink-faint">
                          {account.is_mock ? "Mock account · " : ""}
                          {PLATFORM_LABELS[account.platform]}
                        </span>
                      </span>
                    </label>
                  ))}
                </div>
              )}
            </div>

            <Input
              label="Publish at"
              type="datetime-local"
              value={scheduleAt}
              onChange={(event) => setScheduleAt(event.target.value)}
              hint={`Interpreted in your device timezone (${timezone}). Scheduled times are stored in UTC.`}
              required
            />

            <div className="flex justify-end gap-3 pt-2">
              <Button type="button" variant="ghost" onClick={() => setScheduleOpen(false)}>
                Cancel
              </Button>
              <Button
                type="submit"
                loading={saving}
                disabled={matchingAccounts.length === 0}
              >
                <Send className="h-4 w-4" /> Schedule
              </Button>
            </div>
          </form>
        )}
      </Modal>

      <Modal
        open={bulkOpen}
        onClose={() => setBulkOpen(false)}
        title="Bulk schedule approved content"
        description="Create one job per account for each time slot. Up to 20 time slots at once."
        widthClassName="max-w-2xl"
      >
        {variantOptions.length === 0 ? (
          <Alert kind="info">
            No approved ad variations are available. Generate and approve a variation in the AI
            Ad Studio first.
          </Alert>
        ) : connectedAccounts.length === 0 ? (
          <Alert kind="info">Connect at least one social account before scheduling content.</Alert>
        ) : (
          <form onSubmit={submitBulk} className="space-y-4">
            {bulkError ? <Alert kind="error">{bulkError}</Alert> : null}
            <Select
              label="Approved variation"
              value={selectedVariantId}
              onChange={(event) => chooseVariant(event.target.value)}
              required
            >
              {variantOptions.map((variant) => (
                <option key={variant.variant_id} value={variant.variant_id}>
                  {variant.product_name} · {PLATFORM_LABELS[variant.platform]} ·{" "}
                  {variant.headline}
                </option>
              ))}
            </Select>

            <div>
              <p className="label-base">Destination accounts</p>
              {matchingAccounts.length === 0 ? (
                <p className="rounded-xl border border-dashed border-line bg-surface-muted/30 p-3 text-xs text-ink-muted">
                  No connected {selectedVariant ? PLATFORM_LABELS[selectedVariant.platform] : ""}{" "}
                  accounts. Connect one on the Social Accounts page, then return here.
                </p>
              ) : (
                <div className="space-y-2">
                  {matchingAccounts.map((account) => (
                    <label
                      key={account.id}
                      className="flex cursor-pointer items-center gap-3 rounded-xl border border-line bg-surface-muted/30 px-3 py-2.5 text-sm text-ink"
                    >
                      <input
                        type="checkbox"
                        checked={selectedAccountIds.includes(account.id)}
                        onChange={() => toggleAccount(account.id)}
                        className="h-4 w-4 rounded border-line text-brand-500 focus:ring-brand-400"
                      />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate font-medium">{account.account_name}</span>
                        <span className="block text-xs text-ink-faint">
                          {account.is_mock ? "Mock account · " : ""}
                          {PLATFORM_LABELS[account.platform]}
                        </span>
                      </span>
                    </label>
                  ))}
                </div>
              )}
            </div>

            <Textarea
              label="Publish times"
              value={bulkTimes}
              onChange={(event) => setBulkTimes(event.target.value)}
              rows={6}
              hint={`One local date-time per line, e.g. 2026-08-01T09:00. Interpreted in ${timezone} and stored in UTC.`}
              required
            />

            <div className="flex justify-end gap-3 pt-2">
              <Button type="button" variant="ghost" onClick={() => setBulkOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" loading={bulkSaving} disabled={matchingAccounts.length === 0}>
                <CalendarDays className="h-4 w-4" /> Create bulk schedule
              </Button>
            </div>
          </form>
        )}
      </Modal>

      <Modal
        open={Boolean(detail) || detailLoading}
        onClose={closeDetail}
        title={detail?.headline ?? "Publishing job"}
        description={
          detail ? `${PLATFORM_LABELS[detail.platform]} · ${detail.account.account_name}` : undefined
        }
        widthClassName="max-w-2xl"
        footer={
          detail ? (
            <>
              {canSchedule && detail.status === "SCHEDULED" ? (
                <Button
                  variant="ghost"
                  loading={busyJobId === detail.id}
                  onClick={() => void jobAction(detail.id, "cancel")}
                >
                  Cancel job
                </Button>
              ) : null}
              {canSchedule && detail.status === "FAILED" ? (
                <Button
                  variant="secondary"
                  loading={busyJobId === detail.id}
                  onClick={() => void jobAction(detail.id, "retry")}
                >
                  Retry job
                </Button>
              ) : null}
              <Button variant="ghost" onClick={closeDetail}>
                Close
              </Button>
            </>
          ) : undefined
        }
      >
        {detailLoading && !detail ? (
          <div className="flex justify-center py-8">
            <Spinner className="h-6 w-6 text-brand-400" />
          </div>
        ) : null}
        {detail ? (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={PUBLISHING_STATUS_TONES[detail.status]}>
                {PUBLISHING_STATUS_LABELS[detail.status]}
              </Badge>
              {detail.account.is_mock ? <Badge tone="warning">Mock account</Badge> : null}
              <Badge tone="neutral">
                Attempt {detail.attempt_count} / {detail.max_attempts}
              </Badge>
            </div>

            <dl className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl border border-line bg-surface-muted/30 p-3">
                <dt className="text-xs text-ink-faint">Scheduled</dt>
                <dd className="mt-0.5 font-medium text-ink">
                  {formatDateTime(detail.scheduled_for)}
                </dd>
                <dd className="text-xs text-ink-faint">Timezone: {detail.timezone}</dd>
              </div>
              <div className="rounded-xl border border-line bg-surface-muted/30 p-3">
                <dt className="text-xs text-ink-faint">
                  {detail.published_at ? "Published" : "Next retry"}
                </dt>
                <dd className="mt-0.5 font-medium text-ink">
                  {formatDateTime(detail.published_at ?? detail.next_retry_at)}
                </dd>
                {detail.external_post_id ? (
                  <dd className="truncate text-xs text-ink-faint">
                    External ID: {detail.external_post_id}
                  </dd>
                ) : null}
              </div>
            </dl>

            <div className="rounded-xl border border-line bg-surface-muted/30 p-3">
              <p className="text-xs font-semibold uppercase tracking-wide text-ink-faint">
                Copy snapshot
              </p>
              <p className="mt-2 whitespace-pre-wrap text-ink">{detail.caption}</p>
              <p className="mt-2 text-xs text-ink-muted">CTA: {detail.cta}</p>
              {detail.hashtags.length > 0 ? (
                <p className="mt-1 text-xs text-brand-600 dark:text-brand-300">
                  {detail.hashtags.join(" ")}
                </p>
              ) : null}
            </div>

            {detail.last_error ? (
              <Alert kind="error" title="Last error">
                {detail.last_error}
              </Alert>
            ) : null}

            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-faint">
                Attempts
              </p>
              {detail.attempts.length === 0 ? (
                <p className="text-xs text-ink-faint">No attempts yet.</p>
              ) : (
                <ul className="space-y-2">
                  {detail.attempts.map((attempt) => (
                    <li
                      key={attempt.id}
                      className="flex items-start justify-between gap-3 rounded-lg border border-line px-3 py-2"
                    >
                      <div>
                        <p className="text-xs font-medium text-ink">
                          Attempt {attempt.attempt_number} · {attempt.status}
                        </p>
                        <p className="text-xs text-ink-faint">
                          {formatDateTime(attempt.started_at)}
                          {attempt.finished_at
                            ? ` → ${formatDateTime(attempt.finished_at)}`
                            : ""}
                        </p>
                        {attempt.error ? (
                          <p className="mt-1 text-xs text-rose-600 dark:text-rose-300">
                            {attempt.error}
                          </p>
                        ) : null}
                      </div>
                      {attempt.http_status ? (
                        <Badge tone="neutral">HTTP {attempt.http_status}</Badge>
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}

"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { CalendarPlus, ClipboardCopy, FileText, Library, Search } from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Badge, Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { Input, Select } from "@/components/ui/Field";
import { PageHeader } from "@/components/ui/PageHeader";
import { Spinner } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";
import { PLATFORM_LABELS, PLATFORMS } from "@/lib/ads";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useResource } from "@/lib/useResource";
import { formatDate } from "@/lib/utils";
import type {
  AdPlatform,
  AdProjectDetail,
  AdVariant,
  PublishingJob,
  PublishingOptions,
} from "@/types";

interface ContentItem {
  projectId: string;
  productName: string;
  variant: AdVariant;
}

interface ContentData {
  items: ContentItem[];
  jobs: PublishingJob[];
}

export default function ContentLibraryPage() {
  const toast = useToast();
  const { selectedOrgId } = useAuth();
  const [search, setSearch] = useState("");
  const [platform, setPlatform] = useState<AdPlatform | "">("");

  const { data, loading, error } = useResource<ContentData>(
    selectedOrgId
      ? async () => {
          const [options, jobs] = await Promise.all([
            apiFetch<PublishingOptions>(
              `/organizations/${selectedOrgId}/publishing-jobs/options`,
            ),
            apiFetch<PublishingJob[]>(`/organizations/${selectedOrgId}/publishing-jobs`),
          ]);
          const projectIds = Array.from(
            new Set(options.variants.map((variant) => variant.project_id)),
          );
          const projects = await Promise.all(
            projectIds.map((projectId) =>
              apiFetch<AdProjectDetail>(
                `/organizations/${selectedOrgId}/ad-projects/${projectId}`,
              ),
            ),
          );
          const items: ContentItem[] = [];
          for (const project of projects) {
            for (const variant of project.variants) {
              if (!variant.is_approved) continue;
              items.push({
                projectId: project.id,
                productName: project.product_name,
                variant,
              });
            }
          }
          return { items, jobs };
        }
      : null,
    [selectedOrgId],
  );

  const filtered = useMemo(() => {
    const needle = search.trim().toLowerCase();
    return (data?.items ?? []).filter((item) => {
      if (platform && item.variant.platform !== platform) return false;
      if (!needle) return true;
      return [item.productName, item.variant.headline, item.variant.caption, item.variant.cta]
        .join(" ")
        .toLowerCase()
        .includes(needle);
    });
  }, [data, platform, search]);

  const published = (data?.jobs ?? []).filter((job) => job.status === "PUBLISHED");

  async function copyContent(item: ContentItem) {
    const text = [
      item.variant.headline,
      "",
      item.variant.caption,
      "",
      item.variant.cta,
      item.variant.hashtags.length ? item.variant.hashtags.map((tag) => `#${tag}`).join(" ") : "",
    ]
      .filter((line) => line !== undefined)
      .join("\n")
      .trim();
    try {
      await navigator.clipboard.writeText(text);
      toast.success("Approved content copied to clipboard.");
    } catch {
      toast.error("Clipboard access was blocked by the browser.");
    }
  }

  if (!selectedOrgId) {
    return (
      <div>
        <PageHeader title="Content Library" />
        <Alert kind="info">Select an organization to browse approved content.</Alert>
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Content Library"
        description="Every approved ad variation in one place. Copy content or jump to the publishing calendar to schedule it."
        actions={
          <Link href="/publishing">
            <Button variant="secondary">
              <CalendarPlus className="h-4 w-4" /> Schedule content
            </Button>
          </Link>
        }
      />

      {error ? (
        <Alert kind="error" title="Could not load the content library">
          {error}
        </Alert>
      ) : null}

      <Card className="mb-6 flex flex-col gap-3 p-4 sm:flex-row sm:items-end">
        <div className="flex-1">
          <Input
            label="Search approved content"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Product, headline, caption or call to action"
          />
        </div>
        <div className="w-full sm:w-48">
          <Select
            label="Platform"
            value={platform}
            onChange={(event) => setPlatform(event.target.value as AdPlatform | "")}
          >
            <option value="">All platforms</option>
            {PLATFORMS.map((item) => (
              <option key={item} value={item}>
                {PLATFORM_LABELS[item]}
              </option>
            ))}
          </Select>
        </div>
        <div className="flex h-11 items-center gap-1.5 rounded-xl border border-line px-3 text-xs text-ink-faint">
          <Search className="h-3.5 w-3.5" /> {filtered.length} item(s)
        </div>
      </Card>

      {loading && !data ? (
        <div className="flex justify-center py-16">
          <Spinner className="h-6 w-6 text-brand-400" />
        </div>
      ) : null}

      {!loading && filtered.length === 0 ? (
        <Card>
          <EmptyState
            icon={Library}
            title="No approved content found"
            description="Approve platform variations in the AI Ad Studio and they will appear here for reuse."
            action={
              <Link href="/studio">
                <Button>Open AI Ad Studio</Button>
              </Link>
            }
            className="border-none bg-transparent"
          />
        </Card>
      ) : null}

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {filtered.map((item) => (
          <Card key={item.variant.id} className="flex flex-col p-5">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <Badge tone="brand">{PLATFORM_LABELS[item.variant.platform]}</Badge>
                <Badge tone="success">Approved</Badge>
              </div>
              <Badge tone="neutral">{item.variant.format.label}</Badge>
            </div>
            <p className="mt-3 text-xs font-medium uppercase tracking-wide text-ink-faint">
              {item.productName}
            </p>
            <h2 className="mt-1 text-base font-semibold text-ink">{item.variant.headline}</h2>
            <p className="mt-2 line-clamp-4 whitespace-pre-wrap text-sm text-ink-muted">
              {item.variant.caption}
            </p>
            <p className="mt-2 text-xs font-medium text-brand-600 dark:text-brand-300">
              CTA: {item.variant.cta}
            </p>
            {item.variant.hashtags.length > 0 ? (
              <div className="mt-2 flex flex-wrap gap-1">
                {item.variant.hashtags.slice(0, 6).map((tag) => (
                  <span
                    key={tag}
                    className="rounded-full bg-surface-muted px-2 py-0.5 text-[11px] text-ink-muted"
                  >
                    #{tag.replace(/^#/, "")}
                  </span>
                ))}
              </div>
            ) : null}
            <div className="mt-auto flex items-center justify-between gap-2 border-t border-line pt-3">
              <p className="text-[11px] text-ink-faint">
                {item.variant.provider === "mock" ? "Mock generated" : item.variant.provider}
                {item.variant.approved_at ? ` · ${formatDate(item.variant.approved_at)}` : ""}
              </p>
              <Button size="sm" variant="secondary" onClick={() => void copyContent(item)}>
                <ClipboardCopy className="h-3.5 w-3.5" /> Copy
              </Button>
            </div>
          </Card>
        ))}
      </div>

      {published.length > 0 ? (
        <div className="mt-8">
          <h2 className="mb-3 flex items-center gap-2 text-base font-semibold text-ink">
            <FileText className="h-4 w-4 text-brand-500" /> Published content
          </h2>
          <div className="space-y-2.5">
            {published.slice(0, 20).map((job) => (
              <Card key={job.id} className="flex flex-col gap-2 p-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-ink">{job.headline}</p>
                  <p className="text-xs text-ink-faint">
                    {PLATFORM_LABELS[job.platform]} · {job.account.account_name} ·{" "}
                    {formatDate(job.published_at)}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone={job.external_post_id ? "success" : "neutral"}>
                    {job.external_post_id ? "Published" : "No external ID"}
                  </Badge>
                  <Link href="/publishing">
                    <Button size="sm" variant="ghost">
                      View job
                    </Button>
                  </Link>
                </div>
              </Card>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}

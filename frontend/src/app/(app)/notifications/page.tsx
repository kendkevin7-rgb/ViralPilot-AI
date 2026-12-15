"use client";

import { useState } from "react";
import Link from "next/link";
import { Bell, CheckCheck, Inbox } from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Badge, Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageHeader } from "@/components/ui/PageHeader";
import { Spinner } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { NOTIFICATION_LABELS, NOTIFICATION_TONES } from "@/lib/notifications";
import { useResource } from "@/lib/useResource";
import { cn, formatDateTime, getErrorMessage } from "@/lib/utils";
import type { AppNotification, NotificationList } from "@/types";

function notificationHref(notification: AppNotification): string | null {
  if (notification.type === "SUBSCRIPTION_EVENT") return "/billing";
  if (notification.type === "TREND_DISCOVERY") return "/trends";
  if (notification.type === "PERFORMANCE_MILESTONE") return "/analytics";
  if (notification.resource_type === "social_account") return "/social";
  if (notification.resource_type === "publishing_job") return "/publishing";
  return null;
}

export default function NotificationsPage() {
  const toast = useToast();
  const { selectedOrgId } = useAuth();
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [busy, setBusy] = useState(false);

  const { data, loading, error, refresh } = useResource<NotificationList>(
    selectedOrgId
      ? () =>
          apiFetch<NotificationList>(
            `/organizations/${selectedOrgId}/notifications?limit=100${
              unreadOnly ? "&unread_only=true" : ""
            }`,
          )
      : null,
    [selectedOrgId, unreadOnly],
  );

  async function markRead(notification: AppNotification) {
    if (!selectedOrgId || notification.read_at) return;
    setBusy(true);
    try {
      await apiFetch<AppNotification>(
        `/organizations/${selectedOrgId}/notifications/${notification.id}/read`,
        { method: "POST" },
      );
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err), "Could not update notification");
    } finally {
      setBusy(false);
    }
  }

  async function markAllRead() {
    if (!selectedOrgId) return;
    setBusy(true);
    try {
      await apiFetch<{ message: string }>(
        `/organizations/${selectedOrgId}/notifications/read-all`,
        { method: "POST" },
      );
      toast.success("All notifications marked as read.");
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err), "Could not update notifications");
    } finally {
      setBusy(false);
    }
  }

  if (!selectedOrgId) {
    return (
      <div>
        <PageHeader title="Notifications" />
        <Alert kind="info">Select an organization to view notifications.</Alert>
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Notifications"
        description="Publishing results, account issues, trend discoveries, milestones and subscription updates."
        actions={
          <>
            <Button
              variant={unreadOnly ? "outline" : "secondary"}
              onClick={() => setUnreadOnly((value) => !value)}
            >
              <Inbox className="h-4 w-4" /> {unreadOnly ? "Showing unread" : "Unread only"}
            </Button>
            <Button
              variant="secondary"
              loading={busy}
              disabled={!data?.unread_count}
              onClick={() => void markAllRead()}
            >
              <CheckCheck className="h-4 w-4" /> Mark all read
            </Button>
          </>
        }
      />

      {error ? (
        <Alert kind="error" title="Could not load notifications">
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
          <div className="mb-4 flex flex-wrap items-center gap-2 text-sm text-ink-muted">
            <Badge tone="brand">{data.unread_count} unread</Badge>
            <span>{data.total} total</span>
          </div>

          {data.items.length === 0 ? (
            <Card>
              <EmptyState
                icon={Bell}
                title={unreadOnly ? "No unread notifications" : "Nothing here yet"}
                description={
                  unreadOnly
                    ? "You are all caught up. Switch off the unread filter to see history."
                    : "Publishing results, account issues and marketing updates will appear here."
                }
                action={
                  <Link href="/publishing">
                    <Button variant="secondary">Open publishing</Button>
                  </Link>
                }
                className="border-none bg-transparent"
              />
            </Card>
          ) : (
            <div className="space-y-2.5">
              {data.items.map((notification) => {
                const href = notificationHref(notification);
                const unread = !notification.read_at;
                return (
                  <Card
                    key={notification.id}
                    className={cn("p-4", unread && "border-brand-400/40 bg-brand-500/[0.03]")}
                  >
                    <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge tone={NOTIFICATION_TONES[notification.type]}>
                            {NOTIFICATION_LABELS[notification.type]}
                          </Badge>
                          {unread ? <span className="h-2 w-2 rounded-full bg-brand-500" /> : null}
                          <span className="text-xs text-ink-faint">
                            {formatDateTime(notification.created_at)}
                          </span>
                        </div>
                        <p className="mt-2 text-sm font-semibold text-ink">
                          {href ? (
                            <Link href={href} className="hover:text-brand-600 dark:hover:text-brand-300">
                              {notification.title}
                            </Link>
                          ) : (
                            notification.title
                          )}
                        </p>
                        <p className="mt-1 text-sm text-ink-muted">{notification.body}</p>
                      </div>
                      <div className="flex shrink-0 items-center gap-2">
                        {unread ? (
                          <Button
                            size="sm"
                            variant="secondary"
                            disabled={busy}
                            onClick={() => void markRead(notification)}
                          >
                            Mark read
                          </Button>
                        ) : (
                          <Badge tone="neutral">Read</Badge>
                        )}
                        {href ? (
                          <Link href={href}>
                            <Button size="sm" variant="ghost">
                              Open
                            </Button>
                          </Link>
                        ) : null}
                      </div>
                    </div>
                  </Card>
                );
              })}
            </div>
          )}
        </>
      ) : null}
    </div>
  );
}

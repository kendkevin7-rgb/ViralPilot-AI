"use client";

import { useEffect } from "react";
import Link from "next/link";
import { Bell } from "lucide-react";

import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useResource } from "@/lib/useResource";
import type { NotificationList } from "@/types";

export function NotificationBell() {
  const { selectedOrgId } = useAuth();
  const { data, refresh } = useResource<NotificationList>(
    selectedOrgId
      ? () =>
          apiFetch<NotificationList>(
            `/organizations/${selectedOrgId}/notifications?limit=1&unread_only=true`,
          )
      : null,
    [selectedOrgId],
  );

  useEffect(() => {
    const timer = window.setInterval(() => refresh(), 60_000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const unread = data?.unread_count ?? 0;

  return (
    <Link
      href="/notifications"
      className="relative rounded-xl border border-line bg-surface p-2 text-ink-muted transition hover:border-brand-400/60 hover:text-brand-600 dark:hover:text-brand-300"
      aria-label={unread > 0 ? `Notifications, ${unread} unread` : "Notifications"}
      title="Notifications"
    >
      <Bell className="h-4 w-4" />
      {unread > 0 ? (
        <span className="absolute -right-1.5 -top-1.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-brand-500 px-1 text-[10px] font-bold text-white">
          {unread > 9 ? "9+" : unread}
        </span>
      ) : null}
    </Link>
  );
}

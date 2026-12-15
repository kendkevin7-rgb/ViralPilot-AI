"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  AtSign,
  CalendarDays,
  Camera,
  Link2,
  MessageCircle,
  Music2,
  Network,
  RefreshCw,
  ShieldCheck,
  ThumbsUp,
  Unplug,
  Wand2,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Badge, Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeader";
import { Spinner } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";
import { PLATFORM_LABELS, PLATFORMS } from "@/lib/ads";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  canManageSocial,
  SOCIAL_STATUS_LABELS,
  SOCIAL_STATUS_TONES,
} from "@/lib/publishing";
import { useResource } from "@/lib/useResource";
import { cn, formatDateTime, getErrorMessage, PLAN_LABELS } from "@/lib/utils";
import type {
  AdPlatform,
  ConnectStartResponse,
  SocialAccount,
  SocialAccountOverview,
} from "@/types";

const PLATFORM_ICONS: Record<AdPlatform, LucideIcon> = {
  INSTAGRAM: Camera,
  FACEBOOK: ThumbsUp,
  TIKTOK: Music2,
  X: AtSign,
  LINKEDIN: Network,
  WHATSAPP: MessageCircle,
};

const CONNECT_ERROR_MESSAGES: Record<string, string> = {
  provider_denied: "The connection was cancelled at the provider.",
  invalid_callback: "The connection callback was incomplete. Please try again.",
  invalid_oauth_state: "The connection link expired. Start the connection again.",
  plan_limit_reached: "Your plan's social account limit is reached.",
  provider_not_configured: "Live platform adapters are not enabled in this build.",
  forbidden: "You no longer have permission to connect accounts.",
};

export default function SocialAccountsPage() {
  const toast = useToast();
  const { selectedOrgId, selectedOrganization } = useAuth();
  const canManage = canManageSocial(selectedOrganization?.role);
  const notifiedRef = useRef(false);

  const { data, loading, error, refresh } = useResource<SocialAccountOverview>(
    selectedOrgId
      ? () =>
          apiFetch<SocialAccountOverview>(
            `/organizations/${selectedOrgId}/social-accounts`,
          )
      : null,
    [selectedOrgId],
  );

  const [busy, setBusy] = useState<string | null>(null);
  const [disconnectTarget, setDisconnectTarget] = useState<SocialAccount | null>(null);

  useEffect(() => {
    if (notifiedRef.current) return;
    const params = new URLSearchParams(window.location.search);
    const connected = params.get("connected");
    const callbackError = params.get("error");
    if (!connected && !callbackError) return;
    notifiedRef.current = true;
    if (connected) {
      const label = PLATFORM_LABELS[connected as AdPlatform] ?? connected;
      toast.success(
        `${label} connected. Mock mode simulates the connection locally; no real platform was contacted.`,
        "Social account connected",
      );
    } else if (callbackError) {
      toast.error(
        CONNECT_ERROR_MESSAGES[callbackError] ?? `Connection failed (${callbackError}).`,
        "Could not connect account",
      );
    }
    window.history.replaceState({}, "", window.location.pathname);
    refresh();
  }, [refresh, toast]);

  async function connect(platform: AdPlatform) {
    if (!selectedOrgId) return;
    setBusy(`connect:${platform}`);
    try {
      const started = await apiFetch<ConnectStartResponse>(
        `/organizations/${selectedOrgId}/social-accounts/connect/${platform}`,
        { method: "POST" },
      );
      window.location.assign(started.authorize_url);
    } catch (err) {
      toast.error(getErrorMessage(err), "Could not start the connection");
      setBusy(null);
    }
  }

  async function checkHealth(account: SocialAccount) {
    if (!selectedOrgId) return;
    setBusy(`check:${account.id}`);
    try {
      const updated = await apiFetch<SocialAccount>(
        `/organizations/${selectedOrgId}/social-accounts/${account.id}/check`,
        { method: "POST" },
      );
      if (updated.status === "CONNECTED") {
        toast.success(
          updated.is_mock
            ? "Mock health check passed. No real platform was contacted."
            : "Account health check passed.",
        );
      } else {
        toast.error(
          updated.last_error ?? "The account needs to be reconnected.",
          "Health check failed",
        );
      }
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err), "Health check failed");
    } finally {
      setBusy(null);
    }
  }

  async function refreshTokens(account: SocialAccount) {
    if (!selectedOrgId) return;
    setBusy(`refresh:${account.id}`);
    try {
      const updated = await apiFetch<SocialAccount>(
        `/organizations/${selectedOrgId}/social-accounts/${account.id}/refresh`,
        { method: "POST" },
      );
      toast.success(
        updated.is_mock
          ? "Mock tokens rotated. No real platform was contacted."
          : "OAuth tokens refreshed.",
        "Connection refreshed",
      );
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err), "Could not refresh credentials");
    } finally {
      setBusy(null);
    }
  }

  async function disconnect(account: SocialAccount) {
    if (!selectedOrgId) return;
    setBusy(`disconnect:${account.id}`);
    try {
      await apiFetch<{ message: string }>(
        `/organizations/${selectedOrgId}/social-accounts/${account.id}`,
        { method: "DELETE" },
      );
      toast.success("Account disconnected and stored credentials removed.");
      setDisconnectTarget(null);
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err), "Could not disconnect account");
    } finally {
      setBusy(null);
    }
  }

  if (!selectedOrgId) {
    return (
      <div>
        <PageHeader title="Social Accounts" />
        <Alert kind="info">Select an organization to manage social connections.</Alert>
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Social Accounts"
        description="Connect the destinations you publish to. Credentials are encrypted at rest and never exposed to the browser."
        actions={
          <>
            <Link
              href="/publishing"
              className="inline-flex h-10 items-center justify-center gap-2 rounded-xl border border-line bg-surface px-4 text-sm font-semibold text-ink transition hover:border-brand-400/60 hover:text-brand-600 dark:hover:text-brand-300"
            >
              <CalendarDays className="h-4 w-4" /> Publishing calendar
            </Link>
            <Badge tone="neutral">{PLAN_LABELS[selectedOrganization?.plan ?? "FREE"]} plan</Badge>
          </>
        }
      />

      {error ? (
        <Alert kind="error" title="Could not load social accounts">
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
                        ? "Mock social provider"
                        : "Live provider mode"}
                    </p>
                    <Badge tone={data.provider_mode === "mock" ? "warning" : "success"}>
                      {data.provider_mode === "mock" ? "Simulation only" : "Live"}
                    </Badge>
                  </div>
                  <p className="mt-1 max-w-2xl text-xs leading-5 text-ink-muted">
                    {data.provider_mode === "mock" ? (
                      <>
                        Connections and publishing are simulated locally so the workflow can be
                        tested end to end. No OAuth request is sent to Instagram, Facebook, TikTok,
                        X, LinkedIn or WhatsApp, and no content is published. Real integrations
                        require approved platform apps and adapters.
                      </>
                    ) : (
                      <>
                        Live mode is selected but real platform adapters are not enabled in this
                        build. Connection attempts fail explicitly instead of pretending to work.
                      </>
                    )}
                  </p>
                </div>
              </div>

              <div className="w-full max-w-sm shrink-0">
                <div className="flex items-center justify-between text-xs text-ink-muted">
                  <span className="font-medium">Connected accounts</span>
                  <span>
                    {data.used} / {data.limit}
                  </span>
                </div>
                <div className="mt-2 h-2 overflow-hidden rounded-full bg-surface-muted">
                  <div
                    className={cn(
                      "h-full rounded-full",
                      data.remaining === 0
                        ? "bg-rose-500"
                        : "bg-gradient-to-r from-brand-500 to-accent-500",
                    )}
                    style={{
                      width: `${Math.min(100, Math.round((data.used / Math.max(data.limit, 1)) * 100))}%`,
                    }}
                  />
                </div>
                <p className="mt-1.5 text-xs text-ink-faint">
                  {data.remaining} slot{data.remaining === 1 ? "" : "s"} remaining on this plan
                </p>
              </div>
            </div>
          </Card>

          <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
            {PLATFORMS.map((platform) => {
              const account =
                data.items.find(
                  (item) => item.platform === platform && item.status !== "DISCONNECTED",
                ) ?? data.items.find((item) => item.platform === platform);
              const Icon = PLATFORM_ICONS[platform];
              const isConnected = account?.status === "CONNECTED";
              return (
                <Card key={platform} className="flex h-full flex-col p-5">
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-500/10 text-brand-500 dark:text-brand-300">
                        <Icon className="h-5 w-5" />
                      </span>
                      <div>
                        <h2 className="text-sm font-semibold text-ink">
                          {PLATFORM_LABELS[platform]}
                        </h2>
                        <p className="text-xs text-ink-faint">
                          {account ? account.account_name : "Not connected"}
                        </p>
                      </div>
                    </div>
                    {account ? (
                      <Badge tone={SOCIAL_STATUS_TONES[account.status]}>
                        {SOCIAL_STATUS_LABELS[account.status]}
                      </Badge>
                    ) : (
                      <Badge tone="neutral">Not connected</Badge>
                    )}
                  </div>

                  {account?.is_mock ? (
                    <p className="mt-3 text-xs text-amber-600 dark:text-amber-300">
                      Mock account · no real platform authorization
                    </p>
                  ) : null}

                  {account?.last_error ? (
                    <p className="mt-3 rounded-lg border border-rose-500/20 bg-rose-500/10 px-3 py-2 text-xs text-rose-600 dark:text-rose-300">
                      {account.last_error}
                    </p>
                  ) : null}

                  {account?.last_health_check_at ? (
                    <p className="mt-2 text-xs text-ink-faint">
                      Last health check {formatDateTime(account.last_health_check_at)}
                    </p>
                  ) : null}

                  <div className="mt-auto flex flex-wrap gap-2 pt-5">
                    {canManage ? (
                      <>
                        {isConnected && account ? (
                          <>
                            <Button
                              variant="secondary"
                              size="sm"
                              loading={busy === `check:${account.id}`}
                              onClick={() => void checkHealth(account)}
                            >
                              <RefreshCw className="h-3.5 w-3.5" /> Check
                            </Button>
                            <Button
                              variant="secondary"
                              size="sm"
                              loading={busy === `refresh:${account.id}`}
                              onClick={() => void refreshTokens(account)}
                            >
                              <ShieldCheck className="h-3.5 w-3.5" /> Refresh token
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => setDisconnectTarget(account)}
                            >
                              <Unplug className="h-3.5 w-3.5" /> Disconnect
                            </Button>
                          </>
                        ) : (
                          <Button
                            size="sm"
                            loading={busy === `connect:${platform}`}
                            onClick={() => void connect(platform)}
                          >
                            <Link2 className="h-3.5 w-3.5" />
                            {account ? "Reconnect" : "Connect"}
                          </Button>
                        )}
                      </>
                    ) : (
                      <p className="text-xs text-ink-faint">
                        Ask an owner, administrator or marketing manager to manage connections.
                      </p>
                    )}
                  </div>
                </Card>
              );
            })}
          </div>

          <div className="mt-6 flex flex-wrap items-center gap-2 text-xs text-ink-faint">
            <ShieldCheck className="h-4 w-4" />
            <span>
              OAuth tokens are encrypted at rest and served only through authenticated API calls.
            </span>
            <Link
              href="/publishing"
              className="ml-2 inline-flex items-center gap-1 font-medium text-brand-600 hover:underline dark:text-brand-300"
            >
              Schedule approved content <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </>
      ) : null}

      <Modal
        open={Boolean(disconnectTarget)}
        onClose={() => setDisconnectTarget(null)}
        title="Disconnect social account"
        description={
          disconnectTarget
            ? `Stored credentials for ${disconnectTarget.account_name} will be deleted.`
            : undefined
        }
        footer={
          <>
            <Button variant="ghost" onClick={() => setDisconnectTarget(null)}>
              Keep account
            </Button>
            <Button
              variant="danger"
              loading={busy === `disconnect:${disconnectTarget?.id}`}
              onClick={() => disconnectTarget && void disconnect(disconnectTarget)}
            >
              Disconnect
            </Button>
          </>
        }
      >
        <p className="text-sm text-ink-muted">
          Any content still scheduled to this account will fail to publish until the account is
          reconnected. You can reconnect at any time if you have a free plan slot.
        </p>
      </Modal>
    </div>
  );
}

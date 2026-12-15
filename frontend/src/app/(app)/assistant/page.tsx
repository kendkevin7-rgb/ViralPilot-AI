"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Bot, Lightbulb, Send, Sparkles, Trash2, UserRound, Wand2 } from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Badge, Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { Textarea } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeader";
import { Spinner } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";
import { PLATFORM_LABELS } from "@/lib/ads";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { aiAssistantIncluded, canManageMarketing } from "@/lib/plans";
import { useResource } from "@/lib/useResource";
import { formatDateTime, getErrorMessage, PLAN_LABELS } from "@/lib/utils";
import type {
  AssistantContextSummary,
  AssistantHistory,
  AssistantReply,
  AssistantSuggestions,
} from "@/types";

interface AssistantData {
  history: AssistantHistory;
  suggestions: AssistantSuggestions;
  context: AssistantContextSummary;
}

export default function AssistantPage() {
  const toast = useToast();
  const { selectedOrgId, selectedOrganization } = useAuth();
  const planIncluded = aiAssistantIncluded(selectedOrganization?.plan);
  const canClear = canManageMarketing(selectedOrganization?.role);

  const [question, setQuestion] = useState("");
  const [pending, setPending] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [clearOpen, setClearOpen] = useState(false);
  const [clearing, setClearing] = useState(false);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  const { data, loading, error, refresh, setData } = useResource<AssistantData>(
    selectedOrgId && planIncluded
      ? async () => {
          const base = `/organizations/${selectedOrgId}/assistant`;
          const [history, suggestions, context] = await Promise.all([
            apiFetch<AssistantHistory>(base),
            apiFetch<AssistantSuggestions>(`${base}/suggestions`),
            apiFetch<AssistantContextSummary>(`${base}/context`),
          ]);
          return { history, suggestions, context };
        }
      : null,
    [selectedOrgId, planIncluded],
  );

  const messageCount = data?.history.items.length ?? 0;

  useEffect(() => {
    if (!scrollRef.current) return;
    scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [messageCount, pending, sending]);

  async function ask(text: string) {
    if (!selectedOrgId || !text.trim() || sending) return;
    const trimmed = text.trim();
    setSending(true);
    setPending(trimmed);
    setQuestion("");
    try {
      const reply = await apiFetch<AssistantReply>(
        `/organizations/${selectedOrgId}/assistant/messages`,
        { method: "POST", body: { question: trimmed } },
      );
      toast.success(
        reply.is_mock
          ? "Mock assistant answered using workspace evidence only."
          : `${reply.provider} answered using workspace evidence.`,
        "Assistant replied",
      );
      if (data) {
        setData({
          ...data,
          history: {
            ...data.history,
            items: [
              ...data.history.items,
              {
                id: `${reply.id}-question`,
                role: "USER",
                content: reply.question,
                evidence: [],
                data_gaps: [],
                suggested_actions: [],
                provider: "workspace",
                is_mock: false,
                created_at: reply.created_at,
              },
              {
                id: reply.id,
                role: "ASSISTANT",
                content: reply.answer,
                evidence: reply.evidence,
                data_gaps: reply.data_gaps,
                suggested_actions: reply.suggested_actions,
                provider: reply.provider,
                is_mock: reply.is_mock,
                created_at: reply.created_at,
              },
            ],
          },
        });
      }
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err), "Assistant could not reply");
      setQuestion(trimmed);
    } finally {
      setPending(null);
      setSending(false);
    }
  }

  async function clearHistory() {
    if (!selectedOrgId) return;
    setClearing(true);
    try {
      await apiFetch<{ message: string }>(
        `/organizations/${selectedOrgId}/assistant/messages`,
        { method: "DELETE" },
      );
      toast.success("Conversation history cleared.");
      setClearOpen(false);
      refresh();
    } catch (err) {
      toast.error(getErrorMessage(err), "Could not clear history");
    } finally {
      setClearing(false);
    }
  }

  if (!selectedOrgId) {
    return (
      <div>
        <PageHeader title="AI Marketing Assistant" />
        <Alert kind="info">Select an organization to use the assistant.</Alert>
      </div>
    );
  }

  if (!planIncluded) {
    return (
      <div>
        <PageHeader
          title="AI Marketing Assistant"
          description="Ask questions grounded in your business profile, trends, analytics and published posts."
        />
        <Card>
          <EmptyState
            icon={Bot}
            title="AI assistant is a Professional feature"
            description={`Your workspace is on the ${
              PLAN_LABELS[selectedOrganization?.plan ?? "FREE"]
            } plan. Upgrade to Professional to ask grounded marketing questions with cited workspace evidence.`}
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

  return (
    <div>
      <PageHeader
        title="AI Marketing Assistant"
        description="A workspace-grounded assistant. Answers cite the evidence they use and call out missing data instead of inventing numbers."
        actions={
          canClear && messageCount > 0 ? (
            <Button variant="secondary" onClick={() => setClearOpen(true)}>
              <Trash2 className="h-4 w-4" /> Clear history
            </Button>
          ) : null
        }
      />

      {error ? (
        <Alert kind="error" title="Could not load the assistant">
          {error}
        </Alert>
      ) : null}

      {data?.history.is_mock ? (
        <Alert kind="info" title="Mock assistant mode" className="mb-6">
          {data.history.data_note}
        </Alert>
      ) : null}

      <div className="grid gap-6 xl:grid-cols-[2fr_1fr]">
        <Card className="flex min-h-[34rem] flex-col overflow-hidden">
          <div className="flex items-center justify-between gap-3 border-b border-line px-5 py-4">
            <div className="flex items-center gap-2">
              <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-brand-500/15 text-brand-500">
                <Bot className="h-4 w-4" />
              </span>
              <div>
                <p className="text-sm font-semibold text-ink">Workspace assistant</p>
                <p className="text-xs text-ink-faint">
                  {data?.history.provider_name ?? "Loading provider"} ·{" "}
                  {data?.history.is_mock ? "mock" : "live"} mode
                </p>
              </div>
            </div>
            <Badge tone="brand">Evidence-only</Badge>
          </div>

          <div ref={scrollRef} className="flex-1 space-y-4 overflow-y-auto px-5 py-5">
            {loading && !data ? (
              <div className="flex justify-center py-12">
                <Spinner className="h-6 w-6 text-brand-400" />
              </div>
            ) : null}

            {!loading && messageCount === 0 ? (
              <EmptyState
                icon={Lightbulb}
                title="Ask about your marketing"
                description="Try a suggested question or ask about trends, posting times, campaign ideas or what to do next."
                className="border-none bg-transparent"
              />
            ) : null}

            {data?.history.items.map((message) =>
              message.role === "USER" ? (
                <div key={message.id} className="flex justify-end">
                  <div className="max-w-[85%] rounded-2xl rounded-br-md bg-brand-500 px-4 py-3 text-sm text-white">
                    {message.content}
                  </div>
                </div>
              ) : (
                <div key={message.id} className="flex gap-3">
                  <span className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-brand-500/15 text-brand-500">
                    <Bot className="h-4 w-4" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="rounded-2xl rounded-tl-md border border-line bg-surface-muted/40 px-4 py-3">
                      <p className="whitespace-pre-wrap text-sm text-ink">{message.content}</p>
                      {message.evidence.length > 0 ? (
                        <div className="mt-3 space-y-1.5 border-t border-line/70 pt-3">
                          <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-faint">
                            Evidence used
                          </p>
                          {message.evidence.map((item, index) => (
                            <p
                              key={`${message.id}-evidence-${index}`}
                              className="text-xs text-ink-muted"
                            >
                              <span className="font-medium text-ink">{item.label}:</span>{" "}
                              {item.value}{" "}
                              <span className="text-ink-faint">({item.source})</span>
                            </p>
                          ))}
                        </div>
                      ) : null}
                      {message.data_gaps.length > 0 ? (
                        <div className="mt-2.5 flex flex-wrap gap-1.5">
                          {message.data_gaps.map((gap) => (
                            <Badge key={`${message.id}-gap-${gap}`} tone="warning">
                              Data gap: {gap}
                            </Badge>
                          ))}
                        </div>
                      ) : null}
                      {message.suggested_actions.length > 0 ? (
                        <div className="mt-3 flex flex-wrap gap-2">
                          {message.suggested_actions.map((action) => (
                            <button
                              key={`${message.id}-action-${action}`}
                              type="button"
                              onClick={() => setQuestion(action)}
                              className="rounded-full border border-brand-500/30 bg-brand-500/5 px-3 py-1 text-xs font-medium text-brand-600 transition hover:bg-brand-500/10 dark:text-brand-200"
                            >
                              {action}
                            </button>
                          ))}
                        </div>
                      ) : null}
                    </div>
                    <p className="mt-1.5 text-[11px] text-ink-faint">
                      {formatDateTime(message.created_at)} · {message.provider}
                      {message.is_mock ? " (mock)" : ""}
                    </p>
                  </div>
                </div>
              ),
            )}

            {pending ? (
              <div className="flex justify-end">
                <div className="max-w-[85%] rounded-2xl rounded-br-md bg-brand-500/20 px-4 py-3 text-sm text-ink">
                  {pending}
                </div>
              </div>
            ) : null}
            {sending ? (
              <div className="flex items-center gap-2 text-xs text-ink-faint">
                <Spinner className="h-4 w-4 text-brand-400" /> Assistant is checking your workspace
                evidence…
              </div>
            ) : null}
          </div>

          <form
            className="border-t border-line p-4"
            onSubmit={(event) => {
              event.preventDefault();
              void ask(question);
            }}
          >
            <Textarea
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  void ask(question);
                }
              }}
              placeholder="Ask about trends, posting times, campaign performance or what to publish next…"
              rows={3}
              maxLength={1000}
              disabled={sending}
            />
            <div className="mt-3 flex items-center justify-between gap-3">
              <p className="text-xs text-ink-faint">
                Enter to send · Shift+Enter for a new line · {question.length}/1000
              </p>
              <Button type="submit" loading={sending} disabled={question.trim().length < 3}>
                <Send className="h-4 w-4" /> Ask assistant
              </Button>
            </div>
          </form>
        </Card>

        <div className="space-y-6">
          <Card className="p-5">
            <div className="flex items-center gap-2">
              <Wand2 className="h-4 w-4 text-accent-500" />
              <h2 className="text-base font-semibold text-ink">Suggested questions</h2>
            </div>
            <div className="mt-3 flex flex-col gap-2">
              {(data?.suggestions.items ?? []).map((suggestion) => (
                <button
                  key={suggestion}
                  type="button"
                  onClick={() => setQuestion(suggestion)}
                  className="rounded-xl border border-line bg-surface-muted/40 px-3 py-2.5 text-left text-sm text-ink-muted transition hover:border-brand-400/50 hover:text-ink"
                >
                  {suggestion}
                </button>
              ))}
            </div>
          </Card>

          <Card className="p-5">
            <h2 className="text-base font-semibold text-ink">Workspace context</h2>
            <p className="mt-1 text-xs text-ink-muted">{data?.context.data_note}</p>
            <dl className="mt-4 space-y-2 text-sm">
              <div className="flex justify-between gap-3">
                <dt className="text-ink-muted">Business profile</dt>
                <dd className="font-medium text-ink">
                  {data?.context.business_profile_complete ? "Complete" : "Missing details"}
                </dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-ink-muted">Connected platforms</dt>
                <dd className="font-medium text-ink">
                  {data?.context.connected_platforms.length
                    ? data.context.connected_platforms
                        .map((platform) => PLATFORM_LABELS[platform])
                        .join(", ")
                    : "None"}
                </dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-ink-muted">Trend signals</dt>
                <dd className="font-medium text-ink">{data?.context.trend_count ?? 0}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-ink-muted">Published posts</dt>
                <dd className="font-medium text-ink">{data?.context.published_posts ?? 0}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-ink-muted">Campaigns</dt>
                <dd className="font-medium text-ink">{data?.context.campaign_count ?? 0}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-ink-muted">Analytics</dt>
                <dd className="font-medium text-ink">
                  {data?.context.analytics_available ? "Available" : "Not connected"}
                </dd>
              </div>
            </dl>
            {(data?.context.data_gaps ?? []).length > 0 ? (
              <div className="mt-4 flex flex-wrap gap-1.5">
                {data?.context.data_gaps.map((gap) => (
                  <Badge key={gap} tone="warning">
                    {gap}
                  </Badge>
                ))}
              </div>
            ) : null}
          </Card>

          <Card className="p-5">
            <div className="flex items-center gap-2">
              <UserRound className="h-4 w-4 text-brand-500" />
              <p className="text-sm font-medium text-ink">How answers are built</p>
            </div>
            <p className="mt-2 text-xs text-ink-muted">
              The assistant reads your business profile, trend signals, analytics snapshots,
              best-time windows, published posts and campaigns. When data is missing it says so
              instead of guessing.
            </p>
          </Card>
        </div>
      </div>

      <Modal
        open={clearOpen}
        onClose={() => setClearOpen(false)}
        title="Clear assistant history?"
        description="This deletes the saved conversation for everyone in the workspace. It cannot be undone."
        footer={
          <>
            <Button variant="secondary" onClick={() => setClearOpen(false)}>
              Cancel
            </Button>
            <Button variant="danger" loading={clearing} onClick={() => void clearHistory()}>
              Clear history
            </Button>
          </>
        }
      >
        <p className="text-sm text-ink-muted">
          New questions will start with a clean transcript. Workspace data is not affected.
        </p>
      </Modal>
    </div>
  );
}

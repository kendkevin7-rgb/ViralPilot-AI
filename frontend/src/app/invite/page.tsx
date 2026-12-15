"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { CheckCircle2, ShieldAlert } from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Logo } from "@/components/ui/Logo";
import { Spinner } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { getErrorMessage, ROLE_LABELS } from "@/lib/utils";
import type { InvitationAcceptResponse, InvitationPreview } from "@/types";

function InviteContent() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token");
  const router = useRouter();
  const toast = useToast();
  const { user, isReady, refreshMe, selectOrganization } = useAuth();
  const [preview, setPreview] = useState<InvitationPreview | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [accepting, setAccepting] = useState(false);
  const [acceptError, setAcceptError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) {
      setPreviewError("This invitation link is missing its token.");
      return;
    }
    apiFetch<InvitationPreview>(`/invitations/preview?token=${encodeURIComponent(token)}`, {
      auth: false,
      retryOn401: false,
    })
      .then(setPreview)
      .catch((error) => setPreviewError(getErrorMessage(error)));
  }, [token]);

  async function accept() {
    if (!token) return;
    setAccepting(true);
    setAcceptError(null);
    try {
      const result = await apiFetch<InvitationAcceptResponse>("/invitations/accept", {
        method: "POST",
        body: { token },
      });
      await refreshMe();
      selectOrganization(result.organization_id);
      toast.success(`You joined ${result.organization_name}.`, "Invitation accepted");
      router.replace("/dashboard");
    } catch (error) {
      setAcceptError(getErrorMessage(error));
      setAccepting(false);
    }
  }

  const nextPath = token ? `/invite?token=${encodeURIComponent(token)}` : "/invite";

  if (!isReady) {
    return <div className="flex justify-center"><Spinner /></div>;
  }

  if (previewError) {
    return (
      <div className="text-center">
        <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-rose-500/10 text-rose-500">
          <ShieldAlert className="h-7 w-7" />
        </span>
        <h1 className="mt-5 text-2xl font-bold text-ink">Invitation unavailable</h1>
        <p className="mt-2 text-sm text-ink-muted">{previewError}</p>
        <Link href="/login" className="mt-6 inline-block">
          <Button variant="secondary">Go to sign in</Button>
        </Link>
      </div>
    );
  }

  if (!preview) {
    return <div className="flex justify-center"><Spinner /></div>;
  }

  const emailMatches = user?.email.toLowerCase() === preview.email.toLowerCase();

  return (
    <div>
      <div className="text-center">
        <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-500/10 text-brand-500">
          <CheckCircle2 className="h-7 w-7" />
        </span>
        <h1 className="mt-5 text-2xl font-bold text-ink">
          Join {preview.organization_name}
        </h1>
        <p className="mt-2 text-sm text-ink-muted">
          You have been invited as{" "}
          <span className="font-medium text-ink">{ROLE_LABELS[preview.role]}</span>.
        </p>
      </div>

      {!preview.valid ? (
        <Alert kind="error" className="mt-6">
          This invitation has expired or was already used. Ask an organization administrator for a
          new invitation.
        </Alert>
      ) : null}

      {acceptError ? (
        <Alert kind="error" className="mt-6">
          {acceptError}
        </Alert>
      ) : null}

      {preview.valid ? (
        <div className="mt-6 space-y-4">
          {!user ? (
            <>
              <Alert kind="info">
                Sign in or create an account with <strong>{preview.email}</strong> to accept this
                invitation.
              </Alert>
              <Link href={`/login?next=${encodeURIComponent(nextPath)}`} className="block">
                <Button className="w-full">Sign in to accept</Button>
              </Link>
              <Link href={`/register?next=${encodeURIComponent(nextPath)}`} className="block">
                <Button variant="secondary" className="w-full">
                  Create an account
                </Button>
              </Link>
            </>
          ) : emailMatches ? (
            <Button className="w-full" onClick={() => void accept()} loading={accepting}>
              Accept invitation
            </Button>
          ) : (
            <>
              <Alert kind="error">
                You are signed in as <strong>{user.email}</strong>, but this invitation was sent to{" "}
                <strong>{preview.email}</strong>. Sign in with the invited email to accept.
              </Alert>
              <Button
                variant="secondary"
                className="w-full"
                onClick={() => router.push(`/login?next=${encodeURIComponent(nextPath)}`)}
              >
                Switch account
              </Button>
            </>
          )}
        </div>
      ) : null}
    </div>
  );
}

export default function InvitePage() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-background px-5 py-14">
      <div className="w-full max-w-md">
        <div className="mb-8 flex justify-center">
          <Link href="/">
            <Logo />
          </Link>
        </div>
        <div className="card animate-fade-up p-6 sm:p-8">
          <Suspense fallback={<div className="flex justify-center"><Spinner /></div>}>
            <InviteContent />
          </Suspense>
        </div>
      </div>
    </div>
  );
}

"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";

import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Field";
import { Spinner } from "@/components/ui/Spinner";
import { apiFetch } from "@/lib/api";
import type { MessageResponse } from "@/types";

function ResetPasswordForm() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    if (password !== confirm) {
      setError("The two passwords do not match.");
      return;
    }
    if (!token) {
      setError("This reset link is missing its token. Request a new link.");
      return;
    }
    setLoading(true);
    try {
      await apiFetch<MessageResponse>("/auth/reset-password", {
        method: "POST",
        body: { token, new_password: password },
        auth: false,
        retryOn401: false,
      });
      setDone(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to reset your password.");
    } finally {
      setLoading(false);
    }
  }

  if (!token) {
    return (
      <div>
        <h1 className="text-2xl font-bold text-ink">Reset link missing</h1>
        <Alert kind="error" className="mt-5">
          This page needs a valid reset token. Request a new email to continue.
        </Alert>
        <Link href="/forgot-password" className="mt-6 inline-block">
          <Button>Request a new link</Button>
        </Link>
      </div>
    );
  }

  if (done) {
    return (
      <div className="text-center">
        <h1 className="text-2xl font-bold text-ink">Password updated</h1>
        <p className="mt-2 text-sm text-ink-muted">
          Your password has been reset and all other sessions were signed out.
        </p>
        <Link href="/login" className="mt-6 inline-block">
          <Button>Sign in with your new password</Button>
        </Link>
      </div>
    );
  }

  return (
    <div>
      <h1 className="text-2xl font-bold tracking-tight text-ink">Choose a new password</h1>
      <p className="mt-1.5 text-sm text-ink-muted">
        Use at least 10 characters, including a letter and a number.
      </p>

      {error ? (
        <Alert kind="error" className="mt-5">
          {error}
        </Alert>
      ) : null}

      <form onSubmit={handleSubmit} className="mt-6 space-y-4">
        <Input
          label="New password"
          type="password"
          autoComplete="new-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          required
        />
        <Input
          label="Confirm new password"
          type="password"
          autoComplete="new-password"
          value={confirm}
          onChange={(event) => setConfirm(event.target.value)}
          required
        />
        <Button type="submit" className="w-full" loading={loading}>
          Update password
        </Button>
      </form>
    </div>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<div className="flex justify-center"><Spinner /></div>}>
      <ResetPasswordForm />
    </Suspense>
  );
}

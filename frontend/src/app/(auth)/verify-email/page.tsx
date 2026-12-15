"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, XCircle } from "lucide-react";

import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import { apiFetch } from "@/lib/api";
import type { MessageResponse } from "@/types";

type Status = "loading" | "success" | "error";

function VerifyEmailContent() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token");
  const [status, setStatus] = useState<Status>("loading");
  const [message, setMessage] = useState("Verifying your email address…");
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;

    if (!token) {
      setStatus("error");
      setMessage("This verification link is missing its token.");
      return;
    }

    apiFetch<MessageResponse>("/auth/verify-email", {
      method: "POST",
      body: { token },
      auth: false,
      retryOn401: false,
    })
      .then((response) => {
        setStatus("success");
        setMessage(response.message);
      })
      .catch((error) => {
        setStatus("error");
        setMessage(error instanceof Error ? error.message : "Verification failed.");
      });
  }, [token]);

  return (
    <div className="text-center">
      {status === "loading" ? (
        <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-500/10">
          <Spinner className="h-6 w-6 text-brand-500" />
        </span>
      ) : status === "success" ? (
        <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-500/10 text-emerald-500">
          <CheckCircle2 className="h-7 w-7" />
        </span>
      ) : (
        <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-rose-500/10 text-rose-500">
          <XCircle className="h-7 w-7" />
        </span>
      )}
      <h1 className="mt-5 text-2xl font-bold text-ink">
        {status === "loading" ? "Verifying…" : status === "success" ? "Email verified" : "Could not verify email"}
      </h1>
      <p className="mt-2 text-sm text-ink-muted">{message}</p>
      <Link href="/dashboard" className="mt-6 inline-block">
        <Button>Go to dashboard</Button>
      </Link>
      <p className="mt-4 text-xs text-ink-faint">
        You can request a new verification email from your account settings.
      </p>
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={<div className="flex justify-center"><Spinner /></div>}>
      <VerifyEmailContent />
    </Suspense>
  );
}

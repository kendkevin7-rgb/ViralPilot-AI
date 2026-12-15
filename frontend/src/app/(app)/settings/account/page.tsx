"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { BadgeCheck, KeyRound, LogOut, MailWarning, Palette, UserRound } from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Badge, Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Field";
import { PageHeader } from "@/components/ui/PageHeader";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { useToast } from "@/components/ui/Toast";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, getErrorMessage, ROLE_LABELS } from "@/lib/utils";
import type { MessageResponse, User } from "@/types";

export default function AccountSettingsPage() {
  const router = useRouter();
  const toast = useToast();
  const { user, updateUser, clearSession, logout, refreshMe, selectedOrganization } = useAuth();

  const [fullName, setFullName] = useState("");
  const [savingName, setSavingName] = useState(false);
  const [nameError, setNameError] = useState<string | null>(null);

  const [resending, setResending] = useState(false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [changingPassword, setChangingPassword] = useState(false);

  useEffect(() => {
    if (user) setFullName(user.full_name);
  }, [user]);

  if (!user) {
    return null;
  }

  async function saveProfile(event: React.FormEvent) {
    event.preventDefault();
    setNameError(null);
    setSavingName(true);
    try {
      const updated = await apiFetch<User>("/users/me", {
        method: "PATCH",
        body: { full_name: fullName },
      });
      updateUser(updated);
      toast.success("Your profile was updated.");
    } catch (err) {
      setNameError(getErrorMessage(err));
    } finally {
      setSavingName(false);
    }
  }

  async function resendVerification() {
    setResending(true);
    try {
      await apiFetch<MessageResponse>("/users/me/resend-verification", { method: "POST" });
      toast.success(
        "Verification email sent. In development, the link is printed in the backend console.",
      );
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setResending(false);
    }
  }

  async function changePassword(event: React.FormEvent) {
    event.preventDefault();
    setPasswordError(null);
    if (newPassword !== confirmPassword) {
      setPasswordError("The new passwords do not match.");
      return;
    }
    setChangingPassword(true);
    try {
      await apiFetch<MessageResponse>("/auth/change-password", {
        method: "POST",
        body: { current_password: currentPassword, new_password: newPassword },
      });
      toast.success("Password changed. Please sign in again.", "Security updated");
      clearSession();
      router.replace("/login");
    } catch (err) {
      setPasswordError(getErrorMessage(err));
      setChangingPassword(false);
    }
  }

  return (
    <div>
      <PageHeader
        title="Account settings"
        description="Manage your personal profile, security and workspace session."
        actions={<ThemeToggle />}
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Card className="p-5">
            <div className="flex items-center gap-2">
              <UserRound className="h-4 w-4 text-ink-faint" />
              <h2 className="text-sm font-semibold text-ink">Profile</h2>
            </div>
            {nameError ? (
              <Alert kind="error" className="mt-4">
                {nameError}
              </Alert>
            ) : null}
            <form onSubmit={saveProfile} className="mt-4 space-y-4">
              <Input
                label="Full name"
                value={fullName}
                onChange={(event) => setFullName(event.target.value)}
                required
              />
              <Input label="Email address" value={user.email} disabled hint="Contact support to change your email in a future release." />
              <div className="flex justify-end">
                <Button type="submit" loading={savingName}>
                  Save profile
                </Button>
              </div>
            </form>
          </Card>

          <Card className="p-5">
            <div className="flex items-center gap-2">
              <KeyRound className="h-4 w-4 text-ink-faint" />
              <h2 className="text-sm font-semibold text-ink">Change password</h2>
            </div>
            {passwordError ? (
              <Alert kind="error" className="mt-4">
                {passwordError}
              </Alert>
            ) : null}
            <form onSubmit={changePassword} className="mt-4 space-y-4">
              <Input
                label="Current password"
                type="password"
                autoComplete="current-password"
                value={currentPassword}
                onChange={(event) => setCurrentPassword(event.target.value)}
                required
              />
              <div className="grid gap-4 sm:grid-cols-2">
                <Input
                  label="New password"
                  type="password"
                  autoComplete="new-password"
                  value={newPassword}
                  onChange={(event) => setNewPassword(event.target.value)}
                  hint="At least 10 characters with a letter and number."
                  required
                />
                <Input
                  label="Confirm new password"
                  type="password"
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(event) => setConfirmPassword(event.target.value)}
                  required
                />
              </div>
              <div className="flex justify-end">
                <Button type="submit" loading={changingPassword}>
                  Update password
                </Button>
              </div>
            </form>
          </Card>

          <Card className="p-5">
            <div className="flex items-center gap-2">
              <Palette className="h-4 w-4 text-ink-faint" />
              <h2 className="text-sm font-semibold text-ink">Appearance</h2>
            </div>
            <div className="mt-3 flex items-center justify-between gap-4 rounded-xl bg-surface-muted/50 p-3">
              <div>
                <p className="text-sm font-medium text-ink">Theme</p>
                <p className="text-xs text-ink-muted">Switch between light and dark workspace themes.</p>
              </div>
              <ThemeToggle />
            </div>
          </Card>
        </div>

        <div className="space-y-5">
          <Card className="p-5">
            <h2 className="text-sm font-semibold text-ink">Account details</h2>
            <dl className="mt-3 space-y-3 text-sm">
              <div className="flex items-center justify-between gap-3">
                <dt className="text-ink-muted">Email status</dt>
                <dd>
                  {user.email_verified ? (
                    <Badge tone="success">
                      <BadgeCheck className="h-3 w-3" /> Verified
                    </Badge>
                  ) : (
                    <Badge tone="warning">
                      <MailWarning className="h-3 w-3" /> Unverified
                    </Badge>
                  )}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3">
                <dt className="text-ink-muted">Member since</dt>
                <dd className="font-medium text-ink">{formatDate(user.created_at)}</dd>
              </div>
              <div className="flex items-center justify-between gap-3">
                <dt className="text-ink-muted">Workspace role</dt>
                <dd className="font-medium text-ink">
                  {selectedOrganization ? ROLE_LABELS[selectedOrganization.role] : "—"}
                </dd>
              </div>
            </dl>
            {!user.email_verified ? (
              <Button
                variant="secondary"
                size="sm"
                className="mt-4 w-full"
                loading={resending}
                onClick={() => void resendVerification()}
              >
                Resend verification email
              </Button>
            ) : null}
          </Card>

          <Card className="p-5">
            <h2 className="text-sm font-semibold text-ink">Session</h2>
            <p className="mt-1 text-xs text-ink-muted">
              Signing out revokes the refresh token stored in this browser.
            </p>
            <Button variant="secondary" className="mt-4 w-full" onClick={() => void logout()}>
              <LogOut className="h-4 w-4" /> Sign out
            </Button>
            <Button
              variant="ghost"
              size="sm"
              className="mt-2 w-full"
              onClick={() => void refreshMe().then(() => toast.success("Session is active.")).catch((err) => toast.error(getErrorMessage(err)))}
            >
              Refresh session
            </Button>
          </Card>
        </div>
      </div>
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  Bot,
  Building2,
  CalendarDays,
  LayoutDashboard,
  Library,
  LogOut,
  Megaphone,
  Menu,
  PenLine,
  Share2,
  ShieldCheck,
  Store,
  TrendingUp,
  UserCog,
  Users,
  Wallet,
  X,
} from "lucide-react";

import { NotificationBell } from "@/components/layout/NotificationBell";

import { Badge } from "@/components/ui/Card";
import { Logo } from "@/components/ui/Logo";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { useAuth } from "@/lib/auth";
import { cn, initials, PLAN_LABELS, ROLE_LABELS } from "@/lib/utils";

const BASE_NAV = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/studio", label: "AI Ad Studio", icon: PenLine },
  { href: "/content", label: "Content Library", icon: Library },
  { href: "/social", label: "Social Accounts", icon: Share2 },
  { href: "/publishing", label: "Publishing", icon: CalendarDays },
  { href: "/campaigns", label: "Campaigns", icon: Megaphone },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/assistant", label: "AI Assistant", icon: Bot },
  { href: "/trends", label: "Trend Intelligence", icon: TrendingUp },
  { href: "/billing", label: "Billing", icon: Wallet },
  { href: "/settings/business", label: "Business Profile", icon: Store },
  { href: "/team", label: "Team", icon: Users },
  { href: "/settings/organization", label: "Organization", icon: Building2 },
  { href: "/settings/account", label: "Account", icon: UserCog },
];

const ADMIN_NAV = { href: "/admin", label: "Admin Console", icon: ShieldCheck };

function NavLinks({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const { user } = useAuth();
  const items = user?.platform_role === "SUPER_ADMIN" ? [...BASE_NAV, ADMIN_NAV] : BASE_NAV;

  return (
    <nav className="flex flex-col gap-1">
      {items.map((item) => {
        const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
        const Icon = item.icon;
        return (
          <Link
            key={item.href}
            href={item.href}
            onClick={onNavigate}
            className={cn(
              "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition",
              active
                ? "bg-brand-500/15 text-brand-700 shadow-sm dark:text-brand-200"
                : "text-ink-muted hover:bg-surface-muted hover:text-ink",
            )}
          >
            <Icon className={cn("h-4 w-4", active ? "text-brand-500 dark:text-brand-300" : "")} />
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}

function OrgSwitcher() {
  const { organizations, selectedOrgId, selectOrganization, selectedOrganization } = useAuth();
  if (organizations.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-line px-3 py-2.5 text-xs text-ink-muted">
        No organization memberships
      </div>
    );
  }
  return (
    <div>
      <label htmlFor="org-switcher" className="sr-only">
        Active organization
      </label>
      <select
        id="org-switcher"
        value={selectedOrgId ?? ""}
        onChange={(event) => selectOrganization(event.target.value)}
        className="w-full rounded-xl border border-line bg-surface-muted/60 px-3 py-2.5 text-sm font-medium text-ink outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-500/20"
      >
        {organizations.map((org) => (
          <option key={org.id} value={org.id}>
            {org.name}
          </option>
        ))}
      </select>
      {selectedOrganization ? (
        <div className="mt-2 flex items-center gap-2">
          <Badge tone="brand">{PLAN_LABELS[selectedOrganization.plan]}</Badge>
          <span className="text-xs text-ink-faint">{ROLE_LABELS[selectedOrganization.role]}</span>
        </div>
      ) : null}
    </div>
  );
}

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const { user, logout } = useAuth();
  return (
    <div className="flex h-full flex-col gap-6 p-5">
      <Link href="/dashboard" onClick={onNavigate} aria-label="ViralPilot AI dashboard">
        <Logo />
      </Link>
      <OrgSwitcher />
      <div className="min-h-0 flex-1 overflow-y-auto pr-1">
        <p className="mb-2 px-3 text-[11px] font-semibold uppercase tracking-widest text-ink-faint">
          Workspace
        </p>
        <NavLinks onNavigate={onNavigate} />
      </div>
      {user ? (
        <div className="rounded-2xl border border-line bg-surface-muted/50 p-3">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-brand-500 to-accent-500 text-xs font-bold text-white">
              {initials(user.full_name)}
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-ink">{user.full_name}</p>
              <p className="truncate text-xs text-ink-faint">{user.email}</p>
            </div>
            <button
              type="button"
              onClick={() => void logout()}
              className="rounded-lg p-1.5 text-ink-faint transition hover:bg-surface hover:text-ink"
              aria-label="Sign out"
              title="Sign out"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const pathname = usePathname();

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  const current = [...BASE_NAV, ADMIN_NAV].find(
    (item) => pathname === item.href || pathname.startsWith(`${item.href}/`),
  );

  return (
    <div className="min-h-screen bg-background">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-72 border-r border-line bg-surface/80 backdrop-blur-xl lg:block">
        <SidebarContent />
      </aside>

      {mobileOpen ? (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="absolute inset-0 bg-slate-950/70 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="absolute inset-y-0 left-0 w-72 animate-fade-in border-r border-line bg-surface shadow-2xl">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              className="absolute right-3 top-3 rounded-lg p-1.5 text-ink-muted hover:bg-surface-muted"
              aria-label="Close navigation"
            >
              <X className="h-4 w-4" />
            </button>
            <SidebarContent onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      ) : null}

      <div className="lg:pl-72">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-line bg-background/80 px-4 backdrop-blur-xl sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-xl border border-line bg-surface p-2 text-ink-muted lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <p className="text-sm font-medium text-ink-muted">{current?.label ?? "Workspace"}</p>
          </div>
          <div className="flex items-center gap-2">
            <NotificationBell />
            <ThemeToggle />
          </div>
        </header>
        <main className="page-container">{children}</main>
        <div className="pointer-events-none fixed inset-x-0 bottom-0 -z-10 h-64 bg-gradient-to-t from-brand-500/5 to-transparent" />
      </div>
    </div>
  );
}

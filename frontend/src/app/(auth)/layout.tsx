import Link from "next/link";
import { ArrowLeft, BarChart3, CalendarClock, Sparkles, TrendingUp } from "lucide-react";

import { Logo } from "@/components/ui/Logo";

const highlights = [
  {
    icon: TrendingUp,
    title: "Know what is moving",
    description: "Trend intelligence with transparent momentum scoring, not hype.",
  },
  {
    icon: Sparkles,
    title: "Create with an AI copilot",
    description: "Generate captions, scripts and platform-ready variations from one brief.",
  },
  {
    icon: CalendarClock,
    title: "Publish on your schedule",
    description: "Plan across platforms with timezone-aware scheduling and clear status tracking.",
  },
  {
    icon: BarChart3,
    title: "Learn from every post",
    description: "Cross-platform analytics that separate unavailable metrics from real zeros.",
  },
];

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="relative hidden overflow-hidden bg-slate-950 p-10 text-white lg:flex lg:flex-col">
        <div className="absolute inset-0 grid-glow opacity-70" aria-hidden="true" />
        <div
          className="absolute -left-24 top-1/3 h-96 w-96 rounded-full bg-brand-600/30 blur-3xl"
          aria-hidden="true"
        />
        <div
          className="absolute -bottom-32 right-0 h-96 w-96 rounded-full bg-accent-500/20 blur-3xl"
          aria-hidden="true"
        />
        <div className="relative z-10">
          <Link href="/" className="inline-flex items-center gap-2">
            <Logo />
          </Link>
        </div>
        <div className="relative z-10 my-auto max-w-md">
          <p className="mb-3 inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-medium text-white/80">
            <Sparkles className="h-3.5 w-3.5 text-brand-300" />
            One workspace for your whole marketing workflow
          </p>
          <h1 className="text-4xl font-bold leading-tight tracking-tight">
            Your entire digital marketing department, <span className="text-gradient">in one place.</span>
          </h1>
          <p className="mt-4 text-sm leading-6 text-slate-300">
            ViralPilot AI brings trend discovery, AI content creation, scheduling, publishing and
            analytics together for growing businesses.
          </p>
          <div className="mt-8 space-y-4">
            {highlights.map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.title} className="flex items-start gap-3">
                  <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-white/10">
                    <Icon className="h-4 w-4 text-brand-300" />
                  </span>
                  <div>
                    <p className="text-sm font-semibold">{item.title}</p>
                    <p className="text-xs leading-5 text-slate-400">{item.description}</p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
        <p className="relative z-10 text-xs text-slate-500">
          Built for international businesses, starting with Rwanda and East Africa.
        </p>
      </div>

      <div className="flex min-h-screen flex-col bg-background">
        <div className="flex items-center justify-between p-5 sm:p-8 lg:justify-end">
          <Link href="/" className="lg:hidden">
            <Logo />
          </Link>
          <Link
            href="/"
            className="inline-flex items-center gap-2 text-sm font-medium text-ink-muted transition hover:text-ink"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to home
          </Link>
        </div>
        <div className="flex flex-1 items-center justify-center px-5 pb-14 sm:px-8">
          <div className="w-full max-w-md animate-fade-up">{children}</div>
        </div>
      </div>
    </div>
  );
}

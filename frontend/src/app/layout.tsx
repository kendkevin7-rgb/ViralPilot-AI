import type { Metadata } from "next";

import { Providers } from "./providers";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "ViralPilot AI — Your AI marketing department",
    template: "%s · ViralPilot AI",
  },
  description:
    "Discover trends, create on-brand advertisements, schedule posts, publish across social platforms, and understand performance from one workspace.",
};

const themeScript = `(function(){try{var stored=localStorage.getItem('vp_theme');var dark=stored?stored==='dark':true;document.documentElement.classList.toggle('dark',dark);}catch(e){document.documentElement.classList.add('dark');}})();`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="min-h-screen font-sans">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}

import type { Metadata } from "next";
import { Geist, Inter } from "next/font/google";

import { DemoBanner } from "@/components/demo-banner";
import { HelpDrawer } from "@/components/help-drawer";
import { SiteNav } from "@/components/site-nav";
import "@/components/arc/foundation.css";
import "./globals.css";

const geist = Geist({ subsets: ["latin"], variable: "--font-geist", display: "swap" });
const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });

export const metadata: Metadata = {
  title: "AuthGuard",
  description: "Check therapy sessions against prior authorizations before billing.",
};

/** Applies the stored theme before the first paint so a dark page never flashes light. */
const themeScript = `
try {
  var stored = localStorage.getItem("authguard-theme");
  var theme = stored === "dark" || stored === "light"
    ? stored
    : (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  document.documentElement.dataset.theme = theme;
} catch (error) {}
`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      data-accent="blue"
      className={`${geist.variable} ${inter.variable} antialiased`}
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body>
        <DemoBanner />
        <SiteNav />
        {children}
        <HelpDrawer />
      </body>
    </html>
  );
}

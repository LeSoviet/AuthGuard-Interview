import type { Metadata } from "next";
import Link from "next/link";

import { DemoBanner } from "@/components/demo-banner";
import "./globals.css";

export const metadata: Metadata = {
  title: "AuthGuard",
  description: "Check therapy sessions against prior authorizations before billing.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="flex min-h-full flex-col font-sans">
        <DemoBanner />
        <nav className="border-b border-line bg-surface">
          <div className="mx-auto flex w-full max-w-5xl items-center justify-between px-4 py-3.5 text-sm sm:px-6">
            <Link href="/" className="text-base font-bold tracking-tight">
              AuthGuard
            </Link>
            <div className="flex items-center gap-6 font-medium text-muted">
              <Link href="/demo" className="hover:text-ink">
                Demo
              </Link>
              <Link href="/pricing" className="hover:text-ink">
                Pricing
              </Link>
            </div>
          </div>
        </nav>
        {children}
      </body>
    </html>
  );
}

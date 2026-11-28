"use client";

import Link from "next/link";

import { DemoBanner } from "@/components/demo-banner";
import "./globals.css";

export default function RootLayout({
  children,
}: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full flex flex-col font-sans">
        <DemoBanner />
        <nav className="border-b border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-950">
          <div className="mx-auto flex w-full max-w-3xl items-center justify-between px-6 py-3 text-sm">
            <Link href="/" className="font-semibold tracking-tight">
              AuthGuard
            </Link>
            <div className="flex items-center gap-4">
              <Link href="/demo" className="hover:underline">
                Demo
              </Link>
              <Link href="/pricing" className="hover:underline">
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

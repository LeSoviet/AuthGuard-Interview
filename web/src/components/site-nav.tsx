"use client";

import { ShieldCheck } from "lucide-react";
import { usePathname } from "next/navigation";

import { SiteHeader } from "@/components/arc/blocks/site-header/site-header";
import type { SiteHeaderItem } from "@/components/arc/blocks/site-header/site-header";

const ITEMS: SiteHeaderItem[] = [
  { value: "home", label: "Overview", href: "/" },
  { value: "demo", label: "Demo", href: "/demo" },
  { value: "pricing", label: "Pricing", href: "/pricing" },
];

export function SiteNav() {
  const pathname = usePathname();
  const current = pathname.startsWith("/demo")
    ? "demo"
    : pathname.startsWith("/pricing") || pathname.startsWith("/billing")
      ? "pricing"
      : "home";

  return (
    <SiteHeader
      variant="simple"
      label="Main"
      brand={{
        name: "AuthGuard",
        href: "/",
        mark: <ShieldCheck size={20} strokeWidth={1.75} aria-hidden="true" />,
      }}
      items={ITEMS}
      current={current}
      secondaryAction={null}
      primaryAction={{ label: "Try the demo", href: "/demo" }}
    />
  );
}

"use client";

import { usePathname } from "next/navigation";
import { Header } from "@/components/layout/Header";

/**
 * Renders the global marketing header everywhere except the dashboard routes,
 * which provide their own fixed-height header. Without this gate the global
 * fixed header sits on top of the dashboard header (z-50) and intercepts clicks
 * on its links (e.g. the Integrations button).
 */
export function SiteHeader() {
  const pathname = usePathname();
  if (pathname?.startsWith("/dashboard")) {
    return null;
  }
  return <Header />;
}

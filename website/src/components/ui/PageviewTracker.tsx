"use client";

import { useEffect, useRef } from "react";
import { usePathname } from "next/navigation";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

/**
 * Cookie-free page view beacon. Sends one POST per client-side route change.
 * Skips /dashboard and /chat to avoid counting logged-in app usage as site traffic.
 */
export function PageviewTracker() {
  const pathname = usePathname();
  const last = useRef<string | null>(null);

  useEffect(() => {
    if (!pathname || last.current === pathname) return;
    if (pathname.startsWith("/dashboard") || pathname.startsWith("/chat")) return;
    last.current = pathname;
    try {
      fetch(`${API_URL}/api/v1/analytics/pageview`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path: pathname, referrer: document.referrer || null }),
        keepalive: true,
      }).catch(() => {});
    } catch {
      /* analytics must never break the page */
    }
  }, [pathname]);

  return null;
}

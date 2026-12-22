"use client";

import dynamic from "next/dynamic";

// Client-only, code-split: the chat and feedback bundles load after first paint.
const ChatWidget = dynamic(
  () => import("@/components/ui/ChatWidget").then((m) => m.ChatWidget),
  { ssr: false, loading: () => null }
);

const FeedbackWidget = dynamic(
  () => import("@/components/ui/FeedbackWidget").then((m) => m.FeedbackWidget),
  { ssr: false, loading: () => null }
);

export function LazyWidgets() {
  return (
    <>
      <ChatWidget />
      <FeedbackWidget />
    </>
  );
}

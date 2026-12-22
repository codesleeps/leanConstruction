"use client";

import { useState } from "react";
import { MessageSquarePlus, ThumbsUp, ThumbsDown, X, Check } from "lucide-react";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function FeedbackWidget() {
  const [open, setOpen] = useState(false);
  const [rating, setRating] = useState<number | null>(null);
  const [comment, setComment] = useState("");
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error">("idle");

  const submit = async () => {
    if (rating === null && !comment.trim()) return;
    setState("sending");
    try {
      const token = typeof window !== "undefined" ? localStorage.getItem("access_token") || localStorage.getItem("token") : null;
      const res = await fetch(`${API_URL}/api/v1/feedback`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          rating: rating,
          comment: comment.trim() || null,
          page: typeof window !== "undefined" ? window.location.pathname : null,
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setState("sent");
      setTimeout(() => {
        setOpen(false);
        setState("idle");
        setRating(null);
        setComment("");
      }, 1600);
    } catch {
      setState("error");
    }
  };

  return (
    <div className="fixed left-4 bottom-4 z-40 print:hidden">
      {open ? (
        <div className="w-80 rounded-2xl bg-white shadow-2xl border border-gray-200 p-4">
          <div className="flex items-start justify-between mb-2">
            <p className="text-sm font-semibold text-gray-900">How are we doing?</p>
            <button aria-label="Close feedback" onClick={() => setOpen(false)} className="text-gray-400 hover:text-gray-600">
              <X className="h-4 w-4" />
            </button>
          </div>
          {state === "sent" ? (
            <p className="flex items-center gap-2 text-sm text-emerald-600 py-3">
              <Check className="h-4 w-4" /> Thanks — feedback received.
            </p>
          ) : (
            <>
              <div className="flex gap-2 mb-3">
                <button
                  type="button"
                  aria-label="Thumbs up"
                  onClick={() => setRating(1)}
                  className={`flex-1 flex items-center justify-center gap-2 rounded-lg border py-2 text-sm transition ${
                    rating === 1 ? "border-emerald-500 bg-emerald-50 text-emerald-700" : "border-gray-200 text-gray-600 hover:bg-gray-50"
                  }`}
                >
                  <ThumbsUp className="h-4 w-4" /> Helpful
                </button>
                <button
                  type="button"
                  aria-label="Thumbs down"
                  onClick={() => setRating(-1)}
                  className={`flex-1 flex items-center justify-center gap-2 rounded-lg border py-2 text-sm transition ${
                    rating === -1 ? "border-red-400 bg-red-50 text-red-700" : "border-gray-200 text-gray-600 hover:bg-gray-50"
                  }`}
                >
                  <ThumbsDown className="h-4 w-4" /> Not really
                </button>
              </div>
              <textarea
                value={comment}
                onChange={(e) => setComment(e.target.value)}
                rows={3}
                maxLength={2000}
                placeholder="Anything we should fix or add? (optional)"
                className="w-full rounded-lg border border-gray-200 p-2 text-sm text-gray-800 focus:outline-none focus:ring-2 focus:ring-emerald-500"
              />
              <button
                type="button"
                onClick={submit}
                disabled={state === "sending" || (rating === null && !comment.trim())}
                className="mt-2 w-full rounded-lg bg-emerald-600 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-40"
              >
                {state === "sending" ? "Sending…" : "Send feedback"}
              </button>
              {state === "error" && <p className="mt-2 text-xs text-red-600">Could not send — please try again.</p>}
            </>
          )}
        </div>
      ) : (
        <button
          type="button"
          aria-label="Give feedback"
          onClick={() => setOpen(true)}
          className="flex items-center gap-2 rounded-full bg-white/90 backdrop-blur px-3 py-2 text-xs font-medium text-gray-700 shadow-lg border border-gray-200 hover:bg-white"
        >
          <MessageSquarePlus className="h-4 w-4 text-emerald-600" />
          Feedback
        </button>
      )}
    </div>
  );
}

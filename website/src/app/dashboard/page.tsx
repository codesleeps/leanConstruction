"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  Activity,
  AlertTriangle,
  Building2,
  Calendar,
  CheckCircle2,
  Clock,
  LogOut,
  PoundSterling,
  RefreshCw,
  TrendingDown,
  XCircle,
} from "lucide-react";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type User = {
  id?: number;
  email?: string;
  full_name?: string;
  company?: string;
  role?: string;
};

type OverrunData = {
  project: string;
  original_budget: number;
  current_cost_low: number;
  current_cost_high: number;
  spent_to_date: number;
  overrun_low_pct: number;
  overrun_high_pct: number;
  budget_growth_from_original: number;
  waste_breakdown: {
    type: string;
    total_cost: number;
    count: number;
    items: { description: string; cost: number }[];
  }[];
};

type TimelineEvent = { date: string; event: string; status: string };
type Task = {
  name: string;
  description: string;
  status: string;
  priority: string;
  estimated_hours: number;
  actual_hours: number;
};
type WasteLog = {
  waste_type: string;
  description: string;
  impact_cost: number;
  impact_time: number;
  detected_at: string;
};

const gbp = (n: number) => {
  if (n >= 1e9) return `£${(n / 1e9).toFixed(1)}bn`;
  if (n >= 1e6) return `£${(n / 1e6).toFixed(0)}m`;
  return `£${n.toLocaleString()}`;
};

const fmtDate = (iso: string) => {
  try {
    return new Date(iso).toLocaleString("en-GB", {
      day: "2-digit",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
};

const statusStyle = (s: string) => {
  const t = s.toLowerCase();
  if (t.includes("complete") || t.includes("done"))
    return "bg-green-100 text-green-800";
  if (t.includes("progress") || t.includes("active"))
    return "bg-blue-100 text-blue-800";
  if (t.includes("block") || t.includes("delay"))
    return "bg-red-100 text-red-800";
  return "bg-gray-100 text-gray-700";
};

export default function Dashboard() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [overrun, setOverrun] = useState<OverrunData | null>(null);
  const [timeline, setTimeline] = useState<TimelineEvent[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [wasteLogs, setWasteLogs] = useState<WasteLog[]>([]);
  const [modules, setModules] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    const token =
      localStorage.getItem("access_token") || localStorage.getItem("token");
    if (!token) {
      router.replace("/login");
      return;
    }
    setLoading(true);
    setError("");

    const authHeaders = { Authorization: `Bearer ${token}` };
    try {
      const meRes = await fetch(`${API_URL}/api/auth/users/me`, {
        headers: authHeaders,
      });
      if (meRes.status === 401) {
        localStorage.removeItem("access_token");
        localStorage.removeItem("token");
        router.replace("/login");
        return;
      }
      if (meRes.ok) setUser(await meRes.json());

      const [ov, tl, tk, wl, hl] = await Promise.all([
        fetch(`${API_URL}/api/v1/ml/live/hs2/overrun`).then((r) => r.json()),
        fetch(`${API_URL}/api/v1/ml/live/hs2/timeline`).then((r) => r.json()),
        fetch(`${API_URL}/api/v1/ml/live/hs2/tasks`).then((r) => r.json()),
        fetch(`${API_URL}/api/v1/ml/live/hs2/waste-logs`).then((r) => r.json()),
        fetch(`${API_URL}/api/v1/ml/health`).then((r) => r.json()),
      ]);

      setOverrun(ov?.data ?? null);
      setTimeline(tl?.timeline ?? []);
      setTasks(tk?.tasks ?? []);
      setWasteLogs(wl?.waste_logs ?? []);
      setModules(hl?.modules ?? {});
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Unable to load project data."
      );
    } finally {
      setLoading(false);
    }
  }, [router]);

  useEffect(() => {
    load();
  }, [load]);

  const logout = () => {
    localStorage.removeItem("access_token");
    localStorage.removeItem("token");
    localStorage.removeItem("user_data");
    router.push("/");
  };

  // Refresh session automatically: access tokens expire after 30 minutes.
  useEffect(() => {
    const id = setInterval(() => {
      const token =
        localStorage.getItem("access_token") || localStorage.getItem("token");
      if (!token) router.replace("/login");
    }, 60_000);
    return () => clearInterval(id);
  }, [router]);

  const healthCount = Object.values(modules).filter(
    (v) => v === "available"
  ).length;
  const moduleCount = Object.keys(modules).length;

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-200">
        <div className="container-custom flex items-center justify-between py-4">
          <Link href="/" className="flex items-center gap-2">
            <div className="w-9 h-9 rounded-lg gradient-bg flex items-center justify-center">
              <span className="text-white font-bold">L</span>
            </div>
            <span className="font-heading font-bold text-lg text-gray-900">
              Lean AI Construction
            </span>
          </Link>
          <div className="flex flex-wrap items-center gap-3">
            <div className="hidden sm:block text-right">
              <p className="text-sm font-semibold text-gray-900">
                {user?.full_name || "Signed in"}
              </p>
              <p className="text-xs text-gray-500">
                {user?.company || user?.email || ""}
              </p>
            </div>
            <Link
              href="/dashboard/integrations"
              className="inline-flex items-center gap-2 text-sm font-semibold text-primary-600 hover:text-primary-700 border border-primary-200 rounded-lg px-3 py-2"
            >
              Integrations
            </Link>
            <Link
              href="/dashboard/import"
              className="inline-flex items-center gap-2 text-sm font-semibold text-primary-600 hover:text-primary-700 border border-primary-200 rounded-lg px-3 py-2"
            >
              Import
            </Link>
            <Link
              href="/dashboard/fuel"
              className="inline-flex items-center gap-2 text-sm font-semibold text-primary-600 hover:text-primary-700 border border-primary-200 rounded-lg px-3 py-2"
            >
              Fuel
            </Link>
            <Link
              href="/dashboard/last-planner"
              className="inline-flex items-center gap-2 text-sm font-semibold text-primary-600 hover:text-primary-700 border border-primary-200 rounded-lg px-3 py-2"
            >
              Last Planner
            </Link>
            <Link
              href="/dashboard/report"
              className="inline-flex items-center gap-2 text-sm font-semibold text-primary-600 hover:text-primary-700 border border-primary-200 rounded-lg px-3 py-2"
            >
              Report
            </Link>
            <button
              onClick={logout}
              className="inline-flex items-center gap-2 text-sm font-semibold text-gray-700 hover:text-gray-900 border border-gray-300 rounded-lg px-3 py-2"
            >
              <LogOut className="h-4 w-4" /> Sign out
            </button>
          </div>
        </div>
      </header>

      <main className="container-custom py-8 space-y-8">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-2xl sm:text-3xl font-heading font-bold text-gray-900">
              Project Command Centre
            </h1>
            <p className="text-gray-600 mt-1">
              {overrun?.project || "HS2 London–Birmingham Phase 1"}
            </p>
          </div>
          <button
            onClick={load}
            disabled={loading}
            className="inline-flex items-center gap-2 text-sm font-semibold text-primary-600 hover:text-primary-700 disabled:opacity-50"
          >
            <RefreshCw
              className={`h-4 w-4 ${loading ? "animate-spin" : ""}`}
            />
            Refresh
          </button>
        </div>

        {error && (
          <div className="bg-red-50 border border-red-200 rounded-xl p-4 flex items-start gap-3">
            <AlertTriangle className="h-5 w-5 text-red-600 mt-0.5" />
            <p className="text-red-700 text-sm">{error}</p>
          </div>
        )}

        {/* KPI cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-white rounded-xl border border-gray-200 p-5">
            <div className="flex items-center justify-between">
              <p className="text-sm font-medium text-gray-500">
                Original budget
              </p>
              <PoundSterling className="h-5 w-5 text-gray-400" />
            </div>
            <p className="mt-2 text-2xl font-bold text-gray-900">
              {overrun ? gbp(overrun.original_budget) : "—"}
            </p>
            <p className="mt-1 text-xs text-gray-500">2012 estimate</p>
          </div>

          <div className="bg-white rounded-xl border border-gray-200 p-5">
            <div className="flex items-center justify-between">
              <p className="text-sm font-medium text-gray-500">
                Current cost range
              </p>
              <TrendingDown className="h-5 w-5 text-gray-400" />
            </div>
            <p className="mt-2 text-2xl font-bold text-gray-900">
              {overrun
                ? `${gbp(overrun.current_cost_low)}–${gbp(
                    overrun.current_cost_high
                  )}`
                : "—"}
            </p>
            <p className="mt-1 text-xs text-gray-500">
              {overrun
                ? `${overrun.overrun_low_pct}%–${overrun.overrun_high_pct}% over`
                : ""}
            </p>
          </div>

          <div className="bg-white rounded-xl border border-gray-200 p-5">
            <div className="flex items-center justify-between">
              <p className="text-sm font-medium text-gray-500">
                Spent to date
              </p>
              <Activity className="h-5 w-5 text-gray-400" />
            </div>
            <p className="mt-2 text-2xl font-bold text-gray-900">
              {overrun ? gbp(overrun.spent_to_date) : "—"}
            </p>
            <p className="mt-1 text-xs text-gray-500">
              of {overrun ? gbp(overrun.current_cost_low) : "—"} lower estimate
            </p>
          </div>

          <div className="bg-white rounded-xl border border-gray-200 p-5">
            <div className="flex items-center justify-between">
              <p className="text-sm font-medium text-gray-500">
                Platform health
              </p>
              <CheckCircle2 className="h-5 w-5 text-green-500" />
            </div>
            <p className="mt-2 text-2xl font-bold text-gray-900">
              {moduleCount ? `${healthCount}/${moduleCount}` : "—"}
            </p>
            <p className="mt-1 text-xs text-gray-500">AI modules available</p>
          </div>
        </div>

        {/* Waste breakdown */}
        <div className="bg-white rounded-xl border border-gray-200">
          <div className="px-5 py-4 border-b border-gray-100">
            <h2 className="font-heading font-bold text-lg text-gray-900">
              Waste &amp; loss breakdown
            </h2>
            <p className="text-sm text-gray-500">
              Modelled estimate — the cost gap allocated across the eight lean
              waste categories. Not an NAO-audited figure.
            </p>
          </div>
          <div className="p-5 space-y-5">
            {(overrun?.waste_breakdown || []).map((w) => (
              <div key={w.type}>
                <div className="flex items-center justify-between mb-1">
                  <p className="text-sm font-semibold capitalize text-gray-900">
                    {w.type}
                  </p>
                  <p className="text-sm font-semibold text-gray-700">
                    {gbp(w.total_cost)}
                  </p>
                </div>
                <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-primary-600 rounded-full"
                    style={{
                      width: `${Math.min(
                        100,
                        (w.total_cost /
                          Math.max(
                            1,
                            overrun?.waste_breakdown?.[0]?.total_cost || 1
                          )) *
                          100
                      )}%`,
                    }}
                  />
                </div>
                <ul className="mt-2 space-y-1">
                  {w.items.map((it, i) => (
                    <li
                      key={i}
                      className="text-xs text-gray-600 flex justify-between gap-4"
                    >
                      <span>{it.description}</span>
                      <span className="whitespace-nowrap text-gray-500">
                        {gbp(it.cost)}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
            {!overrun && (
              <p className="text-sm text-gray-500">No waste data available.</p>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Tasks */}
          <div className="bg-white rounded-xl border border-gray-200">
            <div className="px-5 py-4 border-b border-gray-100">
              <h2 className="font-heading font-bold text-lg text-gray-900">
                Active work packages
              </h2>
            </div>
            <div className="divide-y divide-gray-100">
              {tasks.map((t) => (
                <div key={t.name} className="px-5 py-4">
                  <div className="flex items-start justify-between gap-3">
                    <p className="text-sm font-semibold text-gray-900">
                      {t.name}
                    </p>
                    <span
                      className={`text-xs font-semibold px-2 py-1 rounded-full capitalize whitespace-nowrap ${statusStyle(
                        t.status
                      )}`}
                    >
                      {t.status.replace("_", " ")}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-gray-600">{t.description}</p>
                  <div className="mt-2 text-xs text-gray-500 flex gap-4">
                    <span>
                      Est. {t.estimated_hours.toLocaleString()}h
                    </span>
                    <span>Actual {t.actual_hours.toLocaleString()}h</span>
                  </div>
                </div>
              ))}
              {!tasks.length && (
                <p className="px-5 py-6 text-sm text-gray-500">
                  No work packages.
                </p>
              )}
            </div>
          </div>

          {/* Timeline */}
          <div className="bg-white rounded-xl border border-gray-200">
            <div className="px-5 py-4 border-b border-gray-100">
              <h2 className="font-heading font-bold text-lg text-gray-900">
                Programme timeline
              </h2>
            </div>
            <ul className="p-5 space-y-4">
              {timeline.map((e, i) => (
                <li key={i} className="flex gap-3">
                  {e.status?.toLowerCase().includes("complete") ? (
                    <CheckCircle2 className="h-4 w-4 text-green-600 mt-0.5 shrink-0" />
                  ) : e.status?.toLowerCase().includes("delay") ||
                    e.status?.toLowerCase().includes("block") ? (
                    <XCircle className="h-4 w-4 text-red-600 mt-0.5 shrink-0" />
                  ) : (
                    <Clock className="h-4 w-4 text-gray-400 mt-0.5 shrink-0" />
                  )}
                  <div>
                    <p className="text-xs font-semibold text-gray-500">
                      {e.date}
                    </p>
                    <p className="text-sm text-gray-800">{e.event}</p>
                  </div>
                </li>
              ))}
              {!timeline.length && (
                <p className="text-sm text-gray-500">No timeline events.</p>
              )}
            </ul>
          </div>
        </div>

        {/* Live waste feed */}
        <div className="bg-white rounded-xl border border-gray-200">
          <div className="px-5 py-4 border-b border-gray-100 flex items-center gap-2">
            <Calendar className="h-5 w-5 text-gray-400" />
            <h2 className="font-heading font-bold text-lg text-gray-900">
              Waste detection log
            </h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs uppercase tracking-wide text-gray-500 bg-gray-50">
                  <th className="px-5 py-3">Detected</th>
                  <th className="px-5 py-3">Type</th>
                  <th className="px-5 py-3">Finding</th>
                  <th className="px-5 py-3 text-right">Cost impact</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {wasteLogs.map((w, i) => (
                  <tr key={i}>
                    <td className="px-5 py-3 whitespace-nowrap text-gray-600">
                      {fmtDate(w.detected_at)}
                    </td>
                    <td className="px-5 py-3 capitalize font-medium text-gray-900">
                      {w.waste_type}
                    </td>
                    <td className="px-5 py-3 text-gray-700">
                      {w.description}
                    </td>
                    <td className="px-5 py-3 text-right whitespace-nowrap font-semibold text-gray-900">
                      {gbp(w.impact_cost)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!wasteLogs.length && (
              <p className="px-5 py-6 text-sm text-gray-500">
                No waste events detected.
              </p>
            )}
          </div>
        </div>

        <p className="text-xs text-gray-500 flex items-center gap-2">
          <Building2 className="h-3.5 w-3.5" />
          Built for HS2 Phase 1 (London–Birmingham). Cost and spend figures
          from published HS2 Ltd and NAO reporting; the waste split is a
          modelled editorial allocation, not an audited figure.
        </p>
      </main>
    </div>
  );
}

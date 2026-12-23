"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  Download,
  FileSpreadsheet,
  FileText,
  Loader2,
  PlusCircle,
  RefreshCw,
} from "lucide-react";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type ProjectRow = {
  id: number;
  name: string;
  status: string;
  task_count: number;
};

type ReasonCount = { reason: string; count: number };

type WeeklyReport = {
  generated_at: string;
  project: { id: number; name: string; status: string | null };
  period: { from_date: string; to_date: string };
  programme: {
    total_tasks: number;
    completed: number;
    in_progress: number;
    pending: number;
    pct_complete: number | null;
    planned_in_period: number;
    completed_in_period: number;
    ppc: number | null;
    open_in_period: {
      id: number;
      name: string;
      status: string;
      end_date: string | null;
      blocker_reason: string | null;
    }[];
    reasons: ReasonCount[];
  };
  waste: {
    entries: number;
    total_cost: number;
    total_time_hours: number;
    by_type: { waste_type: string; count: number; cost: number; time_hours: number }[];
  };
  fuel: {
    totals: {
      delivered_litres: number;
      accounted_litres: number;
      unaccounted_litres: number;
      unaccounted_pct: number | null;
      flagged_bowsers: number;
      bowsers: number;
      co2e_kg: number;
      co2e_tonnes: number;
      estimated_cost_gbp: number | null;
    };
    price_per_litre: number | null;
    co2e_factor_kg_per_litre: number;
  } | null;
  notes: string[];
};

const WASTE_TYPES: { value: string; label: string }[] = [
  { value: "defects", label: "Defects" },
  { value: "waiting", label: "Waiting" },
  { value: "transportation", label: "Transportation" },
  { value: "inventory", label: "Inventory" },
  { value: "motion", label: "Motion" },
  { value: "overprocessing", label: "Over-processing" },
  { value: "overproduction", label: "Overproduction" },
  { value: "unused_talent", label: "Unused talent" },
];

const authHeaders = (): Record<string, string> => {
  const token =
    localStorage.getItem("access_token") || localStorage.getItem("token");
  return token ? { Authorization: `Bearer ${token}` } : {};
};

const isoDaysAgo = (days: number) => {
  const d = new Date();
  d.setDate(d.getDate() - days);
  return d.toISOString().slice(0, 10);
};

const nf = (value: number, digits = 0) =>
  value.toLocaleString("en-GB", { maximumFractionDigits: digits });

export default function WeeklyReportPage() {
  const router = useRouter();
  const [projects, setProjects] = useState<ProjectRow[]>([]);
  const [projectId, setProjectId] = useState<number | "">("");
  const [fromDate, setFromDate] = useState(isoDaysAgo(6));
  const [toDate, setToDate] = useState(isoDaysAgo(0));
  const [price, setPrice] = useState("1.40");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<"json" | "pdf" | "xlsx" | "">("");
  const [error, setError] = useState("");
  const [report, setReport] = useState<WeeklyReport | null>(null);

  // Waste quick-add
  const [wType, setWType] = useState("waiting");
  const [wDesc, setWDesc] = useState("");
  const [wCost, setWCost] = useState("");
  const [wTime, setWTime] = useState("");
  const [wBusy, setWBusy] = useState(false);
  const [wMsg, setWMsg] = useState("");
  const [wErr, setWErr] = useState("");

  const loadProjects = useCallback(async () => {
    const token =
      localStorage.getItem("access_token") || localStorage.getItem("token");
    if (!token) {
      router.replace("/login");
      return;
    }
    setLoading(true);
    try {
      const res = await fetch(`${API_URL}/api/v1/projects`, {
        headers: authHeaders(),
      });
      if (res.status === 401) {
        router.replace("/login");
        return;
      }
      if (!res.ok) throw new Error("Could not load your projects");
      const data = await res.json();
      const list: ProjectRow[] = data.projects || [];
      setProjects(list);
      if (list.length && projectId === "") setProjectId(list[0].id);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load projects");
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [router]);

  const query = useCallback(() => {
    const params = new URLSearchParams({ project_id: String(projectId) });
    if (fromDate) params.set("from_date", fromDate);
    if (toDate) params.set("to_date", toDate);
    if (price !== "") params.set("price_per_litre", price);
    return params.toString();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId, fromDate, toDate, price]);

  const loadReport = useCallback(async () => {
    if (projectId === "") return;
    setBusy("json");
    setError("");
    try {
      const res = await fetch(
        `${API_URL}/api/v1/reports/weekly?${query()}`,
        { headers: authHeaders() },
      );
      if (res.status === 401) {
        router.replace("/login");
        return;
      }
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail || "Could not build the report");
      }
      setReport(await res.json());
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load report");
    } finally {
      setBusy("");
    }
  }, [projectId, query, router]);

  useEffect(() => {
    loadProjects();
  }, [loadProjects]);

  useEffect(() => {
    if (projectId !== "") loadReport();
  }, [projectId, loadReport]);

  const downloadFile = async (ext: "pdf" | "xlsx") => {
    if (projectId === "") return;
    setBusy(ext);
    setError("");
    try {
      const res = await fetch(
        `${API_URL}/api/v1/reports/weekly.${ext}?${query()}`,
        { headers: authHeaders() },
      );
      if (res.status === 401) {
        router.replace("/login");
        return;
      }
      if (!res.ok) throw new Error(`Could not build the ${ext.toUpperCase()}`);
      const blob = await res.blob();
      const href = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = href;
      a.download = `weekly-report-${report?.period.from_date || fromDate}_to_${
        report?.period.to_date || toDate
      }.${ext}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(href);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Download failed");
    } finally {
      setBusy("");
    }
  };

  const logWaste = async () => {
    if (projectId === "") {
      setWErr("Choose a project first.");
      return;
    }
    setWBusy(true);
    setWErr("");
    setWMsg("");
    try {
      const res = await fetch(
        `${API_URL}/api/v1/projects/${projectId}/waste-logs`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json", ...authHeaders() },
          body: JSON.stringify({
            waste_type: wType,
            description: wDesc,
            impact_cost: Number(wCost || 0),
            impact_time: Number(wTime || 0),
          }),
        },
      );
      if (res.status === 401) {
        router.replace("/login");
        return;
      }
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const detail = Array.isArray(data.detail)
          ? data.detail.map((d: { msg: string }) => d.msg).join(", ")
          : data.detail;
        throw new Error(detail || "Could not log the waste event");
      }
      setWMsg(`Logged: ${wType.replace("_", " ")} — £${data.impact_cost}.`);
      setWDesc("");
      setWCost("");
      setWTime("");
      await loadReport();
    } catch (e: unknown) {
      setWErr(e instanceof Error ? e.message : "Could not log waste");
    } finally {
      setWBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-200">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-4 flex items-center gap-3">
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-2 text-sm font-semibold text-gray-700 hover:text-primary-700"
          >
            <ArrowLeft className="h-4 w-4" />
            Dashboard
          </Link>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 sm:px-6 py-8 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
            <FileText className="h-6 w-6 text-primary-700" />
            Weekly report pack
          </h1>
          <p className="text-sm text-gray-600 mt-1">
            One page for the client or your own review: programme completion,
            PPC, waste log and fuel reconciliation, built from the rows you
            have entered.
          </p>
        </div>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        <section className="bg-white rounded-xl border border-gray-200 p-5 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5 items-end">
            <div className="lg:col-span-2">
              <label
                htmlFor="rep-project"
                className="block text-sm font-semibold text-gray-900 mb-1"
              >
                Project
              </label>
              <select
                id="rep-project"
                value={projectId}
                onChange={(e) =>
                  setProjectId(e.target.value ? Number(e.target.value) : "")
                }
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-900"
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label
                htmlFor="rep-from"
                className="block text-sm font-semibold text-gray-900 mb-1"
              >
                From
              </label>
              <input
                id="rep-from"
                type="date"
                value={fromDate}
                onChange={(e) => setFromDate(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-900"
              />
            </div>
            <div>
              <label
                htmlFor="rep-to"
                className="block text-sm font-semibold text-gray-900 mb-1"
              >
                To
              </label>
              <input
                id="rep-to"
                type="date"
                value={toDate}
                onChange={(e) => setToDate(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-900"
              />
            </div>
            <div>
              <label
                htmlFor="rep-price"
                className="block text-sm font-semibold text-gray-900 mb-1"
              >
                Diesel £/L
              </label>
              <input
                id="rep-price"
                type="number"
                min={0}
                step={0.01}
                value={price}
                onChange={(e) => setPrice(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-900"
              />
            </div>
          </div>

          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={loadReport}
              disabled={busy !== "" || projectId === ""}
              className="inline-flex items-center gap-2 rounded-lg bg-primary-600 px-4 py-2 text-sm font-semibold text-white hover:bg-primary-700 disabled:opacity-50"
            >
              {busy === "json" ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <RefreshCw className="h-4 w-4" />
              )}
              Build report
            </button>
            <button
              type="button"
              onClick={() => downloadFile("pdf")}
              disabled={busy !== "" || projectId === ""}
              className="inline-flex items-center gap-2 rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-semibold text-gray-900 hover:bg-gray-50 disabled:opacity-50"
            >
              {busy === "pdf" ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Download className="h-4 w-4" />
              )}
              Download PDF
            </button>
            <button
              type="button"
              onClick={() => downloadFile("xlsx")}
              disabled={busy !== "" || projectId === ""}
              className="inline-flex items-center gap-2 rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-semibold text-gray-900 hover:bg-gray-50 disabled:opacity-50"
            >
              {busy === "xlsx" ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <FileSpreadsheet className="h-4 w-4" />
              )}
              Download Excel
            </button>
          </div>
        </section>

        {loading && !report && (
          <div className="flex items-center gap-2 text-sm text-gray-600">
            <Loader2 className="h-4 w-4 animate-spin" />
            Loading…
          </div>
        )}

        {report && (
          <>
            <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="bg-white rounded-xl border border-gray-200 p-5">
                <p className="text-sm text-gray-500">Programme complete</p>
                <p className="text-3xl font-bold text-gray-900">
                  {report.programme.pct_complete === null
                    ? "—"
                    : `${Math.round(report.programme.pct_complete)}%`}
                </p>
                <p className="text-xs text-gray-500">
                  {report.programme.completed} of {report.programme.total_tasks}{" "}
                  tasks
                </p>
              </div>
              <div className="bg-white rounded-xl border border-gray-200 p-5">
                <p className="text-sm text-gray-500">PPC in period</p>
                <p className="text-3xl font-bold text-gray-900">
                  {report.programme.ppc === null
                    ? "—"
                    : `${Math.round(report.programme.ppc)}%`}
                </p>
                <p className="text-xs text-gray-500">
                  {report.programme.completed_in_period} of{" "}
                  {report.programme.planned_in_period} due tasks closed
                </p>
              </div>
              <div className="bg-white rounded-xl border border-gray-200 p-5">
                <p className="text-sm text-gray-500">Waste logged</p>
                <p className="text-3xl font-bold text-gray-900">
                  £{nf(report.waste.total_cost)}
                </p>
                <p className="text-xs text-gray-500">
                  {report.waste.entries} entries ·{" "}
                  {nf(report.waste.total_time_hours, 1)} h
                </p>
              </div>
              <div className="bg-white rounded-xl border border-gray-200 p-5">
                <p className="text-sm text-gray-500">Fuel unexplained</p>
                <p className="text-3xl font-bold text-gray-900">
                  {report.fuel
                    ? `${nf(report.fuel.totals.unaccounted_litres, 0)} L`
                    : "—"}
                </p>
                <p className="text-xs text-gray-500">
                  {report.fuel
                    ? `${nf(report.fuel.totals.delivered_litres, 0)} L delivered · ${
                        report.fuel.totals.co2e_tonnes
                      } t CO2e`
                    : "No fuel data in this project"}
                </p>
              </div>
            </section>

            <section className="bg-white rounded-xl border border-gray-200 p-5 space-y-4">
              <h2 className="font-semibold text-gray-900">
                Open tasks due in period
              </h2>
              {report.programme.open_in_period.length === 0 ? (
                <p className="text-sm text-gray-600">
                  No open tasks had an end date inside this period.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead>
                      <tr className="text-left text-gray-500 border-b border-gray-200">
                        <th className="py-2 pr-4 font-semibold">Task</th>
                        <th className="py-2 pr-4 font-semibold">Due</th>
                        <th className="py-2 pr-4 font-semibold">Status</th>
                        <th className="py-2 font-semibold">Reason</th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.programme.open_in_period.map((t) => (
                        <tr key={t.id} className="border-b border-gray-100">
                          <td className="py-2 pr-4 text-gray-900">{t.name}</td>
                          <td className="py-2 pr-4 text-gray-600">
                            {t.end_date || "—"}
                          </td>
                          <td className="py-2 pr-4 text-gray-600">
                            {t.status}
                          </td>
                          <td className="py-2 text-gray-600">
                            {t.blocker_reason || "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {report.programme.reasons.length > 0 && (
                <p className="text-sm text-gray-600">
                  Reasons:{" "}
                  {report.programme.reasons
                    .map((r) => `${r.reason} (${r.count})`)
                    .join("; ")}
                </p>
              )}
            </section>

            <section className="bg-white rounded-xl border border-gray-200 p-5 space-y-4">
              <h2 className="font-semibold text-gray-900">
                Waste log (DOWNTIME)
              </h2>
              {report.waste.by_type.length === 0 ? (
                <p className="text-sm text-gray-600">
                  No waste recorded in this period.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead>
                      <tr className="text-left text-gray-500 border-b border-gray-200">
                        <th className="py-2 pr-4 font-semibold">Type</th>
                        <th className="py-2 pr-4 font-semibold text-right">
                          Entries
                        </th>
                        <th className="py-2 pr-4 font-semibold text-right">
                          Cost (£)
                        </th>
                        <th className="py-2 font-semibold text-right">
                          Time (h)
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.waste.by_type.map((row) => (
                        <tr key={row.waste_type} className="border-b border-gray-100">
                          <td className="py-2 pr-4 text-gray-900">
                            {row.waste_type.replace("_", " ")}
                          </td>
                          <td className="py-2 pr-4 text-right text-gray-700">
                            {row.count}
                          </td>
                          <td className="py-2 pr-4 text-right text-gray-700">
                            £{nf(row.cost)}
                          </td>
                          <td className="py-2 text-right text-gray-700">
                            {nf(row.time_hours, 1)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            {report.notes.length > 0 && (
              <section className="rounded-xl border border-gray-200 bg-white p-5 space-y-2">
                <h2 className="font-semibold text-gray-900">
                  How these figures are built
                </h2>
                <ul className="list-disc pl-5 space-y-1 text-sm text-gray-600">
                  {report.notes.map((note, i) => (
                    <li key={i}>{note}</li>
                  ))}
                </ul>
              </section>
            )}
          </>
        )}

        <section className="bg-white rounded-xl border border-gray-200 p-5 space-y-4">
          <div>
            <h2 className="font-semibold text-gray-900 flex items-center gap-2">
              <PlusCircle className="h-5 w-5 text-primary-700" />
              Log a waste event
            </h2>
            <p className="text-sm text-gray-600">
              Site team observations only: your own cost and time estimate.
            </p>
          </div>
          {wErr && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {wErr}
            </div>
          )}
          {wMsg && (
            <div className="rounded-lg border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-800">
              {wMsg}
            </div>
          )}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              logWaste();
            }}
            className="space-y-3"
          >
            <div className="grid gap-3 sm:grid-cols-4">
              <select
                aria-label="Waste type"
                value={wType}
                onChange={(e) => setWType(e.target.value)}
                className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
              >
                {WASTE_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>
                    {t.label}
                  </option>
                ))}
              </select>
              <input
                placeholder="What happened?"
                aria-label="Description"
                required
                value={wDesc}
                onChange={(e) => setWDesc(e.target.value)}
                className="rounded-lg border border-gray-300 px-3 py-2 text-sm sm:col-span-2"
              />
              <input
                type="number"
                inputMode="decimal"
                min="0"
                step="0.01"
                placeholder="Cost £"
                aria-label="Impact cost in pounds"
                value={wCost}
                onChange={(e) => setWCost(e.target.value)}
                className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
              />
              <input
                type="number"
                inputMode="decimal"
                min="0"
                step="0.1"
                placeholder="Lost hours (optional)"
                aria-label="Impact time in hours"
                value={wTime}
                onChange={(e) => setWTime(e.target.value)}
                className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              disabled={wBusy || !wDesc}
              className="inline-flex items-center gap-2 rounded-lg bg-primary-600 px-4 py-2 text-sm font-semibold text-white hover:bg-primary-700 disabled:opacity-50"
            >
              {wBusy ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <PlusCircle className="h-4 w-4" />
              )}
              Add waste entry
            </button>
          </form>
        </section>
      </main>
    </div>
  );
}

"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ClipboardCheck,
  Loader2,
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

type WeekRow = {
  week_start: string;
  week_end: string;
  planned: number;
  completed: number;
  ppc: number | null;
  reasons: ReasonCount[];
};

type TaskRow = {
  id: number;
  name: string;
  status: string;
  priority: string;
  blocker_reason: string | null;
  end_date: string | null;
  progress: number | null;
};

type PpcReport = {
  project_id: number;
  project_name: string;
  overall_ppc: number | null;
  weeks: WeekRow[];
  current_week: WeekRow & { tasks: TaskRow[] };
  reasons_options: string[];
  tasks_without_dates: number;
};

const authHeaders = (): Record<string, string> => {
  const token =
    localStorage.getItem("access_token") || localStorage.getItem("token");
  return token ? { Authorization: `Bearer ${token}` } : {};
};

// The API returns percentages already (0-100), e.g. 45.3.
const pct = (value: number | null) =>
  value === null || value === undefined ? "—" : `${Math.round(value)}%`;

const STATUS_LABEL: Record<string, string> = {
  pending: "Not started",
  in_progress: "In progress",
  completed: "Complete",
};

export default function LastPlannerPage() {
  const router = useRouter();
  const [projects, setProjects] = useState<ProjectRow[]>([]);
  const [projectId, setProjectId] = useState<number | "">("");
  const [weeks, setWeeks] = useState("8");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [report, setReport] = useState<PpcReport | null>(null);
  const [saving, setSaving] = useState<number | null>(null);
  const [saved, setSaved] = useState<number | null>(null);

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

  const loadPpc = useCallback(async (pid: number) => {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({
        project_id: String(pid),
        weeks,
      });
      const res = await fetch(
        `${API_URL}/api/v1/last-planner/ppc?${params.toString()}`,
        { headers: authHeaders() },
      );
      if (res.status === 401) {
        router.replace("/login");
        return;
      }
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail || "Could not load PPC");
      }
      setReport(await res.json());
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load PPC");
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    loadProjects();
  }, [loadProjects]);

  useEffect(() => {
    if (projectId !== "") loadPpc(projectId);
  }, [projectId, loadPpc]);

  const updateTask = async (task: TaskRow) => {
    setSaving(task.id);
    setError("");
    setSaved(null);
    try {
      const body: Record<string, string> = { status: task.status };
      if (task.status === "completed") {
        body.blocker_reason = "";
      } else {
        body.blocker_reason = task.blocker_reason || "";
      }
      const res = await fetch(`${API_URL}/api/v1/tasks/${task.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify(body),
      });
      if (res.status === 401) {
        router.replace("/login");
        return;
      }
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail || "Could not update task");
      }
      setSaved(task.id);
      if (projectId !== "") await loadPpc(projectId);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to update task");
    } finally {
      setSaving(null);
    }
  };

  const patchLocal = (id: number, patch: Partial<TaskRow>) => {
    setReport((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        current_week: {
          ...prev.current_week,
          tasks: prev.current_week.tasks.map((t) =>
            t.id === id ? { ...t, ...patch } : t,
          ),
        },
      };
    });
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
        <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
              <ClipboardCheck className="h-6 w-6 text-primary-700" />
              Last Planner — PPC
            </h1>
            <p className="text-sm text-gray-600 mt-1">
              Percentage Plan Complete: of the tasks planned to finish each
              Mon–Sun week, how many closed. Mark this week&apos;s tasks and
              record the reason when something slips.
            </p>
          </div>
          <div className="flex items-end gap-3">
            <div>
              <label
                htmlFor="ppc-project"
                className="block text-sm font-semibold text-gray-900 mb-1"
              >
                Project
              </label>
              <select
                id="ppc-project"
                value={projectId}
                onChange={(e) =>
                  setProjectId(e.target.value ? Number(e.target.value) : "")
                }
                className="rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-900"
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
                htmlFor="ppc-weeks"
                className="block text-sm font-semibold text-gray-900 mb-1"
              >
                Weeks
              </label>
              <select
                id="ppc-weeks"
                value={weeks}
                onChange={(e) => setWeeks(e.target.value)}
                className="rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-900"
              >
                <option value="4">Last 4</option>
                <option value="8">Last 8</option>
                <option value="12">Last 12</option>
                <option value="26">Last 26</option>
              </select>
            </div>
          </div>
        </div>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {loading && !report && (
          <div className="flex items-center gap-2 text-sm text-gray-600">
            <Loader2 className="h-4 w-4 animate-spin" />
            Loading…
          </div>
        )}

        {report && (
          <>
            {report.tasks_without_dates > 0 && (
              <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900 flex items-start gap-2">
                <AlertTriangle className="h-4 w-4 mt-0.5" />
                <span>
                  {report.tasks_without_dates} task
                  {report.tasks_without_dates === 1 ? "" : "s"} have no end
                  date, so they are not counted in PPC. Add finish dates on the
                  programme import.
                </span>
              </div>
            )}

            <section className="grid gap-3 sm:grid-cols-3">
              <div className="bg-white rounded-xl border border-gray-200 p-5">
                <p className="text-sm text-gray-500">Overall PPC</p>
                <p className="text-3xl font-bold text-gray-900">
                  {pct(report.overall_ppc)}
                </p>
                <p className="text-xs text-gray-500">
                  All weeks in the window
                </p>
              </div>
              <div className="bg-white rounded-xl border border-gray-200 p-5">
                <p className="text-sm text-gray-500">This week PPC</p>
                <p className="text-3xl font-bold text-gray-900">
                  {pct(report.current_week.ppc)}
                </p>
                <p className="text-xs text-gray-500">
                  {report.current_week.week_start} →{" "}
                  {report.current_week.week_end}
                </p>
              </div>
              <div className="bg-white rounded-xl border border-gray-200 p-5">
                <p className="text-sm text-gray-500">Planned / Complete</p>
                <p className="text-3xl font-bold text-gray-900">
                  {report.current_week.completed} /{" "}
                  {report.current_week.planned}
                </p>
                <p className="text-xs text-gray-500">Tasks due this week</p>
              </div>
            </section>

            <section className="bg-white rounded-xl border border-gray-200 p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold text-gray-900">
                  This week&apos;s tasks
                </h2>
                <button
                  type="button"
                  onClick={() => projectId !== "" && loadPpc(projectId)}
                  className="inline-flex items-center gap-2 text-sm font-semibold text-primary-700 hover:text-primary-800"
                >
                  <RefreshCw className="h-4 w-4" />
                  Refresh
                </button>
              </div>

              {report.current_week.tasks.length === 0 ? (
                <p className="text-sm text-gray-600">
                  No tasks are due to finish this week. Tasks appear here once
                  they have an end date inside the current Mon–Sun week.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead>
                      <tr className="text-left text-gray-500 border-b border-gray-200">
                        <th className="py-2 pr-4 font-semibold">Task</th>
                        <th className="py-2 pr-4 font-semibold">Due</th>
                        <th className="py-2 pr-4 font-semibold">Status</th>
                        <th className="py-2 pr-4 font-semibold">
                          Reason if not complete
                        </th>
                        <th className="py-2 font-semibold" />
                      </tr>
                    </thead>
                    <tbody>
                      {report.current_week.tasks.map((task) => (
                        <tr
                          key={task.id}
                          className="border-b border-gray-100 align-top"
                        >
                          <td className="py-3 pr-4 text-gray-900">
                            {task.name}
                            {task.status === "completed" && (
                              <CheckCircle2 className="inline h-3.5 w-3.5 text-green-600 ml-2" />
                            )}
                          </td>
                          <td className="py-3 pr-4 text-gray-600 whitespace-nowrap">
                            {task.end_date || "—"}
                          </td>
                          <td className="py-3 pr-4">
                            <select
                              aria-label={`Status for ${task.name}`}
                              value={task.status}
                              onChange={(e) =>
                                patchLocal(task.id, { status: e.target.value })
                              }
                              className="rounded-lg border border-gray-300 px-2 py-1.5 text-sm"
                            >
                              {Object.entries(STATUS_LABEL).map(
                                ([value, label]) => (
                                  <option key={value} value={value}>
                                    {label}
                                  </option>
                                ),
                              )}
                            </select>
                          </td>
                          <td className="py-3 pr-4">
                            <select
                              aria-label={`Blocker reason for ${task.name}`}
                              value={task.blocker_reason || ""}
                              disabled={task.status === "completed"}
                              onChange={(e) =>
                                patchLocal(task.id, {
                                  blocker_reason: e.target.value || null,
                                })
                              }
                              className="rounded-lg border border-gray-300 px-2 py-1.5 text-sm disabled:bg-gray-100 disabled:text-gray-400 max-w-[14rem]"
                            >
                              <option value="">—</option>
                              {report.reasons_options.map((reason) => (
                                <option key={reason} value={reason}>
                                  {reason}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td className="py-3 whitespace-nowrap">
                            <button
                              type="button"
                              onClick={() => updateTask(task)}
                              disabled={saving === task.id}
                              className="inline-flex items-center gap-1.5 rounded-lg bg-primary-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-primary-700 disabled:opacity-50"
                            >
                              {saving === task.id ? (
                                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                              ) : null}
                              Save
                            </button>
                            {saved === task.id && (
                              <span className="ml-2 text-xs text-green-700">
                                Saved
                              </span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="bg-white rounded-xl border border-gray-200 p-5 space-y-4">
              <h2 className="font-semibold text-gray-900">Weekly PPC</h2>
              {report.weeks.length === 0 ? (
                <p className="text-sm text-gray-600">
                  No weeks with dated tasks yet.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead>
                      <tr className="text-left text-gray-500 border-b border-gray-200">
                        <th className="py-2 pr-4 font-semibold">Week of</th>
                        <th className="py-2 pr-4 font-semibold text-right">
                          Planned
                        </th>
                        <th className="py-2 pr-4 font-semibold text-right">
                          Complete
                        </th>
                        <th className="py-2 pr-4 font-semibold text-right">
                          PPC
                        </th>
                        <th className="py-2 font-semibold">
                          Top reasons
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.weeks.map((w) => (
                        <tr
                          key={w.week_start}
                          className="border-b border-gray-100"
                        >
                          <td className="py-2 pr-4 text-gray-800 whitespace-nowrap">
                            {w.week_start}
                          </td>
                          <td className="py-2 pr-4 text-right text-gray-700">
                            {w.planned}
                          </td>
                          <td className="py-2 pr-4 text-right text-gray-700">
                            {w.completed}
                          </td>
                          <td className="py-2 pr-4 text-right font-semibold text-gray-900">
                            {pct(w.ppc)}
                          </td>
                          <td className="py-2 text-gray-600">
                            {w.reasons.length === 0
                              ? "—"
                              : w.reasons
                                  .slice(0, 3)
                                  .map((r) => `${r.reason} (${r.count})`)
                                  .join("; ")}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              <p className="text-xs text-gray-500">
                PPC counts a task as planned in the week its end date falls and
                complete when its status is &quot;completed&quot;. It uses
                your own programme rows only.
              </p>
            </section>
          </>
        )}
      </main>
    </div>
  );
}

"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  CheckCircle2,
  FileSpreadsheet,
  Loader2,
  Upload,
} from "lucide-react";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type ProjectRow = {
  id: number;
  name: string;
  status: string;
  task_count: number;
  start_date: string | null;
  end_date: string | null;
};

type SkippedRow = { row: number; reason: string };
type WarningRow = { row: number; field: string; reason: string };

type ImportResult = {
  project_id: number;
  project_name: string;
  mode: string;
  rows_read: number;
  tasks_created: number;
  tasks_deleted: number;
  skipped: SkippedRow[];
  warnings: WarningRow[];
};

const authHeaders = (): Record<string, string> => {
  const token =
    localStorage.getItem("access_token") || localStorage.getItem("token");
  return token ? { Authorization: `Bearer ${token}` } : {};
};

export default function ImportPage() {
  const router = useRouter();
  const [projects, setProjects] = useState<ProjectRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<ImportResult | null>(null);

  const [file, setFile] = useState<File | null>(null);
  const [projectName, setProjectName] = useState("");
  const [mode, setMode] = useState<"replace" | "append">("replace");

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
      setProjects(data.projects || []);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load projects");
    } finally {
      setLoading(false);
    }
  }, [router]);

  useEffect(() => {
    loadProjects();
  }, [loadProjects]);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!file) {
      setError("Choose a CSV or Excel file first.");
      return;
    }
    setSubmitting(true);
    setError("");
    setResult(null);
    try {
      const form = new FormData();
      form.append("file", file);
      if (projectName.trim()) form.append("project_name", projectName.trim());
      form.append("mode", mode);

      const res = await fetch(`${API_URL}/api/v1/import/programme`, {
        method: "POST",
        headers: authHeaders(),
        body: form,
      });
      if (res.status === 401) {
        router.replace("/login");
        return;
      }
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || "Import failed");
      }
      setResult(data as ImportResult);
      await loadProjects();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Import failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-200">
        <div className="container-custom flex items-center justify-between py-4">
          <Link href="/dashboard" className="flex items-center gap-2">
            <div className="w-9 h-9 rounded-lg gradient-bg flex items-center justify-center">
              <span className="text-white font-bold">L</span>
            </div>
            <span className="font-heading font-bold text-lg text-gray-900">
              Lean AI Construction
            </span>
          </Link>
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-2 text-sm font-semibold text-gray-700 hover:text-gray-900 border border-gray-300 rounded-lg px-3 py-2"
          >
            <ArrowLeft className="h-4 w-4" /> Dashboard
          </Link>
        </div>
      </header>

      <main className="container-custom py-8 space-y-6">
        <div>
          <h1 className="text-2xl sm:text-3xl font-heading font-bold text-gray-900">
            Import programme
          </h1>
          <p className="text-gray-600 mt-1">
            Import your own programme file (CSV or Excel). Tasks are created from
            the rows in your file — nothing is synced from a third-party vendor.
          </p>
          <p className="text-sm text-gray-600 mt-2">
            Need the column layout?{" "}
            <a
              href="/templates/programme.csv"
              download
              className="text-primary-700 underline"
            >
              Download the programme CSV template
            </a>
            .
          </p>
        </div>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        <form
          onSubmit={submit}
          className="bg-white rounded-xl border border-gray-200 p-5 space-y-4"
        >
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="programme-file"
                className="block text-sm font-semibold text-gray-900 mb-1"
              >
                Programme file (.csv, .xlsx, .xlsm)
              </label>
              <input
                id="programme-file"
                type="file"
                accept=".csv,.xlsx,.xlsm"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="block w-full text-sm text-gray-700 file:mr-3 file:rounded-lg file:border-0 file:bg-primary-50 file:px-3 file:py-2 file:text-sm file:font-semibold file:text-primary-700"
              />
              <p className="text-xs text-gray-500 mt-1">
                Max 5 MB, 5000 rows. Columns: name, start, end, progress, status,
                priority, hours, notes.
              </p>
            </div>
            <div>
              <label
                htmlFor="project-name"
                className="block text-sm font-semibold text-gray-900 mb-1"
              >
                Project name (optional)
              </label>
              <input
                id="project-name"
                type="text"
                value={projectName}
                onChange={(e) => setProjectName(e.target.value)}
                placeholder="Defaults to the file name"
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-900"
              />
            </div>
          </div>

          <fieldset className="flex flex-wrap items-center gap-4 text-sm text-gray-700">
            <legend className="text-sm font-semibold text-gray-900 mb-1">
              Import mode
            </legend>
            <label className="inline-flex items-center gap-2">
              <input
                type="radio"
                name="mode"
                value="replace"
                checked={mode === "replace"}
                onChange={() => setMode("replace")}
              />
              Replace existing tasks in this project
            </label>
            <label className="inline-flex items-center gap-2">
              <input
                type="radio"
                name="mode"
                value="append"
                checked={mode === "append"}
                onChange={() => setMode("append")}
              />
              Append to existing tasks
            </label>
          </fieldset>

          <button
            type="submit"
            disabled={submitting || !file}
            className="inline-flex items-center gap-2 text-sm font-semibold bg-primary-600 text-white rounded-lg px-4 py-2 hover:bg-primary-700 disabled:opacity-50"
          >
            {submitting ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Upload className="h-4 w-4" />
            )}
            Import programme
          </button>
        </form>

        {result && (
          <section className="bg-white rounded-xl border border-gray-200 p-5 space-y-4">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-5 w-5 text-green-600" />
              <h2 className="font-semibold text-gray-900">
                Imported into {result.project_name}
              </h2>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
              <div className="rounded-lg bg-gray-50 p-3">
                <p className="text-gray-500">Rows read</p>
                <p className="text-xl font-bold text-gray-900">
                  {result.rows_read}
                </p>
              </div>
              <div className="rounded-lg bg-gray-50 p-3">
                <p className="text-gray-500">Tasks created</p>
                <p className="text-xl font-bold text-gray-900">
                  {result.tasks_created}
                </p>
              </div>
              <div className="rounded-lg bg-gray-50 p-3">
                <p className="text-gray-500">Tasks deleted</p>
                <p className="text-xl font-bold text-gray-900">
                  {result.tasks_deleted}
                </p>
              </div>
              <div className="rounded-lg bg-gray-50 p-3">
                <p className="text-gray-500">Mode</p>
                <p className="text-xl font-bold text-gray-900">
                  {result.mode}
                </p>
              </div>
            </div>

            {result.skipped.length > 0 && (
              <div>
                <h3 className="font-semibold text-gray-900 mb-2">
                  Skipped rows ({result.skipped.length})
                </h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left border border-gray-200">
                    <thead className="bg-gray-50 text-gray-600">
                      <tr>
                        <th className="px-3 py-2">Row</th>
                        <th className="px-3 py-2">Reason</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.skipped.map((s, i) => (
                        <tr key={i} className="border-t border-gray-100">
                          <td className="px-3 py-2">{s.row}</td>
                          <td className="px-3 py-2">{s.reason}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {result.warnings.length > 0 && (
              <div>
                <h3 className="font-semibold text-gray-900 mb-2">
                  Warnings ({result.warnings.length})
                </h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left border border-gray-200">
                    <thead className="bg-gray-50 text-gray-600">
                      <tr>
                        <th className="px-3 py-2">Row</th>
                        <th className="px-3 py-2">Field</th>
                        <th className="px-3 py-2">Reason</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.warnings.map((w, i) => (
                        <tr key={i} className="border-t border-gray-100">
                          <td className="px-3 py-2">{w.row}</td>
                          <td className="px-3 py-2">{w.field}</td>
                          <td className="px-3 py-2">{w.reason}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </section>
        )}

        <section className="space-y-3">
          <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
            <FileSpreadsheet className="h-5 w-5 text-primary-600" /> Your
            projects
          </h2>
          {loading && projects.length === 0 ? (
            <div className="flex items-center gap-2 text-sm text-gray-500">
              <Loader2 className="h-4 w-4 animate-spin" /> Loading projects…
            </div>
          ) : projects.length === 0 ? (
            <p className="text-sm text-gray-500">
              No projects yet. Import a programme file above to create one.
            </p>
          ) : (
            <div className="overflow-x-auto bg-white rounded-xl border border-gray-200">
              <table className="w-full text-sm text-left">
                <thead className="bg-gray-50 text-gray-600">
                  <tr>
                    <th className="px-4 py-3">Project</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Tasks</th>
                    <th className="px-4 py-3">Start</th>
                    <th className="px-4 py-3">End</th>
                  </tr>
                </thead>
                <tbody>
                  {projects.map((p) => (
                    <tr key={p.id} className="border-t border-gray-100">
                      <td className="px-4 py-3 font-medium text-gray-900">
                        {p.name}
                      </td>
                      <td className="px-4 py-3 text-gray-700">{p.status}</td>
                      <td className="px-4 py-3 text-gray-700">
                        {p.task_count}
                      </td>
                      <td className="px-4 py-3 text-gray-700">
                        {p.start_date || "—"}
                      </td>
                      <td className="px-4 py-3 text-gray-700">
                        {p.end_date || "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}

"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Fuel,
  Loader2,
  RefreshCw,
  Upload,
} from "lucide-react";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type ProjectRow = {
  id: number;
  name: string;
  status: string;
  task_count: number;
};

type SkippedRow = { row: number; reason: string };

type UploadResult = {
  project_id: number;
  project_name: string;
  kind: string;
  mode: string;
  rows_read: number;
  rows_imported: number;
  rows_deleted: number;
  skipped: SkippedRow[];
};

type BowserRow = {
  bowser: string;
  delivered_litres: number;
  accounted_litres: number;
  unaccounted_litres: number;
  unaccounted_pct: number | null;
  deliveries: number;
  usage_rows: number;
  plants: string[];
  first_date: string | null;
  last_date: string | null;
  status: string;
  flagged: boolean;
  co2e_kg: number;
  estimated_cost_gbp: number | null;
};

type WeeklyRow = {
  week_start: string;
  week_end: string;
  delivered_litres: number;
  accounted_litres: number;
  unaccounted_litres: number;
  co2e_kg: number;
  estimated_cost_gbp: number | null;
};

type Reconciliation = {
  project_id: number;
  project_name: string;
  from_date: string | null;
  to_date: string | null;
  threshold_pct: number;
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
  co2e_factor_kg_per_litre: number;
  price_per_litre: number | null;
  bowsers: BowserRow[];
  weekly: WeeklyRow[];
};

const authHeaders = (): Record<string, string> => {
  const token =
    localStorage.getItem("access_token") || localStorage.getItem("token");
  return token ? { Authorization: `Bearer ${token}` } : {};
};

const fmtLitres = (value: number) =>
  `${value.toLocaleString("en-GB", { maximumFractionDigits: 1 })} L`;

const STATUS_LABEL: Record<string, string> = {
  ok: "Within threshold",
  variance: "Unexplained draw",
  usage_exceeds_deliveries: "Usage exceeds deliveries",
  no_usage_data: "No usage recorded",
};

export default function FuelPage() {
  const router = useRouter();
  const [projects, setProjects] = useState<ProjectRow[]>([]);
  const [projectId, setProjectId] = useState<number | "">("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [deliveriesFile, setDeliveriesFile] = useState<File | null>(null);
  const [usageFile, setUsageFile] = useState<File | null>(null);
  const [mode, setMode] = useState<"replace" | "append">("replace");
  const [busy, setBusy] = useState<"deliveries" | "usage" | "load" | "">("");
  const [lastUpload, setLastUpload] = useState<UploadResult | null>(null);

  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [threshold, setThreshold] = useState("2");
  // Indicative diesel price for the cost view. The default is an assumption
  // the user can overwrite with their own rate.
  const [price, setPrice] = useState("1.40");
  const [rec, setRec] = useState<Reconciliation | null>(null);

  // Quick-add (single entry) forms
  const today = new Date().toISOString().slice(0, 10);
  const [entryBusy, setEntryBusy] = useState<"delivery" | "usage" | "">("");
  const [entryMsg, setEntryMsg] = useState("");
  const [entryErr, setEntryErr] = useState("");
  const [dDate, setDDate] = useState(today);
  const [dBowser, setDBowser] = useState("");
  const [dLitres, setDLitres] = useState("");
  const [dSupplier, setDSupplier] = useState("");
  const [uDate, setUDate] = useState(today);
  const [uBowser, setUBowser] = useState("");
  const [uPlant, setUPlant] = useState("");
  const [uHours, setUHours] = useState("");
  const [uBurn, setUBurn] = useState("");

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

  const fetchReconciliation = useCallback(
    async (pid: number) => {
      setBusy("load");
      setError("");
      try {
        const params = new URLSearchParams({ project_id: String(pid) });
        if (fromDate) params.set("from_date", fromDate);
        if (toDate) params.set("to_date", toDate);
        if (threshold !== "") params.set("threshold_pct", threshold);
        if (price !== "") params.set("price_per_litre", price);
        const res = await fetch(
          `${API_URL}/api/v1/fuel/reconciliation?${params.toString()}`,
          { headers: authHeaders() },
        );
        if (res.status === 401) {
          router.replace("/login");
          return;
        }
        const data = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(data.detail || "Could not reconcile fuel");
        setRec(data as Reconciliation);
      } catch (e: unknown) {
        setError(e instanceof Error ? e.message : "Reconciliation failed");
      } finally {
        setBusy("");
      }
    },
    [fromDate, toDate, threshold, price, router],
  );

  useEffect(() => {
    loadProjects();
  }, [loadProjects]);

  useEffect(() => {
    if (projectId !== "") fetchReconciliation(projectId as number);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId]);

  const quickAdd = async (kind: "delivery" | "usage") => {
    if (projectId === "") {
      setEntryErr("Choose a project first.");
      return;
    }
    setEntryBusy(kind);
    setEntryErr("");
    setEntryMsg("");
    try {
      const body =
        kind === "delivery"
          ? {
              project_id: projectId,
              delivered_on: dDate,
              bowser: dBowser,
              litres: Number(dLitres),
              supplier: dSupplier || null,
            }
          : {
              project_id: projectId,
              used_on: uDate,
              bowser: uBowser,
              plant: uPlant,
              hours: Number(uHours),
              burn_rate_lph: Number(uBurn),
            };
      const url =
        kind === "delivery"
          ? `${API_URL}/api/v1/fuel/deliveries/entry`
          : `${API_URL}/api/v1/fuel/usage/entry`;
      const res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify(body),
      });
      if (res.status === 401) {
        router.replace("/login");
        return;
      }
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const detail = Array.isArray(data.detail)
          ? data.detail.map((d: { msg: string }) => d.msg).join(", ")
          : data.detail;
        throw new Error(detail || `Could not save ${kind}`);
      }
      setEntryMsg(
        kind === "delivery"
          ? `Delivery saved: ${data.litres} L into ${data.bowser}.`
          : `Usage saved: ${data.hours} h on ${data.plant} (${data.litres_accounted} L accounted).`,
      );
      if (kind === "delivery") {
        setDBowser("");
        setDLitres("");
      } else {
        setUPlant("");
        setUHours("");
      }
      await fetchReconciliation(projectId as number);
    } catch (e: unknown) {
      setEntryErr(e instanceof Error ? e.message : "Could not save entry");
    } finally {
      setEntryBusy("");
    }
  };

  const upload = async (kind: "deliveries" | "usage") => {
    const file = kind === "deliveries" ? deliveriesFile : usageFile;
    if (projectId === "" || !file) {
      setError(`Choose a project and a ${kind} CSV first.`);
      return;
    }
    setBusy(kind);
    setError("");
    setLastUpload(null);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("project_id", String(projectId));
      form.append("mode", mode);
      const res = await fetch(`${API_URL}/api/v1/fuel/${kind}`, {
        method: "POST",
        headers: authHeaders(),
        body: form,
      });
      if (res.status === 401) {
        router.replace("/login");
        return;
      }
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || `${kind} upload failed`);
      setLastUpload(data as UploadResult);
      await fetchReconciliation(projectId as number);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Upload failed");
    } finally {
      setBusy("");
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
          <h1 className="text-2xl sm:text-3xl font-heading font-bold text-gray-900 flex items-center gap-2">
            <Fuel className="h-7 w-7 text-primary-600" /> Fuel reconciliation
          </h1>
          <p className="text-gray-600 mt-1">
            Match litres delivered to each bowser against what plant hours
            account for. Unexplained draw is litres no machine-hours explain.
          </p>
        </div>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {loading ? (
          <div className="flex items-center gap-2 text-gray-600 text-sm">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading projects…
          </div>
        ) : projects.length === 0 ? (
          <div className="bg-white rounded-xl border border-gray-200 p-5 text-sm text-gray-600">
            No projects yet — import a programme first on the{" "}
            <Link href="/dashboard/import" className="text-primary-700 underline">
              Import
            </Link>{" "}
            page.
          </div>
        ) : (
          <>
            <section className="bg-white rounded-xl border border-gray-200 p-5 space-y-4">
              <div className="grid gap-4 sm:grid-cols-3">
                <div>
                  <label
                    htmlFor="fuel-project"
                    className="block text-sm font-semibold text-gray-900 mb-1"
                  >
                    Project
                  </label>
                  <select
                    id="fuel-project"
                    value={projectId}
                    onChange={(e) => setProjectId(Number(e.target.value))}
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
                    htmlFor="fuel-from"
                    className="block text-sm font-semibold text-gray-900 mb-1"
                  >
                    From (optional)
                  </label>
                  <input
                    id="fuel-from"
                    type="date"
                    value={fromDate}
                    onChange={(e) => setFromDate(e.target.value)}
                    className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-900"
                  />
                </div>
                <div>
                  <label
                    htmlFor="fuel-to"
                    className="block text-sm font-semibold text-gray-900 mb-1"
                  >
                    To (optional)
                  </label>
                  <input
                    id="fuel-to"
                    type="date"
                    value={toDate}
                    onChange={(e) => setToDate(e.target.value)}
                    className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-900"
                  />
                </div>
              </div>
              <div className="grid gap-4 sm:grid-cols-3 items-end">
                <div>
                  <label
                    htmlFor="fuel-threshold"
                    className="block text-sm font-semibold text-gray-900 mb-1"
                  >
                    Flag variance above (%)
                  </label>
                  <input
                    id="fuel-threshold"
                    type="number"
                    min={0}
                    max={100}
                    step={0.5}
                    value={threshold}
                    onChange={(e) => setThreshold(e.target.value)}
                    className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-900"
                  />
                </div>
                <div>
                  <label
                    htmlFor="fuel-price"
                    className="block text-sm font-semibold text-gray-900 mb-1"
                  >
                    Diesel price (£/L, indicative)
                  </label>
                  <input
                    id="fuel-price"
                    type="number"
                    min={0}
                    step={0.01}
                    value={price}
                    onChange={(e) => setPrice(e.target.value)}
                    className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-900"
                  />
                  <p className="mt-1 text-xs text-gray-500">
                    Used only for the indicative cost line. Your own rate.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() =>
                    projectId !== "" &&
                    fetchReconciliation(projectId as number)
                  }
                  disabled={busy === "load"}
                  className="inline-flex items-center justify-center gap-2 text-sm font-semibold bg-primary-600 text-white rounded-lg px-4 py-2 hover:bg-primary-700 disabled:opacity-50"
                >
                  {busy === "load" ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <RefreshCw className="h-4 w-4" />
                  )}
                  Reconcile
                </button>
              </div>
            </section>

            <section className="bg-white rounded-xl border border-gray-200 p-5 space-y-4">
              <h2 className="font-semibold text-gray-900">Upload fuel data</h2>
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-2">
                  <label
                    htmlFor="fuel-deliveries"
                    className="block text-sm font-semibold text-gray-900"
                  >
                    Deliveries CSV
                  </label>
                  <input
                    id="fuel-deliveries"
                    type="file"
                    accept=".csv"
                    onChange={(e) =>
                      setDeliveriesFile(e.target.files?.[0] || null)
                    }
                    className="block w-full text-sm text-gray-700 file:mr-3 file:rounded-lg file:border-0 file:bg-primary-50 file:px-3 file:py-2 file:text-sm file:font-semibold file:text-primary-700"
                  />
                  <p className="text-xs text-gray-500">
                    Columns: date, bowser, litres, invoice, supplier.
                  </p>
                  <button
                    type="button"
                    onClick={() => upload("deliveries")}
                    disabled={busy !== "" || !deliveriesFile}
                    className="inline-flex items-center gap-2 text-sm font-semibold bg-primary-600 text-white rounded-lg px-4 py-2 hover:bg-primary-700 disabled:opacity-50"
                  >
                    {busy === "deliveries" ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Upload className="h-4 w-4" />
                    )}
                    Upload deliveries
                  </button>
                </div>

                <div className="space-y-2">
                  <label
                    htmlFor="fuel-usage"
                    className="block text-sm font-semibold text-gray-900"
                  >
                    Plant usage CSV
                  </label>
                  <input
                    id="fuel-usage"
                    type="file"
                    accept=".csv"
                    onChange={(e) => setUsageFile(e.target.files?.[0] || null)}
                    className="block w-full text-sm text-gray-700 file:mr-3 file:rounded-lg file:border-0 file:bg-primary-50 file:px-3 file:py-2 file:text-sm file:font-semibold file:text-primary-700"
                  />
                  <p className="text-xs text-gray-500">
                    Columns: date, bowser, plant, hours, burn_rate_lph.
                  </p>
                  <button
                    type="button"
                    onClick={() => upload("usage")}
                    disabled={busy !== "" || !usageFile}
                    className="inline-flex items-center gap-2 text-sm font-semibold bg-primary-600 text-white rounded-lg px-4 py-2 hover:bg-primary-700 disabled:opacity-50"
                  >
                    {busy === "usage" ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Upload className="h-4 w-4" />
                    )}
                    Upload usage
                  </button>
                </div>
              </div>

              <fieldset className="flex flex-wrap items-center gap-4 text-sm text-gray-700">
                <legend className="text-sm font-semibold text-gray-900 mb-1">
                  Import mode (applies to both files)
                </legend>
                <label className="inline-flex items-center gap-2">
                  <input
                    type="radio"
                    name="fuel-mode"
                    value="replace"
                    checked={mode === "replace"}
                    onChange={() => setMode("replace")}
                  />
                  Replace existing rows
                </label>
                <label className="inline-flex items-center gap-2">
                  <input
                    type="radio"
                    name="fuel-mode"
                    value="append"
                    checked={mode === "append"}
                    onChange={() => setMode("append")}
                  />
                  Append to existing rows
                </label>
              </fieldset>

              {lastUpload && (
                <div className="rounded-lg bg-gray-50 p-4 text-sm text-gray-700 space-y-1">
                  <p className="flex items-center gap-2 font-semibold text-gray-900">
                    <CheckCircle2 className="h-4 w-4 text-green-600" />
                    {lastUpload.kind === "deliveries"
                      ? "Deliveries"
                      : "Usage"}{" "}
                    imported into {lastUpload.project_name}
                  </p>
                  <p>
                    Rows read {lastUpload.rows_read} · imported{" "}
                    {lastUpload.rows_imported} · deleted {lastUpload.rows_deleted}
                  </p>
                  {lastUpload.skipped.length > 0 && (
                    <ul className="text-xs text-amber-800 space-y-0.5 pt-1">
                      {lastUpload.skipped.slice(0, 10).map((s) => (
                        <li key={s.row}>
                          Row {s.row}: {s.reason}
                        </li>
                      ))}
                      {lastUpload.skipped.length > 10 && (
                        <li>…and {lastUpload.skipped.length - 10} more</li>
                      )}
                    </ul>
                  )}
                </div>
              )}
            </section>

            <section className="bg-white rounded-xl border border-gray-200 p-5 space-y-4">
              <div>
                <h2 className="font-semibold text-gray-900">
                  Quick add (one entry)
                </h2>
                <p className="text-sm text-gray-600">
                  For the yard phone: log a delivery or a plant day without
                  building a CSV.
                </p>
              </div>
              {entryErr && (
                <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
                  {entryErr}
                </div>
              )}
              {entryMsg && (
                <div className="rounded-lg border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-800">
                  {entryMsg}
                </div>
              )}
              <div className="grid gap-4 lg:grid-cols-2">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    quickAdd("delivery");
                  }}
                  className="space-y-3 rounded-lg border border-gray-200 p-4"
                >
                  <p className="text-sm font-semibold text-gray-900">
                    Fuel delivery
                  </p>
                  <div className="grid grid-cols-2 gap-3">
                    <input
                      type="date"
                      aria-label="Delivery date"
                      value={dDate}
                      onChange={(e) => setDDate(e.target.value)}
                      className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
                    />
                    <input
                      placeholder="Bowser"
                      aria-label="Bowser"
                      value={dBowser}
                      onChange={(e) => setDBowser(e.target.value)}
                      className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
                    />
                    <input
                      type="number"
                      inputMode="decimal"
                      step="0.1"
                      min="0"
                      placeholder="Litres"
                      aria-label="Litres"
                      value={dLitres}
                      onChange={(e) => setDLitres(e.target.value)}
                      className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
                    />
                    <input
                      placeholder="Supplier (optional)"
                      aria-label="Supplier"
                      value={dSupplier}
                      onChange={(e) => setDSupplier(e.target.value)}
                      className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={entryBusy !== "" || !dBowser || !dLitres}
                    className="inline-flex items-center gap-2 rounded-lg bg-primary-600 px-4 py-2 text-sm font-semibold text-white hover:bg-primary-700 disabled:opacity-50"
                  >
                    {entryBusy === "delivery" ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Upload className="h-4 w-4" />
                    )}
                    Add delivery
                  </button>
                </form>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    quickAdd("usage");
                  }}
                  className="space-y-3 rounded-lg border border-gray-200 p-4"
                >
                  <p className="text-sm font-semibold text-gray-900">
                    Plant hours
                  </p>
                  <div className="grid grid-cols-2 gap-3">
                    <input
                      type="date"
                      aria-label="Usage date"
                      value={uDate}
                      onChange={(e) => setUDate(e.target.value)}
                      className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
                    />
                    <input
                      placeholder="Bowser"
                      aria-label="Bowser for usage"
                      value={uBowser}
                      onChange={(e) => setUBowser(e.target.value)}
                      className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
                    />
                    <input
                      placeholder="Plant (e.g. Excavator 1)"
                      aria-label="Plant"
                      value={uPlant}
                      onChange={(e) => setUPlant(e.target.value)}
                      className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
                    />
                    <input
                      type="number"
                      inputMode="decimal"
                      step="0.1"
                      min="0"
                      placeholder="Hours"
                      aria-label="Hours"
                      value={uHours}
                      onChange={(e) => setUHours(e.target.value)}
                      className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
                    />
                    <input
                      type="number"
                      inputMode="decimal"
                      step="0.1"
                      min="0"
                      placeholder="Burn rate L/h"
                      aria-label="Burn rate litres per hour"
                      value={uBurn}
                      onChange={(e) => setUBurn(e.target.value)}
                      className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={
                      entryBusy !== "" || !uBowser || !uPlant || !uHours || !uBurn
                    }
                    className="inline-flex items-center gap-2 rounded-lg bg-primary-600 px-4 py-2 text-sm font-semibold text-white hover:bg-primary-700 disabled:opacity-50"
                  >
                    {entryBusy === "usage" ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Upload className="h-4 w-4" />
                    )}
                    Add usage
                  </button>
                </form>
              </div>
              <p className="text-xs text-gray-500">
                Prefer a spreadsheet?{" "}
                <a
                  href="/templates/fuel-deliveries.csv"
                  download
                  className="text-primary-700 underline"
                >
                  deliveries template
                </a>{" "}
                ·{" "}
                <a
                  href="/templates/fuel-usage.csv"
                  download
                  className="text-primary-700 underline"
                >
                  plant usage template
                </a>
              </p>
            </section>

            {rec && (
              <section className="bg-white rounded-xl border border-gray-200 p-5 space-y-4">
                <div className="flex items-center justify-between flex-wrap gap-2">
                  <h2 className="font-semibold text-gray-900">
                    {rec.project_name}
                    {rec.from_date || rec.to_date
                      ? ` · ${rec.from_date || "start"} → ${rec.to_date || "today"}`
                      : ""}
                  </h2>
                  <span className="text-xs text-gray-500">
                    Flagging above {rec.threshold_pct}%
                  </span>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-sm">
                  <div className="rounded-lg bg-gray-50 p-3">
                    <p className="text-gray-500">Delivered</p>
                    <p className="text-xl font-bold text-gray-900">
                      {fmtLitres(rec.totals.delivered_litres)}
                    </p>
                  </div>
                  <div className="rounded-lg bg-gray-50 p-3">
                    <p className="text-gray-500">Accounted by hours</p>
                    <p className="text-xl font-bold text-gray-900">
                      {fmtLitres(rec.totals.accounted_litres)}
                    </p>
                  </div>
                  <div className="rounded-lg bg-gray-50 p-3">
                    <p className="text-gray-500">Unexplained</p>
                    <p
                      className={`text-xl font-bold ${
                        rec.totals.unaccounted_litres > 0
                          ? "text-red-700"
                          : "text-gray-900"
                      }`}
                    >
                      {fmtLitres(rec.totals.unaccounted_litres)}
                    </p>
                    {rec.totals.unaccounted_pct !== null && (
                      <p className="text-xs text-gray-500">
                        {rec.totals.unaccounted_pct}%
                      </p>
                    )}
                  </div>
                  <div className="rounded-lg bg-gray-50 p-3">
                    <p className="text-gray-500">Flagged bowsers</p>
                    <p className="text-xl font-bold text-gray-900">
                      {rec.totals.flagged_bowsers} / {rec.totals.bowsers}
                    </p>
                  </div>
                  <div className="rounded-lg bg-gray-50 p-3">
                    <p className="text-gray-500">CO2e (delivered)</p>
                    <p className="text-xl font-bold text-gray-900">
                      {rec.totals.co2e_tonnes.toLocaleString("en-GB", {
                        maximumFractionDigits: 2,
                      })}{" "}
                      t
                    </p>
                    <p className="text-xs text-gray-500">
                      {rec.co2e_factor_kg_per_litre} kg/L diesel
                    </p>
                  </div>
                  <div className="rounded-lg bg-gray-50 p-3">
                    <p className="text-gray-500">Indicative fuel cost</p>
                    <p className="text-xl font-bold text-gray-900">
                      {rec.totals.estimated_cost_gbp === null
                        ? "—"
                        : `£${rec.totals.estimated_cost_gbp.toLocaleString(
                            "en-GB",
                            { maximumFractionDigits: 0 },
                          )}`}
                    </p>
                    {rec.price_per_litre !== null && (
                      <p className="text-xs text-gray-500">
                        at £{rec.price_per_litre.toFixed(2)}/L
                      </p>
                    )}
                  </div>
                </div>

                {rec.bowsers.length === 0 ? (
                  <p className="text-sm text-gray-600">
                    No fuel rows for this project yet. Upload both CSVs above.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="min-w-full text-sm">
                      <thead>
                        <tr className="text-left text-gray-500 border-b border-gray-200">
                          <th className="py-2 pr-4 font-semibold">Bowser</th>
                          <th className="py-2 pr-4 font-semibold text-right">
                            Delivered
                          </th>
                          <th className="py-2 pr-4 font-semibold text-right">
                            Accounted
                          </th>
                          <th className="py-2 pr-4 font-semibold text-right">
                            Unexplained
                          </th>
                          <th className="py-2 pr-4 font-semibold text-right">
                            %
                          </th>
                          <th className="py-2 pr-4 font-semibold text-right">
                            CO2e (kg)
                          </th>
                          <th className="py-2 pr-4 font-semibold text-right">
                            Cost (£)
                          </th>
                          <th className="py-2 pr-4 font-semibold">Plants</th>
                          <th className="py-2 font-semibold">Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {rec.bowsers.map((b) => (
                          <tr
                            key={b.bowser}
                            className={`border-b border-gray-100 ${
                              b.flagged ? "bg-red-50/50" : ""
                            }`}
                          >
                            <td className="py-2 pr-4 font-semibold text-gray-900">
                              {b.bowser}
                            </td>
                            <td className="py-2 pr-4 text-right text-gray-700">
                              {fmtLitres(b.delivered_litres)}
                            </td>
                            <td className="py-2 pr-4 text-right text-gray-700">
                              {fmtLitres(b.accounted_litres)}
                            </td>
                            <td
                              className={`py-2 pr-4 text-right font-semibold ${
                                b.unaccounted_litres > 0
                                  ? "text-red-700"
                                  : "text-gray-700"
                              }`}
                            >
                              {fmtLitres(b.unaccounted_litres)}
                            </td>
                            <td className="py-2 pr-4 text-right text-gray-700">
                              {b.unaccounted_pct === null
                                ? "—"
                                : `${b.unaccounted_pct}%`}
                            </td>
                            <td className="py-2 pr-4 text-right text-gray-700">
                              {b.co2e_kg.toLocaleString("en-GB", {
                                maximumFractionDigits: 0,
                              })}
                            </td>
                            <td className="py-2 pr-4 text-right text-gray-700">
                              {b.estimated_cost_gbp === null
                                ? "—"
                                : `£${b.estimated_cost_gbp.toLocaleString(
                                    "en-GB",
                                    { maximumFractionDigits: 0 },
                                  )}`}
                            </td>
                            <td className="py-2 pr-4 text-gray-600">
                              {b.plants.length ? b.plants.join(", ") : "—"}
                            </td>
                            <td className="py-2">
                              <span
                                className={`inline-flex items-center gap-1 text-xs font-semibold rounded-full px-2 py-1 ${
                                  b.flagged
                                    ? "bg-red-100 text-red-800"
                                    : "bg-green-100 text-green-800"
                                }`}
                              >
                                {b.flagged && (
                                  <AlertTriangle className="h-3 w-3" />
                                )}
                                {STATUS_LABEL[b.status] || b.status}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                {rec.weekly.length > 0 && (
                  <div className="space-y-2 pt-2">
                    <h3 className="text-sm font-semibold text-gray-900">
                      Weekly trend
                    </h3>
                    <div className="overflow-x-auto">
                      <table className="min-w-full text-sm">
                        <thead>
                          <tr className="text-left text-gray-500 border-b border-gray-200">
                            <th className="py-2 pr-4 font-semibold">Week of</th>
                            <th className="py-2 pr-4 font-semibold text-right">
                              Delivered
                            </th>
                            <th className="py-2 pr-4 font-semibold text-right">
                              Accounted
                            </th>
                            <th className="py-2 pr-4 font-semibold text-right">
                              Unexplained
                            </th>
                            <th className="py-2 pr-4 font-semibold text-right">
                              CO2e (kg)
                            </th>
                            <th className="py-2 font-semibold text-right">
                              Cost (£)
                            </th>
                          </tr>
                        </thead>
                        <tbody>
                          {rec.weekly.map((w) => (
                            <tr key={w.week_start} className="border-b border-gray-100">
                              <td className="py-2 pr-4 text-gray-800">
                                {w.week_start}
                              </td>
                              <td className="py-2 pr-4 text-right text-gray-700">
                                {fmtLitres(w.delivered_litres)}
                              </td>
                              <td className="py-2 pr-4 text-right text-gray-700">
                                {fmtLitres(w.accounted_litres)}
                              </td>
                              <td className="py-2 pr-4 text-right text-gray-700">
                                {fmtLitres(w.unaccounted_litres)}
                              </td>
                              <td className="py-2 pr-4 text-right text-gray-700">
                                {w.co2e_kg.toLocaleString("en-GB", {
                                  maximumFractionDigits: 0,
                                })}
                              </td>
                              <td className="py-2 text-right text-gray-700">
                                {w.estimated_cost_gbp === null
                                  ? "—"
                                  : `£${w.estimated_cost_gbp.toLocaleString(
                                      "en-GB",
                                      { maximumFractionDigits: 0 },
                                    )}`}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
              </section>
            )}
          </>
        )}
      </main>
    </div>
  );
}

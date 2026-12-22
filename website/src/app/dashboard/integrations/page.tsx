"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  CheckCircle2,
  Link2,
  Loader2,
  RefreshCw,
  Unlink,
} from "lucide-react";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type Integration = {
  key: string;
  name: string;
  logo: string;
  auth: string;
  status: string;
  configured: boolean;
  connectable: string;
  connectable_status: string;
  missing_env: string[];
  docs_url: string;
  note: string;
};

type Connection = {
  provider: string;
  account?: string | null;
  external_id?: string | null;
  connected_at?: string | null;
  last_synced_at?: string | null;
};

type RemoteProject = { id: string | number; name: string };

const authHeaders = (): Record<string, string> => {
  const token =
    localStorage.getItem("access_token") || localStorage.getItem("token");
  return token ? { Authorization: `Bearer ${token}` } : {};
};

export default function IntegrationsPage() {
  const router = useRouter();
  const [catalog, setCatalog] = useState<Integration[]>([]);
  const [connections, setConnections] = useState<Connection[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string>("");
  const [error, setError] = useState("");
  const [projects, setProjects] = useState<Record<string, RemoteProject[]>>({});

  const load = useCallback(async () => {
    const token =
      localStorage.getItem("access_token") || localStorage.getItem("token");
    if (!token) {
      router.replace("/login");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const [catRes, connRes] = await Promise.all([
        fetch(`${API_URL}/api/v1/integrations/catalog`),
        fetch(`${API_URL}/api/v1/integrations/connections`, {
          headers: authHeaders(),
        }),
      ]);
      if (connRes.status === 401) {
        router.replace("/login");
        return;
      }
      if (!catRes.ok) throw new Error("Could not load the integration catalog");
      const cat = await catRes.json();
      setCatalog(cat.integrations || []);
      if (connRes.ok) {
        const connData = await connRes.json();
        setConnections(connData.connections || []);
      }
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load integrations");
    } finally {
      setLoading(false);
    }
  }, [router]);

  useEffect(() => {
    load();
  }, [load]);

  const connectionFor = (key: string) =>
    connections.find((c) => c.provider === key);

  const connect = async (item: Integration) => {
    const key = item.connectable || item.key;
    setBusy(key);
    setError("");
    try {
      const res = await fetch(`${API_URL}/api/v1/integrations/${key}/authorize`, {
        headers: authHeaders(),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Could not start OAuth");
      window.location.href = data.authorize_url;
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Connect failed");
      setBusy("");
    }
  };

  const disconnect = async (key: string) => {
    setBusy(key);
    setError("");
    try {
      const res = await fetch(
        `${API_URL}/api/v1/integrations/connections/${key}`,
        { method: "DELETE", headers: authHeaders() }
      );
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail || "Disconnect failed");
      }
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Disconnect failed");
    } finally {
      setBusy("");
    }
  };

  const sync = async (key: string) => {
    setBusy(key);
    setError("");
    try {
      const res = await fetch(`${API_URL}/api/v1/integrations/${key}/projects`, {
        headers: authHeaders(),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Sync failed");
      setProjects((p) => ({ ...p, [key]: data.projects || [] }));
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Sync failed");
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
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-2xl sm:text-3xl font-heading font-bold text-gray-900">
              Integrations
            </h1>
            <p className="text-gray-600 mt-1">
              Connect your construction platforms to sync projects and records.
            </p>
          </div>
          <button
            onClick={load}
            disabled={loading}
            className="inline-flex items-center gap-2 text-sm font-semibold text-primary-600 hover:text-primary-700 disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {loading && catalog.length === 0 ? (
          <div className="flex items-center gap-2 text-sm text-gray-500">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading integrations…
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {catalog.map((item) => {
              const key = item.connectable || item.key;
              const conn = connectionFor(key);
              const canConnect =
                item.configured && item.auth === "oauth2" && !conn;
              const isBusy = busy === key;
              return (
                <div
                  key={item.key}
                  className="bg-white rounded-xl border border-gray-200 p-5 flex flex-col gap-3"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={item.logo}
                        alt={item.name}
                        className="h-9 w-9 object-contain"
                      />
                      <div>
                        <p className="font-semibold text-gray-900">
                          {item.name}
                        </p>
                        <span
                          className={`inline-block mt-0.5 text-xs font-medium rounded-full px-2 py-0.5 ${
                            conn
                              ? "bg-green-100 text-green-800"
                              : item.configured
                              ? "bg-blue-100 text-blue-800"
                              : "bg-gray-100 text-gray-600"
                          }`}
                        >
                          {conn
                            ? "Connected"
                            : item.configured
                            ? "Available"
                            : item.status.replace(/_/g, " ")}
                        </span>
                      </div>
                    </div>
                  </div>

                  {conn && (
                    <div className="text-sm text-gray-700 space-y-1">
                      {conn.account && (
                        <p className="flex items-center gap-1.5">
                          <CheckCircle2 className="h-4 w-4 text-green-600" />
                          {conn.account}
                        </p>
                      )}
                      {conn.last_synced_at && (
                        <p className="text-xs text-gray-500">
                          Last synced{" "}
                          {new Date(conn.last_synced_at).toLocaleString("en-GB")}
                        </p>
                      )}
                    </div>
                  )}

                  {!item.configured && item.missing_env?.length > 0 && (
                    <p className="text-xs text-gray-500">
                      Awaiting {item.missing_env.join(", ")}
                    </p>
                  )}

                  {projects[key] && projects[key].length > 0 && (
                    <ul className="text-sm text-gray-700 list-disc pl-5 space-y-0.5">
                      {projects[key].slice(0, 6).map((p) => (
                        <li key={p.id}>{p.name}</li>
                      ))}
                    </ul>
                  )}

                  <div className="mt-auto flex flex-wrap gap-2 pt-2">
                    {conn ? (
                      <>
                        <button
                          onClick={() => sync(key)}
                          disabled={isBusy}
                          className="inline-flex items-center gap-1.5 text-sm font-semibold text-primary-600 hover:text-primary-700 disabled:opacity-50"
                        >
                          <RefreshCw
                            className={`h-4 w-4 ${isBusy ? "animate-spin" : ""}`}
                          />
                          Sync projects
                        </button>
                        <button
                          onClick={() => disconnect(key)}
                          disabled={isBusy}
                          className="inline-flex items-center gap-1.5 text-sm font-semibold text-red-600 hover:text-red-700 disabled:opacity-50"
                        >
                          <Unlink className="h-4 w-4" /> Disconnect
                        </button>
                      </>
                    ) : canConnect ? (
                      <button
                        onClick={() => connect(item)}
                        disabled={isBusy}
                        className="inline-flex items-center gap-1.5 text-sm font-semibold bg-primary-600 text-white rounded-lg px-3 py-2 hover:bg-primary-700 disabled:opacity-50"
                      >
                        <Link2 className="h-4 w-4" /> Connect
                      </button>
                    ) : (
                      <span className="text-xs text-gray-400">
                        {item.note || "Connector coming soon"}
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </main>
    </div>
  );
}

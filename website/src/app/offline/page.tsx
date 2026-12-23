export const metadata = { title: "Offline - Lean AI Construction" };

export default function OfflinePage() {
  return (
    <div className="mx-auto max-w-xl px-6 py-24 text-center">
      <h1 className="text-2xl font-semibold text-gray-900">You are offline</h1>
      <p className="mt-3 text-gray-600">
        Lean AI Construction needs a connection to refresh project data. Your most
        recent pages stay available once you are back online.
      </p>
      <a href="/dashboard" className="mt-6 inline-block rounded-lg bg-blue-600 px-4 py-2 text-white">
        Try the dashboard
      </a>
    </div>
  );
}

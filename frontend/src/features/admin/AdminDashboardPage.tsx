import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AlertTriangle, Copy, List, Map as MapIcon, RefreshCw } from "lucide-react";
import { api } from "../../api/client";
import type {
  AdminReportSummary,
  AdminStats,
  GeoFeatureCollection,
  IssueCategory,
  ReportStatus,
} from "../../api/types";
import { AiModeBadge, CATEGORY_LABELS, SourceBadge, StatusBadge } from "../../components/Badges";
import { IssuesMap } from "../map/IssuesMap";

export function AdminDashboardPage() {
  const navigate = useNavigate();
  const [view, setView] = useState<"queue" | "map">("queue");
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [reports, setReports] = useState<AdminReportSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [geoJson, setGeoJson] = useState<GeoFeatureCollection | null>(null);
  const [loading, setLoading] = useState(true);

  const [statusFilter, setStatusFilter] = useState<ReportStatus | "">("");
  const [categoryFilter, setCategoryFilter] = useState<IssueCategory | "">("");
  const [needsReviewOnly, setNeedsReviewOnly] = useState(false);
  const [searchQ, setSearchQ] = useState("");
  const [bbox, setBbox] = useState<string | undefined>(undefined);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [statsRes, listRes, mapRes] = await Promise.all([
        api.getStats(),
        api.listAdminReports({
          status: statusFilter || undefined,
          category: categoryFilter || undefined,
          needs_review: needsReviewOnly ? true : undefined,
          q: searchQ || undefined,
          page_size: 50,
        }),
        api.getMapGeoJson({
          bbox,
          status: statusFilter,
          category: categoryFilter,
        }),
      ]);
      setStats(statsRes);
      setReports(listRes.items);
      setTotal(listRes.total);
      setGeoJson(mapRes);
    } finally {
      setLoading(false);
    }
  }, [statusFilter, categoryFilter, needsReviewOnly, searchQ, bbox]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openCount =
    (stats?.by_status.submitted ?? 0) +
    (stats?.by_status.under_review ?? 0) +
    (stats?.by_status.reopened ?? 0);
  const activeCount = (stats?.by_status.assigned ?? 0) + (stats?.by_status.in_progress ?? 0);
  const resolvedCount = stats?.by_status.resolved ?? 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slatecore-900">
            Municipal Triage Dashboard{" "}
            <span className="ml-1 rounded-full border border-slate-300 bg-slate-100 px-2.5 py-0.5 align-middle text-xs font-medium text-slate-600">
              Demo Portal
            </span>
          </h1>
          <p className="mt-1 text-xs text-slate-600">
            Review evidence, inspect AI suggestions, check duplicates, and update resolution status.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {stats && (
            <AiModeBadge mode={stats.vision_backend === "yolo" ? "real" : "mock"} />
          )}
          <button
            onClick={loadData}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        <KpiCard label="Total Tickets" value={stats?.total ?? 0} tone="slate" />
        <KpiCard label="Open / Triage" value={openCount} tone="amber" />
        <KpiCard label="Assigned / Active" value={activeCount} tone="sky" />
        <KpiCard label="Resolved" value={resolvedCount} tone="emerald" />
        <KpiCard
          label="Needs Review"
          value={stats?.needs_review_count ?? 0}
          sub={
            stats && stats.pending_duplicates_count > 0
              ? `${stats.pending_duplicates_count} dup candidate(s)`
              : undefined
          }
          tone="purple"
        />
      </div>

      {/* Filter Bar + View Toggle */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-3.5 shadow-sm">
        <div className="flex flex-wrap items-center gap-2.5">
          <input
            value={searchQ}
            onChange={(e) => setSearchQ(e.target.value)}
            placeholder="Search ticket ID or text..."
            className="w-48 rounded-lg border border-slate-300 px-3 py-1.5 text-xs outline-none focus:border-civic-500"
          />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as ReportStatus | "")}
            className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs outline-none focus:border-civic-500"
          >
            <option value="">All statuses</option>
            <option value="submitted">Submitted</option>
            <option value="under_review">Under review</option>
            <option value="assigned">Assigned</option>
            <option value="in_progress">In progress</option>
            <option value="resolved">Resolved</option>
            <option value="rejected">Rejected</option>
            <option value="reopened">Reopened</option>
          </select>
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value as IssueCategory | "")}
            className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs outline-none focus:border-civic-500"
          >
            <option value="">All categories</option>
            {Object.entries(CATEGORY_LABELS).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
          <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs text-slate-700">
            <input
              type="checkbox"
              checked={needsReviewOnly}
              onChange={(e) => setNeedsReviewOnly(e.target.checked)}
              className="accent-civic-600"
            />
            Needs review only
          </label>
        </div>

        <div className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5 text-xs">
          <button
            onClick={() => setView("queue")}
            className={`inline-flex items-center gap-1 rounded-md px-3 py-1 font-medium ${
              view === "queue" ? "bg-white text-slatecore-900 shadow-sm" : "text-slate-600"
            }`}
          >
            <List className="h-3.5 w-3.5" /> Queue ({total})
          </button>
          <button
            onClick={() => setView("map")}
            className={`inline-flex items-center gap-1 rounded-md px-3 py-1 font-medium ${
              view === "map" ? "bg-white text-slatecore-900 shadow-sm" : "text-slate-600"
            }`}
          >
            <MapIcon className="h-3.5 w-3.5" /> Map
          </button>
        </div>
      </div>

      {/* Main Content */}
      {view === "map" ? (
        <div className="space-y-2 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-xs text-slate-500">
            Click a marker to inspect the ticket. Map queries use a validated bounding box (max 5°).
          </p>
          <IssuesMap
            geoJson={geoJson}
            onSelectTicket={(id) => navigate(`/admin/reports/${id}`)}
            onBoundsChange={(b) => setBbox(b)}
          />
        </div>
      ) : (
        <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
          <table className="w-full min-w-[780px] text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Ticket</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Department</th>
                <th className="px-4 py-3">AI Triage</th>
                <th className="px-4 py-3">Flags</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {reports.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-slate-500">
                    {loading ? "Loading tickets..." : "No tickets match the selected filters."}
                  </td>
                </tr>
              ) : (
                reports.map((r) => (
                  <tr key={r.id} className="transition hover:bg-civic-50/40">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-semibold text-slatecore-900">
                          {r.ticket_code}
                        </span>
                        <SourceBadge source={r.source} />
                      </div>
                      <div className="mt-0.5 max-w-[230px] truncate text-[11px] text-slate-500">
                        {r.location_label || `${r.latitude.toFixed(4)}, ${r.longitude.toFixed(4)}`}
                      </div>
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-800">
                      {CATEGORY_LABELS[r.category] ?? r.category}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={r.status} />
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {r.department_name ?? "Unassigned"}
                    </td>
                    <td className="px-4 py-3">
                      {r.ai_mode && <AiModeBadge mode={r.ai_mode} />}
                      {r.ai_confidence !== null && (
                        <span className="ml-1.5 font-mono text-[11px] text-slate-600">
                          {(r.ai_confidence * 100).toFixed(0)}%
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1.5">
                        {r.needs_review && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                            <AlertTriangle className="h-3 w-3" /> Review
                          </span>
                        )}
                        {r.duplicate_count > 0 && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-indigo-100 px-2 py-0.5 text-[10px] font-semibold text-indigo-800">
                            <Copy className="h-3 w-3" /> {r.duplicate_count} dup
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={`/admin/reports/${r.id}`}
                        className="inline-flex rounded-lg bg-civic-600 px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-civic-700"
                      >
                        Review →
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function KpiCard({
  label,
  value,
  sub,
  tone,
}: {
  label: string;
  value: number;
  sub?: string;
  tone: "slate" | "amber" | "sky" | "emerald" | "purple";
}) {
  const accent: Record<string, string> = {
    slate: "border-l-slatecore-900",
    amber: "border-l-amber-500",
    sky: "border-l-sky-500",
    emerald: "border-l-emerald-500",
    purple: "border-l-purple-500",
  };
  return (
    <div
      className={`rounded-2xl border border-slate-200 border-l-4 ${accent[tone]} bg-white p-4 shadow-sm`}
    >
      <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
        {label}
      </div>
      <div className="mt-1 text-2xl font-bold text-slatecore-900">{value}</div>
      {sub && <div className="mt-0.5 text-[11px] text-slate-500">{sub}</div>}
    </div>
  );
}

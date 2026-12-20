import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Check, RefreshCw, X, AlertCircle } from "lucide-react";
import { api, ApiError, resolveMediaUrl } from "../../api/client";
import type { AdminReportDetail, Department, IssueCategory, ReportStatus } from "../../api/types";
import { AiModeBadge, CATEGORY_LABELS, SourceBadge, StatusBadge } from "../../components/Badges";

export function TicketDetailPage() {
  const { id } = useParams();
  const [ticket, setTicket] = useState<AdminReportDetail | null>(null);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Category override state
  const [editCat, setEditCat] = useState<IssueCategory>("pothole");
  const [catReason, setCatReason] = useState("");

  // Assignment state
  const [deptSlug, setDeptSlug] = useState("roads");
  const [assignReason, setAssignReason] = useState("");

  // Status update state
  const [nextStatus, setNextStatus] = useState<ReportStatus | "">("");
  const [statusNote, setStatusNote] = useState("");
  const [isPublic, setIsPublic] = useState(true);
  const [evidenceFile, setEvidenceFile] = useState<File | null>(null);

  const load = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    setError(null);
    try {
      const [detail, depts] = await Promise.all([api.getAdminReport(id), api.getDepartments()]);
      setTicket(detail);
      setDepartments(depts);
      setEditCat(detail.category);
      setNextStatus(detail.allowed_next_statuses[0] ?? "");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load ticket.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const flash = (msg: string) => {
    setNotice(msg);
    setTimeout(() => setNotice(null), 3500);
  };

  const handleCategorySave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ticket || catReason.trim().length < 3) return;
    setError(null);
    try {
      const updated = await api.updateCategory(ticket.id, editCat, catReason.trim());
      setTicket(updated);
      setCatReason("");
      flash("Category updated and logged in audit trail.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update category.");
    }
  };

  const handleAssign = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ticket) return;
    setError(null);
    try {
      const updated = await api.assignDepartment(
        ticket.id,
        deptSlug,
        assignReason.trim() || "Assigned via admin portal."
      );
      setTicket(updated);
      setAssignReason("");
      flash("Department assignment saved.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to assign department.");
    }
  };

  const handleStatusUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ticket || !nextStatus) return;
    setError(null);
    try {
      const form = new FormData();
      form.append("new_status", nextStatus);
      form.append("note", statusNote.trim());
      form.append("is_public", String(isPublic));
      if (evidenceFile) form.append("evidence", evidenceFile);
      await api.updateStatus(ticket.id, form);
      setStatusNote("");
      setEvidenceFile(null);
      flash(`Ticket transitioned to ${nextStatus.replace("_", " ")}.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Status transition rejected.");
    }
  };

  const handleDuplicateReview = async (dupId: string, state: "confirmed" | "dismissed") => {
    if (!ticket) return;
    setError(null);
    try {
      await api.reviewDuplicate(ticket.id, dupId, state);
      flash(`Duplicate candidate marked ${state}.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Duplicate review failed.");
    }
  };

  const handleRetryAi = async () => {
    if (!ticket) return;
    await api.retryAnalysis(ticket.id);
    flash("Re-analysis queued.");
    setTimeout(load, 800);
  };

  if (loading && !ticket) {
    return <div className="py-12 text-center text-sm text-slate-500">Loading ticket detail...</div>;
  }

  if (!ticket) {
    return (
      <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-800">
        {error ?? "Ticket not found."}
      </div>
    );
  }

  const pred = ticket.latest_prediction;
  const primaryPhoto = ticket.media.find((m) => m.kind === "submission") ?? ticket.media[0];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link
            to="/admin"
            className="inline-flex items-center gap-1 text-xs font-medium text-civic-700 hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Queue
          </Link>
          <div className="mt-1 flex flex-wrap items-center gap-2">
            <h1 className="font-mono text-2xl font-bold text-slatecore-900">{ticket.ticket_code}</h1>
            <StatusBadge status={ticket.status} />
            <SourceBadge source={ticket.source} />
          </div>
          <p className="mt-0.5 text-xs text-slate-600">
            {ticket.location_label || `${ticket.latitude.toFixed(5)}, ${ticket.longitude.toFixed(5)}`}
            {ticket.location_accuracy_m ? ` (±${ticket.location_accuracy_m} m)` : ""} ·{" "}
            {ticket.department_name ?? "Unassigned"}
          </p>
        </div>

        <button
          onClick={handleRetryAi}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Retry AI Analysis
        </button>
      </div>

      {notice && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2 text-xs font-medium text-emerald-800">
          {notice}
        </div>
      )}
      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[1.2fr_1fr]">
        {/* Left Column: Photo + AI Overlay + Duplicates + Timeline */}
        <div className="space-y-5">
          {/* Evidence + Detection Bounding Boxes */}
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-slatecore-900">Submitted Evidence & AI Overlay</h2>
              {pred && <AiModeBadge mode={pred.mode} modelVersion={pred.model_version} />}
            </div>

            {primaryPhoto ? (
              <div className="relative overflow-hidden rounded-xl border border-slate-200 bg-slate-900">
                <img
                  src={resolveMediaUrl(primaryPhoto.url)}
                  alt="Submitted civic issue"
                  className="block max-h-[380px] w-full object-contain"
                />
                {pred && pred.boxes.length > 0 && (
                  <svg
                    viewBox="0 0 100 100"
                    preserveAspectRatio="none"
                    className="pointer-events-none absolute inset-0 h-full w-full"
                  >
                    {pred.boxes.map((b, i) => (
                      <g key={i}>
                        <rect
                          x={b.x1 * 100}
                          y={b.y1 * 100}
                          width={(b.x2 - b.x1) * 100}
                          height={(b.y2 - b.y1) * 100}
                          fill="rgba(13, 148, 136, 0.14)"
                          stroke="#14b8a6"
                          strokeWidth="0.9"
                        />
                      </g>
                    ))}
                  </svg>
                )}
              </div>
            ) : (
              <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 py-10 text-center text-xs text-slate-500">
                No photo attached (synthetic seed ticket).
              </div>
            )}

            {ticket.description && (
              <p className="mt-3 rounded-xl bg-slate-50 p-3 text-xs text-slate-700">
                <strong className="text-slate-900">Citizen description:</strong>{" "}
                {ticket.description}
              </p>
            )}

            {pred && (
              <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                  <div>
                    <span className="text-slate-500">Citizen category</span>
                    <div className="font-semibold capitalize text-slate-800">
                      {ticket.user_category.replace("_", " ")}
                    </div>
                  </div>
                  <div>
                    <span className="text-slate-500">AI suggestion</span>
                    <div className="font-semibold capitalize text-slate-800">
                      {pred.suggested_category ?? "None / unsupported"}
                    </div>
                  </div>
                  <div>
                    <span className="text-slate-500">Model score</span>
                    <div className="font-mono font-semibold text-slate-800">
                      {pred.confidence !== null ? `${(pred.confidence * 100).toFixed(1)}%` : "N/A"}
                    </div>
                  </div>
                </div>
                <p className="mt-2 text-slate-600">{pred.summary}</p>
                <p className="mt-1 text-[11px] text-slate-400">{pred.disclaimer}</p>
              </div>
            )}
          </div>

          {/* Duplicate Candidates */}
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <h2 className="text-sm font-bold text-slatecore-900">
              Duplicate Candidates ({ticket.duplicates.length})
            </h2>
            <p className="mt-0.5 text-[11px] text-slate-500">
              Ranked by PostGIS distance, text similarity, and perceptual image hash. Never
              auto-merged.
            </p>
            {ticket.duplicates.length === 0 ? (
              <p className="mt-3 text-xs text-slate-500">No duplicate candidates flagged.</p>
            ) : (
              <div className="mt-3 space-y-2.5">
                {ticket.duplicates.map((d) => (
                  <div
                    key={d.id}
                    className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <Link
                        to={`/admin/reports/${d.canonical_id}`}
                        className="font-mono font-bold text-civic-700 hover:underline"
                      >
                        {d.canonical_ticket_code}
                      </Link>
                      <span className="rounded-full bg-white px-2 py-0.5 text-[11px] font-semibold capitalize text-slate-700">
                        {d.review_state}
                      </span>
                    </div>
                    <div className="mt-1 text-slate-600">
                      Score: <strong>{(d.similarity_score * 100).toFixed(0)}%</strong> · Distance:{" "}
                      <strong>{d.distance_m.toFixed(1)} m</strong>
                    </div>
                    {d.match_signals.reasons && (
                      <div className="mt-1.5 flex flex-wrap gap-1">
                        {d.match_signals.reasons.map((r, i) => (
                          <span
                            key={i}
                            className="rounded bg-white px-1.5 py-0.5 text-[10px] text-slate-600 border border-slate-200"
                          >
                            {r}
                          </span>
                        ))}
                      </div>
                    )}
                    {d.review_state === "candidate" && (
                      <div className="mt-2.5 flex gap-2">
                        <button
                          onClick={() => handleDuplicateReview(d.id, "confirmed")}
                          className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-emerald-700"
                        >
                          <Check className="h-3 w-3" /> Confirm Duplicate
                        </button>
                        <button
                          onClick={() => handleDuplicateReview(d.id, "dismissed")}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                        >
                          <X className="h-3 w-3" /> Dismiss
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Full Timeline (includes internal notes) */}
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <h2 className="text-sm font-bold text-slatecore-900">Full Status History</h2>
            <ol className="mt-3 space-y-3 border-l-2 border-civic-100 pl-4 text-xs">
              {ticket.events.map((ev) => (
                <li key={ev.id} className="relative">
                  <span className="absolute -left-[22px] top-1 h-2.5 w-2.5 rounded-full bg-civic-500 ring-4 ring-white" />
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={ev.new_status} />
                    {!ev.is_public && (
                      <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold text-slate-700">
                        Internal Only
                      </span>
                    )}
                    <span className="text-[11px] text-slate-500">
                      {new Date(ev.created_at).toLocaleString()} · {ev.actor_role}
                    </span>
                  </div>
                  {ev.note && <p className="mt-1 text-slate-700">{ev.note}</p>}
                  {ev.evidence_url && (
                    <img
                      src={resolveMediaUrl(ev.evidence_url)}
                      alt="Evidence"
                      className="mt-2 h-24 rounded-lg border border-slate-200 object-cover"
                    />
                  )}
                </li>
              ))}
            </ol>
          </div>
        </div>

        {/* Right Column: Action Controls + Audit Trail */}
        <div className="space-y-5">
          {/* Status Transition */}
          <form
            onSubmit={handleStatusUpdate}
            className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
          >
            <h2 className="text-sm font-bold text-slatecore-900">Update Status</h2>
            {ticket.allowed_next_statuses.length === 0 ? (
              <p className="text-xs text-slate-500">No further transitions available.</p>
            ) : (
              <>
                <select
                  value={nextStatus}
                  onChange={(e) => setNextStatus(e.target.value as ReportStatus)}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs outline-none focus:border-civic-500"
                >
                  {ticket.allowed_next_statuses.map((s) => (
                    <option key={s} value={s}>
                      Move to: {s.replace("_", " ")}
                    </option>
                  ))}
                </select>
                <textarea
                  rows={2}
                  value={statusNote}
                  onChange={(e) => setStatusNote(e.target.value)}
                  placeholder="Update note (required for Rejected / Reopened)..."
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs outline-none focus:border-civic-500"
                />
                <div className="flex items-center justify-between text-xs">
                  <label className="inline-flex items-center gap-1.5 text-slate-700">
                    <input
                      type="checkbox"
                      checked={isPublic}
                      onChange={(e) => setIsPublic(e.target.checked)}
                      className="accent-civic-600"
                    />
                    Visible to citizen
                  </label>
                </div>
                <div className="text-[11px] text-slate-500">
                  Optional evidence photo (e.g., repair proof):
                  <input
                    type="file"
                    accept="image/jpeg,image/png"
                    onChange={(e) => setEvidenceFile(e.target.files?.[0] ?? null)}
                    className="mt-1 block w-full text-xs"
                  />
                </div>
                <button
                  type="submit"
                  className="w-full rounded-xl bg-civic-600 px-4 py-2 text-xs font-semibold text-white hover:bg-civic-700"
                >
                  Apply Status Update
                </button>
              </>
            )}
          </form>

          {/* Department Assignment */}
          <form
            onSubmit={handleAssign}
            className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
          >
            <h2 className="text-sm font-bold text-slatecore-900">Assign Department</h2>
            <select
              value={deptSlug}
              onChange={(e) => setDeptSlug(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs outline-none focus:border-civic-500"
            >
              {departments.map((d) => (
                <option key={d.id} value={d.slug}>
                  {d.name}
                </option>
              ))}
            </select>
            <input
              value={assignReason}
              onChange={(e) => setAssignReason(e.target.value)}
              placeholder="Assignment reason (optional)"
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs outline-none focus:border-civic-500"
            />
            <button
              type="submit"
              className="w-full rounded-xl bg-slatecore-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slatecore-800"
            >
              Assign Department
            </button>
          </form>

          {/* Category Correction (Audited) */}
          <form
            onSubmit={handleCategorySave}
            className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
          >
            <h2 className="text-sm font-bold text-slatecore-900">Correct Category (Audited)</h2>
            <select
              value={editCat}
              onChange={(e) => setEditCat(e.target.value as IssueCategory)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs outline-none focus:border-civic-500"
            >
              {Object.entries(CATEGORY_LABELS).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
            <input
              required
              minLength={3}
              value={catReason}
              onChange={(e) => setCatReason(e.target.value)}
              placeholder="Reason for overriding category..."
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs outline-none focus:border-civic-500"
            />
            <button
              type="submit"
              className="w-full rounded-xl border border-civic-600 bg-civic-50 px-4 py-2 text-xs font-semibold text-civic-700 hover:bg-civic-100"
            >
              Save Override
            </button>
          </form>

          {/* Audit Logs */}
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <h2 className="text-sm font-bold text-slatecore-900">Audit Trail</h2>
            {ticket.audit_logs.length === 0 ? (
              <p className="mt-2 text-xs text-slate-500">No admin overrides recorded yet.</p>
            ) : (
              <ul className="mt-2 space-y-2 text-[11px] text-slate-600">
                {ticket.audit_logs.map((a) => (
                  <li key={a.id} className="rounded-lg bg-slate-50 p-2">
                    <div className="font-semibold text-slate-800">{a.action}</div>
                    <div className="text-slate-500">{new Date(a.created_at).toLocaleString()}</div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

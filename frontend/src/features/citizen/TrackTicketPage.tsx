import { useEffect, useState } from "react";
import { useParams, useSearchParams, useNavigate } from "react-router-dom";
import { AlertCircle, Clock, RotateCcw, Search } from "lucide-react";
import { api, ApiError, resolveMediaUrl } from "../../api/client";
import type { CitizenReportDetail } from "../../api/types";
import { AiModeBadge, CATEGORY_LABELS, SourceBadge, StatusBadge } from "../../components/Badges";

export function TrackTicketPage() {
  const { ticketCode: routeCode } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [codeInput, setCodeInput] = useState(routeCode ?? "");
  const [tokenInput, setTokenInput] = useState(searchParams.get("token") ?? "");
  const [report, setReport] = useState<CitizenReportDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [reopenReason, setReopenReason] = useState("");
  const [reopenFile, setReopenFile] = useState<File | null>(null);
  const [reopenBusy, setReopenBusy] = useState(false);
  const [reopenMsg, setReopenMsg] = useState<string | null>(null);

  const fetchTicket = async (code: string, token: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getReportByCode(code.trim().toUpperCase(), token.trim());
      setReport(data);
    } catch (err) {
      setReport(null);
      setError(
        err instanceof ApiError
          ? err.message
          : "Unable to load ticket. Verify both ticket code and tracking token."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!routeCode) return;
    const saved =
      searchParams.get("token") ||
      (() => {
        try {
          return localStorage.getItem(`civicsense_track_${routeCode.toUpperCase()}`) || "";
        } catch {
          return "";
        }
      })();
    setCodeInput(routeCode.toUpperCase());
    if (saved) {
      setTokenInput(saved);
      fetchTicket(routeCode, saved);
    }
  }, [routeCode, searchParams]);

  const handleLookup = (e: React.FormEvent) => {
    e.preventDefault();
    if (!codeInput.trim() || !tokenInput.trim()) {
      setError("Please enter both your Ticket ID and your private Tracking Token.");
      return;
    }
    navigate(`/track/${encodeURIComponent(codeInput.trim().toUpperCase())}?token=${encodeURIComponent(tokenInput.trim())}`);
  };

  const handleReopen = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!report || reopenReason.trim().length < 5) return;
    setReopenBusy(true);
    setReopenMsg(null);
    setError(null);
    try {
      const form = new FormData();
      form.append("reason", reopenReason.trim());
      if (reopenFile) form.append("evidence", reopenFile);
      await api.reopenReport(report.ticket_code, tokenInput.trim(), form);
      setReopenReason("");
      setReopenFile(null);
      setReopenMsg("Reopen request submitted. Municipal staff will review your evidence.");
      await fetchTicket(report.ticket_code, tokenInput.trim());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to submit reopen request.");
    } finally {
      setReopenBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <form
        onSubmit={handleLookup}
        className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
      >
        <h1 className="text-xl font-bold text-slatecore-900">Track Your Ticket</h1>
        <p className="mt-1 text-xs text-slate-600">
          Private tracking requires your Ticket ID and secret token issued when you submitted the
          report (or open your saved tracking URL directly).
        </p>

        <div className="mt-4 grid gap-3 sm:grid-cols-[180px_1fr_auto]">
          <input
            value={codeInput}
            onChange={(e) => setCodeInput(e.target.value)}
            placeholder="CS-2026-XXXXXX"
            className="rounded-xl border border-slate-300 px-3 py-2 font-mono text-sm uppercase outline-none focus:border-civic-500"
          />
          <input
            value={tokenInput}
            onChange={(e) => setTokenInput(e.target.value)}
            placeholder="Private tracking token"
            className="rounded-xl border border-slate-300 px-3 py-2 font-mono text-sm outline-none focus:border-civic-500"
          />
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-civic-600 px-4 py-2 text-sm font-semibold text-white hover:bg-civic-700 disabled:opacity-60"
          >
            <Search className="h-4 w-4" />
            {loading ? "Loading..." : "Lookup"}
          </button>
        </div>

        {error && (
          <div className="mt-3 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
            <AlertCircle className="h-4 w-4 shrink-0" />
            {error}
          </div>
        )}
      </form>

      {report && (
        <div className="space-y-5">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-mono text-lg font-bold text-slatecore-900">
                    {report.ticket_code}
                  </h2>
                  <StatusBadge status={report.status} />
                  <SourceBadge source={report.source} />
                </div>
                <p className="mt-1 text-sm text-slate-600">
                  {CATEGORY_LABELS[report.category] ?? report.category} ·{" "}
                  {report.location_label || `${report.latitude.toFixed(4)}, ${report.longitude.toFixed(4)}`}
                </p>
              </div>
              <div className="text-right text-xs text-slate-500">
                <div>Assigned department</div>
                <div className="font-semibold text-slate-800">
                  {report.department_name ?? "Pending Triage"}
                </div>
              </div>
            </div>

            {report.description && (
              <p className="mt-4 rounded-xl bg-slate-50 p-3 text-sm text-slate-700">
                {report.description}
              </p>
            )}

            {report.media.length > 0 && (
              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                {report.media.map((m) => (
                  <figure key={m.id} className="overflow-hidden rounded-xl border border-slate-200">
                    <img
                      src={resolveMediaUrl(m.url)}
                      alt={m.kind}
                      className="h-48 w-full object-cover"
                    />
                    <figcaption className="bg-slate-50 px-3 py-1.5 text-[11px] font-medium capitalize text-slate-600">
                      {m.kind.replace("_", " ")} (EXIF stripped)
                    </figcaption>
                  </figure>
                ))}
              </div>
            )}

            {report.latest_prediction && (
              <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-slate-800">Automated Triage Summary</span>
                  <AiModeBadge
                    mode={report.latest_prediction.mode}
                    modelVersion={report.latest_prediction.model_version}
                  />
                </div>
                <p className="mt-1.5 text-slate-600">{report.latest_prediction.summary}</p>
                {report.latest_prediction.confidence !== null && (
                  <p className="mt-1 text-slate-500">
                    Detection score:{" "}
                    <strong>{(report.latest_prediction.confidence * 100).toFixed(0)}%</strong>{" "}
                    (uncalibrated model score, not a probability guarantee)
                  </p>
                )}
              </div>
            )}
          </div>

          {/* Public-Safe Timeline */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="flex items-center gap-2 text-sm font-bold text-slatecore-900">
              <Clock className="h-4 w-4 text-civic-600" />
              Status Timeline
            </h3>
            <ol className="mt-4 space-y-4 border-l-2 border-civic-100 pl-4">
              {report.events.map((ev) => (
                <li key={ev.id} className="relative">
                  <span className="absolute -left-[22px] top-1 h-2.5 w-2.5 rounded-full bg-civic-500 ring-4 ring-white" />
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={ev.new_status} />
                    <span className="text-[11px] text-slate-500">
                      {new Date(ev.created_at).toLocaleString()} · {ev.actor_role}
                    </span>
                  </div>
                  {ev.note && <p className="mt-1 text-xs text-slate-700">{ev.note}</p>}
                  {ev.evidence_url && (
                    <img
                      src={resolveMediaUrl(ev.evidence_url)}
                      alt="Evidence"
                      className="mt-2 h-28 rounded-lg border border-slate-200 object-cover"
                    />
                  )}
                </li>
              ))}
            </ol>
          </div>

          {/* Citizen Reopen Request (only when resolved) */}
          {report.status === "resolved" && (
            <form
              onSubmit={handleReopen}
              className="space-y-3 rounded-2xl border border-orange-200 bg-orange-50/50 p-5"
            >
              <h3 className="flex items-center gap-2 text-sm font-bold text-orange-900">
                <RotateCcw className="h-4 w-4" />
                Issue not resolved? Request Reopening
              </h3>
              <textarea
                rows={2}
                required
                minLength={5}
                value={reopenReason}
                onChange={(e) => setReopenReason(e.target.value)}
                placeholder="Explain why this issue needs to be reopened (min 5 chars)..."
                className="w-full rounded-xl border border-orange-200 bg-white px-3 py-2 text-sm outline-none focus:border-orange-400"
              />
              <input
                type="file"
                accept="image/jpeg,image/png"
                onChange={(e) => setReopenFile(e.target.files?.[0] ?? null)}
                className="block text-xs text-slate-600"
              />
              <button
                type="submit"
                disabled={reopenBusy}
                className="rounded-xl bg-orange-600 px-4 py-2 text-xs font-semibold text-white hover:bg-orange-700 disabled:opacity-60"
              >
                {reopenBusy ? "Submitting..." : "Submit Reopen Request"}
              </button>
              {reopenMsg && <p className="text-xs font-medium text-emerald-700">{reopenMsg}</p>}
            </form>
          )}
        </div>
      )}
    </div>
  );
}

import type { IssueCategory, ReportStatus } from "../api/types";

export const CATEGORY_LABELS: Record<IssueCategory | string, string> = {
  pothole: "Pothole / Road Damage",
  garbage: "Overflowing Bin / Waste",
  streetlight: "Broken Streetlight",
  water_leak: "Water Leak / Drainage",
  other: "Other / Unsure",
};

const STATUS_STYLES: Record<ReportStatus, string> = {
  submitted: "bg-slate-100 text-slate-700 border-slate-200",
  under_review: "bg-amber-50 text-amber-800 border-amber-200",
  assigned: "bg-sky-50 text-sky-800 border-sky-200",
  in_progress: "bg-indigo-50 text-indigo-800 border-indigo-200",
  resolved: "bg-emerald-50 text-emerald-800 border-emerald-200",
  rejected: "bg-rose-50 text-rose-800 border-rose-200",
  reopened: "bg-orange-50 text-orange-800 border-orange-200",
};

export function StatusBadge({ status }: { status: ReportStatus | string }) {
  const cls = STATUS_STYLES[status as ReportStatus] ?? "bg-slate-100 text-slate-700 border-slate-200";
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${cls}`}
    >
      {status.replace("_", " ")}
    </span>
  );
}

export function AiModeBadge({ mode, modelVersion }: { mode: "mock" | "real"; modelVersion?: string }) {
  const isMock = mode === "mock";
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide ${
        isMock
          ? "border-purple-200 bg-purple-50 text-purple-800"
          : "border-teal-200 bg-teal-50 text-teal-800"
      }`}
      title={
        isMock
          ? "Simulated adapter output for MVP/CI — not a real computer vision model."
          : `Real model inference (${modelVersion ?? "cv"})`
      }
    >
      <span className={`h-1.5 w-1.5 rounded-full ${isMock ? "bg-purple-500" : "bg-teal-500"}`} />
      {isMock ? "Mock AI" : "Real CV"}
      {modelVersion ? ` · ${modelVersion}` : ""}
    </span>
  );
}

export function SourceBadge({ source }: { source: string }) {
  if (source !== "synthetic_seed") return null;
  return (
    <span className="inline-flex items-center rounded-full border border-dashed border-slate-300 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-600">
      Synthetic Seed
    </span>
  );
}

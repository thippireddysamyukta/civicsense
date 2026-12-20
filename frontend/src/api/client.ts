import type {
  AdminReportDetail,
  AdminReportSummary,
  AdminStats,
  CitizenReportDetail,
  Department,
  DuplicateCandidate,
  DuplicateReviewState,
  GeoFeatureCollection,
  IssueCategory,
  NearbySummary,
  PaginatedResponse,
  ReportCreateResponse,
  ReportStatus,
  StatusEvent,
  UserProfile,
} from "./types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1").replace(
  /\/$/,
  ""
);

export const API_ORIGIN = API_BASE.replace(/\/api\/v1$/, "");

export function resolveMediaUrl(pathOrUrl: string): string {
  if (pathOrUrl.startsWith("http://") || pathOrUrl.startsWith("https://")) {
    return pathOrUrl;
  }
  return `${API_ORIGIN}${pathOrUrl}`;
}

export class ApiError extends Error {
  status: number;
  code: string;
  constructor(message: string, status: number, code = "api_error") {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: "include",
  });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    let code = "http_error";
    try {
      const body = await res.json();
      if (body?.error?.message) msg = body.error.message;
      if (body?.error?.code) code = body.error.code;
    } catch {
      // Non-JSON error body
    }
    throw new ApiError(msg, res.status, code);
  }
  return res.json() as Promise<T>;
}

export const api = {
  // Auth
  login: (email: string, password: string) =>
    request<{ user: UserProfile; access_token: string }>("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    }),
  logout: () => request<{ status: string }>("/auth/logout", { method: "POST" }),
  me: () => request<UserProfile>("/auth/me"),

  // Citizen
  nearbySummary: (lat: number, lon: number, radiusM = 50) =>
    request<NearbySummary>(
      `/reports/nearby-summary?lat=${lat.toFixed(6)}&lon=${lon.toFixed(6)}&radius_m=${radiusM}`
    ),
  createReport: (formData: FormData, idempotencyKey?: string) =>
    request<ReportCreateResponse>("/reports", {
      method: "POST",
      headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : undefined,
      body: formData,
    }),
  getReportByCode: (ticketCode: string, trackingToken: string) =>
    request<CitizenReportDetail>(`/reports/${encodeURIComponent(ticketCode)}`, {
      headers: { "X-Tracking-Token": trackingToken },
    }),
  reopenReport: (ticketCode: string, trackingToken: string, formData: FormData) =>
    request<StatusEvent>(`/reports/${encodeURIComponent(ticketCode)}/reopen-request`, {
      method: "POST",
      headers: { "X-Tracking-Token": trackingToken },
      body: formData,
    }),

  // Admin
  getStats: () => request<AdminStats>("/admin/stats"),
  getDepartments: () => request<Department[]>("/admin/departments"),
  listAdminReports: (params: Record<string, string | number | boolean | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    return request<PaginatedResponse<AdminReportSummary>>(`/admin/reports?${qs.toString()}`);
  },
  getAdminReport: (id: string) => request<AdminReportDetail>(`/admin/reports/${id}`),
  updateCategory: (id: string, category: IssueCategory, reason: string) =>
    request<AdminReportDetail>(`/admin/reports/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ category, reason }),
    }),
  assignDepartment: (id: string, departmentSlug: string, reason: string) =>
    request<AdminReportDetail>(`/admin/reports/${id}/assignment`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ department_slug: departmentSlug, reason }),
    }),
  updateStatus: (id: string, formData: FormData) =>
    request<StatusEvent>(`/admin/reports/${id}/status`, {
      method: "PATCH",
      body: formData,
    }),
  reviewDuplicate: (reportId: string, dupId: string, reviewState: DuplicateReviewState) =>
    request<DuplicateCandidate>(`/admin/reports/${reportId}/duplicates/${dupId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ review_state: reviewState }),
    }),
  retryAnalysis: (reportId: string) =>
    request<{ status: string }>(`/admin/reports/${reportId}/retry-analysis`, {
      method: "POST",
    }),
  getMapGeoJson: (params: { bbox?: string; status?: ReportStatus | ""; category?: IssueCategory | "" }) => {
    const qs = new URLSearchParams();
    if (params.bbox) qs.set("bbox", params.bbox);
    if (params.status) qs.set("status", params.status);
    if (params.category) qs.set("category", params.category);
    return request<GeoFeatureCollection>(`/admin/map?${qs.toString()}`);
  },
};

export type IssueCategory = "pothole" | "garbage" | "streetlight" | "water_leak" | "other";

export type ReportStatus =
  | "submitted"
  | "under_review"
  | "assigned"
  | "in_progress"
  | "resolved"
  | "rejected"
  | "reopened";

export type DuplicateReviewState = "candidate" | "confirmed" | "dismissed";

export interface UserProfile {
  id: string;
  email: string | null;
  role: string;
  display_name: string;
}

export interface Department {
  id: string;
  slug: string;
  name: string;
  description: string;
  supported_categories: string[];
}

export interface MediaItem {
  id: string;
  kind: string;
  mime_type: string;
  width: number;
  height: number;
  size_bytes: number;
  url: string;
  created_at: string;
}

export interface PredictionBox {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  label: string;
  confidence: number;
}

export interface Prediction {
  id: string;
  status: string;
  mode: "mock" | "real";
  model_version: string;
  suggested_category: string | null;
  label: string | null;
  confidence: number | null;
  needs_review: boolean;
  summary: string | null;
  boxes: PredictionBox[];
  inference_ms: number | null;
  error_code: string | null;
  disclaimer: string;
  created_at: string;
  completed_at: string | null;
}

export interface StatusEvent {
  id: string;
  actor_role: string;
  old_status: string | null;
  new_status: ReportStatus;
  note: string;
  is_public: boolean;
  evidence_url: string | null;
  created_at: string;
}

export interface Assignment {
  id: string;
  department: Department;
  assigned_via: string;
  reason: string;
  assigned_at: string;
}

export interface ReportCreateResponse {
  id: string;
  ticket_code: string;
  tracking_token: string;
  tracking_path: string;
  status: ReportStatus;
  category: IssueCategory;
  department: Department | null;
  message: string;
}

export interface CitizenReportDetail {
  id: string;
  ticket_code: string;
  category: IssueCategory;
  user_category: IssueCategory;
  ai_suggested_category: string | null;
  description: string;
  location_label: string;
  latitude: number;
  longitude: number;
  location_accuracy_m: number | null;
  status: ReportStatus;
  department_name: string | null;
  source: "citizen" | "synthetic_seed";
  media: MediaItem[];
  latest_prediction: Prediction | null;
  events: StatusEvent[];
  created_at: string;
  updated_at: string;
}

export interface AdminReportSummary {
  id: string;
  ticket_code: string;
  category: IssueCategory;
  user_category: IssueCategory;
  ai_suggested_category: string | null;
  status: ReportStatus;
  source: "citizen" | "synthetic_seed";
  location_label: string;
  latitude: number;
  longitude: number;
  department_slug: string | null;
  department_name: string | null;
  needs_review: boolean;
  ai_confidence: number | null;
  ai_mode: "mock" | "real" | null;
  duplicate_count: number;
  created_at: string;
  updated_at: string;
}

export interface DuplicateCandidate {
  id: string;
  canonical_id: string;
  canonical_ticket_code: string;
  canonical_status: string;
  canonical_category: string;
  canonical_location_label: string;
  canonical_description: string;
  distance_m: number;
  similarity_score: number;
  match_signals: {
    spatial_score?: number;
    category_match?: boolean;
    text_similarity?: number;
    phash_distance?: number | null;
    reasons?: string[];
  };
  review_state: DuplicateReviewState;
  reviewed_at: string | null;
}

export interface AuditLog {
  id: string;
  action: string;
  entity_type: string;
  before_state: Record<string, unknown> | null;
  after_state: Record<string, unknown> | null;
  created_at: string;
}

export interface AdminReportDetail extends CitizenReportDetail {
  assignments: Assignment[];
  duplicates: DuplicateCandidate[];
  audit_logs: AuditLog[];
  allowed_next_statuses: ReportStatus[];
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface NearbySummary {
  radius_meters: number;
  open_count: number;
  categories: Record<string, number>;
  message: string;
}

export interface AdminStats {
  total: number;
  by_status: Record<string, number>;
  by_category: Record<string, number>;
  by_source: Record<string, number>;
  needs_review_count: number;
  pending_duplicates_count: number;
  vision_backend: string;
  llm_enabled: boolean;
}

export interface GeoFeatureCollection {
  type: "FeatureCollection";
  features: Array<{
    type: "Feature";
    geometry: { type: "Point"; coordinates: [number, number] };
    properties: {
      id: string;
      ticket_code: string;
      category: IssueCategory;
      status: ReportStatus;
      source: string;
      location_label: string;
      department_name: string | null;
      created_at: string;
    };
  }>;
}

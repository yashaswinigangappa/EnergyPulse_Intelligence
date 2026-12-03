export type UserRole = "admin" | "analyst" | "customer";

export interface User {
  user_id: number;
  name: string;
  email: string;
  role: UserRole;
}

export interface AuthResponse {
  user: User;
  token: string;
}

export interface FeedbackItem {
  feedback_id: number;
  feedback_text: string;
  source: string;
  state: string;
  district: string;
  issue_category: string | null;
  submitted_at: string;
  sentiment?: "positive" | "negative" | "neutral" | null;
  confidence?: number | null;
  model_version?: string | null;
  analyzed_at?: string | null;
}

export interface PredictionResult {
  result_id?: number;
  sentiment: "positive" | "negative" | "neutral";
  confidence?: number;
  sentiment_confidence?: number;
  sentiment_probabilities: Record<string, number>;
  predicted_issue_category?: string;
  issue_category?: string;
  issue_confidence: number;
  issue_probabilities?: Record<string, number>;
  model_version: string;
}

export interface DashboardKpis {
  total_feedback: number;
  synthetic_count: number;
  real_count: number;
  positive_count: number;
  negative_count: number;
  neutral_count: number;
  unanalyzed_count: number;
  avg_confidence: number | null;
}

export interface SentimentTrendPoint {
  date: string;
  positive: number;
  negative: number;
  neutral: number;
  total: number;
}

export interface IssueBreakdown {
  issue_category: string;
  total: number;
  positive: number;
  negative: number;
  neutral: number;
  avg_confidence: number | null;
}

export interface DashboardResponse {
  kpis: DashboardKpis;
  sentiment_distribution: Array<{ sentiment: string; count: number }>;
  issue_distribution: Array<{ issue_category: string; count: number }>;
  trends: SentimentTrendPoint[];
  location_summary: Array<{ state: string; district: string; total: number; negative_count: number }>;
  recent_feedback: FeedbackItem[];
  disclaimer: string;
}

export interface PaginationMeta {
  page: number;
  per_page: number;
  total: number;
  total_pages: number;
}

export interface FeedbackListResponse {
  items: FeedbackItem[];
  pagination: PaginationMeta;
}

export interface FeedbackDetailResponse {
  feedback: FeedbackItem;
  predictions: Array<{
    result_id: number;
    sentiment: "positive" | "negative" | "neutral";
    confidence: number;
    model_version: string;
    analyzed_at: string;
  }>;
}

export interface UploadResponse {
  mode: "preview" | "commit";
  filename: string;
  columns: string[];
  summary: {
    total_rows: number;
    valid_rows: number;
    invalid_rows: number;
    duplicate_rows: number;
    inserted_rows: number;
  };
  preview_rows: Array<{
    row_number: number;
    status: "valid" | "invalid" | "duplicate";
    feedback_text?: string;
    source?: string;
    state?: string;
    district?: string;
    issue_category?: string | null;
    reason?: string;
    errors?: string[];
  }>;
  errors: Array<{ row_number: number; errors: string[] }>;
  duplicates: Array<{ row_number: number; reason: string }>;
  job_id: number | null;
}

export interface ProcessingJob {
  job_id: number;
  job_type: string;
  job_status: "pending" | "running" | "completed" | "failed";
  started_at: string | null;
  completed_at: string | null;
  records_processed: number;
  error_message: string | null;
}

export interface ReportFilters {
  date_from?: string;
  date_to?: string;
  state?: string;
  district?: string;
  sentiment?: string;
  issue_category?: string;
  source?: string;
  search?: string;
  page?: number;
  per_page?: number;
}

export interface ReportsResponse {
  summary: {
    total: number;
    positive: number;
    negative: number;
    neutral: number;
  };
  items: FeedbackItem[];
  pagination: PaginationMeta;
  filters: ReportFilters;
}

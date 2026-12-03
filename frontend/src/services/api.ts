import type {
  AuthResponse,
  DashboardResponse,
  FeedbackDetailResponse,
  FeedbackListResponse,
  IssueBreakdown,
  PredictionResult,
  ProcessingJob,
  ReportFilters,
  ReportsResponse,
  SentimentTrendPoint,
  UploadResponse,
  User,
} from "../types/api";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") || "";
export const AUTH_STORAGE_KEY = "ep_auth_token";

export class ApiClientError extends Error {
  status: number;
  code: string;
  details?: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(AUTH_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(AUTH_STORAGE_KEY, token);
    } else {
      localStorage.removeItem(AUTH_STORAGE_KEY);
    }
  } catch {
    // Ignore storage quota errors in restricted environments
  }
}

function buildQuery(params: Record<string, string | number | undefined>): string {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== "") {
      sp.set(k, String(v).trim());
    }
  });
  const qs = sp.toString();
  return qs ? `?${qs}` : "";
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  const contentType = res.headers.get("content-type") || "";

  if (!res.ok) {
    let code = "REQUEST_ERROR";
    let message = `Request failed (${res.status})`;
    let details: unknown;
    if (contentType.includes("application/json")) {
      const data = await res.json().catch(() => null);
      if (data?.error) {
        code = data.error.code || code;
        message = data.error.message || message;
        details = data.error.details;
      }
    }
    throw new ApiClientError(res.status, code, message, details);
  }

  return (await res.json()) as T;
}

export const authApi = {
  register(payload: { name: string; email: string; password: string }): Promise<AuthResponse> {
    return request<AuthResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  login(payload: { email: string; password: string }): Promise<AuthResponse> {
    return request<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  logout(): Promise<{ message: string }> {
    return request<{ message: string }>("/api/auth/logout", { method: "POST" });
  },
  me(): Promise<{ user: User }> {
    return request<{ user: User }>("/api/auth/me");
  },
};

export const feedbackApi = {
  submit(payload: {
    feedback_text: string;
    state: string;
    district: string;
    issue_category?: string;
  }): Promise<{
    feedback: {
      feedback_id: number;
      feedback_text: string;
      source: string;
      state: string;
      district: string;
      issue_category: string | null;
      submitted_at: string;
    };
    prediction: PredictionResult;
    disclaimer: string;
  }> {
    return request("/api/feedback", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  analyze(feedback_text: string): Promise<{ prediction: PredictionResult; disclaimer: string }> {
    return request("/api/analyze", {
      method: "POST",
      body: JSON.stringify({ feedback_text }),
    });
  },
  list(filters: ReportFilters): Promise<FeedbackListResponse> {
    const qs = buildQuery(filters as Record<string, string | number | undefined>);
    return request<FeedbackListResponse>(`/api/feedback${qs}`);
  },
  detail(id: number): Promise<FeedbackDetailResponse> {
    return request<FeedbackDetailResponse>(`/api/feedback/${id}`);
  },
};

export const analyticsApi = {
  dashboard(): Promise<DashboardResponse> {
    return request<DashboardResponse>("/api/dashboard");
  },
  sentimentTrends(filters: ReportFilters = {}): Promise<{
    trends: SentimentTrendPoint[];
    disclaimer: string;
  }> {
    const qs = buildQuery(filters as Record<string, string | number | undefined>);
    return request(`/api/sentiment-trends${qs}`);
  },
  issues(filters: ReportFilters = {}): Promise<{
    issues: IssueBreakdown[];
    disclaimer: string;
  }> {
    const qs = buildQuery(filters as Record<string, string | number | undefined>);
    return request(`/api/issues${qs}`);
  },
};

export const uploadApi = {
  uploadCsv(file: File, mode: "preview" | "commit"): Promise<UploadResponse> {
    const form = new FormData();
    form.append("file", file);
    form.append("mode", mode);
    return request<UploadResponse>(`/api/upload?mode=${mode}`, {
      method: "POST",
      body: form,
    });
  },
  history(): Promise<{ history: ProcessingJob[] }> {
    return request<{ history: ProcessingJob[] }>("/api/upload/history");
  },
};

export const jobsApi = {
  triggerSqoopImport(): Promise<{ job: ProcessingJob; message: string }> {
    return request("/api/sqoop/import", { method: "POST" });
  },
  analyzePending(): Promise<{ job_id: number; records_processed: number }> {
    return request("/api/jobs/analyze-pending", { method: "POST" });
  },
  getJob(jobId: number): Promise<{ job: ProcessingJob }> {
    return request(`/api/jobs/${jobId}`);
  },
  listJobs(): Promise<{ jobs: ProcessingJob[] }> {
    return request("/api/jobs");
  },
};

export const reportsApi = {
  getReports(filters: ReportFilters): Promise<ReportsResponse> {
    const qs = buildQuery(filters as Record<string, string | number | undefined>);
    return request<ReportsResponse>(`/api/reports${qs}`);
  },
  async exportReport(format: "csv" | "pdf", filters: ReportFilters): Promise<Blob> {
    const token = getStoredToken();
    const headers = new Headers({ "Content-Type": "application/json" });
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
    const res = await fetch(`${API_BASE}/api/reports/export`, {
      method: "POST",
      headers,
      body: JSON.stringify({ format, ...filters }),
    });
    if (!res.ok) {
      throw new ApiClientError(res.status, "EXPORT_FAILED", `Export failed (${res.status})`);
    }
    return await res.blob();
  },
};

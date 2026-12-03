import React, { useCallback, useEffect, useState } from "react";
import { Download, FileText } from "lucide-react";
import { ApiClientError, reportsApi } from "../services/api";
import type { ReportFilters, ReportsResponse } from "../types/api";
import {
  EmptyState,
  ErrorAlert,
  LoadingState,
  SentimentBadge,
  SourceBadge,
} from "../components/StatusState";

const ISSUES = [
  "power interruption",
  "billing",
  "voltage fluctuation",
  "supply quality",
  "customer service",
  "renewable energy",
  "electricity pricing",
  "other",
];

export const ReportsPage: React.FC = () => {
  const [filters, setFilters] = useState<ReportFilters>({ page: 1, per_page: 20 });
  const [report, setReport] = useState<ReportsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState<"csv" | "pdf" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadReports = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await reportsApi.getReports(filters);
      setReport(res);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load reports.");
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  const handleExport = async (format: "csv" | "pdf") => {
    setError(null);
    setExporting(format);
    try {
      const blob = await reportsApi.exportReport(format, filters);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `energypulse_report.${format}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Report export failed.");
    } finally {
      setExporting(null);
    }
  };

  const updateFilter = (key: keyof ReportFilters, value: string) => {
    setFilters((prev) => ({
      ...prev,
      page: 1,
      [key]: value || undefined,
    }));
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Reports &amp; Exports</h1>
          <p className="mt-1 text-sm text-slate-600">
            Filter stored sentiment and issue records and export live CSV or PDF reports.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            disabled={exporting !== null}
            onClick={() => handleExport("csv")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-100 disabled:opacity-50"
          >
            <Download className="h-3.5 w-3.5" />
            {exporting === "csv" ? "Exporting..." : "Export CSV"}
          </button>
          <button
            type="button"
            disabled={exporting !== null}
            onClick={() => handleExport("pdf")}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
          >
            <FileText className="h-3.5 w-3.5" />
            {exporting === "pdf" ? "Generating PDF..." : "Export PDF"}
          </button>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
        <input
          type="date"
          value={filters.date_from || ""}
          onChange={(e) => updateFilter("date_from", e.target.value)}
          aria-label="Start date"
          className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs"
        />
        <input
          type="date"
          value={filters.date_to || ""}
          onChange={(e) => updateFilter("date_to", e.target.value)}
          aria-label="End date"
          className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs"
        />
        <input
          type="text"
          value={filters.state || ""}
          onChange={(e) => updateFilter("state", e.target.value)}
          placeholder="State (exact)"
          className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs"
        />
        <select
          value={filters.sentiment || ""}
          onChange={(e) => updateFilter("sentiment", e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs"
        >
          <option value="">All Sentiments</option>
          <option value="positive">Positive</option>
          <option value="negative">Negative</option>
          <option value="neutral">Neutral</option>
        </select>
        <select
          value={filters.issue_category || ""}
          onChange={(e) => updateFilter("issue_category", e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs"
        >
          <option value="">All Issues</option>
          {ISSUES.map((i) => (
            <option key={i} value={i}>
              {i}
            </option>
          ))}
        </select>
        <select
          value={filters.source || ""}
          onChange={(e) => updateFilter("source", e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs"
        >
          <option value="">All Sources</option>
          <option value="web_portal">web_portal</option>
          <option value="csv_upload">csv_upload</option>
          <option value="public_dataset">public_dataset</option>
          <option value="synthetic">synthetic</option>
        </select>
      </div>

      {error && <ErrorAlert message={error} onRetry={loadReports} />}
      {loading && <LoadingState label="Generating report view..." />}

      {!loading && !error && report && (
        <>
          <div className="grid gap-3 sm:grid-cols-4">
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Matching Records</div>
              <div className="mt-1 text-xl font-bold text-slate-900">{report.summary.total}</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Positive</div>
              <div className="mt-1 text-xl font-bold text-emerald-700">{report.summary.positive}</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Neutral</div>
              <div className="mt-1 text-xl font-bold text-sky-700">{report.summary.neutral}</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Negative</div>
              <div className="mt-1 text-xl font-bold text-rose-700">{report.summary.negative}</div>
            </div>
          </div>

          {report.items.length === 0 ? (
            <EmptyState
              title="No matching rows for this report filter"
              subtitle="Adjust date range, location, sentiment, or source filters."
            />
          ) : (
            <div className="rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-900 text-slate-100">
                    <tr>
                      <th className="px-4 py-3">ID</th>
                      <th className="px-4 py-3">Feedback</th>
                      <th className="px-4 py-3">Location</th>
                      <th className="px-4 py-3">Issue</th>
                      <th className="px-4 py-3">Sentiment</th>
                      <th className="px-4 py-3">Source</th>
                      <th className="px-4 py-3">Date</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {report.items.map((r) => (
                      <tr key={r.feedback_id}>
                        <td className="px-4 py-2.5 font-mono">#{r.feedback_id}</td>
                        <td className="px-4 py-2.5 max-w-md">{r.feedback_text}</td>
                        <td className="px-4 py-2.5 whitespace-nowrap">
                          {r.district}, {r.state}
                        </td>
                        <td className="px-4 py-2.5 capitalize">{r.issue_category || "unspecified"}</td>
                        <td className="px-4 py-2.5">
                          <SentimentBadge sentiment={r.sentiment} />
                        </td>
                        <td className="px-4 py-2.5">
                          <SourceBadge source={r.source} />
                        </td>
                        <td className="px-4 py-2.5 whitespace-nowrap text-slate-500">
                          {r.submitted_at}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};

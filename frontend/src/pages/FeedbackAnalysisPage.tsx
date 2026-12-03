import React, { useCallback, useEffect, useState } from "react";
import { Search, X } from "lucide-react";
import { ApiClientError, feedbackApi } from "../services/api";
import type { FeedbackDetailResponse, FeedbackItem, PaginationMeta } from "../types/api";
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

export const FeedbackAnalysisPage: React.FC = () => {
  const [items, setItems] = useState<FeedbackItem[]>([]);
  const [pagination, setPagination] = useState<PaginationMeta>({
    page: 1,
    per_page: 15,
    total: 0,
    total_pages: 1,
  });
  const [search, setSearch] = useState("");
  const [sentiment, setSentiment] = useState("");
  const [issueCategory, setIssueCategory] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [page, setPage] = useState(1);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [detail, setDetail] = useState<FeedbackDetailResponse | null>(null);

  const loadItems = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await feedbackApi.list({
        page,
        per_page: 15,
        search: search || undefined,
        sentiment: sentiment || undefined,
        issue_category: issueCategory || undefined,
        state: stateFilter || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      });
      setItems(res.items);
      setPagination(res.pagination);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load feedback list.");
    } finally {
      setLoading(false);
    }
  }, [page, search, sentiment, issueCategory, stateFilter, dateFrom, dateTo]);

  useEffect(() => {
    loadItems();
  }, [loadItems]);

  const openDetail = async (id: number) => {
    try {
      const res = await feedbackApi.detail(id);
      setDetail(res);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load feedback detail.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Feedback Analysis</h1>
        <p className="mt-1 text-sm text-slate-600">
          Search and filter stored feedback records with sentiment predictions, confidence scores, and
          provenance tags.
        </p>
      </div>

      {/* Filter bar */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
        <div className="lg:col-span-2 relative">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
            placeholder="Search feedback text..."
            className="w-full rounded-lg border border-slate-300 pl-9 pr-3 py-2 text-xs text-slate-900 focus:border-sky-500 focus:outline-none"
          />
        </div>

        <select
          value={sentiment}
          onChange={(e) => {
            setPage(1);
            setSentiment(e.target.value);
          }}
          className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900"
        >
          <option value="">All Sentiments</option>
          <option value="positive">Positive</option>
          <option value="negative">Negative</option>
          <option value="neutral">Neutral</option>
        </select>

        <select
          value={issueCategory}
          onChange={(e) => {
            setPage(1);
            setIssueCategory(e.target.value);
          }}
          className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900"
        >
          <option value="">All Issues</option>
          {ISSUES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>

        <input
          type="text"
          value={stateFilter}
          onChange={(e) => {
            setPage(1);
            setStateFilter(e.target.value);
          }}
          placeholder="State (exact)"
          className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs text-slate-900"
        />

        <div className="flex gap-1.5">
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => {
              setPage(1);
              setDateFrom(e.target.value);
            }}
            aria-label="Date from"
            className="w-1/2 rounded-lg border border-slate-300 px-2 py-2 text-xs text-slate-900"
          />
          <input
            type="date"
            value={dateTo}
            onChange={(e) => {
              setPage(1);
              setDateTo(e.target.value);
            }}
            aria-label="Date to"
            className="w-1/2 rounded-lg border border-slate-300 px-2 py-2 text-xs text-slate-900"
          />
        </div>
      </div>

      {error && <ErrorAlert message={error} onRetry={loadItems} />}
      {loading && <LoadingState label="Fetching feedback records..." />}

      {!loading && !error && items.length === 0 && (
        <EmptyState
          title="No matching feedback records"
          subtitle="Try clearing one or more filters to view stored feedback."
        />
      )}

      {!loading && items.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-900 text-slate-100">
                <tr>
                  <th className="px-4 py-3 font-semibold">ID</th>
                  <th className="px-4 py-3 font-semibold">Feedback</th>
                  <th className="px-4 py-3 font-semibold">Location</th>
                  <th className="px-4 py-3 font-semibold">Issue</th>
                  <th className="px-4 py-3 font-semibold">Sentiment</th>
                  <th className="px-4 py-3 font-semibold">Confidence</th>
                  <th className="px-4 py-3 font-semibold">Source</th>
                  <th className="px-4 py-3 font-semibold">Submitted</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((row) => (
                  <tr
                    key={row.feedback_id}
                    onClick={() => openDetail(row.feedback_id)}
                    className="cursor-pointer hover:bg-sky-50/50"
                  >
                    <td className="px-4 py-3 font-mono text-slate-600">#{row.feedback_id}</td>
                    <td className="px-4 py-3 text-slate-900 max-w-md">{row.feedback_text}</td>
                    <td className="px-4 py-3 text-slate-700 whitespace-nowrap">
                      {row.district}, {row.state}
                    </td>
                    <td className="px-4 py-3 capitalize text-slate-700 whitespace-nowrap">
                      {row.issue_category || "unspecified"}
                    </td>
                    <td className="px-4 py-3">
                      <SentimentBadge sentiment={row.sentiment} />
                    </td>
                    <td className="px-4 py-3 font-mono text-slate-700">
                      {row.confidence != null ? `${(row.confidence * 100).toFixed(1)}%` : "-"}
                    </td>
                    <td className="px-4 py-3">
                      <SourceBadge source={row.source} />
                    </td>
                    <td className="px-4 py-3 text-slate-500 whitespace-nowrap">
                      {row.submitted_at}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3 text-xs text-slate-600">
            <span>
              Showing page {pagination.page} of {pagination.total_pages} ({pagination.total} records)
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="rounded border border-slate-300 px-3 py-1 font-medium disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={page >= pagination.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="rounded border border-slate-300 px-3 py-1 font-medium disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}

      {detail && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4">
          <div className="w-full max-w-xl rounded-2xl bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <h3 className="text-base font-bold text-slate-900">
                Feedback #{detail.feedback.feedback_id}
              </h3>
              <button
                type="button"
                onClick={() => setDetail(null)}
                className="rounded p-1 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="mt-4 text-sm text-slate-800">{detail.feedback.feedback_text}</p>
            <div className="mt-3 flex flex-wrap gap-2 text-xs text-slate-600">
              <SourceBadge source={detail.feedback.source} />
              <span>
                {detail.feedback.district}, {detail.feedback.state}
              </span>
              <span>• Issue: {detail.feedback.issue_category || "unspecified"}</span>
            </div>

            <h4 className="mt-5 text-xs font-semibold uppercase tracking-wide text-slate-500">
              Prediction History ({detail.predictions.length})
            </h4>
            <div className="mt-2 space-y-2">
              {detail.predictions.map((p) => (
                <div
                  key={p.result_id}
                  className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                >
                  <SentimentBadge sentiment={p.sentiment} />
                  <span className="font-mono">{(p.confidence * 100).toFixed(1)}%</span>
                  <span className="font-mono text-slate-500">{p.model_version}</span>
                  <span className="text-slate-500">{p.analyzed_at}</span>
                </div>
              ))}
              {detail.predictions.length === 0 && (
                <p className="text-xs text-slate-500">No predictions recorded yet.</p>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

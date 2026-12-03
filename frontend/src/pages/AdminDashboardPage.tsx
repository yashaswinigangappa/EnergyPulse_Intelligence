import React, { useCallback, useEffect, useState } from "react";
import { RefreshCw, Sparkles } from "lucide-react";
import { analyticsApi, ApiClientError, jobsApi } from "../services/api";
import { useAuth } from "../hooks/useAuth";
import type { DashboardResponse } from "../types/api";
import {
  EmptyState,
  ErrorAlert,
  LoadingState,
  SentimentBadge,
  SourceBadge,
} from "../components/StatusState";
import { KpiCards } from "../dashboard/KpiCards";
import {
  IssueBarChart,
  SentimentDoughnutChart,
  SentimentTrendChart,
} from "../dashboard/Charts";

export const AdminDashboardPage: React.FC = () => {
  const { user } = useAuth();
  const [data, setData] = useState<DashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [scoring, setScoring] = useState(false);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await analyticsApi.dashboard();
      setData(res);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load dashboard data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const handleScorePending = async () => {
    setScoring(true);
    setError(null);
    try {
      await jobsApi.analyzePending();
      await loadDashboard();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Batch scoring failed.");
    } finally {
      setScoring(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Energy Intelligence Dashboard</h1>
          <p className="mt-1 text-sm text-slate-600">
            Live metrics computed directly from stored feedback and ML prediction tables in MySQL.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          {user?.role === "admin" && data && data.kpis.unanalyzed_count > 0 && (
            <button
              type="button"
              onClick={handleScorePending}
              disabled={scoring}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-60"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {scoring ? "Scoring..." : `Score ${data.kpis.unanalyzed_count} Pending Rows`}
            </button>
          )}
          <button
            type="button"
            onClick={loadDashboard}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {error && <ErrorAlert message={error} onRetry={loadDashboard} />}
      {loading && <LoadingState label="Loading real-time KPIs and Chart.js analytics..." />}

      {!loading && !error && data && data.kpis.total_feedback === 0 && (
        <EmptyState
          title="No feedback records available yet"
          subtitle="Submit customer feedback or import a CSV dataset to populate dashboard charts."
        />
      )}

      {!loading && data && data.kpis.total_feedback > 0 && (
        <>
          <KpiCards kpis={data.kpis} />

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="text-sm font-semibold text-slate-900">Sentiment Distribution</h2>
              <p className="text-xs text-slate-500 mb-3">Latest ML predictions per stored record</p>
              <SentimentDoughnutChart data={data.sentiment_distribution} />
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="text-sm font-semibold text-slate-900">Feedback by Issue Category</h2>
              <p className="text-xs text-slate-500 mb-3">Volume across the 8 grid issue categories</p>
              <IssueBarChart data={data.issue_distribution} />
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="text-sm font-semibold text-slate-900">Sentiment Trend Over Time</h2>
            <p className="text-xs text-slate-500 mb-3">Daily positive, neutral, and negative counts</p>
            <SentimentTrendChart trends={data.trends} />
          </div>

          <div className="grid gap-6 lg:grid-cols-5">
            <div className="lg:col-span-2 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="text-sm font-semibold text-slate-900 mb-3">Location Summary</h2>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2 pr-2 font-semibold">State / District</th>
                      <th className="py-2 px-2 text-right font-semibold">Total</th>
                      <th className="py-2 pl-2 text-right font-semibold">Negative</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.location_summary.map((loc) => (
                      <tr key={`${loc.state}-${loc.district}`}>
                        <td className="py-2 pr-2 font-medium text-slate-800">
                          {loc.district}, <span className="text-slate-500">{loc.state}</span>
                        </td>
                        <td className="py-2 px-2 text-right text-slate-700">{loc.total}</td>
                        <td className="py-2 pl-2 text-right font-semibold text-rose-700">
                          {loc.negative_count}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="lg:col-span-3 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="text-sm font-semibold text-slate-900 mb-3">Recent Feedback</h2>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2 pr-2 font-semibold">Feedback</th>
                      <th className="py-2 px-2 font-semibold">Location</th>
                      <th className="py-2 px-2 font-semibold">Sentiment</th>
                      <th className="py-2 pl-2 font-semibold">Source</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.recent_feedback.map((item) => (
                      <tr key={item.feedback_id}>
                        <td className="py-2.5 pr-2 text-slate-800 max-w-xs truncate">
                          {item.feedback_text}
                        </td>
                        <td className="py-2.5 px-2 text-slate-600 whitespace-nowrap">
                          {item.district}
                        </td>
                        <td className="py-2.5 px-2">
                          <SentimentBadge sentiment={item.sentiment} />
                        </td>
                        <td className="py-2.5 pl-2">
                          <SourceBadge source={item.source} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
};

import React, { useCallback, useEffect, useState } from "react";
import { analyticsApi, ApiClientError } from "../services/api";
import type { IssueBreakdown, SentimentTrendPoint } from "../types/api";
import {
  EmptyState,
  ErrorAlert,
  LoadingState,
} from "../components/StatusState";
import { IssueStackedSentimentChart, SentimentTrendChart } from "../dashboard/Charts";

export const IssueAnalyticsPage: React.FC = () => {
  const [issues, setIssues] = useState<IssueBreakdown[]>([]);
  const [trends, setTrends] = useState<SentimentTrendPoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [issRes, trRes] = await Promise.all([
        analyticsApi.issues(),
        analyticsApi.sentimentTrends(),
      ]);
      setIssues(issRes.issues);
      setTrends(trRes.trends);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load issue analytics.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Issue Analytics</h1>
        <p className="mt-1 text-sm text-slate-600">
          Sentiment breakdown and model confidence across the 8 standardized power-grid issue
          categories.
        </p>
      </div>

      {error && <ErrorAlert message={error} onRetry={loadData} />}
      {loading && <LoadingState label="Loading issue breakdown..." />}

      {!loading && !error && issues.length === 0 && (
        <EmptyState
          title="No issue analytics available"
          subtitle="Feedback data is required to generate issue category breakdowns."
        />
      )}

      {!loading && issues.length > 0 && (
        <>
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="text-sm font-semibold text-slate-900 mb-3">
              Sentiment Split by Issue Category
            </h2>
            <IssueStackedSentimentChart issues={issues} />
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="text-sm font-semibold text-slate-900 mb-3">Daily Sentiment Volume</h2>
            <SentimentTrendChart trends={trends} />
          </div>

          <div className="rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-900 text-slate-100">
                <tr>
                  <th className="px-4 py-3 font-semibold">Issue Category</th>
                  <th className="px-4 py-3 text-right font-semibold">Total</th>
                  <th className="px-4 py-3 text-right font-semibold">Positive</th>
                  <th className="px-4 py-3 text-right font-semibold">Neutral</th>
                  <th className="px-4 py-3 text-right font-semibold">Negative</th>
                  <th className="px-4 py-3 text-right font-semibold">Avg Confidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {issues.map((row) => (
                  <tr key={row.issue_category}>
                    <td className="px-4 py-3 font-semibold capitalize text-slate-900">
                      {row.issue_category}
                    </td>
                    <td className="px-4 py-3 text-right font-mono">{row.total}</td>
                    <td className="px-4 py-3 text-right font-mono text-emerald-700">
                      {row.positive}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-sky-700">{row.neutral}</td>
                    <td className="px-4 py-3 text-right font-mono text-rose-700">{row.negative}</td>
                    <td className="px-4 py-3 text-right font-mono text-slate-700">
                      {row.avg_confidence !== null
                        ? `${(row.avg_confidence * 100).toFixed(1)}%`
                        : "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
};

import React from "react";
import { Bar, Doughnut, Line } from "react-chartjs-2";
import "./ChartSetup";
import type { IssueBreakdown, SentimentTrendPoint } from "../types/api";

const SENTIMENT_COLORS: Record<string, string> = {
  positive: "#10b981",
  negative: "#ef4444",
  neutral: "#0ea5e9",
  unanalyzed: "#94a3b8",
};

export const SentimentDoughnutChart: React.FC<{
  data: Array<{ sentiment: string; count: number }>;
}> = ({ data }) => {
  const chartData = {
    labels: data.map((d) => d.sentiment.toUpperCase()),
    datasets: [
      {
        data: data.map((d) => d.count),
        backgroundColor: data.map((d) => SENTIMENT_COLORS[d.sentiment] || "#64748b"),
        borderWidth: 2,
        borderColor: "#ffffff",
      },
    ],
  };

  return (
    <div className="h-64">
      <Doughnut
        data={chartData}
        options={{
          responsive: true,
          maintainAspectRatio: false,
          animation: { duration: 250 },
          plugins: {
            legend: { position: "bottom", labels: { boxWidth: 12, color: "#0f172a" } },
          },
        }}
      />
    </div>
  );
};

export const IssueBarChart: React.FC<{
  data: Array<{ issue_category: string; count: number }>;
}> = ({ data }) => {
  const chartData = {
    labels: data.map((d) => d.issue_category),
    datasets: [
      {
        label: "Feedback Count",
        data: data.map((d) => d.count),
        backgroundColor: "#0ea5e9",
        borderRadius: 6,
      },
    ],
  };

  return (
    <div className="h-64">
      <Bar
        data={chartData}
        options={{
          indexAxis: "y",
          responsive: true,
          maintainAspectRatio: false,
          animation: { duration: 250 },
          plugins: { legend: { display: false } },
          scales: {
            x: { beginAtZero: true, ticks: { precision: 0, color: "#475569" } },
            y: { ticks: { color: "#0f172a", font: { size: 11 } } },
          },
        }}
      />
    </div>
  );
};

export const SentimentTrendChart: React.FC<{ trends: SentimentTrendPoint[] }> = ({ trends }) => {
  const chartData = {
    labels: trends.map((t) => t.date),
    datasets: [
      {
        label: "Negative",
        data: trends.map((t) => t.negative),
        borderColor: "#ef4444",
        backgroundColor: "rgba(239, 68, 68, 0.12)",
        tension: 0.2,
      },
      {
        label: "Positive",
        data: trends.map((t) => t.positive),
        borderColor: "#10b981",
        backgroundColor: "rgba(16, 185, 129, 0.12)",
        tension: 0.2,
      },
      {
        label: "Neutral",
        data: trends.map((t) => t.neutral),
        borderColor: "#0ea5e9",
        backgroundColor: "rgba(14, 165, 233, 0.12)",
        tension: 0.2,
      },
    ],
  };

  return (
    <div className="h-72">
      <Line
        data={chartData}
        options={{
          responsive: true,
          maintainAspectRatio: false,
          animation: { duration: 250 },
          plugins: {
            legend: { position: "top", labels: { color: "#0f172a", boxWidth: 12 } },
          },
          scales: {
            y: { beginAtZero: true, ticks: { precision: 0, color: "#475569" } },
            x: { ticks: { color: "#475569", maxTicksLimit: 12 } },
          },
        }}
      />
    </div>
  );
};

export const IssueStackedSentimentChart: React.FC<{ issues: IssueBreakdown[] }> = ({ issues }) => {
  const chartData = {
    labels: issues.map((i) => i.issue_category),
    datasets: [
      { label: "Positive", data: issues.map((i) => i.positive), backgroundColor: "#10b981" },
      { label: "Neutral", data: issues.map((i) => i.neutral), backgroundColor: "#0ea5e9" },
      { label: "Negative", data: issues.map((i) => i.negative), backgroundColor: "#ef4444" },
    ],
  };

  return (
    <div className="h-80">
      <Bar
        data={chartData}
        options={{
          responsive: true,
          maintainAspectRatio: false,
          animation: { duration: 250 },
          plugins: {
            legend: { position: "top", labels: { color: "#0f172a", boxWidth: 12 } },
          },
          scales: {
            x: { stacked: true, ticks: { color: "#0f172a", font: { size: 11 } } },
            y: { stacked: true, beginAtZero: true, ticks: { precision: 0, color: "#475569" } },
          },
        }}
      />
    </div>
  );
};

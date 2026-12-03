import React from "react";
import { Activity, AlertTriangle, CheckCircle2, MessageSquare } from "lucide-react";
import type { DashboardKpis } from "../types/api";

export const KpiCards: React.FC<{ kpis: DashboardKpis }> = ({ kpis }) => {
  const total = kpis.total_feedback || 0;
  const pct = (n: number) => (total > 0 ? `${((n / total) * 100).toFixed(1)}%` : "0.0%");

  const cards = [
    {
      label: "Total Stored Feedback",
      value: total.toLocaleString(),
      sub: `${kpis.synthetic_count} synthetic · ${kpis.real_count} non-synthetic`,
      icon: <MessageSquare className="h-5 w-5 text-sky-600" />,
      accent: "border-l-4 border-l-sky-500",
    },
    {
      label: "Negative Sentiment",
      value: `${kpis.negative_count}`,
      sub: `${pct(kpis.negative_count)} of scored feedback`,
      icon: <AlertTriangle className="h-5 w-5 text-rose-600" />,
      accent: "border-l-4 border-l-rose-500",
    },
    {
      label: "Positive Sentiment",
      value: `${kpis.positive_count}`,
      sub: `${pct(kpis.positive_count)} of scored feedback`,
      icon: <CheckCircle2 className="h-5 w-5 text-emerald-600" />,
      accent: "border-l-4 border-l-emerald-500",
    },
    {
      label: "Avg Model Confidence",
      value: kpis.avg_confidence !== null ? `${(kpis.avg_confidence * 100).toFixed(1)}%` : "N/A",
      sub: `${kpis.neutral_count} neutral · ${kpis.unanalyzed_count} unanalyzed`,
      icon: <Activity className="h-5 w-5 text-slate-700" />,
      accent: "border-l-4 border-l-slate-800",
    },
  ];

  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {cards.map((c) => (
        <div
          key={c.label}
          className={`rounded-xl border border-slate-200 bg-white p-5 shadow-xs ${c.accent}`}
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              {c.label}
            </span>
            {c.icon}
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{c.value}</div>
          <div className="mt-1 text-xs text-slate-500">{c.sub}</div>
        </div>
      ))}
    </div>
  );
};

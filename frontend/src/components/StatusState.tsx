import React from "react";
import { AlertCircle, Info, Loader2, Inbox } from "lucide-react";

export const LoadingState: React.FC<{ label?: string }> = ({ label = "Loading data..." }) => (
  <div className="flex items-center justify-center gap-3 rounded-xl border border-slate-200 bg-white p-8 text-slate-600 shadow-xs">
    <Loader2 className="h-5 w-5 animate-spin text-sky-600" />
    <span className="text-sm font-medium">{label}</span>
  </div>
);

export const ErrorAlert: React.FC<{ message: string; onRetry?: () => void }> = ({
  message,
  onRetry,
}) => (
  <div
    role="alert"
    className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-rose-900"
  >
    <div className="flex items-center gap-2.5 text-sm">
      <AlertCircle className="h-5 w-5 shrink-0 text-rose-600" />
      <span>{message}</span>
    </div>
    {onRetry && (
      <button
        type="button"
        onClick={onRetry}
        className="rounded-lg border border-rose-300 bg-white px-3 py-1 text-xs font-medium text-rose-800 hover:bg-rose-100"
      >
        Retry
      </button>
    )}
  </div>
);

export const EmptyState: React.FC<{ title: string; subtitle: string }> = ({ title, subtitle }) => (
  <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
    <Inbox className="h-8 w-8 text-slate-400" />
    <h3 className="mt-3 text-sm font-semibold text-slate-800">{title}</h3>
    <p className="mt-1 max-w-md text-xs text-slate-500">{subtitle}</p>
  </div>
);

export const OutageDisclaimerBanner: React.FC<{ customText?: string }> = ({ customText }) => (
  <div className="flex items-start gap-2.5 rounded-xl border border-sky-200 bg-sky-50 px-4 py-3 text-xs text-slate-800">
    <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-700" />
    <p>
      <span className="font-semibold text-slate-900">Analytical Scope Notice: </span>
      {customText ||
        "Sentiment and issue classification reflect what customers report in feedback and do not confirm physical power outages or grid equipment faults."}
    </p>
  </div>
);

export const SentimentBadge: React.FC<{ sentiment?: string | null }> = ({ sentiment }) => {
  const s = (sentiment || "unanalyzed").toLowerCase();
  const styles: Record<string, string> = {
    positive: "bg-emerald-50 text-emerald-800 border-emerald-200",
    negative: "bg-rose-50 text-rose-800 border-rose-200",
    neutral: "bg-sky-50 text-sky-800 border-sky-200",
    unanalyzed: "bg-slate-100 text-slate-700 border-slate-200",
  };
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${
        styles[s] || styles.unanalyzed
      }`}
    >
      {s}
    </span>
  );
};

export const SourceBadge: React.FC<{ source: string }> = ({ source }) => {
  const isSynthetic = source.toLowerCase() === "synthetic";
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-medium ${
        isSynthetic
          ? "border-amber-200 bg-amber-50 text-amber-900"
          : "border-slate-200 bg-slate-100 text-slate-700"
      }`}
    >
      {isSynthetic ? "SYNTHETIC" : source}
    </span>
  );
};

import React, { useMemo, useState } from "react";
import { CheckCircle2 } from "lucide-react";
import { INDIA_STATES, INDIA_STATES_CITIES } from "../data/indiaLocations";
import { ApiClientError, feedbackApi } from "../services/api";
import { ErrorAlert, OutageDisclaimerBanner } from "../components/StatusState";

const ISSUE_OPTIONS = [
  "",
  "power interruption",
  "billing",
  "voltage fluctuation",
  "supply quality",
  "customer service",
  "renewable energy",
  "electricity pricing",
  "other",
];

export const CustomerFeedbackPage: React.FC = () => {
  const [feedbackText, setFeedbackText] = useState("");
  const [stateName, setStateName] = useState("");
  const [city, setCity] = useState("");
  const [issueCategory, setIssueCategory] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submissionStatus, setSubmissionStatus] = useState<{
    feedbackId: number;
    state: string;
    city: string;
    submittedAt: string;
  } | null>(null);

  const citiesForState = useMemo(() => {
    if (!stateName) return [];
    return INDIA_STATES_CITIES[stateName] || [];
  }, [stateName]);

  const validateForm = (): string | null => {
    if (feedbackText.trim().length < 5 || feedbackText.trim().length > 4000) {
      return "Feedback text must be between 5 and 4000 characters.";
    }
    if (!stateName) {
      return "Please select a State / Union Territory.";
    }
    if (!city) {
      return "Please select a City.";
    }
    return null;
  };

  const handleStateChange = (nextState: string) => {
    setStateName(nextState);
    setCity("");
    setError(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmissionStatus(null);
    const clientErr = validateForm();
    if (clientErr) {
      setError(clientErr);
      return;
    }
    setSubmitting(true);
    try {
      const res = await feedbackApi.submit({
        feedback_text: feedbackText.trim(),
        state: stateName,
        district: city,
        issue_category: issueCategory || undefined,
      });
      setSubmissionStatus({
        feedbackId: res.feedback.feedback_id,
        state: res.feedback.state,
        city: res.feedback.district,
        submittedAt: res.feedback.submitted_at,
      });
      setFeedbackText("");
      setIssueCategory("");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Feedback could not be submitted. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Submit Electricity Feedback</h1>
        <p className="mt-1 text-sm text-slate-600">
          Share service reliability, billing, voltage, or solar net-metering feedback for your city.
        </p>
      </div>

      <OutageDisclaimerBanner />

      <form
        onSubmit={handleSubmit}
        className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4"
        noValidate
      >
        {error && <ErrorAlert message={error} />}

        <div>
          <label htmlFor="fb-text" className="block text-xs font-semibold text-slate-700">
            Feedback Message <span className="text-rose-600">*</span>
          </label>
          <textarea
            id="fb-text"
            rows={4}
            value={feedbackText}
            onChange={(e) => setFeedbackText(e.target.value)}
            placeholder="Describe power quality, outage duration, billing issue, or service experience..."
            className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-sky-500 focus:outline-none"
            required
          />
          <div className="mt-1 text-right text-[11px] text-slate-400">
            {feedbackText.trim().length} / 4000 chars
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="fb-state" className="block text-xs font-semibold text-slate-700">
              State <span className="text-rose-600">*</span>
            </label>
            <select
              id="fb-state"
              value={stateName}
              onChange={(e) => handleStateChange(e.target.value)}
              className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-sky-500 focus:outline-none"
              required
            >
              <option value="">Select a State / UT</option>
              {INDIA_STATES.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="fb-district" className="block text-xs font-semibold text-slate-700">
              City <span className="text-rose-600">*</span>
            </label>
            <select
              id="fb-district"
              value={city}
              onChange={(e) => setCity(e.target.value)}
              disabled={!stateName}
              className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-sky-500 focus:outline-none disabled:bg-slate-100 disabled:text-slate-400"
              required
            >
              <option value="">
                {stateName ? `Select a City (${citiesForState.length} available)` : "Select State first"}
              </option>
              {citiesForState.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label htmlFor="fb-issue" className="block text-xs font-semibold text-slate-700">
            Issue Category (optional)
          </label>
          <select
            id="fb-issue"
            value={issueCategory}
            onChange={(e) => setIssueCategory(e.target.value)}
            className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-sky-500 focus:outline-none"
          >
            <option value="">Select category or leave unspecified</option>
            {ISSUE_OPTIONS.filter(Boolean).map((opt) => (
              <option key={opt} value={opt}>
                {opt}
              </option>
            ))}
          </select>
        </div>

        <div className="pt-2">
          <button
            type="submit"
            disabled={submitting}
            className="rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
          >
            {submitting ? "Submitting..." : "Submit Feedback"}
          </button>
        </div>
      </form>

      {submissionStatus && (
        <div
          role="status"
          className="flex items-start gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-5 text-emerald-950 shadow-xs"
        >
          <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
          <div>
            <h2 className="text-sm font-semibold text-emerald-900">
              Feedback Submitted Successfully
            </h2>
            <p className="mt-1 text-xs text-emerald-800">
              Reference <span className="font-mono font-semibold">#{submissionStatus.feedbackId}</span>{" "}
              for {submissionStatus.city}, {submissionStatus.state} was recorded at{" "}
              {submissionStatus.submittedAt}.
            </p>
          </div>
        </div>
      )}
    </div>
  );
};

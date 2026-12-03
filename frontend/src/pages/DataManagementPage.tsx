import React, { useCallback, useEffect, useState } from "react";
import { Database, Play, RefreshCw, UploadCloud } from "lucide-react";
import { ApiClientError, jobsApi, uploadApi } from "../services/api";
import { useAuth } from "../hooks/useAuth";
import type { ProcessingJob, UploadResponse } from "../types/api";
import { EmptyState, ErrorAlert, LoadingState } from "../components/StatusState";

export const DataManagementPage: React.FC = () => {
  const { user } = useAuth();
  const [file, setFile] = useState<File | null>(null);
  const [uploadRes, setUploadRes] = useState<UploadResponse | null>(null);
  const [history, setHistory] = useState<ProcessingJob[]>([]);
  const [jobs, setJobs] = useState<ProcessingJob[]>([]);
  const [loadingMeta, setLoadingMeta] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [triggeringSqoop, setTriggeringSqoop] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [jobMessage, setJobMessage] = useState<string | null>(null);

  const loadHistoryAndJobs = useCallback(async () => {
    setLoadingMeta(true);
    try {
      const [histRes, jobsRes] = await Promise.all([uploadApi.history(), jobsApi.listJobs()]);
      setHistory(histRes.history);
      setJobs(jobsRes.jobs);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load pipeline history.");
    } finally {
      setLoadingMeta(false);
    }
  }, []);

  useEffect(() => {
    loadHistoryAndJobs();
  }, [loadHistoryAndJobs]);

  const validateSelectedFile = (candidate: File | null): string | null => {
    if (!candidate) return "Please select a .csv file first.";
    if (!candidate.name.toLowerCase().endsWith(".csv")) {
      return "Only .csv files are allowed.";
    }
    if (candidate.size > 5 * 1024 * 1024) {
      return "CSV file exceeds the 5 MB size limit.";
    }
    return null;
  };

  const handleUpload = async (mode: "preview" | "commit") => {
    setError(null);
    const fileErr = validateSelectedFile(file);
    if (fileErr || !file) {
      setError(fileErr || "No file selected.");
      return;
    }
    setUploading(true);
    try {
      const res = await uploadApi.uploadCsv(file, mode);
      setUploadRes(res);
      if (mode === "commit") {
        await loadHistoryAndJobs();
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "CSV upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleTriggerSqoop = async () => {
    setError(null);
    setJobMessage(null);
    setTriggeringSqoop(true);
    try {
      const res = await jobsApi.triggerSqoopImport();
      setJobMessage(`Triggered Sqoop import job #${res.job.job_id} (${res.job.job_status}).`);
      await loadHistoryAndJobs();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to start Sqoop job.");
    } finally {
      setTriggeringSqoop(false);
    }
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Data Management &amp; Batch Pipeline</h1>
        <p className="mt-1 text-sm text-slate-600">
          Validate and preview CSV uploads before committing to MySQL, and monitor Apache Sqoop
          import jobs to Hadoop HDFS.
        </p>
      </div>

      {error && <ErrorAlert message={error} onRetry={loadHistoryAndJobs} />}

      {/* CSV Upload */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
        <div className="flex items-center gap-2">
          <UploadCloud className="h-5 w-5 text-sky-600" />
          <h2 className="text-base font-semibold text-slate-900">CSV Dataset Upload</h2>
        </div>
        <p className="text-xs text-slate-600">
          Required columns: <code className="font-mono">feedback_text</code>,{" "}
          <code className="font-mono">state</code>, <code className="font-mono">district</code>.
          Optional: <code className="font-mono">issue_category</code>,{" "}
          <code className="font-mono">source</code>, <code className="font-mono">submitted_at</code>.
          Max 5 MB / 5,000 rows.
        </p>

        <div className="flex flex-wrap items-center gap-3">
          <input
            type="file"
            accept=".csv,text/csv"
            onChange={(e) => {
              setFile(e.target.files?.[0] || null);
              setUploadRes(null);
              setError(null);
            }}
            className="text-xs text-slate-700 file:mr-3 file:rounded-lg file:border file:border-slate-300 file:bg-slate-100 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-slate-800 hover:file:bg-slate-200"
          />
          <button
            type="button"
            disabled={uploading || !file}
            onClick={() => handleUpload("preview")}
            className="rounded-lg border border-sky-300 bg-sky-50 px-4 py-2 text-xs font-semibold text-sky-900 hover:bg-sky-100 disabled:opacity-50"
          >
            {uploading ? "Processing..." : "Validate & Preview"}
          </button>
          <button
            type="button"
            disabled={uploading || !file}
            onClick={() => handleUpload("commit")}
            className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
          >
            Import Valid Rows
          </button>
        </div>

        {uploadRes && (
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 space-y-3">
            <div className="flex flex-wrap gap-4 text-xs">
              <span>
                Mode: <strong className="uppercase">{uploadRes.mode}</strong>
              </span>
              <span>
                Total: <strong>{uploadRes.summary.total_rows}</strong>
              </span>
              <span className="text-emerald-700">
                Valid: <strong>{uploadRes.summary.valid_rows}</strong>
              </span>
              <span className="text-amber-700">
                Duplicates: <strong>{uploadRes.summary.duplicate_rows}</strong>
              </span>
              <span className="text-rose-700">
                Invalid: <strong>{uploadRes.summary.invalid_rows}</strong>
              </span>
              {uploadRes.mode === "commit" && (
                <span className="text-sky-800">
                  Inserted: <strong>{uploadRes.summary.inserted_rows}</strong>
                </span>
              )}
            </div>

            {uploadRes.preview_rows.length > 0 && (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs bg-white rounded border border-slate-200">
                  <thead className="bg-slate-100 text-slate-700">
                    <tr>
                      <th className="px-3 py-2">Row</th>
                      <th className="px-3 py-2">Status</th>
                      <th className="px-3 py-2">Feedback</th>
                      <th className="px-3 py-2">Location</th>
                      <th className="px-3 py-2">Notes</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {uploadRes.preview_rows.map((r) => (
                      <tr key={r.row_number}>
                        <td className="px-3 py-2 font-mono">#{r.row_number}</td>
                        <td className="px-3 py-2 capitalize font-semibold">{r.status}</td>
                        <td className="px-3 py-2 max-w-xs truncate">{r.feedback_text || "-"}</td>
                        <td className="px-3 py-2">
                          {r.district ? `${r.district}, ${r.state}` : "-"}
                        </td>
                        <td className="px-3 py-2 text-slate-600">
                          {r.reason || (r.errors ? r.errors.join("; ") : "Ready")}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </section>

      {/* Sqoop & Batch Jobs */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Database className="h-5 w-5 text-emerald-600" />
            <h2 className="text-base font-semibold text-slate-900">
              Controlled Sqoop Import &amp; Processing Jobs
            </h2>
          </div>
          <div className="flex items-center gap-2">
            {user?.role === "admin" && (
              <button
                type="button"
                disabled={triggeringSqoop}
                onClick={handleTriggerSqoop}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-60"
              >
                <Play className="h-3.5 w-3.5" />
                {triggeringSqoop ? "Starting..." : "Run Real Sqoop Import"}
              </button>
            )}
            <button
              type="button"
              onClick={loadHistoryAndJobs}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh Status
            </button>
          </div>
        </div>

        {jobMessage && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-900">
            {jobMessage}
          </div>
        )}

        {loadingMeta ? (
          <LoadingState label="Loading job history..." />
        ) : jobs.length === 0 ? (
          <EmptyState
            title="No batch jobs recorded yet"
            subtitle="Run a CSV import, Spark/Hive load, or Sqoop transfer to see job status."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-900 text-slate-100">
                <tr>
                  <th className="px-4 py-2.5">Job ID</th>
                  <th className="px-4 py-2.5">Type</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5 text-right">Records</th>
                  <th className="px-4 py-2.5">Started</th>
                  <th className="px-4 py-2.5">Completed</th>
                  <th className="px-4 py-2.5">Error</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {jobs.map((j) => (
                  <tr key={j.job_id}>
                    <td className="px-4 py-2.5 font-mono">#{j.job_id}</td>
                    <td className="px-4 py-2.5 font-mono text-slate-700">{j.job_type}</td>
                    <td className="px-4 py-2.5 capitalize font-semibold">{j.job_status}</td>
                    <td className="px-4 py-2.5 text-right font-mono">{j.records_processed}</td>
                    <td className="px-4 py-2.5 text-slate-500">{j.started_at || "-"}</td>
                    <td className="px-4 py-2.5 text-slate-500">{j.completed_at || "-"}</td>
                    <td className="px-4 py-2.5 text-rose-700 max-w-xs truncate">
                      {j.error_message || "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {history.length > 0 && (
          <div className="pt-2">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2">
              Recent CSV Import History ({history.length})
            </h3>
            <div className="flex flex-wrap gap-2">
              {history.slice(0, 6).map((h) => (
                <span
                  key={h.job_id}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs text-slate-700"
                >
                  Job #{h.job_id}: <strong>{h.records_processed}</strong> rows ({h.job_status})
                </span>
              ))}
            </div>
          </div>
        )}
      </section>
    </div>
  );
};

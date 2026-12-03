import React from "react";
import { Link } from "react-router-dom";
import { ArrowRight, BarChart3, Cpu, Database, ShieldCheck, Zap } from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import { OutageDisclaimerBanner } from "../components/StatusState";

export const LandingPage: React.FC = () => {
  const { user } = useAuth();

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800/80 bg-slate-950/90">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky-500/20 text-sky-400 border border-sky-500/30">
              <Zap className="h-5 w-5" />
            </span>
            <div>
              <span className="text-base font-bold tracking-tight text-white">EnergyPulse Intelligence</span>
              <p className="text-[11px] text-emerald-400">Turning Public Sentiment into Energy Intelligence</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            {user ? (
              <Link
                to={user.role === "customer" ? "/feedback/submit" : "/dashboard"}
                className="inline-flex items-center gap-2 rounded-lg bg-sky-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-sky-400"
              >
                Open Workspace
                <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="rounded-lg border border-slate-700 px-4 py-2 text-sm font-medium text-slate-200 hover:bg-slate-800"
                >
                  Sign In
                </Link>
                <Link
                  to="/login?tab=register"
                  className="rounded-lg bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-emerald-400"
                >
                  Create Account
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 py-16">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-2 rounded-full border border-sky-500/30 bg-sky-500/10 px-3 py-1 text-xs font-medium text-sky-300">
            Apache Sqoop 1.4.7 • Spark • Hive • scikit-learn NLP
          </span>
          <h1 className="mt-5 text-4xl font-bold tracking-tight text-white sm:text-5xl">
            Public Sentiment &amp; Issue Analytics for Power Distribution Grids
          </h1>
          <p className="mt-5 text-base leading-relaxed text-slate-300">
            Collect electricity customer feedback in MySQL, transfer batch records to Hadoop HDFS via
            Apache Sqoop, process and aggregate with Spark and Hive, classify sentiment and 8-category
            utility issues with negation-aware ML models, and monitor trends in a role-protected dashboard.
          </p>
          <div className="mt-8 flex flex-wrap gap-4">
            {user?.role !== "admin" && (
              <Link
                to={user ? "/feedback/submit" : "/login"}
                className="inline-flex items-center gap-2 rounded-lg bg-sky-500 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-sky-400"
              >
                Submit Utility Feedback
                <ArrowRight className="h-4 w-4" />
              </Link>
            )}
            <Link
              to={user && user.role !== "customer" ? "/dashboard" : "/login"}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-900 px-5 py-3 text-sm font-semibold text-white hover:bg-slate-800"
            >
              View Analytics Dashboard
            </Link>
          </div>
        </div>

        <div className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-6">
            <Database className="h-6 w-6 text-sky-400" />
            <h2 className="mt-4 text-base font-semibold text-white">MySQL → Sqoop → HDFS → Spark/Hive</h2>
            <p className="mt-2 text-sm text-slate-400">
              Controlled batch ingestion transfers raw feedback into HDFS, cleans duplicates with Spark,
              and runs analytical Hive queries with count parity verification.
            </p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-6">
            <Cpu className="h-6 w-6 text-emerald-400" />
            <h2 className="mt-4 text-base font-semibold text-white">Dual NLP Classifiers</h2>
            <p className="mt-2 text-sm text-slate-400">
              Negation-preserving TF-IDF models classify sentiment and 8 utility issue categories
              independently with probability-derived confidence and stored model versions.
            </p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-6">
            <BarChart3 className="h-6 w-6 text-sky-400" />
            <h2 className="mt-4 text-base font-semibold text-white">Role-Protected Governance</h2>
            <p className="mt-2 text-sm text-slate-400">
              Role-based access separates customer submissions from analyst/admin dashboards, CSV
              validation workflows, controlled Sqoop triggers, and CSV/PDF reporting.
            </p>
          </div>
        </div>

        <div className="mt-10">
          <OutageDisclaimerBanner />
        </div>

        <footer className="mt-10 flex items-center gap-2 text-xs text-slate-500">
          <ShieldCheck className="h-4 w-4 text-emerald-500" />
          <span>Synthetic development records are explicitly tagged and separated from real customer feedback.</span>
        </footer>
      </main>
    </div>
  );
};

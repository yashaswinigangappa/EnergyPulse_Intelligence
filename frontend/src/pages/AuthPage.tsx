import React, { useState } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { Zap } from "lucide-react";
import { ApiClientError } from "../services/api";
import { useAuth } from "../hooks/useAuth";
import { ErrorAlert } from "../components/StatusState";

export const AuthPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialMode = searchParams.get("tab") === "register" ? "register" : "login";
  const [mode, setMode] = useState<"login" | "register">(initialMode);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const { login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectFrom = (location.state as { from?: string } | null)?.from;

  const validateClient = (): string | null => {
    if (mode === "register" && name.trim().length < 2) {
      return "Full name must be at least 2 characters.";
    }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) {
      return "Please enter a valid email address.";
    }
    if (password.length < (mode === "register" ? 8 : 1)) {
      return mode === "register"
        ? "Password must be at least 8 characters."
        : "Password is required.";
    }
    return null;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const clientErr = validateClient();
    if (clientErr) {
      setError(clientErr);
      return;
    }

    setSubmitting(true);
    try {
      const signedInUser =
        mode === "login"
          ? await login(email.trim(), password)
          : await register(name.trim(), email.trim(), password);

      if (redirectFrom && redirectFrom !== "/login") {
        navigate(redirectFrom, { replace: true });
      } else {
        navigate(signedInUser.role === "customer" ? "/feedback/submit" : "/dashboard", {
          replace: true,
        });
      }
    } catch (err) {
      if (err instanceof ApiClientError) {
        const details = Array.isArray(err.details) ? ` (${err.details.join("; ")})` : "";
        setError(`${err.message}${details}`);
      } else {
        setError("Unable to reach authentication service.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 flex flex-col justify-center px-4 py-12">
      <div className="mx-auto w-full max-w-md">
        <Link to="/" className="mb-8 flex items-center justify-center gap-2.5 text-white">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky-500/20 text-sky-400 border border-sky-500/30">
            <Zap className="h-5 w-5" />
          </span>
          <span className="text-lg font-bold tracking-tight">EnergyPulse Intelligence</span>
        </Link>

        <div className="rounded-2xl border border-slate-800 bg-white p-7 shadow-xl">
          <div className="grid grid-cols-2 rounded-lg bg-slate-100 p-1 text-sm font-medium">
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError(null);
              }}
              className={`rounded-md py-2 transition-colors ${
                mode === "login" ? "bg-slate-900 text-white" : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("register");
                setError(null);
              }}
              className={`rounded-md py-2 transition-colors ${
                mode === "register" ? "bg-slate-900 text-white" : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Register
            </button>
          </div>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
            {error && <ErrorAlert message={error} />}

            {mode === "register" && (
              <div>
                <label htmlFor="auth-name" className="block text-xs font-semibold text-slate-700">
                  Full Name
                </label>
                <input
                  id="auth-name"
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Asha Nair"
                  className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-sky-500 focus:outline-none"
                  required
                />
              </div>
            )}

            <div>
              <label htmlFor="auth-email" className="block text-xs font-semibold text-slate-700">
                Email Address
              </label>
              <input
                id="auth-email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@utility.org"
                className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-sky-500 focus:outline-none"
                required
              />
            </div>

            <div>
              <label htmlFor="auth-password" className="block text-xs font-semibold text-slate-700">
                Password
              </label>
              <input
                id="auth-password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={mode === "register" ? "Minimum 8 characters" : "Enter password"}
                className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-sky-500 focus:outline-none"
                required
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
            >
              {submitting
                ? "Please wait..."
                : mode === "login"
                ? "Sign In"
                : "Create Customer Account"}
            </button>
          </form>

          <p className="mt-4 text-xs text-slate-500">
            {mode === "register"
              ? "Self-registered accounts are assigned the customer role (Submit Feedback). "
              : "Customer accounts access Submit Feedback. "}
            Admin Dashboard, Feedback Analysis, Issue Analytics, Data &amp; Batch Jobs, and Reports
            require an <span className="font-mono">analyst</span> or{" "}
            <span className="font-mono">admin</span> account.
          </p>
        </div>
      </div>
    </div>
  );
};

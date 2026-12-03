import React, { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Database,
  FileSpreadsheet,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquarePlus,
  SearchCheck,
  X,
  Zap,
} from "lucide-react";
import { useAuth } from "../hooks/useAuth";

interface NavItem {
  to: string;
  label: string;
  icon: React.ReactNode;
  roles: Array<"admin" | "analyst" | "customer">;
}

const NAV_ITEMS: NavItem[] = [
  {
    to: "/feedback/submit",
    label: "Submit Feedback",
    icon: <MessageSquarePlus className="h-4 w-4" />,
    roles: ["customer", "analyst"],
  },
  {
    to: "/dashboard",
    label: "Admin Dashboard",
    icon: <LayoutDashboard className="h-4 w-4" />,
    roles: ["analyst", "admin"],
  },
  {
    to: "/analysis",
    label: "Feedback Analysis",
    icon: <SearchCheck className="h-4 w-4" />,
    roles: ["analyst", "admin"],
  },
  {
    to: "/issues",
    label: "Issue Analytics",
    icon: <BarChart3 className="h-4 w-4" />,
    roles: ["analyst", "admin"],
  },
  {
    to: "/data",
    label: "Data & Batch Jobs",
    icon: <Database className="h-4 w-4" />,
    roles: ["analyst", "admin"],
  },
  {
    to: "/reports",
    label: "Reports & Export",
    icon: <FileSpreadsheet className="h-4 w-4" />,
    roles: ["analyst", "admin"],
  },
];

export const AppLayout: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const visibleNav = NAV_ITEMS.filter((item) => (user ? item.roles.includes(user.role) : false));

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col lg:flex-row">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 bg-slate-900 text-slate-100 flex flex-col transition-transform duration-150 lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
          <Link to="/" className="flex items-center gap-2.5 text-white">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-sky-500/20 text-sky-400 border border-sky-500/30">
              <Zap className="h-4 w-4" />
            </span>
            <div>
              <div className="text-sm font-bold tracking-tight">EnergyPulse</div>
              <div className="text-[11px] text-emerald-400 font-medium">Grid Intelligence</div>
            </div>
          </Link>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="lg:hidden rounded p-1 text-slate-400 hover:text-white"
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 px-3 py-4">
          {visibleNav.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-sky-500/15 text-sky-300 border border-sky-500/30"
                    : "text-slate-300 hover:bg-slate-800 hover:text-white"
                }`
              }
            >
              {item.icon}
              <span>{item.label}</span>
            </NavLink>
          ))}
          {user?.role === "customer" && (
            <div className="mt-4 rounded-lg border border-slate-800 bg-slate-800/50 p-3 text-[11px] leading-relaxed text-slate-400">
              Signed in as <strong className="text-slate-200">customer</strong>. Analytics
              Dashboard, Feedback Analysis, Issue Analytics, Data Management, and Reports require an{" "}
              <strong className="text-sky-300">analyst</strong> or{" "}
              <strong className="text-emerald-300">admin</strong> account.
            </div>
          )}
        </nav>

        {user && (
          <div className="border-t border-slate-800 p-4">
            <div className="rounded-lg bg-slate-800/80 p-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-white truncate">{user.name}</span>
                <span className="rounded bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-300 border border-emerald-500/30">
                  {user.role}
                </span>
              </div>
              <div className="mt-0.5 text-[11px] text-slate-400 truncate">{user.email}</div>
              <button
                type="button"
                onClick={handleLogout}
                className="mt-3 flex w-full items-center justify-center gap-2 rounded-md border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign Out
              </button>
            </div>
          </div>
        )}
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden rounded-lg border border-slate-200 p-1.5 text-slate-700 hover:bg-slate-100"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
              <Activity className="h-3.5 w-3.5 text-emerald-600" />
              <span>EnergyPulse Intelligence MVP</span>
            </div>
          </div>
          <Link to="/" className="text-xs font-medium text-sky-700 hover:text-sky-900">
            Overview
          </Link>
        </header>

        <main className="flex-1 p-4 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
};

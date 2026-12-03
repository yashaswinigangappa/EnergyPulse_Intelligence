import React from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import type { UserRole } from "../types/api";
import { LoadingState } from "./StatusState";

interface ProtectedRouteProps {
  allowedRoles?: UserRole[];
  children: React.ReactNode;
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({ allowedRoles, children }) => {
  const { user, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <LoadingState label="Verifying session..." />
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return (
      <div className="max-w-xl mx-auto my-12 rounded-xl border border-amber-200 bg-amber-50 p-6 text-slate-900">
        <h2 className="text-lg font-semibold text-amber-900">Access Restricted</h2>
        <p className="mt-2 text-sm text-amber-800">
          Your current role (<span className="font-mono font-semibold">{user.role}</span>) does not
          have permission to access this view. Required role:{" "}
          <span className="font-mono font-semibold">{allowedRoles.join(" or ")}</span>.
        </p>
      </div>
    );
  }

  return <>{children}</>;
};

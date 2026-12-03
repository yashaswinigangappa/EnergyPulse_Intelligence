import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./hooks/useAuth";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AppLayout } from "./layouts/AppLayout";
import { LandingPage } from "./pages/LandingPage";
import { AuthPage } from "./pages/AuthPage";
import { CustomerFeedbackPage } from "./pages/CustomerFeedbackPage";
import { AdminDashboardPage } from "./pages/AdminDashboardPage";
import { FeedbackAnalysisPage } from "./pages/FeedbackAnalysisPage";
import { IssueAnalyticsPage } from "./pages/IssueAnalyticsPage";
import { DataManagementPage } from "./pages/DataManagementPage";
import { ReportsPage } from "./pages/ReportsPage";

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<AuthPage />} />

          <Route
            element={
              <ProtectedRoute>
                <AppLayout />
              </ProtectedRoute>
            }
          >
            <Route
              path="/feedback/submit"
              element={
                <ProtectedRoute allowedRoles={["customer", "analyst"]}>
                  <CustomerFeedbackPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute allowedRoles={["admin", "analyst"]}>
                  <AdminDashboardPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/analysis"
              element={
                <ProtectedRoute allowedRoles={["admin", "analyst"]}>
                  <FeedbackAnalysisPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/issues"
              element={
                <ProtectedRoute allowedRoles={["admin", "analyst"]}>
                  <IssueAnalyticsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/data"
              element={
                <ProtectedRoute allowedRoles={["admin", "analyst"]}>
                  <DataManagementPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/reports"
              element={
                <ProtectedRoute allowedRoles={["admin", "analyst"]}>
                  <ReportsPage />
                </ProtectedRoute>
              }
            />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
};

export default App;

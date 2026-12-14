import { BrowserRouter, Navigate, Outlet, Route, Routes } from "react-router-dom";
import { AdminAuthProvider, useAdminAuth } from "../context/AdminAuthContext";
import { AdminLayout } from "../components/layout/AdminLayout";
import { AdminLogin } from "../pages/AdminLogin";
import { Dashboard } from "../pages/Dashboard";
import { ManagementPages } from "../pages/ManagementPages";
import { AdminRiders } from "../pages/AdminRiders";

function ProtectedRoutes() {
  const { user, loading } = useAdminAuth();
  if (loading) return <div className="admin-loading">Checking administrator session…</div>;
  if (!user) return <Navigate to="/admin/login" replace />;
  return <AdminLayout />;
}

export function AdminRoutes() {
  return (
    <BrowserRouter>
      <AdminAuthProvider>
        <Routes>
          <Route path="/admin/login" element={<AdminLogin />} />
          <Route path="/admin" element={<ProtectedRoutes />}>
            <Route index element={<Dashboard />} />
            <Route path="users" element={<ManagementPages title="Users" />} />
            <Route path="riders" element={<AdminRiders />} />
            <Route path="riders/pending" element={<AdminRiders />} />
            <Route path="passengers" element={<ManagementPages title="Passengers" />} />
            <Route path="motorcycles" element={<ManagementPages title="Motorcycles" />} />
            <Route path="trips" element={<ManagementPages title="Trips" />} />
            <Route path="tracking" element={<ManagementPages title="Live Tracking" />} />
            <Route path="emergencies" element={<ManagementPages title="Emergencies" />} />
            <Route path="emergencies/:id" element={<ManagementPages title="Emergencies" />} />
            <Route path="incidents" element={<ManagementPages title="Incidents" />} />
            <Route path="identification" element={<ManagementPages title="Identification" />} />
            <Route path="notifications" element={<ManagementPages title="Notifications" />} />
            <Route path="analytics" element={<ManagementPages title="Analytics & Reports" />} />
            <Route path="administrators" element={<ManagementPages title="Administrators" />} />
            <Route path="audit-logs" element={<ManagementPages title="Audit Logs" />} />
            <Route path="settings" element={<ManagementPages title="Settings" />} />
          </Route>
          <Route path="*" element={<Navigate to="/admin" replace />} />
        </Routes>
      </AdminAuthProvider>
    </BrowserRouter>
  );
}

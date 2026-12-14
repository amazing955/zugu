import { Outlet, useLocation } from "react-router-dom";
import { AdminSidebar } from "./AdminSidebar";
import { AdminTopbar } from "./AdminTopbar";
import { useAdminAuth } from "../../context/AdminAuthContext";

export function AdminLayout() {
  const { user, logout } = useAdminAuth();
  const location = useLocation();

  return (
    <div className="admin-shell">
      <AdminSidebar currentPath={location.pathname} emergencyCount={3} incidentCount={5} />
      <div className="admin-main">
        <AdminTopbar user={user} />
        <main className="admin-content">
          <Outlet />
        </main>
        <footer className="admin-footer">
          <span>ZUGU | Boda Boda Safety &amp; Accountability Platform</span>
          <button type="button" onClick={() => void logout()}>Log out</button>
        </footer>
      </div>
    </div>
  );
}

import { useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { AdminSidebar } from "./AdminSidebar";
import { AdminTopbar } from "./AdminTopbar";
import { useAdminAuth } from "../../context/AdminAuthContext";
import { adminRequest } from "../../services/adminApi";

export function AdminLayout() {
  const { user, logout } = useAdminAuth();
  const location = useLocation();
  const [emergencyCount, setEmergencyCount] = useState(0);
  const [incidentCount, setIncidentCount] = useState(0);

  useEffect(() => {
    let active = true;
    adminRequest<any>("/dashboard/overview/")
      .then(result => {
        if (!active) return;
        setEmergencyCount(Number(result.data?.emergencies?.active || 0));
        setIncidentCount(Number(result.data?.incidents?.pending || 0));
      })
      .catch(() => { if (active) { setEmergencyCount(0); setIncidentCount(0); } });
    return () => { active = false; };
  }, []);

  return (
    <div className="admin-shell">
      <AdminSidebar currentPath={location.pathname} emergencyCount={emergencyCount} incidentCount={incidentCount} />
      <div className="admin-main">
        <AdminTopbar user={user} />
        <main className="admin-content"><Outlet /></main>
        <footer className="admin-footer">
          <span>ZUGU | Boda Boda Safety &amp; Accountability Platform</span>
          <button type="button" onClick={() => void logout()}>Log out</button>
        </footer>
      </div>
    </div>
  );
}

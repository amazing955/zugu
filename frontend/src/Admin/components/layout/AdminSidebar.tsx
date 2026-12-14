import { useState } from "react";
import { NavLink } from "react-router-dom";
import {
  Activity, Bell, ChevronLeft, ChevronRight, ClipboardCheck, FileText,
  Gauge, IdCard, LogOut, MapPin, Search, Settings,
  ShieldAlert, Siren, Users, UserRoundCheck, Wrench, Bike,
} from "lucide-react";

const nav = [
  { to: "/admin", label: "Dashboard", icon: Gauge, exact: true },
  { to: "/admin/users", label: "Users", icon: Users },
  { to: "/admin/riders", label: "Riders", icon: UserRoundCheck },
  { to: "/admin/passengers", label: "Passengers", icon: Users },
  { to: "/admin/motorcycles", label: "Motorcycles", icon: Bike },
  { to: "/admin/trips", label: "Trips", icon: MapPin },
  { to: "/admin/tracking", label: "Live Tracking", icon: Activity },
  { to: "/admin/emergencies", label: "Emergencies", icon: Siren, badge: "emergency" },
  { to: "/admin/incidents", label: "Incidents", icon: ShieldAlert, badge: "incident" },
  { to: "/admin/identification", label: "Identification", icon: IdCard },
  { to: "/admin/notifications", label: "Notifications", icon: Bell },
  { to: "/admin/analytics", label: "Analytics & Reports", icon: ClipboardCheck },
  { to: "/admin/administrators", label: "Administrators", icon: Wrench },
  { to: "/admin/audit-logs", label: "Audit Logs", icon: FileText },
  { to: "/admin/settings", label: "Settings", icon: Settings },
];

export function AdminSidebar({ currentPath, emergencyCount, incidentCount }: {
  currentPath: string;
  emergencyCount: number;
  incidentCount: number;
}) {
  const [collapsed, setCollapsed] = useState(false);
  return (
    <aside className={`admin-sidebar ${collapsed ? "collapsed" : ""}`}>
      <div className="admin-brand">
        <div className="admin-brand-mark"><Bike size={27} /></div>
        {!collapsed && <div><strong>ZUGU</strong><span>Ride Safe. Travel Smart.</span></div>}
      </div>
      <button className="sidebar-collapse" type="button" onClick={() => setCollapsed((value) => !value)} aria-label="Collapse sidebar">
        {collapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
      </button>
      <nav className="admin-nav" aria-label="Administrator navigation">
        {nav.map((item) => {
          const Icon = item.icon;
          const active = item.exact ? currentPath === item.to : currentPath.startsWith(item.to);
          const badge = item.badge === "emergency" ? emergencyCount : item.badge === "incident" ? incidentCount : 0;
          return (
            <NavLink key={item.to} to={item.to} className={active ? "active" : ""} title={collapsed ? item.label : undefined}>
              <Icon size={18} />
              {!collapsed && <span>{item.label}</span>}
              {!collapsed && badge > 0 && <b className={item.badge === "emergency" ? "badge danger" : "badge"}>{badge}</b>}
            </NavLink>
          );
        })}
      </nav>
      <div className="admin-sidebar-bottom">
        <div className="system-health"><i /> <span>{collapsed ? "" : "System operational"}</span></div>
        <div className="admin-profile-mini">
          <div className="admin-avatar">AD</div>
          {!collapsed && <div><strong>Administrator</strong><span>Operations</span></div>}
        </div>
      </div>
    </aside>
  );
}

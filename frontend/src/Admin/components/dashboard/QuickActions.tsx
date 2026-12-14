import { Bike, ClipboardCheck, Megaphone, ShieldAlert, Siren, FileDown } from "lucide-react";
import { useNavigate } from "react-router-dom";

export function QuickActions() {
  const navigate = useNavigate();
  const actions = [
    { label: "Verify Rider", icon: Bike, to: "/admin/riders/pending" },
    { label: "Verify Motorcycle", icon: ShieldAlert, to: "/admin/motorcycles" },
    { label: "Review Incidents", icon: ClipboardCheck, to: "/admin/incidents" },
    { label: "Manage Emergency", icon: Siren, to: "/admin/emergencies" },
    { label: "Send Announcement", icon: Megaphone, to: "/admin/notifications" },
    { label: "Generate Report", icon: FileDown, to: "/admin/analytics" },
  ];
  return (
    <article className="admin-card quick-actions">
      <div className="admin-card-heading"><div><h3>Quick Actions</h3></div></div>
      <div className="quick-grid">{actions.map(({ label, icon: Icon, to }) => <button type="button" key={label} onClick={() => navigate(to)}><Icon size={17} /><span>{label}</span></button>)}</div>
    </article>
  );
}

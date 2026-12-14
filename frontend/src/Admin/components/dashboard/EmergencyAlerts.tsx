import { useNavigate } from "react-router-dom";
import { emergencyAlerts } from "../../data/mockData";
export function EmergencyAlerts() {
  const navigate = useNavigate();
  return (
    <article className="admin-card emergency-card">
      <div className="admin-card-heading"><div><h3>Emergency Alerts</h3></div><button type="button" onClick={() => navigate("/admin/emergencies")}>View All</button></div>
      <div className="emergency-list">{emergencyAlerts.map((alert) => <div className={alert.priority === "CRITICAL" ? "critical" : ""} key={alert.id}><span className="emergency-dot" /><div><strong>{alert.priority}</strong><b>{alert.reference}</b><small>{alert.location} · {alert.time}</small></div><button type="button" onClick={() => navigate(`/admin/emergencies/${alert.id}`)}>View Details</button></div>)}</div>
    </article>
  );
}

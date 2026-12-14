import { AlertTriangle, Bike, ClipboardCheck, ShieldCheck, UserRound } from "lucide-react";
import { recentActivity } from "../../data/mockData";

const icons = { verified: ShieldCheck, alert: AlertTriangle, trip: Bike, incident: ClipboardCheck, user: UserRound };
export function RecentActivity() {
  return (
    <article className="admin-card recent-card">
      <div className="admin-card-heading"><div><h3>Recent Activity</h3><p>Latest platform events</p></div><button type="button">View all</button></div>
      <div className="activity-list">{recentActivity.map((item) => {
        const Icon = icons[item.icon as keyof typeof icons];
        return <div className="activity-row" key={item.id}><span className={`activity-icon ${item.tone}`}><Icon size={15} /></span><div><strong>{item.title}</strong><small>{item.reference}</small></div><time>{item.time}</time></div>;
      })}</div>
    </article>
  );
}

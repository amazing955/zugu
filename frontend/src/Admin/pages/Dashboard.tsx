import { useEffect, useState } from "react";
import { Bike, CalendarDays, RefreshCw, Siren, UserRound, Users } from "lucide-react";
import { StatCard } from "../components/dashboard/StatCard";
import { ActivityChart } from "../components/dashboard/ActivityChart";
import { LiveOperationsMap } from "../components/dashboard/LiveOperationsMap";
import { QuickActions } from "../components/dashboard/QuickActions";
import { RecentActivity } from "../components/dashboard/RecentActivity";
import { EmergencyAlerts } from "../components/dashboard/EmergencyAlerts";
import { PendingReviews } from "../components/dashboard/PendingReviews";
import { adminRequest } from "../services/adminApi";

type Overview = {
  users: { riders: number; passengers: number };
  trips: { today: number; active: number };
  emergencies: { active: number };
};

export function Dashboard() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [lastUpdated, setLastUpdated] = useState(new Date());

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const response = await adminRequest<{ data: Overview }>("/dashboard/overview/");
      setOverview(response.data);
      setLastUpdated(new Date());
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Dashboard data could not be loaded.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { void load(); }, []);

  return (
    <div className="admin-page">
      <header className="admin-page-header">
        <div><h1>ZUGU Admin Dashboard</h1><p>Platform overview and operations centre</p></div>
        <div className="admin-header-tools">
          <label><CalendarDays size={16} /><select defaultValue="7"><option value="7">Last 7 days</option><option value="30">Last 30 days</option></select></label>
          <button type="button" onClick={() => void load()}><RefreshCw size={16} /> Refresh</button>
          <time>Updated {lastUpdated.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</time>
        </div>
      </header>
      {error && <div className="admin-error">{error}</div>}
      {loading && <div className="admin-loading">Loading operations data…</div>}
      <section className="admin-stat-grid" aria-label="Platform statistics">
        <StatCard label="Total Riders" value={overview?.users.riders ?? "—"} icon={Bike} tone="blue" />
        <StatCard label="Total Passengers" value={overview?.users.passengers ?? "—"} icon={Users} tone="teal" />
        <StatCard label="Trips Today" value={overview?.trips.today ?? "—"} icon={CalendarDays} tone="green" />
        <StatCard label="Active Trips" value={overview?.trips.active ?? "—"} icon={UserRound} tone="purple" />
        <StatCard label="Active Emergencies" value={overview?.emergencies.active ?? "—"} icon={Siren} tone="red" />
      </section>
      <section className="admin-dashboard-grid">
        <ActivityChart />
        <LiveOperationsMap />
        <QuickActions />
        <RecentActivity />
        <PendingReviews />
        <EmergencyAlerts />
      </section>
    </div>
  );
}

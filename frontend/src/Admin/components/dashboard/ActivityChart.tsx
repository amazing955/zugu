import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from "recharts";
import { platformActivity } from "../../data/mockData";

export function ActivityChart() {
  return (
    <article className="admin-card activity-chart">
      <div className="admin-card-heading"><div><h3>Platform Activity Overview</h3><p>Trips and platform events</p></div><select defaultValue="7"><option value="7">Last 7 days</option><option value="30">Last 30 days</option></select></div>
      <div className="chart-wrap">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={platformActivity} margin={{ top: 12, right: 12, left: -16, bottom: 0 }}>
            <CartesianGrid stroke="#E8EDF4" vertical={false} />
            <XAxis dataKey="date" tick={{ fill: "#8490A3", fontSize: 11 }} axisLine={false} tickLine={false} />
            <YAxis tick={{ fill: "#8490A3", fontSize: 11 }} axisLine={false} tickLine={false} />
            <Tooltip />
            <Legend wrapperStyle={{ fontSize: 12, paddingTop: 12 }} />
            <Line type="monotone" dataKey="trips" stroke="#0EA5E9" strokeWidth={2.5} dot={false} />
            <Line type="monotone" dataKey="registrations" stroke="#0D9488" strokeWidth={2.5} dot={false} />
            <Line type="monotone" dataKey="emergencies" stroke="#EF4444" strokeWidth={2.5} dot={false} />
            <Line type="monotone" dataKey="incidents" stroke="#F59E0B" strokeWidth={2.5} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </article>
  );
}

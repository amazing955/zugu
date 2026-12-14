import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ManagementPage, DataTable } from "../components/common/ManagementPage";
import { adminRequest } from "../services/adminApi";

const pages = [
  ["Users", "Search and manage platform users"],
  ["Riders", "Verify and manage rider accounts"],
  ["Passengers", "Review passenger profiles and account status"],
  ["Motorcycles", "Approve and reject motorcycle registrations"],
  ["Trips", "Monitor trip history and active journeys"],
  ["Live Tracking", "Observe authorized trip and emergency locations"],
  ["Emergencies", "Acknowledge and manage safety alerts"],
  ["Incidents", "Assign, investigate and resolve incident reports"],
  ["Identification", "Review profiles, QR activity and identity checks"],
  ["Notifications", "Review delivery activity and send announcements"],
  ["Analytics & Reports", "Analyze platform trends and download CSV reports"],
  ["Administrators", "View administrator accounts and permissions"],
  ["Audit Logs", "Review immutable administrator actions"],
  ["Settings", "View platform and dashboard preferences"],
];

export function ManagementPages({ title }: { title: string }) {
  const navigate = useNavigate();
  const page = pages.find(([name]) => name === title) || [title, `${title} management`];
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");

  const endpoint = useMemo(() => {
    const endpoints: Record<string, string> = {
      Users: "/dashboard/users/",
      Riders: "/dashboard/riders/",
      Passengers: "/dashboard/passengers/",
      Motorcycles: "/dashboard/motorcycles/",
      Trips: "/dashboard/trips/",
      Emergencies: "/dashboard/emergencies/",
      Incidents: "/dashboard/incidents/",
      Identification: "/dashboard/identification/",
      Notifications: "/dashboard/notifications/",
      "Audit Logs": "/dashboard/audit-logs/",
    };
    return endpoints[title];
  }, [title]);

  useEffect(() => {
    if (!endpoint) return;
    setLoading(true);
    setError("");
    const query = search ? `?search=${encodeURIComponent(search)}` : "";
    adminRequest<{ data: Record<string, unknown>[] }>(`${endpoint}${query}`)
      .then((response) => setRows(response.data || []))
      .catch((requestError) => setError(requestError instanceof Error ? requestError.message : "Records could not be loaded."))
      .finally(() => setLoading(false));
  }, [endpoint, search]);

  const columns = rows.length
    ? Array.from(new Set(rows.flatMap((row) => Object.keys(row)).filter((key) => !key.toLowerCase().includes("phone")))).slice(0, 8)
    : [];
  const tableRows = rows.map((row, index) => (
    <tr key={index}>
      {columns.map((column) => (
        <td key={column}>
          {typeof row[column] === "object" ? JSON.stringify(row[column]) : String(row[column] ?? "—")}
        </td>
      ))}
    </tr>
  ));

  return (
    <ManagementPage title={page[0]} subtitle={String(page[1])}>
      {title === "Live Tracking" ? (
        <div className="tracking-placeholder"><b>Authorized live tracking</b><p>Trip and emergency WebSocket subscriptions will appear here after the selected backend channel is active.</p></div>
      ) : (
        <div className="management-placeholder">
          <div className="placeholder-toolbar">
            {endpoint && <input aria-label={`${title} search`} placeholder={`Search ${title.toLowerCase()}...`} value={search} onChange={(event) => setSearch(event.target.value)} />}
            <select aria-label="Status filter"><option>All statuses</option></select>
          </div>
          {loading && <div className="admin-loading">Loading records…</div>}
          {error && <div className="admin-error">{error}</div>}
          {endpoint && !loading && !error && (
            <DataTable columns={columns.length ? columns : ["Status"]} rows={tableRows} empty={`No ${title.toLowerCase()} records found.`} />
          )}
          {!endpoint && <div className="admin-empty"><b>{title} overview</b><p>Use the dedicated dashboard API and report endpoints for this section.</p></div>}
          {title === "Analytics & Reports" && <button className="admin-primary-button" type="button" onClick={() => navigate("/api/dashboard/reports/users/")}>Download Users CSV</button>}
        </div>
      )}
    </ManagementPage>
  );
}

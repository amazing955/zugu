import { useCallback, useEffect, useMemo, useState } from "react";
import { Download, Eye, Filter, RefreshCw, Search } from "lucide-react";
import { ManagementPage } from "../components/common/ManagementPage";
import { adminRequest } from "../services/adminApi";

type Row = Record<string, any>;
type PageInfo = { count: number; page: number; pages: number; next: string | null; previous: string | null };

const endpoints: Record<string, string> = {
  Users: "/dashboard/users/", Riders: "/dashboard/riders/", Passengers: "/dashboard/passengers/",
  Motorcycles: "/dashboard/motorcycles/", Trips: "/dashboard/trips/", "Live Tracking": "/dashboard/trips/active/",
  Emergencies: "/dashboard/emergencies/", Incidents: "/dashboard/incidents/",
  Identification: "/dashboard/identification/", Notifications: "/dashboard/notifications/",
  "Analytics & Reports": "/dashboard/analytics/", "Audit Logs": "/dashboard/audit-logs/",
};
const descriptions: Record<string, string> = {
  Users: "Search and manage registered platform accounts.", Riders: "Review rider accounts and verification status.",
  Passengers: "Review passenger profiles and account standing.", Motorcycles: "Review registered motorcycles and verification.",
  Trips: "Monitor requested, active, completed and cancelled rides.", "Live Tracking": "Monitor active journeys reported by the platform.",
  Emergencies: "Triage safety alerts and record response outcomes.", Incidents: "Investigate reports and record resolutions.",
  Identification: "Review identity profiles and QR identification records.", Notifications: "Review notification activity and send announcements.",
  "Analytics & Reports": "Platform performance and downloadable operational reports.", "Audit Logs": "Trace administrator actions and changes.",
};
const human = (key: string) => key.replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
const display = (value: unknown) => value == null || value === "" ? "—" : typeof value === "object" ? JSON.stringify(value) : String(value);
const tone = (value: unknown) => {
  const v = String(value ?? "").toLowerCase();
  return /verified|active|completed|resolved|approved|success/.test(v) ? "good" :
    /pending|review|requested|acknowledged|responding/.test(v) ? "warning" :
    /reject|suspend|cancel|failed|critical|expired/.test(v) ? "bad" : "neutral";
};

export function ManagementPages({ title }: { title: string }) {
  const endpoint = endpoints[title];
  const [rows, setRows] = useState<Row[]>([]);
  const [pagination, setPagination] = useState<PageInfo | null>(null);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [role, setRole] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [selected, setSelected] = useState<Row | null>(null);
  const [announcement, setAnnouncement] = useState({ title: "", message: "", audience: "ALL", priority: "NORMAL" });

  const load = useCallback(async () => {
    if (!endpoint) return;
    setLoading(true); setError("");
    try {
      const query = new URLSearchParams({ page: String(page), page_size: "20" });
      if (search.trim()) query.set("search", search.trim());
      if (status) query.set("status", status);
      if (role) query.set("role", role);
      const result = await adminRequest<any>(endpoint + "?" + query.toString());
      const data = result.data;
      if (Array.isArray(data)) { setRows(data); setPagination(result.pagination || null); }
      else if (data && typeof data === "object") {
        setRows(Object.entries(data).flatMap(([group, value]) => Array.isArray(value)
          ? value.map((item, i) => ({ id: group + "-" + i, group, ...(typeof item === "object" ? item : { value: item }) }))
          : [{ id: group, metric: human(group), value }]));
        setPagination(null);
      } else { setRows([]); setPagination(null); }
    } catch (e) { setError(e instanceof Error ? e.message : "Records could not be loaded."); setRows([]); }
    finally { setLoading(false); }
  }, [endpoint, page, search, status, role]);
  useEffect(() => { void load(); }, [load]);

  const columns = useMemo(() => {
    const hidden = ["id", "password", "user", "previous_values", "new_values", "user_agent"];
    return Array.from(new Set(rows.flatMap(row => Object.keys(row)))).filter(key => !hidden.includes(key.toLowerCase())).slice(0, 7);
  }, [rows]);

  const exportCsv = () => {
    if (!rows.length) return;
    const csv = [columns.join(","), ...rows.map(row => columns.map(key => '"' + display(row[key]).replace(/"/g, '""') + '"').join(","))].join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const a = document.createElement("a"); a.href = url; a.download = "zugu-" + title.toLowerCase().replace(/[^a-z0-9]+/g, "-") + ".csv"; a.click(); URL.revokeObjectURL(url);
  };

  const detail = async (row: Row) => {
    const id = row.id ?? row.pk;
    if (id == null) { setSelected(row); return; }
    const paths: Record<string, string> = {
      Users: "/dashboard/users/", Riders: "/dashboard/riders/", Passengers: "/dashboard/passengers/",
      Motorcycles: "/dashboard/motorcycles/", Trips: "/dashboard/trips/", Emergencies: "/dashboard/emergencies/",
      Incidents: "/dashboard/incidents/", Identification: "/dashboard/identification/",
    };
    try { const result = await adminRequest<any>((paths[title] || "") + id + "/"); setSelected(result.data || row); }
    catch { setSelected(row); }
  };

  const action = async (row: Row, path: string, payload: Row = {}) => {
    const id = row.id ?? row.pk;
    if (id == null) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await adminRequest("/dashboard/" + path.replace("{id}", String(id)) + "/", { method: "POST", body: JSON.stringify(payload) });
      setNotice("Action completed successfully."); setSelected(null); await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Action failed."); }
    finally { setBusy(false); }
  };

  const actions = (row: Row) => {
    const state = String(row.status ?? row.account_status ?? "").toUpperCase();
    const buttons: Array<[string, string, Row?]> = [];
    if (title === "Users") buttons.push([row.is_active ? "Suspend" : "Activate", "users/{id}/" + (row.is_active ? "suspend" : "activate"), { reason: "Administrator action" }]);
    if (title === "Passengers") buttons.push([state === "SUSPENDED" ? "Activate" : "Suspend", "passengers/{id}/" + (state === "SUSPENDED" ? "activate" : "suspend")]);
    if (title === "Motorcycles" && !row.is_verified) buttons.push(["Verify", "motorcycles/{id}/verify"], ["Reject", "motorcycles/{id}/reject", { reason: "Verification requirements not met" }]);
    if (title === "Emergencies" && ["ACTIVE", "ACKNOWLEDGED"].includes(state)) {
      if (state === "ACTIVE") buttons.push(["Acknowledge", "emergencies/{id}/acknowledge"]);
      buttons.push(["Respond", "emergencies/{id}/respond"], ["Resolve", "emergencies/{id}/resolve"]);
    }
    if (title === "Incidents" && !["RESOLVED", "REJECTED", "CLOSED"].includes(state)) buttons.push(["Resolve", "incidents/{id}/resolve", { resolution_summary: "Resolved by administrator" }], ["Reject", "incidents/{id}/reject", { reason: "Reviewed by administrator" }]);
    if (title === "Identification" && row.is_active !== false) buttons.push(["Revoke", "identification/{id}/revoke", { reason: "ADMIN_REVOKED" }]);
    return buttons.map(([name, path, payload]) => <button className="table-action" key={name} disabled={busy} onClick={() => void action(row, path, payload)}>{name}</button>);
  };

  const unsupported = ["Administrators", "Settings"].includes(title);
  return <ManagementPage title={title} subtitle={descriptions[title] || title + " management"} actions={
    <div><button type="button" onClick={() => void load()}><RefreshCw size={14}/> Refresh</button>{rows.length > 0 && <button type="button" onClick={exportCsv}><Download size={14}/> Export CSV</button>}</div>
  }>
    {notice && <div className="admin-success">{notice}<button onClick={() => setNotice("")}>×</button></div>}
    {error && <div className="admin-error">{error}</div>}
    {unsupported ? <div className="admin-empty"><b>{title} are protected</b><p>{title === "Administrators" ? "Admin access is controlled by Django staff and superuser permissions. A dedicated admin-management API is not exposed yet." : "No platform-settings API is exposed yet; configuration remains in backend environment settings."}</p></div> : null}
    {title === "Notifications" && <section className="admin-form-panel"><h2>Send platform announcement</h2><form onSubmit={async e => {
      e.preventDefault(); setBusy(true); setError("");
      try { await adminRequest("/dashboard/notifications/announcements/", { method: "POST", body: JSON.stringify(announcement) }); setNotice("Announcement submitted."); setAnnouncement({ title: "", message: "", audience: "ALL", priority: "NORMAL" }); await load(); }
      catch (x) { setError(x instanceof Error ? x.message : "Announcement failed."); } finally { setBusy(false); }
    }}>
      <input required placeholder="Announcement title" value={announcement.title} onChange={e => setAnnouncement(v => ({ ...v, title: e.target.value }))}/>
      <textarea required placeholder="Announcement message" value={announcement.message} onChange={e => setAnnouncement(v => ({ ...v, message: e.target.value }))}/>
      <select value={announcement.audience} onChange={e => setAnnouncement(v => ({ ...v, audience: e.target.value }))}><option value="ALL">Everyone</option><option value="RIDERS">Riders</option><option value="PASSENGERS">Passengers</option><option value="ADMINS">Administrators</option></select>
      <select value={announcement.priority} onChange={e => setAnnouncement(v => ({ ...v, priority: e.target.value }))}><option>NORMAL</option><option>LOW</option><option>HIGH</option><option>CRITICAL</option></select>
      <button className="admin-primary-button" disabled={busy}>Send announcement</button>
    </form></section>}
    {title === "Analytics & Reports" && <div className="report-links">{["users","riders","trips","incidents","emergencies"].map(name => <a key={name} href={"/api/dashboard/reports/" + name + "/"} target="_blank" rel="noreferrer"><Download size={14}/> {human(name)} CSV report</a>)}</div>}
    {endpoint && !unsupported && <div className="table-toolbar">
      <label className="table-search"><Search size={16}/><input placeholder={"Search " + title.toLowerCase() + "..."} value={search} onChange={e => { setPage(1); setSearch(e.target.value); }}/></label>
      <label className="table-filter"><Filter size={15}/><select value={status} onChange={e => { setPage(1); setStatus(e.target.value); }}><option value="">All statuses</option>{["ACTIVE","PENDING","UNDER_REVIEW","VERIFIED","SUSPENDED","REJECTED","COMPLETED","CANCELLED","RESOLVED","ACKNOWLEDGED","RESPONDING","FAILED"].map(s => <option key={s}>{s}</option>)}</select></label>
      {title === "Users" && <select className="table-filter-select" value={role} onChange={e => { setPage(1); setRole(e.target.value); }}><option value="">All roles</option><option value="RIDER">Riders</option><option value="PASSENGER">Passengers</option><option value="ADMIN">Admins</option></select>}
    </div>}
    {endpoint && <div className="admin-table-meta">{pagination ? pagination.count + " records" : rows.length + " records loaded"} <span>Page {pagination?.page || 1}{pagination?.pages ? " of " + pagination.pages : ""}</span></div>}
    {loading ? <div className="admin-loading">Loading {title.toLowerCase()}…</div> : endpoint && !unsupported ? <div className="admin-table-wrap"><table className="admin-table enhanced-table"><thead><tr>{columns.map(key => <th key={key}>{human(key)}</th>)}<th>Actions</th></tr></thead><tbody>
      {rows.map((row, i) => <tr key={String(row.id ?? row.pk ?? i)}>{columns.map(key => <td key={key}>{/status|active|verified|priority/i.test(key) ? <span className={"status-chip " + tone(row[key])}>{display(row[key])}</span> : <span title={display(row[key])}>{display(row[key])}</span>}</td>)}<td className="table-actions"><button className="table-icon-action" title="View details" onClick={() => void detail(row)}><Eye size={15}/></button>{actions(row)}</td></tr>)}
    </tbody></table>{!rows.length && <div className="admin-empty"><b>No records found</b><p>Try changing your search or filters.</p></div>}</div> : null}
    {pagination && <div className="table-pagination"><span>Page {pagination.page} of {pagination.pages}</span><div><button disabled={!pagination.previous || loading} onClick={() => setPage(p => Math.max(1,p-1))}>Previous</button><button disabled={!pagination.next || loading} onClick={() => setPage(p => p+1)}>Next</button></div></div>}
    {selected && <div className="admin-detail-overlay" onMouseDown={e => { if (e.target === e.currentTarget) setSelected(null); }}><section className="admin-detail-drawer"><header><div><small>RECORD DETAILS</small><h2>{title} · #{selected.id ?? selected.pk ?? "Record"}</h2></div><button onClick={() => setSelected(null)}>×</button></header><div className="admin-detail-fields">{Object.entries(selected).filter(([key]) => !["password","previous_values","new_values","user_agent"].includes(key)).map(([key,value]) => <div key={key}><small>{human(key)}</small><b>{display(value)}</b></div>)}</div><footer>{actions(selected)}</footer></section></div>}
  </ManagementPage>;
}

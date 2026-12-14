import { useNavigate } from "react-router-dom";
export function PendingReviews() {
  const navigate = useNavigate();
  const reviews = [
    ["Rider Verification", 8, "/admin/riders"],
    ["Motorcycle Verification", 5, "/admin/motorcycles"],
    ["Passenger Verification", 12, "/admin/passengers"],
    ["Incidents", 5, "/admin/incidents"],
    ["Identification", 3, "/admin/identification"],
  ];
  return (
    <article className="admin-card pending-card">
      <div className="admin-card-heading"><div><h3>Pending Reviews</h3></div></div>
      <div className="pending-list">{reviews.map(([label, count, to]) => <div key={String(label)}><span>{label}</span><b>{count}</b><button type="button" onClick={() => navigate(String(to))}>Review</button></div>)}</div>
    </article>
  );
}

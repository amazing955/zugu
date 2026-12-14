import { useCallback, useEffect, useState } from "react";
import { Bike, Check, FileText, RefreshCw, UserRound, X } from "lucide-react";
import { ManagementPage } from "../components/common/ManagementPage";
import { adminRequest } from "../services/adminApi";
import { getAdminAccessToken } from "../services/adminAuth";

type PendingRider = {
  id: number;
  username: string;
  phone_number: string | null;
  district: string;
  status: string;
  registration_date: string;
};
type RiderDocument = {
  id: number;
  document_type: string;
  document_number: string;
  document_file: string;
  status: string;
  rejection_reason: string;
  uploaded_at: string;
};
type Motorcycle = {
  id: number;
  registration_number: string;
  make: string;
  model: string;
  color: string;
  is_primary: boolean;
  is_verified: boolean;
  photo?: string | null;
};
type RiderDetail = PendingRider & {
  national_id: string;
  date_of_birth: string | null;
  address: string;
  account_status: string;
  motorcycle: Motorcycle[];
  motorcycle_photos?: Array<{ id: number; photo: string | null }>;
  documents: RiderDocument[];
  history?: Array<{ decision: string; comments: string; verified_at: string }>;
};

const API_ROOT = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/+$/, "");

export function AdminRiders() {
  const [riders, setRiders] = useState<PendingRider[]>([]);
  const [selected, setSelected] = useState<RiderDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadPending = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await adminRequest<{ data: PendingRider[] }>("/riders/admin/pending/");
      setRiders(response.data || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Pending rider applications could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void loadPending(); }, [loadPending]);

  const openRider = async (id: number) => {
    setSelected(null);
    setDetailLoading(true);
    setError("");
    try {
      const response = await adminRequest<{ data: RiderDetail }>(`/riders/admin/${id}/`);
      setSelected(response.data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Rider details could not be loaded.");
    } finally {
      setDetailLoading(false);
    }
  };

  const reviewDocument = async (documentId: number, decision: "approve" | "reject") => {
    const reason = decision === "reject" ? window.prompt("Reason for rejecting this document:")?.trim() : "";
    if (decision === "reject" && !reason) return;
    setBusy(`document-${documentId}`);
    setError("");
    try {
      await adminRequest(`/riders/admin-documents/${documentId}/${decision}/`, {
        method: "POST",
        body: JSON.stringify(decision === "reject" ? { reason } : {}),
      });
      if (selected) await openRider(selected.id);
      setNotice(decision === "approve" ? "Document approved." : "Document rejected.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Document review failed.");
    } finally {
      setBusy("");
    }
  };

  const decideRider = async (decision: "approve" | "reject") => {
    if (!selected) return;
    const reason = decision === "reject" ? window.prompt("Reason for rejecting this rider application:")?.trim() : "";
    if (decision === "reject" && !reason) return;
    setBusy("rider");
    setError("");
    try {
      await adminRequest(`/riders/admin/${selected.id}/${decision}/`, {
        method: "POST",
        body: JSON.stringify(decision === "reject" ? { reason } : {}),
      });
      setNotice(decision === "approve" ? "Rider verified successfully. They can now go online." : "Rider application rejected.");
      setSelected(null);
      await loadPending();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Rider decision could not be saved.");
    } finally {
      setBusy("");
    }
  };

  const openDocument = async (documentId: number) => {
    setBusy(`view-${documentId}`);
    try {
      const token = getAdminAccessToken();
      const response = await fetch(`${API_ROOT}/riders/documents/${documentId}/file/`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!response.ok) throw new Error("The document could not be opened.");
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const tab = window.open(url, "_blank");
      if (!tab) URL.revokeObjectURL(url);
      else window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (e) {
      setError(e instanceof Error ? e.message : "The document could not be opened.");
    } finally {
      setBusy("");
    }
  };

  return (
    <ManagementPage
      title="Rider verification"
      subtitle="Review submitted rider profiles and supporting documents before granting access to trips."
      actions={<button type="button" onClick={() => void loadPending()}><RefreshCw size={15} /> Refresh</button>}
    >
      {notice && <div className="rider-notice">{notice}<button onClick={() => setNotice("")} aria-label="Dismiss">×</button></div>}
      {error && <div className="admin-error">{error}</div>}
      <div className="rider-review-layout">
        <section className="rider-queue">
          <div className="rider-queue-heading">
            <div><h2>Pending applications</h2><p>Submitted and waiting for administrator review</p></div>
            <span>{riders.length}</span>
          </div>
          {loading ? <div className="admin-loading">Loading applications…</div> : riders.length === 0 ? (
            <div className="admin-empty"><b>No pending rider applications</b><p>New submissions will appear here.</p></div>
          ) : riders.map((rider) => (
            <button type="button" className={`rider-queue-item ${selected?.id === rider.id ? "selected" : ""}`} key={rider.id} onClick={() => void openRider(rider.id)}>
              <span className="rider-queue-avatar"><Bike size={18}/></span>
              <span className="rider-queue-copy"><b>{rider.username}</b><small>{rider.district || "District not provided"} · {rider.phone_number || "No phone"}</small><small>Submitted {new Date(rider.registration_date).toLocaleDateString()}</small></span>
              <span className="rider-pending-tag">Pending</span>
            </button>
          ))}
        </section>
        <section className="rider-detail-panel">
          {detailLoading ? <div className="admin-loading">Loading rider profile…</div> : !selected ? (
            <div className="rider-detail-empty"><UserRound size={30}/><b>Select an application</b><span>Choose a rider from the pending queue to review their details and documents.</span></div>
          ) : (
            <>
              <div className="rider-detail-heading"><div><span className="rider-pending-tag">Under review</span><h2>{selected.username}</h2><p>{selected.phone_number || "No phone number"} · {selected.district || "District not provided"}</p></div><button className="rider-close" onClick={() => setSelected(null)} aria-label="Close details"><X size={18}/></button></div>
              <div className="rider-facts">
                <div><small>National ID</small><b>{selected.national_id || "Not provided"}</b></div>
                <div><small>Date of birth</small><b>{selected.date_of_birth || "Not provided"}</b></div>
                <div><small>Address</small><b>{selected.address || "Not provided"}</b></div>
              </div>
              <div className="rider-review-section"><h3>Motorcycles</h3>
                {selected.motorcycle?.length ? selected.motorcycle.map((bike) => <div className="rider-review-row" key={bike.id}>{selected.motorcycle_photos?.find((item) => item.id === bike.id)?.photo ? <img className="rider-bike-photo" src={selected.motorcycle_photos.find((item) => item.id === bike.id)?.photo || ""} alt="Rider motorcycle" /> : <Bike size={17}/>}<span><b>{bike.registration_number}</b><small>{bike.make} {bike.model} {bike.color ? `· ${bike.color}` : ""}</small></span><span className={bike.is_verified ? "review-approved" : "review-pending"}>{bike.is_verified ? "Verified" : "Not verified"}</span></div>) : <p className="rider-muted">No motorcycle registered.</p>}
              </div>
              <div className="rider-review-section"><h3>Supporting documents</h3>
                {selected.documents?.length ? selected.documents.map((doc) => <div className="rider-document-row" key={doc.id}>
                  <FileText size={18}/><span><b>{doc.document_type.replace(/_/g, " ")}</b><small>{doc.document_number || "Number not supplied"} · {doc.status}</small>{doc.rejection_reason && <small className="review-reason">{doc.rejection_reason}</small>}</span>
                  <button type="button" onClick={() => void openDocument(doc.id)} disabled={busy === `view-${doc.id}`}>{busy === `view-${doc.id}` ? "Opening…" : "View"}</button>
                  {doc.status !== "APPROVED" && <button type="button" className="review-approve" disabled={busy !== ""} onClick={() => void reviewDocument(doc.id, "approve")}><Check size={14}/> Approve</button>}
                  {doc.status !== "REJECTED" && <button type="button" className="review-reject" disabled={busy !== ""} onClick={() => void reviewDocument(doc.id, "reject")}><X size={14}/> Reject</button>}
                </div>) : <p className="rider-muted">No documents uploaded.</p>}
              </div>
              <div className="rider-decision-bar">
                <p>All mandatory documents must be approved before the rider can be verified.</p>
                <div><button type="button" className="rider-reject-button" disabled={busy !== ""} onClick={() => void decideRider("reject")}>Reject application</button><button type="button" className="rider-approve-button" disabled={busy !== "" || ["NATIONAL_ID","DRIVING_PERMIT","MOTORCYCLE_LOGBOOK"].some((type) => !selected.documents.some((doc) => doc.document_type === type && doc.status === "APPROVED")) || !selected.motorcycle.length} onClick={() => void decideRider("approve")}>{busy === "rider" ? "Saving…" : "Verify rider"}</button></div>
              </div>
            </>
          )}
        </section>
      </div>
    </ManagementPage>
  );
}

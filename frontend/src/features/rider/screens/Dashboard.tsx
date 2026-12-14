import { useCallback, useEffect, useState } from "react";
import { Icon } from "../../../components/common/Icon";
import { Logo, StatusBar } from "../../../components/common/Brand";
import { Map } from "../../../components/maps/Map";
import { RiderBottomNav } from "../../../components/navigation/BottomNav";
import { getAccessToken } from "../../../services/api/client";

type RiderAvailabilityProfile = {
  status: string;
  account_status: string;
  is_online: boolean;
  motorcycle: Array<{ is_verified: boolean }>;
};

const API_ROOT = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/+$/, "");

async function riderRequest<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const token = getAccessToken();
  const response = await fetch(`${API_ROOT}${path}`, {
    method,
    headers: {
      Accept: "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(body ? { "Content-Type": "application/json" } : {}),
    },
    ...(body ? { body: JSON.stringify(body) } : {}),
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.message || payload.detail || "Could not update rider availability.");
  return payload as T;
}

export function Dashboard({ go }: { go: (s: string) => void }) {
  const [profile, setProfile] = useState<RiderAvailabilityProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const loadAvailability = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const rider = await riderRequest<RiderAvailabilityProfile>("/riders/me/");
      setProfile(rider);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Rider status could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void loadAvailability(); }, [loadAvailability]);

  const verifiedAndActive = profile?.status === "VERIFIED"
    && profile.account_status === "ACTIVE"
    && profile.motorcycle?.some((motorcycle) => motorcycle.is_verified);
  const online = Boolean(profile?.is_online);

  const toggleAvailability = async () => {
    if (!verifiedAndActive || saving || !profile) return;
    setSaving(true);
    setError("");
    try {
      const response = await riderRequest<{ data: { is_online: boolean } }>(
        "/riders/availability/", "PATCH", { is_online: !online },
      );
      setProfile((current) => current ? { ...current, is_online: response.data.is_online } : current);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Availability could not be changed.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="screen with-nav dashboard-screen">
      <StatusBar />
      <div className="rider-header">
        <div>
          <Logo />
          <span className="rider-label">RIDER</span>
        </div>
        <button className="icon-button" onClick={() => go("notifications")} aria-label="Notifications">
          <Icon name="bell" />
          <i />
        </button>
      </div>
      <main className="dashboard-content">
        <div className="online-card">
          <div>
            <span className={`status-dot ${online ? "on" : ""}`} />
            <div>
              <b>{loading ? "Checking availability…" : online ? "You’re online" : "You’re offline"}</b>
              <small>{verifiedAndActive ? (online ? "Ready to receive requests" : "Go online to start earning") : "Complete rider verification before going online"}</small>
            </div>
          </div>
          <button
            type="button"
            className={`switch ${online ? "on" : ""}`}
            onClick={() => void toggleAvailability()}
            disabled={loading || saving || !verifiedAndActive}
            aria-label={online ? "Go offline" : "Go online"}
            aria-pressed={online}
            title={!verifiedAndActive ? "Rider verification is required" : online ? "Go offline" : "Go online"}
          >
            <i />
          </button>
        </div>
        {error && <div className="form-message form-error" role="alert">{error} <button type="button" onClick={() => void loadAvailability()}>Retry</button></div>}
        <div className="earnings-card">
          <span>TODAY’S EARNINGS</span>
          <b>UGX 48,500</b>
          <small>+18% from yesterday</small>
          <div>
            <span><b>7</b>Completed rides</span>
            <span><b>4.9</b>Rating</span>
            <span><b>6h 12m</b>Online</span>
          </div>
        </div>
        <div className="dash-map">
          <Map route={false}>
            <div className="you-marker"><Icon name="navigation" size={16} /></div>
          </Map>
          <span className="zone-pill"><i /> High demand near Central Market</span>
        </div>
        <button className="request-preview" onClick={() => go("incoming")} disabled={!online}>
          <span className="pulse-dot" />
          <div><b>New ride request nearby</b><small>Kitara Road · 1.2 km away</small></div>
          <Icon name="arrow" />
        </button>
        <div className="section-title">
          <h3>Recent activity</h3>
          <button onClick={() => go("rider-history")}>View all</button>
        </div>
        <div className="activity-row">
          <span><Icon name="check" /></span>
          <div><b>Ride completed</b><small>To Hoima Regional Hospital · 10:26 AM</small></div>
          <strong>+6,500</strong>
        </div>
      </main>
      <RiderBottomNav active="dashboard" go={go} />
    </div>
  );
}

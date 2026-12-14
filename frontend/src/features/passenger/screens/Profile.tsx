import { useState } from "react";
import type { Role } from "../../../types/navigation";
import type { AuthUser } from "../../../types/auth";
import { Icon } from "../../../components/common/Icon";
import { StatusBar, Avatar, Verified, SafetyStrip } from "../../../components/common/Brand";
import { BottomNav, RiderBottomNav } from "../../../components/navigation/BottomNav";
import { mediaUrl } from "../../../services/api/client";

export function Profile({
  role,
  go,
  user,
  onLogout,
}: {
  role: Role;
  go: (screen: string) => void;
  user: AuthUser | null;
  onLogout: () => Promise<void>;
}) {
  const rider = role === "rider";
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const [loggingOut, setLoggingOut] = useState(false);
  const options = rider
    ? [
        ["bike", "Motorcycle details", "Bajaj Boxer · UFX 241K"],
        ["star", "Ratings & reviews", "4.9 average rating"],
        ["settings", "Account settings", "Personal information"],
        ["lock", "Security", "Change account password"],
        ["help", "Help & support", "Get assistance"],
      ]
    : [
        ["user", "Personal information", "Name, phone and email"],
        ["lock", "Security", "Password and trip PIN"],
        ["shield", "Emergency contacts", "2 trusted contacts"],
        ["help", "Help & support", "FAQs and incident reports"],
      ];
  return (
    <div className="screen with-nav scroll-screen">
      <StatusBar />
      <div className="profile-hero">
        <button className="icon-button light-button">
          <Icon name="settings" />
        </button>
        <Avatar size={82} rider={rider} src={mediaUrl(user?.profile_photo)} />
        <h1>{user?.username ?? (rider ? "Samuel Kato" : "Amina Nansubuga")}</h1>
        <span>{user?.phone_number ?? "+256 772 340 196"}</span>
        {rider && (
          <Verified>
            {user
              ? user.is_verified
                ? "ZUGU verified rider"
                : "Verification pending"
              : "ZUGU verified rider"}
          </Verified>
        )}
      </div>
      <main className="profile-content">
        {rider && (
          <div className="profile-stats">
            <span>
              <b>4.9</b>Rating
            </span>
            <span>
              <b>524</b>Trips
            </span>
            <span>
              <b>98%</b>Acceptance
            </span>
          </div>
        )}
        {!rider && <SafetyStrip />}
        <div className="settings-list">
          {options.map(([icon, title, sub]) => (
            <button
              key={title}
              onClick={() => {
                if (title === "Personal information" || title === "Account settings") {
                  go("edit-profile");
                } else if (title === "Security") {
                  go("change-password");
                }
              }}
            >
              <span className="setting-icon">
                <Icon name={icon} />
              </span>
              <span>
                <b>{title}</b>
                <small>{sub}</small>
              </span>
              <Icon name="arrow" />
            </button>
          ))}
        </div>
        <button className="incident">
          <Icon name="shield" />
          <span>
            <b>Report an incident</b>
            <small>Our safety team is available 24/7</small>
          </span>
          <Icon name="arrow" />
        </button>
        {logoutError && (
          <p className="form-message form-error" role="alert">
            {logoutError}
          </p>
        )}
        {user && (
          <button
            className="logout"
            disabled={loggingOut}
            onClick={async () => {
              setLoggingOut(true);
              setLogoutError(null);
              try {
                await onLogout();
                go(rider ? "rider-welcome" : "welcome");
              } catch (error) {
                setLogoutError(
                  error instanceof Error ? error.message : "Unable to log out. Please try again.",
                );
              } finally {
                setLoggingOut(false);
              }
            }}
          >
            {loggingOut ? "Logging out..." : "Log out"}
          </button>
        )}
        <p className="version">ZUGU v1.0 · Made for Uganda</p>
      </main>
      {rider ? (
        <RiderBottomNav active="rider-profile" go={go} />
      ) : (
        <BottomNav active="profile" go={go} />
      )}
    </div>
  );
}

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Icon } from "./components/common/Icon";
import { Logo } from "./components/common/Brand";
import { passengerScreens, riderScreens } from "./constants/screens";
import { useAuth } from "./context/AuthContext";
import { ChangePassword } from "./features/authentication/screens/ChangePassword";
import { EditProfile } from "./features/authentication/screens/EditProfile";
import { Login } from "./features/authentication/screens/Login";
import { Pending } from "./features/authentication/screens/Pending";
import { Registration } from "./features/authentication/screens/Registration";
import { Verify } from "./features/authentication/screens/Verify";
import { Welcome } from "./features/authentication/screens/Welcome";
import { Home } from "./features/passenger/screens/Home";
import { Destination } from "./features/passenger/screens/Destination";
import { Profile } from "./features/passenger/screens/Profile";
import { Wallet } from "./features/passenger/screens/Wallet";
import { Accepted } from "./features/rider/screens/Accepted";
import { Dashboard } from "./features/rider/screens/Dashboard";
import { Earnings } from "./features/rider/screens/Earnings";
import { Incoming } from "./features/rider/screens/Incoming";
import { Navigation } from "./features/rider/screens/Navigation";
import { Complete } from "./features/rides/screens/Complete";
import { Fare } from "./features/rides/screens/Fare";
import { Found } from "./features/rides/screens/Found";
import { History } from "./features/rides/screens/History";
import { Searching } from "./features/rides/screens/Searching";
import { Trip } from "./features/rides/screens/Trip";
import type { AuthUser } from "./types/auth";
import type { Role } from "./types/navigation";

type ScreenViewProps = {
  role: Role;
  screen: string;
  go: (screen: string) => void;
  user: AuthUser | null;
  onLogin: (username: string, password: string) => Promise<AuthUser>;
  onRegister: (user: Parameters<ReturnType<typeof useAuth>["beginRegistration"]>[0]) => Promise<void>;
  onVerifyRegistration: (code: string) => Promise<AuthUser>;
  onResendRegistrationCode: () => Promise<void>;
  pendingPhoneNumber: string | null;
  onAuthenticated: (user: AuthUser) => void;
  onUpdateProfile: (
    payload: Parameters<ReturnType<typeof useAuth>["updateProfile"]>[0],
  ) => Promise<AuthUser>;
  onChangePassword: (
    payload: Parameters<ReturnType<typeof useAuth>["changePassword"]>[0],
  ) => Promise<void>;
  onLogout: () => Promise<void>;
};

function ScreenView({
  role,
  screen,
  go,
  user,
  onLogin,
  onRegister,
  onVerifyRegistration,
  onResendRegistrationCode,
  pendingPhoneNumber,
  onAuthenticated,
  onUpdateProfile,
  onChangePassword,
  onLogout,
}: ScreenViewProps) {
  if (screen === "welcome" || screen === "rider-welcome") return <Welcome role={role} go={go} />;
  if (screen === "login")
    return <Login role={role} go={go} onLogin={onLogin} onAuthenticated={onAuthenticated} />;
  if (screen === "register" || screen === "rider-register")
    return (
      <Registration role={role} go={go} onRegister={onRegister} />
    );
  if (screen === "verify")
    return (
      <Verify
        go={go}
        phoneNumber={pendingPhoneNumber}
        onVerify={onVerifyRegistration}
        onResend={onResendRegistrationCode}
        onAuthenticated={onAuthenticated}
      />
    );
  if (screen === "home") return <Home go={go} name={user?.username} />;
  if (screen === "destination") return <Destination go={go} />;
  if (screen === "fare") return <Fare go={go} />;
  if (screen === "searching") return <Searching go={go} />;
  if (screen === "found") return <Found go={go} />;
  if (screen === "approaching") return <Found approaching go={go} />;
  if (screen === "trip") return <Trip go={go} />;
  if (screen === "complete") return <Complete go={go} />;
  if (screen === "history" || screen === "rider-history") return <History role={role} go={go} />;
  if (screen === "wallet") return <Wallet go={go} />;
  if (screen === "profile" || screen === "rider-profile")
    return <Profile role={role} go={go} user={user} onLogout={onLogout} />;
  if (screen === "edit-profile")
    return <EditProfile user={user} go={go} onSave={onUpdateProfile} />;
  if (screen === "change-password")
    return <ChangePassword go={go} onChangePassword={onChangePassword} />;
  if (screen === "pending") return <Pending go={go} />;
  if (screen === "dashboard") return <Dashboard go={go} />;
  if (screen === "incoming") return <Incoming go={go} />;
  if (screen === "accepted") return <Accepted go={go} />;
  if (screen === "navigation") return <Navigation go={go} />;
  if (screen === "earnings") return <Earnings go={go} />;
  return null;
}

function roleForUser(user: AuthUser): Role {
  return user.role === "RIDER" ? "rider" : "passenger";
}

function landingScreenForUser(user: AuthUser) {
  if (user.role === "RIDER") return user.is_verified ? "dashboard" : "pending";
  return "home";
}

export default function App() {
  const auth = useAuth();
  const [role, setRole] = useState<Role>("passenger");
  const [screen, setScreen] = useState("welcome");
  const restoredSession = useRef(false);
  const screens = useMemo(() => (role === "passenger" ? passengerScreens : riderScreens), [role]);

  const onAuthenticated = useCallback((user: AuthUser) => {
    setRole(roleForUser(user));
    setScreen(landingScreenForUser(user));
  }, []);

  useEffect(() => {
    if (auth.isLoading || restoredSession.current) return;
    restoredSession.current = true;
    if (auth.user) onAuthenticated(auth.user);
  }, [auth.isLoading, auth.user, onAuthenticated]);

  const switchRole = (next: Role) => {
    setRole(next);
    setScreen(next === "passenger" ? "welcome" : "rider-welcome");
  };

  return (
    <div className="prototype-shell">
      {auth.initializationError && (
        <div className="session-alert form-message form-error" role="alert">
          Could not restore your session: {auth.initializationError}{" "}
          <button type="button" onClick={() => setScreen("login")}>
            Log in
          </button>
        </div>
      )}
      <aside className="prototype-panel">
        <div className="panel-brand">
          <Logo />
          <span>Interactive product prototype</span>
        </div>
        <div className="role-switch">
          <button
            className={role === "passenger" ? "active" : ""}
            onClick={() => switchRole("passenger")}
          >
            <Icon name="user" /> Passenger
          </button>
          <button className={role === "rider" ? "active" : ""} onClick={() => switchRole("rider")}>
            <Icon name="bike" /> Rider
          </button>
        </div>
        <div className="panel-heading">
          <span>{role === "passenger" ? "Passenger application" : "Rider application"}</span>
          <b>{screens.length} screens</b>
        </div>
        <nav className="screen-list">
          {screens.map((item, index) => (
            <button
              key={item.id}
              className={screen === item.id ? "active" : ""}
              onClick={() => setScreen(item.id)}
            >
              <span>{String(index + 1).padStart(2, "0")}</span>
              {item.label}
              <Icon name="arrow" size={16} />
            </button>
          ))}
        </nav>
        <div className="panel-note">
          <Icon name="shield" />
          <p>
            <b>Built around trust</b>
            <br />
            Identity, vehicle and trip security are visible at every step.
          </p>
        </div>
      </aside>
      <main className="device-stage">
        <div className="mobile-role-switch">
          <button
            onClick={() => switchRole("passenger")}
            className={role === "passenger" ? "active" : ""}
          >
            Passenger
          </button>
          <button onClick={() => switchRole("rider")} className={role === "rider" ? "active" : ""}>
            Rider
          </button>
        </div>
        <div className="device">
          <div className="speaker" />
          <ScreenView
            role={role}
            screen={screen}
            go={setScreen}
            user={auth.user}
            onLogin={auth.login}
            onRegister={auth.beginRegistration}
            onVerifyRegistration={auth.verifyRegistration}
            onResendRegistrationCode={auth.resendRegistrationCode}
            pendingPhoneNumber={auth.pendingPhoneNumber}
            onAuthenticated={onAuthenticated}
            onUpdateProfile={auth.updateProfile}
            onChangePassword={auth.changePassword}
            onLogout={auth.logout}
          />
        </div>
        <div className="mobile-screen-nav">
          {screens.map((item) => (
            <button
              className={screen === item.id ? "active" : ""}
              onClick={() => setScreen(item.id)}
              key={item.id}
            >
              {item.label}
            </button>
          ))}
        </div>
      </main>
    </div>
  );
}

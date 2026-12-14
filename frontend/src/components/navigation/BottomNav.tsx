import { Icon } from "../common/Icon";

export function BottomNav({ active, go }: { active: string; go: (s: string) => void }) {
  const items = [
    ["home", "Home", "home"],
    ["history", "Trips", "trips"],
    ["wallet", "Wallet", "wallet"],
    ["profile", "Profile", "user"],
  ];
  return (
    <nav className="bottom-nav">
      {items.map(([id, label, icon]) => (
        <button key={id} className={active === id ? "active" : ""} onClick={() => go(id)}>
          <Icon name={icon} />
          <span>{label}</span>
        </button>
      ))}
    </nav>
  );
}

export function RiderBottomNav({ active, go }: { active: string; go: (s: string) => void }) {
  const items = [
    ["dashboard", "Home", "home"],
    ["rider-history", "Trips", "trips"],
    ["earnings", "Earnings", "wallet"],
    ["rider-profile", "Profile", "user"],
  ];
  return (
    <nav className="bottom-nav">
      {items.map(([id, label, icon]) => (
        <button key={id} className={active === id ? "active" : ""} onClick={() => go(id)}>
          <Icon name={icon} />
          <span>{label}</span>
        </button>
      ))}
    </nav>
  );
}

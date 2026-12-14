import { Bell, ChevronDown, Search } from "lucide-react";

export function AdminTopbar({ user }: { user: { username?: string; role?: string } | null }) {
  return (
    <header className="admin-topbar">
      <div className="admin-search">
        <Search size={17} />
        <input aria-label="Search platform" placeholder="Search users, trips, incidents..." />
      </div>
      <div className="admin-top-actions">
        <button className="admin-icon-button" type="button" aria-label="Notifications"><Bell size={19} /><b>3</b></button>
        <div className="admin-avatar">AD</div>
        <div className="admin-top-profile"><strong>{user?.username || "Administrator"}</strong><span>{user?.role || "ADMIN"}</span></div>
        <ChevronDown size={15} />
      </div>
    </header>
  );
}

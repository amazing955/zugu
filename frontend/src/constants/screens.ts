import type { Screen } from "../types/navigation";

export const passengerScreens: Screen[] = [
  { id: "welcome", label: "Welcome" },
  { id: "login", label: "Log in" },
  { id: "register", label: "Register" },
  { id: "verify", label: "Verify" },
  { id: "home", label: "Home" },
  { id: "destination", label: "Destination" },
  { id: "fare", label: "Fare" },
  { id: "searching", label: "Searching" },
  { id: "found", label: "Rider found" },
  { id: "approaching", label: "Approaching" },
  { id: "trip", label: "In trip" },
  { id: "complete", label: "Complete" },
  { id: "history", label: "Trips" },
  { id: "wallet", label: "Wallet" },
  { id: "profile", label: "Profile" },
  { id: "edit-profile", label: "Edit profile" },
  { id: "change-password", label: "Change password" },
];

export const riderScreens: Screen[] = [
  { id: "rider-welcome", label: "Welcome" },
  { id: "login", label: "Log in" },
  { id: "rider-register", label: "Register" },
  { id: "pending", label: "Verification" },
  { id: "dashboard", label: "Dashboard" },
  { id: "incoming", label: "New request" },
  { id: "accepted", label: "Accepted" },
  { id: "navigation", label: "Navigation" },
  { id: "earnings", label: "Earnings" },
  { id: "rider-history", label: "Trips" },
  { id: "rider-profile", label: "Profile" },
  { id: "edit-profile", label: "Edit profile" },
  { id: "change-password", label: "Change password" },
];

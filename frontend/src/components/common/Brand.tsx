import React from "react";
import { Icon } from "./Icon";
import { RIDER } from "../../constants/assets";

export function Logo({ light = false, compact = false }: { light?: boolean; compact?: boolean }) {
  return (
    <div className={`logo ${light ? "logo-light" : ""}`}>
      <svg viewBox="0 0 44 44" aria-hidden>
        <rect width="44" height="44" rx="13" fill={light ? "white" : "#1769E8"} />
        <path
          d="M11 13h22l-13 18h13"
          fill="none"
          stroke={light ? "#1769E8" : "white"}
          strokeWidth="6"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      {!compact && <b>ZUGU</b>}
    </div>
  );
}

export function StatusBar({ light = false }: { light?: boolean }) {
  return (
    <div className={`statusbar ${light ? "light" : ""}`}>
      <span>9:41</span>
      <span className="status-icons">● ◒ ▰</span>
    </div>
  );
}

export function Avatar({
  size = 48,
  rider = false,
  src,
}: {
  size?: number;
  rider?: boolean;
  src?: string;
}) {
  return (
    <img
      className="avatar"
      style={{ width: size, height: size }}
      src={
        src ||
        (rider
          ? RIDER
          : `https://images.unsplash.com/photo-1506794778202-cad84cf45f1d?crop=faces&fit=crop&w=${size * 3}&h=${size * 3}`)
      }
      alt={rider ? "ZUGU rider" : "Profile"}
    />
  );
}

export function Verified({ children = "Verified" }: { children?: React.ReactNode }) {
  return (
    <span className="verified">
      <Icon name="shield" size={13} />
      {children}
    </span>
  );
}

export function SafetyStrip() {
  return (
    <div className="safety-strip">
      <Icon name="shield" />
      <div>
        <b>Your safety, always visible</b>
        <span>Verified riders · Live tracking · Trip PIN</span>
      </div>
    </div>
  );
}

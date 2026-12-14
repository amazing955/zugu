import React from "react";
import { Icon } from "./Icon";

export function TopBar({
  title,
  onBack,
  action,
}: {
  title: string;
  onBack?: () => void;
  action?: React.ReactNode;
}) {
  return (
    <div className="topbar">
      <button className="icon-button" onClick={onBack} aria-label="Go back">
        <Icon name="back" />
      </button>
      <h2>{title}</h2>
      <div className="top-action">{action || <span />}</div>
    </div>
  );
}

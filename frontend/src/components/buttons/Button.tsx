import React from "react";

export function Button({
  children,
  onClick,
  kind = "primary",
  disabled = false,
  type = "button",
}: {
  children: React.ReactNode;
  onClick?: () => void;
  kind?: "primary" | "secondary" | "danger" | "ghost";
  disabled?: boolean;
  type?: "button" | "submit" | "reset";
}) {
  return (
    <button type={type} disabled={disabled} onClick={onClick} className={`button button-${kind}`}>
      {children}
    </button>
  );
}

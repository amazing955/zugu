import type { ReactNode } from "react";

export function ManagementPage({ title, subtitle, actions, children }: {
  title: string;
  subtitle: string;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="admin-page">
      <header className="admin-page-header"><div><h1>{title}</h1><p>{subtitle}</p></div>{actions && <div className="admin-header-tools">{actions}</div>}</header>
      <div className="admin-card management-card">{children}</div>
    </div>
  );
}

export function DataTable({ columns, rows, empty = "No records found." }: {
  columns: string[];
  rows: ReactNode[];
  empty?: string;
}) {
  return rows.length ? (
    <div className="admin-table-wrap"><table className="admin-table"><thead><tr>{columns.map((column) => <th key={column}>{column}</th>)}</tr></thead><tbody>{rows}</tbody></table></div>
  ) : <div className="admin-empty"><b>{empty}</b></div>;
}

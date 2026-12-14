import type { LucideIcon } from "lucide-react";

export function StatCard({ label, value, icon: Icon, tone, trend }: {
  label: string;
  value: number | string;
  icon: LucideIcon;
  tone: "blue" | "teal" | "green" | "purple" | "red";
  trend?: string;
}) {
  return (
    <article className={`admin-stat-card ${tone}`}>
      <div className="admin-stat-icon"><Icon size={20} /></div>
      <div><span>{label}</span><strong>{value}</strong></div>
      {trend && <small><b>{trend}</b> this month</small>}
      <span className="stat-spark" aria-hidden />
    </article>
  );
}

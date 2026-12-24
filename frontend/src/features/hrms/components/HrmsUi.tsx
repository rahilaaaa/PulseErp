import type { ReactNode } from "react";
import PageHeader from "../../../shared/components/PageHeader";
import type { Breadcrumb } from "../../../shared/components/PageHeader";

import "../Hrms.css";

export function HrmsHeader({ title, actions, description, parents = [] }: {
  title: string;
  actions?: ReactNode;
  description?: ReactNode;
  parents?: readonly Breadcrumb[];
}) {
  return <PageHeader title={title} actions={actions} description={description}
    breadcrumbs={[{ label: "HRMS", to: "/hrms" }, ...parents]} />;
}

export function HrmsTable({ title, controls, children, empty, loading, error }: {
  title: string;
  controls?: ReactNode;
  children: ReactNode;
  empty?: string | false;
  loading?: boolean;
  error?: string;
}) {
  return (
    <section className="hrms-card hrms-table-card">
      <div className="hrms-section-heading">
        <h2>{title}</h2>
        {controls}
      </div>
      {loading ? <HrmsFeedback kind="loading">Loading {title.toLowerCase()}...</HrmsFeedback>
        : empty ? (error ? null : <HrmsFeedback>{empty}</HrmsFeedback>)
        : <div className="hrms-table-scroll" role="region" aria-label={title} tabIndex={0}>
            <table aria-label={title}>{children}</table>
          </div>}
    </section>
  );
}

export function HrmsFeedback({ children, kind = "empty" }: {
  children: ReactNode;
  kind?: "loading" | "empty" | "error" | "success";
}) {
  return <p className={`hrms-${kind}`} role={kind === "error" ? "alert" : "status"}>{children}</p>;
}

export function StatusBadge({ status }: { status: string }) {
  return <span className="hrms-status" data-status={status}>{status.replaceAll("_", " ")}</span>;
}

export function Metrics({ items }: { items: readonly { label: string; value: ReactNode }[] }) {
  return (
    <dl className="hrms-metrics">
      {items.map(({ label, value }) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
    </dl>
  );
}

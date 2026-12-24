import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import "./PageHeader.css";

export interface Breadcrumb {
  label: string;
  to: string;
}

interface PageHeaderProps {
  title: string;
  breadcrumbs?: readonly Breadcrumb[];
  description?: ReactNode;
  actions?: ReactNode;
  count?: number;
}

export default function PageHeader({ title, breadcrumbs, description, actions, count }: PageHeaderProps) {
  return (
    <header className="erp-page-header">
      {breadcrumbs?.length ? (
        <nav aria-label="Breadcrumb">
          <ol>
            {breadcrumbs.map(({ label, to }) => <li key={to}><Link to={to}>{label}</Link></li>)}
            <li aria-current="page">{title}</li>
          </ol>
        </nav>
      ) : null}
      <div className="erp-page-header-row">
        <div>
          <h1>{title}{count !== undefined && <span className="erp-page-count">{count}</span>}</h1>
          {description && <p>{description}</p>}
        </div>
        {actions && <div className="erp-page-header-actions">{actions}</div>}
      </div>
    </header>
  );
}

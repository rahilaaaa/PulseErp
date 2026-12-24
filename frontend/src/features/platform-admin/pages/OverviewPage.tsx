
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getPlatformAdminOverview } from "../api";
import type { PlatformAdminOverview } from "../types";
import "./PlatformAdminPages.css";

export default function OverviewPage() {
  const [data, setData] = useState<PlatformAdminOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    getPlatformAdminOverview()
      .then((result) => {
        if (active) setData(result);
      })
      .catch(() => {
        if (active) setError("Unable to load platform overview.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return <div className="pa-state">Loading platform overview...</div>;
  }

  if (error || !data) {
    return <div className="pa-alert pa-alert-error">{error || "No overview data available."}</div>;
  }

  const companyStats = [
    { label: "Total companies", value: data.companies.total },
    { label: "Active companies", value: data.companies.active },
    { label: "Pending companies", value: data.companies.pending },
    { label: "Suspended companies", value: data.companies.suspended },
  ];

  const userStats = [
    { label: "Total users", value: data.users.total },
    { label: "Active users", value: data.users.active },
    { label: "Active memberships", value: data.active_memberships },
    { label: "Installed modules", value: data.installed_modules },
  ];

  const statusTotal = Math.max(data.companies.total, 1);

  return (
    <div className="pa-page">
      <div className="pa-page-heading">
        <div>
          <span className="pa-eyebrow">PLATFORM ADMINISTRATION</span>
          <h1>Overview</h1>
          <p>Monitor your Pulse platform and company activity.</p>
        </div>
        <Link to="/platform-admin/companies" className="pa-button pa-button-primary">
          View companies
        </Link>
      </div>

      <section className="pa-section">
        <div className="pa-section-heading">
          <h2>Company statistics</h2>
        </div>

        <div className="pa-stat-grid">
          {companyStats.map((item, index) => (
            <div className="pa-stat-card" key={item.label}>
              <span className="pa-stat-label">{item.label}</span>
              <strong className="pa-stat-value">{item.value.toLocaleString()}</strong>
              <span className={`pa-stat-indicator pa-stat-indicator-${index}`} />
            </div>
          ))}
        </div>
      </section>

      <section className="pa-section">
        <div className="pa-section-heading">
          <h2>Platform activity</h2>
        </div>

        <div className="pa-stat-grid">
          {userStats.map((item) => (
            <div className="pa-stat-card" key={item.label}>
              <span className="pa-stat-label">{item.label}</span>
              <strong className="pa-stat-value">{item.value.toLocaleString()}</strong>
            </div>
          ))}
        </div>
      </section>

      <section className="pa-section">
        <div className="pa-section-heading">
          <div>
            <h2>Company distribution</h2>
            <p>Current distribution by company status.</p>
          </div>
          <span className="pa-muted">
            {data.companies.total.toLocaleString()} companies
          </span>
        </div>

        <div className="pa-panel">
          {[
            { label: "Active", value: data.companies.active, color: "active" },
            { label: "Pending", value: data.companies.pending, color: "pending" },
            { label: "Suspended", value: data.companies.suspended, color: "suspended" },
          ].map((item) => {
            const percentage = (item.value / statusTotal) * 100;

            return (
              <div className="pa-distribution-row" key={item.label}>
                <div className="pa-distribution-label">
                  <span>{item.label}</span>
                  <strong>{item.value}</strong>
                </div>
                <div className="pa-progress-track">
                  <div
                    className={`pa-progress-fill pa-progress-${item.color}`}
                    style={{ width: `${percentage}%` }}
                  />
                </div>
                <span className="pa-muted">
                  {percentage.toFixed(1)}%
                </span>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}

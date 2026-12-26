
import { useCallback, useMemo, useEffect, useState } from "react";
import type { FormEvent } from "react";
import "./PlatformAdminPages.css";
import { Link } from "react-router-dom";
import { getPlatformAdminCompanies } from "../api";
import type {
  CompanyListParams,
  CompanyStatus,
  PaginatedResponse,
  PlatformAdminCompany,
} from "../types";

import { PAGINATION_PAGE_SIZE as PAGE_SIZE } from "../../../shared/config/pagination";

function formatDate(value: string) {
  return new Date(value).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function StatusBadge({ status }: { status: CompanyStatus }) {
  return (
    <span className={`pa-status pa-status-${status}`}>
      {status.charAt(0).toUpperCase() + status.slice(1)}
    </span>
  );
}

export default function CompaniesPage() {
  const [data, setData] = useState<
    PaginatedResponse<PlatformAdminCompany> | null
  >(null);
  const [error, setError] = useState("");

  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<CompanyStatus | "">("");
  const [industry, setIndustry] = useState("");
  const [ordering, setOrdering] =
    useState<CompanyListParams["ordering"]>("-created_at");
  const [page, setPage] = useState(1);

  const [retry, setRetry] = useState(0);
  const request = useMemo(() => ({ page, search, status, industry, ordering, retry }), [page, search, status, industry, ordering, retry]);
  const [completed, setCompleted] = useState<typeof request | null>(null);
  const loading = completed !== request;

  const loadCompanies = useCallback((isCurrent: () => boolean = () => true) => {
    const { page, search, status, industry, ordering } = request;
    return getPlatformAdminCompanies({
        page,
        page_size: PAGE_SIZE,
        search,
        status,
        industry,
        ordering,
      })
      .then((result) => {
        if (!isCurrent()) return;
        setError("");
        setData(result);
      }).catch(() => {
        if (!isCurrent()) return;
        setError("Unable to load companies. Please try again.");
      }).finally(() => {
        if (!isCurrent()) return;
        setCompleted(request);
      });
  }, [request]);

  useEffect(() => {
    let active = true;
    void loadCompanies(() => active);
    return () => { active = false; };
  }, [loadCompanies]);

  function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPage(1);
    setSearch(searchInput.trim());
  }

  function handleFilterChange<T extends string>(
    setter: React.Dispatch<React.SetStateAction<T>>,
    value: T
  ) {
    setter(value);
    setPage(1);
  }

  return (
    <div className="pa-page">
      <div className="pa-page-heading">
        <div>
          <span className="pa-eyebrow">PLATFORM MANAGEMENT</span>
          <h1>Companies</h1>
          <p>Manage and monitor all registered companies.</p>
        </div>

        <div className="pa-heading-count">
          <strong>{data?.count ?? 0}</strong>
          <span>Total companies</span>
        </div>
      </div>

      <section className="pa-panel">
        <div className="pa-toolbar">
          <form className="pa-search-form" onSubmit={handleSearch}>
            <input
              className="pa-input"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
              placeholder="Search company, email or industry..."
            />

            <button type="submit" className="pa-button pa-button-primary">
              Search
            </button>
          </form>

          <div className="pa-filters">
            <select
              className="pa-select"
              value={status}
              onChange={(event) =>
                handleFilterChange(
                  setStatus,
                  event.target.value as CompanyStatus | ""
                )
              }
            >
              <option value="">All statuses</option>
              <option value="active">Active</option>
              <option value="pending">Pending</option>
              <option value="suspended">Suspended</option>
            </select>

            <input
              className="pa-input pa-industry-filter"
              value={industry}
              onChange={(event) =>
                handleFilterChange(setIndustry, event.target.value)
              }
              placeholder="Filter by industry"
            />

            <select
              className="pa-select"
              value={ordering}
              onChange={(event) => {
                setOrdering(
                  event.target.value as CompanyListParams["ordering"]
                );
                setPage(1);
              }}
            >
              <option value="-created_at">Newest first</option>
              <option value="created_at">Oldest first</option>
              <option value="name">Name A–Z</option>
              <option value="-name">Name Z–A</option>
              <option value="status">Status ascending</option>
              <option value="-status">Status descending</option>
            </select>
          </div>
        </div>

        {error && (
          <div className="pa-alert pa-alert-error">
            {error}
            <button
              className="pa-text-button"
              onClick={() => { setError(""); setRetry((value) => value + 1); }}
            >
              Retry
            </button>
          </div>
        )}

        <div className="pa-table-wrapper" role="region" tabIndex={0} aria-label="Companies">
          <table className="pa-table">
            <thead>
              <tr>
                <th>Company</th>
                <th>Industry</th>
                <th>Business email</th>
                <th>Status</th>
                <th>Members</th>
                <th>Modules</th>
                <th>Registered</th>
                <th />
              </tr>
            </thead>

            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={8} className="pa-table-message">
                    Loading companies...
                  </td>
                </tr>
              ) : !data?.results.length ? (
                <tr>
                  <td colSpan={8} className="pa-table-message">
                    No companies found.
                  </td>
                </tr>
              ) : (
                data.results.map((company) => (
                  <tr key={company.id}>
                    <td>
                      <strong>{company.name}</strong>
                      <small className="pa-table-subtext">
                        ID: {company.id}
                      </small>
                    </td>

                    <td>{company.industry || "—"}</td>
                    <td>{company.business_email || "—"}</td>
                    <td>
                      <StatusBadge status={company.status} />
                    </td>
                    <td>{company.active_memberships_count}</td>
                    <td>{company.installed_modules_count}</td>
                    <td>{formatDate(company.created_at)}</td>

                    <td>
                      <Link
                        className="pa-table-link"
                        to={`/platform-admin/companies/${company.id}`}
                      >
                        View details
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="pa-pagination">
          <span>
            {data
              ? `Showing ${data.results.length} of ${data.count} companies`
              : "Loading results..."}
          </span>

          <div className="pa-pagination-actions">
            <button
              className="pa-button pa-button-secondary"
              disabled={loading || !data?.previous}
              onClick={() => setPage((current) => Math.max(1, current - 1))}
            >
              Previous
            </button>

            <span>Page {page}</span>

            <button
              className="pa-button pa-button-secondary"
              disabled={loading || !data?.next}
              onClick={() => setPage((current) => current + 1)}
            >
              Next
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}

import ModalFrame from "../../../shared/components/ModalFrame";

import { useCallback, useEffect, useMemo, useState } from "react";

import {
  getPlatformAdminModules,
  getPlatformAdminModuleCompanies,
  updatePlatformAdminModuleStatus,
} from "../api";

import type {
  ModuleLifecycleStatus,
  PaginatedResponse,
  PlatformAdminModule,
  PlatformAdminModuleCompany,
} from "../types";

import "./PlatformAdminPages.css";

import { PAGINATION_PAGE_SIZE as PAGE_SIZE } from "../../../shared/config/pagination";

type StatusFilter = "all" | ModuleLifecycleStatus;
type RegistrationFilter = "all" | "registered" | "unregistered";
type InstallationFilter = "all" | "installed" | "never_installed";
type SortOption = "name" | "most_installed" | "least_installed";

const STATUS_OPTIONS: {
  value: StatusFilter;
  label: string;
}[] = [
  { value: "all", label: "All statuses" },
  { value: "available", label: "Available" },
  { value: "coming_soon", label: "Coming Soon" },
  { value: "maintenance", label: "Maintenance" },
  { value: "disabled", label: "Disabled" },
  { value: "retired", label: "Retired" },
];

const LIFECYCLE_STATUSES: {
  value: ModuleLifecycleStatus;
  label: string;
}[] = [
  { value: "coming_soon", label: "Coming Soon" },
  { value: "available", label: "Available" },
  { value: "disabled", label: "Disabled" },
  { value: "maintenance", label: "Maintenance" },
  { value: "retired", label: "Retired" },
];

function formatStatus(status: ModuleLifecycleStatus): string {
  return status.replaceAll("_", " ");
}

function statusClass(status: ModuleLifecycleStatus): string {
  return `pam-status-${status}`;
}

function getInstallationCount(module: PlatformAdminModule): number {
  return Number(module.installed_companies) || 0;
}

function getTotalCompanyCount(module: PlatformAdminModule): number {
  return (
    (Number(module.installed_companies) || 0) +
    (Number(module.uninstalled_companies) || 0)
  );
}

export default function ModulesPage() {
  // Catalog state
  const [modules, setModules] = useState<PlatformAdminModule[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refreshing, setRefreshing] = useState(false);

  // Catalog filters
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] =
    useState<StatusFilter>("all");
  const [registrationFilter, setRegistrationFilter] =
    useState<RegistrationFilter>("all");
  const [installationFilter, setInstallationFilter] =
    useState<InstallationFilter>("all");
  const [sortOption, setSortOption] =
    useState<SortOption>("name");

  // Details view
  const [selectedModuleKey, setSelectedModuleKey] =
    useState<string | null>(null);

  // Lifecycle management
  const [selectedStatuses, setSelectedStatuses] = useState<
    Record<string, ModuleLifecycleStatus>
  >({});
  const [pendingStatusChange, setPendingStatusChange] =
    useState<PlatformAdminModule | null>(null);
  const [updatingModule, setUpdatingModule] = useState<string | null>(
    null,
  );
  const [statusErrors, setStatusErrors] = useState<
    Record<string, string>
  >({});
  const [statusSuccess, setStatusSuccess] = useState<
    Record<string, string>
  >({});

  // Company installations
  const [companyData, setCompanyData] = useState<
    Record<string, PaginatedResponse<PlatformAdminModuleCompany>>
  >({});
  const [companyPages, setCompanyPages] = useState<
    Record<string, number>
  >({});
  const [companyLoading, setCompanyLoading] = useState<string | null>(
    null,
  );
  const [companyErrors, setCompanyErrors] = useState<
    Record<string, string>
  >({});

  const selectedModule = modules.find(
    (module) => module.key === selectedModuleKey,
  ) ?? null;

  // Fetch module catalog
  const loadModules = useCallback(async () => {
    const result = await getPlatformAdminModules();
    setModules(result);
  }, []);

  useEffect(() => {
    let active = true;

    getPlatformAdminModules()
      .then((result) => {
        if (active) {
          setModules(result);
        }
      })
      .catch(() => {
        if (active) {
          setError("Unable to load modules. Please try again.");
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, []);

  // Refresh catalog
  async function refreshModules() {
    setRefreshing(true);
    setError("");

    try {
      await loadModules();
    } catch {
      setError("Unable to refresh modules. Please try again.");
      throw new Error("Module catalog refresh failed.");
    } finally {
      setRefreshing(false);
    }
  }

  // Load company installations
  async function loadModuleCompanies(
    moduleKey: string,
    page = 1,
  ) {
    setCompanyLoading(moduleKey);

    setCompanyErrors((current) => ({
      ...current,
      [moduleKey]: "",
    }));

    try {
      const result = await getPlatformAdminModuleCompanies(
        moduleKey,
        page,
        PAGE_SIZE,
      );

      setCompanyData((current) => ({
        ...current,
        [moduleKey]: result,
      }));

      setCompanyPages((current) => ({
        ...current,
        [moduleKey]: page,
      }));
    } catch {
      setCompanyErrors((current) => ({
        ...current,
        [moduleKey]: "Unable to load company installations.",
      }));
    } finally {
      setCompanyLoading(null);
    }
  }

  // Open module details
  function openModuleDetails(moduleKey: string) {
    setSelectedModuleKey(moduleKey);

    if (!companyData[moduleKey]) {
      void loadModuleCompanies(moduleKey);
    }
  }

  function closeModuleDetails() {
    setSelectedModuleKey(null);
  }

  // Summary statistics
  const statistics = useMemo(() => {
    return {
      total: modules.length,
      available: modules.filter(
        (module) => module.status === "available",
      ).length,
      comingSoon: modules.filter(
        (module) => module.status === "coming_soon",
      ).length,
      maintenance: modules.filter(
        (module) => module.status === "maintenance",
      ).length,
      disabled: modules.filter(
        (module) => module.status === "disabled",
      ).length,
      retired: modules.filter(
        (module) => module.status === "retired",
      ).length,
      installed: modules.reduce(
        (total, module) => total + getInstallationCount(module),
        0,
      ),
    };
  }, [modules]);

  // Search, filter and sort
  const filteredModules = useMemo(() => {
    const normalizedSearch = search.trim().toLowerCase();

    const result = modules.filter((module) => {
      const matchesSearch =
        !normalizedSearch ||
        module.name.toLowerCase().includes(normalizedSearch) ||
        module.key.toLowerCase().includes(normalizedSearch) ||
        module.description.toLowerCase().includes(normalizedSearch);

      const matchesStatus =
        statusFilter === "all" ||
        module.status === statusFilter;

      const matchesRegistration =
        registrationFilter === "all" ||
        (registrationFilter === "registered" &&
          module.is_registered) ||
        (registrationFilter === "unregistered" &&
          !module.is_registered);

      const installedCount = getInstallationCount(module);

      const matchesInstallation =
        installationFilter === "all" ||
        (installationFilter === "installed" &&
          installedCount > 0) ||
        (installationFilter === "never_installed" &&
          installedCount === 0);

      return (
        matchesSearch &&
        matchesStatus &&
        matchesRegistration &&
        matchesInstallation
      );
    });

    return [...result].sort((a, b) => {
      if (sortOption === "most_installed") {
        return (
          getInstallationCount(b) - getInstallationCount(a) ||
          a.name.localeCompare(b.name)
        );
      }

      if (sortOption === "least_installed") {
        return (
          getInstallationCount(a) - getInstallationCount(b) ||
          a.name.localeCompare(b.name)
        );
      }

      return a.name.localeCompare(b.name);
    });
  }, [
    modules,
    search,
    statusFilter,
    registrationFilter,
    installationFilter,
    sortOption,
  ]);

  // Clear all filters
  function clearFilters() {
    setSearch("");
    setStatusFilter("all");
    setRegistrationFilter("all");
    setInstallationFilter("all");
    setSortOption("name");
  }

  // Request lifecycle update
  function requestStatusUpdate(module: PlatformAdminModule) {
    const nextStatus =
      selectedStatuses[module.key] ?? module.status;

    setStatusErrors((current) => ({
      ...current,
      [module.key]: "",
    }));

    if (nextStatus === module.status) {
      return;
    }

    if (
      nextStatus === "available" &&
      !module.is_registered
    ) {
      setStatusErrors((current) => ({
        ...current,
        [module.key]:
          "This module cannot be made available because its plugin code is not registered.",
      }));
      return;
    }

    setPendingStatusChange(module);
  }

  // Confirm lifecycle update
  async function handleStatusUpdate(module: PlatformAdminModule) {
    const nextStatus =
      selectedStatuses[module.key] ?? module.status;

    if (
      nextStatus === module.status ||
      updatingModule !== null
    ) {
      return;
    }

    if (
      nextStatus === "available" &&
      !module.is_registered
    ) {
      setStatusErrors((current) => ({
        ...current,
        [module.key]:
          "Plugin code must be registered before making this module available.",
      }));
      return;
    }

    setUpdatingModule(module.key);

    setStatusErrors((current) => ({
      ...current,
      [module.key]: "",
    }));

    setStatusSuccess((current) => ({
      ...current,
      [module.key]: "",
    }));

    try {
      await updatePlatformAdminModuleStatus(
        module.key,
        nextStatus,
      );

      // Update the local catalog immediately.
      setModules((current) =>
        current.map((item) =>
          item.key === module.key
            ? { ...item, status: nextStatus }
            : item,
        ),
      );

      setSelectedStatuses((current) => {
        const updated = { ...current };
        delete updated[module.key];
        return updated;
      });

      setStatusSuccess((current) => ({
        ...current,
        [module.key]: "Module status updated successfully.",
      }));

      // Refresh counts and other server-side fields.
      try {
        await loadModules();
      } catch {
        // Keep the successful local status update.
      }
    } catch {
      setStatusErrors((current) => ({
        ...current,
        [module.key]:
          "Unable to update module status. Please try again.",
      }));
    } finally {
      setUpdatingModule(null);
      setPendingStatusChange(null);
    }
  }

  if (loading) {
    return (
      <div className="pa-state">
        Loading module catalog...
      </div>
    );
  }

  if (error && modules.length === 0) {
    return (
      <div className="pa-alert pa-alert-error">
        {error}
        <button
          type="button"
          className="pa-text-button"
          onClick={() => {
            setError("");
            setLoading(true);
            void loadModules()
              .catch(() => {
                setError("Unable to load modules. Please try again.");
              })
              .finally(() => setLoading(false));
          }}
        >
          Retry
        </button>
      </div>
    );
  }

  // ============================================================
  // MODULE DETAILS VIEW
  // ============================================================

  if (selectedModule) {
    const companies = companyData[selectedModule.key];
    const companyPage = companyPages[selectedModule.key] ?? 1;

    const selectedStatus =
      selectedStatuses[selectedModule.key] ??
      selectedModule.status;

    const isUpdating =
      updatingModule === selectedModule.key;

    return (
      <div className="pa-page pam-page">
        <div className="pam-details-topbar">
          <button
            type="button"
            className="pam-back-button"
            onClick={closeModuleDetails}
          >
            <span aria-hidden="true">←</span>
            Back to modules
          </button>

        </div>

        {error && (
          <div className="pa-alert pa-alert-error">{error}</div>
        )}

        <section className="pa-panel pam-details-header">
          <div className="pam-details-identity">
            <div className="pam-module-icon pam-module-icon-large">
              {selectedModule.name.charAt(0).toUpperCase()}
            </div>

            <div>
              <div className="pam-title-line">
                <h1>{selectedModule.name}</h1>

                <span
                  className={`pam-status ${statusClass(
                    selectedModule.status,
                  )}`}
                >
                  {formatStatus(selectedModule.status)}
                </span>
              </div>

              <p>{selectedModule.description || "No description available."}</p>

              <span className="pam-module-meta">
                {selectedModule.key} · Version{" "}
                {selectedModule.version || "—"}
              </span>
            </div>
          </div>

          <div className="pam-registration-summary">
            <span
              className={`pam-registration-dot ${
                selectedModule.is_registered
                  ? "registered"
                  : "unregistered"
              }`}
            />
            {selectedModule.is_registered
              ? "Plugin registered"
              : "Plugin not registered"}
          </div>
        </section>

        {/* Installation summary */}
        <div className="pam-details-stats">
          <div className="pam-detail-stat">
            <span>Installed companies</span>
            <strong>{selectedModule.installed_companies}</strong>
          </div>

          <div className="pam-detail-stat">
            <span>Uninstalled companies</span>
            <strong>{selectedModule.uninstalled_companies}</strong>
          </div>

          <div className="pam-detail-stat">
            <span>Total company records</span>
            <strong>{getTotalCompanyCount(selectedModule)}</strong>
          </div>
        </div>

        {/* Global lifecycle management */}
        <section className="pa-panel pam-management-panel">
          <div className="pam-section-title">
            <h2>Global availability</h2>

            <span className="pam-current-status">
              Current: {formatStatus(selectedModule.status)}
            </span>
          </div>

          <div className="pam-lifecycle-control">
            <label htmlFor="pam-lifecycle-select">Lifecycle status</label>

            <div className="pam-lifecycle-actions">
              <select
                id="pam-lifecycle-select"
                value={selectedStatus}
                disabled={isUpdating || updatingModule !== null}
                onChange={(event) =>
                  setSelectedStatuses((current) => ({
                    ...current,
                    [selectedModule.key]: event.target
                      .value as ModuleLifecycleStatus,
                  }))
                }
              >
                {LIFECYCLE_STATUSES.map((status) => (
                  <option
                    key={status.value}
                    value={status.value}
                    disabled={
                      status.value === "available" &&
                      !selectedModule.is_registered
                    }
                  >
                    {status.label}
                  </option>
                ))}
              </select>

              <button
                type="button"
                className="pa-button pa-button-primary"
                disabled={
                  isUpdating ||
                  updatingModule !== null ||
                  selectedStatus === selectedModule.status
                }
                onClick={() => requestStatusUpdate(selectedModule)}
              >
                {isUpdating ? "Updating..." : "Apply changes"}
              </button>
            </div>
          </div>

          {!selectedModule.is_registered && (
            <p className="pam-warning-text">
              This module's plugin code is not registered. It cannot
              be made available for new installations.
            </p>
          )}

          {statusErrors[selectedModule.key] && (
            <div className="pa-alert pa-alert-error">
              {statusErrors[selectedModule.key]}
            </div>
          )}

          {statusSuccess[selectedModule.key] && (
            <div className="pam-success-message">
              {statusSuccess[selectedModule.key]}
            </div>
          )}
        </section>

        {/* Company installations */}
        <section className="pa-panel pam-companies-panel">
          <div className="pam-section-title">
            <h2>Company installations</h2>

            <span className="pam-company-count">
              {selectedModule.installed_companies} installed
            </span>
          </div>

          {companyLoading === selectedModule.key ? (
            <div className="pa-state">Loading company installations...</div>
          ) : companyErrors[selectedModule.key] ? (
            <div className="pa-alert pa-alert-error">
              {companyErrors[selectedModule.key]}
              <button
                type="button"
                className="pa-text-button"
                onClick={() =>
                  void loadModuleCompanies(
                    selectedModule.key,
                    companyPage,
                  )
                }
              >
                Retry
              </button>
            </div>
          ) : !companies?.results.length ? (
            <div className="pam-empty-companies">
              <h3>No installed companies</h3>
            </div>
          ) : (
            <>
              <div className="pa-table-wrapper" role="region" tabIndex={0} aria-label="Company installations">
                <table className="pa-table">
                  <thead>
                    <tr>
                      <th>Company</th>
                      <th>Industry</th>
                      <th>Business email</th>
                      <th>Company status</th>
                      <th>Subscription</th>
                      <th>Payment</th>
                      <th>Installation date</th>
                    </tr>
                  </thead>

                  <tbody>
                    {companies.results.map((company) => (
                      <tr key={company.company_id}>
                        <td>
                          <strong>{company.company_name}</strong>
                        </td>
                        <td>{company.industry || "—"}</td>
                        <td>{company.business_email || "—"}</td>
                        <td>
                          <span
                            className={`pa-status pa-status-${company.company_status}`}
                          >
                            {company.company_status}
                          </span>
                        </td>
                        <td>
                          <span className={`pa-status pa-status-${company.subscription_status}`}>
                            {company.subscription_status === "not_applicable"
                              ? "Not applicable"
                              : company.subscription_status}
                          </span>
                        </td>
                        <td>
                          <span className={`pa-status pa-status-${company.payment_status}`}>
                            {company.payment_status === "not_applicable"
                              ? "Not applicable"
                              : company.payment_status}
                          </span>
                        </td>
                        <td>
                          {company.installed_at
                            ? new Date(
                                company.installed_at,
                              ).toLocaleDateString()
                            : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="pa-pagination">
                <span>{companies.count} installed companies</span>

                <div className="pa-pagination-actions">
                  <button
                    type="button"
                    className="pa-button pa-button-secondary"
                    disabled={
                      !companies.previous ||
                      companyLoading === selectedModule.key
                    }
                    onClick={() =>
                      void loadModuleCompanies(
                        selectedModule.key,
                        companyPage - 1,
                      )
                    }
                  >
                    Previous
                  </button>

                  <span>Page {companyPage}</span>

                  <button
                    type="button"
                    className="pa-button pa-button-secondary"
                    disabled={
                      !companies.next ||
                      companyLoading === selectedModule.key
                    }
                    onClick={() =>
                      void loadModuleCompanies(
                        selectedModule.key,
                        companyPage + 1,
                      )
                    }
                  >
                    Next
                  </button>
                </div>
              </div>
            </>
          )}
        </section>

        {/* Lifecycle confirmation */}
        {pendingStatusChange && (
          <ModalFrame labelledBy="pam-confirm-title" busy={updatingModule !== null}
            onClose={() => setPendingStatusChange(null)}>
              <div className="pam-modal-icon">!</div>

              <h2 id="pam-confirm-title">
                Change module availability?
              </h2>

              <p>
                Change{" "}
                <strong>{pendingStatusChange.name}</strong> from{" "}
                <strong>
                  {formatStatus(pendingStatusChange.status)}
                </strong>{" "}
                to{" "}
                <strong>
                  {formatStatus(
                    selectedStatuses[pendingStatusChange.key] ??
                      pendingStatusChange.status,
                  )}
                </strong>
                ?
              </p>

              <div className="pam-impact-notice">
                <span className="pam-impact-icon">i</span>
                <p>
                  This affects new installations only. Existing company
                  installations and their data will remain unchanged.
                </p>
              </div>

              <div className="pam-modal-actions">
                <button
                  type="button"
                  className="pa-button pa-button-secondary"
                  disabled={updatingModule !== null}
                  onClick={() => setPendingStatusChange(null)}
                >
                  Cancel
                </button>

                <button
                  type="button"
                  className="pa-button pa-button-primary"
                  disabled={updatingModule !== null}
                  onClick={() =>
                    void handleStatusUpdate(pendingStatusChange)
                  }
                >
                  {updatingModule === pendingStatusChange.key
                    ? "Updating..."
                    : "Confirm change"}
                </button>
              </div>
          </ModalFrame>
        )}
      </div>
    );
  }

  // ============================================================
  // MODULE CATALOG VIEW
  // ============================================================

  return (
    <div className="pa-page pam-page">
      <div className="pam-page-heading">
        <div>
          <h1>Modules</h1>
        </div>

        <button
          type="button"
          className="pa-button pa-button-secondary"
          disabled={refreshing || updatingModule !== null}
          onClick={() => {
            void refreshModules().catch(() => undefined);
          }}
        >
          {refreshing ? "Refreshing..." : "Refresh catalog"}
        </button>
      </div>

      {error && (
        <div className="pa-alert pa-alert-error">{error}</div>
      )}

      {/* Summary cards */}
      <div className="pam-summary-grid">
        <div className="pam-summary-card">
          <span className="pam-summary-icon pam-icon-blue">M</span>
          <div>
            <span>Total modules</span>
            <strong>{statistics.total}</strong>
          </div>
        </div>

        <div className="pam-summary-card">
          <span className="pam-summary-icon pam-icon-green">A</span>
          <div>
            <span>Available</span>
            <strong>{statistics.available}</strong>
          </div>
        </div>

        <div className="pam-summary-card">
          <span className="pam-summary-icon pam-icon-orange">S</span>
          <div>
            <span>Maintenance</span>
            <strong>{statistics.maintenance}</strong>
          </div>
        </div>

        <div className="pam-summary-card">
          <span className="pam-summary-icon pam-icon-gray">D</span>
          <div>
            <span>Disabled</span>
            <strong>{statistics.disabled}</strong>
          </div>
        </div>

        <div className="pam-summary-card">
          <span className="pam-summary-icon pam-icon-purple">I</span>
          <div>
            <span>Installed records</span>
            <strong>{statistics.installed}</strong>
          </div>
        </div>
      </div>

      <section className="pam-catalog-section">
        <div className="pam-search-row">
          <div className="pam-search-box">
            <span aria-hidden="true">⌕</span>
            <input
              type="search"
              value={search}
              placeholder="Search modules..."
              aria-label="Search modules"
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>

          <select
            className="pam-filter-select"
            aria-label="Filter by lifecycle status"
            value={statusFilter}
            onChange={(event) =>
              setStatusFilter(event.target.value as StatusFilter)
            }
          >
            {STATUS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>

          <select
            className="pam-filter-select"
            aria-label="Filter by plugin registration"
            value={registrationFilter}
            onChange={(event) =>
              setRegistrationFilter(
                event.target.value as RegistrationFilter,
              )
            }
          >
            <option value="all">All registrations</option>
            <option value="registered">Registered</option>
            <option value="unregistered">Not registered</option>
          </select>

          <select
            className="pam-filter-select"
            aria-label="Filter by installations"
            value={installationFilter}
            onChange={(event) =>
              setInstallationFilter(
                event.target.value as InstallationFilter,
              )
            }
          >
            <option value="all">All installations</option>
            <option value="installed">Has installations</option>
            <option value="never_installed">Never installed</option>
          </select>

          <select
            className="pam-filter-select pam-sort-select"
            aria-label="Sort modules"
            value={sortOption}
            onChange={(event) =>
              setSortOption(event.target.value as SortOption)
            }
          >
            <option value="name">Name A–Z</option>
            <option value="most_installed">Most installed</option>
            <option value="least_installed">Least installed</option>
          </select>
        </div>

        {/* Active status filters */}
        <div className="pam-status-filters">
          {STATUS_OPTIONS.map((option) => (
            <button
              type="button"
              key={option.value}
              className={`pam-status-filter ${
                statusFilter === option.value ? "active" : ""
              }`}
              onClick={() => setStatusFilter(option.value)}
            >
              {option.label}
              {option.value === "all" && (
                <span>{statistics.total}</span>
              )}
              {option.value === "available" && (
                <span>{statistics.available}</span>
              )}
              {option.value === "coming_soon" && (
                <span>{statistics.comingSoon}</span>
              )}
              {option.value === "maintenance" && (
                <span>{statistics.maintenance}</span>
              )}
              {option.value === "disabled" && (
                <span>{statistics.disabled}</span>
              )}
              {option.value === "retired" && (
                <span>{statistics.retired}</span>
              )}
            </button>
          ))}
        </div>

        {/* Module cards */}
        {filteredModules.length > 0 ? (
          <div className="pam-module-grid">
            {filteredModules.map((module) => (
              <button
                type="button"
                className="pam-module-card"
                key={module.key}
                onClick={() => openModuleDetails(module.key)}
              >
                <div className="pam-card-header">
                  <div className="pam-module-icon">
                    {module.name.charAt(0).toUpperCase()}
                  </div>

                  <span
                    className={`pam-status ${statusClass(module.status)}`}
                  >
                    {formatStatus(module.status)}
                  </span>
                </div>

                <div className="pam-card-title">
                  <h3>{module.name}</h3>
                </div>

                <div className="pam-card-meta">
                  <span>Version {module.version || "—"}</span>
                </div>

                <div className="pam-card-stats">
                  <div>
                    <strong>{module.installed_companies}</strong>
                    <span>Installed</span>
                  </div>

                  <div>
                    <strong>{module.uninstalled_companies}</strong>
                    <span>Uninstalled</span>
                  </div>

                  <div>
                    <span
                      className={`pam-registration-dot ${
                        module.is_registered
                          ? "registered"
                          : "unregistered"
                      }`}
                    />
                    <span>
                      {module.is_registered
                        ? "Registered"
                        : "Not registered"}
                    </span>
                  </div>
                </div>

                <div className="pam-card-footer">
                  <span>View details</span>
                  <span aria-hidden="true">→</span>
                </div>
              </button>
            ))}
          </div>
        ) : (
          <div className="pam-empty-catalog">
            <div className="pam-empty-icon">M</div>
            <h3>No modules found</h3>
            <p>
              No modules match your search or selected filters.
            </p>
            <button
              type="button"
              className="pa-button pa-button-secondary"
              onClick={clearFilters}
            >
              Clear filters
            </button>
          </div>
        )}
      </section>

      {/* Catalog lifecycle confirmation */}
      {pendingStatusChange && (
        <div
          className="pam-modal-overlay"
          onMouseDown={(event) => {
            if (
              event.target === event.currentTarget &&
              updatingModule === null
            ) {
              setPendingStatusChange(null);
            }
          }}
        >
          <div
            className="pam-confirm-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="pam-confirm-title"
          >
            <div className="pam-modal-icon">!</div>

            <h2 id="pam-confirm-title">
              Change module availability?
            </h2>

            <p>
              Change{" "}
              <strong>{pendingStatusChange.name}</strong> from{" "}
              <strong>
                {formatStatus(pendingStatusChange.status)}
              </strong>{" "}
              to{" "}
              <strong>
                {formatStatus(
                  selectedStatuses[pendingStatusChange.key] ??
                    pendingStatusChange.status,
                )}
              </strong>
              ?
            </p>

            <div className="pam-impact-notice">
              <span className="pam-impact-icon">i</span>
              <p>
                This affects new installations only. Existing company
                installations and their data will remain unchanged.
              </p>
            </div>

            <div className="pam-modal-actions">
              <button
                type="button"
                className="pa-button pa-button-secondary"
                disabled={updatingModule !== null}
                onClick={() => setPendingStatusChange(null)}
              >
                Cancel
              </button>

              <button
                type="button"
                className="pa-button pa-button-primary"
                disabled={updatingModule !== null}
                onClick={() =>
                  void handleStatusUpdate(pendingStatusChange)
                }
              >
                {updatingModule === pendingStatusChange.key
                  ? "Updating..."
                  : "Confirm change"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

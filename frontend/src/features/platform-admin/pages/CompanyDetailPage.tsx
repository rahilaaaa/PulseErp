import ModalFrame from "../../../shared/components/ModalFrame";

import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link, useParams } from "react-router-dom";

import {
  activatePlatformAdminCompany,
  getPlatformAdminCompany,
  suspendPlatformAdminCompany,
  updatePlatformAdminCompany,
} from "../api";

import type {
  CompanyUpdatePayload,
  PlatformAdminCompanyDetail,
} from "../types";

import "./PlatformAdminPages.css";

type EditableFields = Required<CompanyUpdatePayload>;
type StatusAction = "suspend" | "activate" | null;

const emptyFields: EditableFields = {
  name: "",
  industry: "",
  company_size: "",
  business_email: "",
  phone: "",
  address_line_1: "",
  address_line_2: "",
  city: "",
  state: "",
  postal_code: "",
  country: "",
  website: "",
  
};

function formatDate(value: string) {
  return new Date(value).toLocaleString();
}

export default function CompanyDetailPage() {
  const { id } = useParams<{ id: string }>();
  const companyId = Number(id);
  if (!Number.isInteger(companyId) || companyId <= 0) {
    return <div className="pa-alert pa-alert-error">Invalid company ID.</div>;
  }
  return <CompanyDetail key={companyId} companyId={companyId} />;
}

function CompanyDetail({ companyId }: { companyId: number }) {

  const [company, setCompany] =
    useState<PlatformAdminCompanyDetail | null>(null);

  const [form, setForm] = useState<EditableFields>(emptyFields);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [statusLoading, setStatusLoading] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Custom confirmation modal state.
  const [confirmAction, setConfirmAction] =
    useState<StatusAction>(null);

  const loadCompany = useCallback((isCurrent: () => boolean = () => true) => {
    return getPlatformAdminCompany(companyId)
      .then((result) => {
        if (!isCurrent()) return;
        setError("");
        setCompany(result);

        setForm({
          name: result.name ?? "",
          industry: result.industry ?? "",
          company_size: result.company_size ?? "",
          business_email: result.business_email ?? "",
          phone: result.phone ?? "",
          address_line_1: result.address_line_1 ?? "",
          address_line_2: result.address_line_2 ?? "",
          city: result.city ?? "",
          state: result.state ?? "",
          postal_code: result.postal_code ?? "",
          country: result.country ?? "",
          website: result.website ?? "",
        });
      }).catch(() => {
        if (!isCurrent()) return;
        setError("Unable to load company details.");
      }).finally(() => {
        if (!isCurrent()) return;
        setLoading(false);
      });
  }, [companyId]);

  useEffect(() => {
    let active = true;
    void loadCompany(() => active);
    return () => { active = false; };
  }, [loadCompany]);

  function updateField(field: keyof EditableFields, value: string) {
    setForm((current) => ({
      ...current,
      [field]: value,
    }));
  }

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!company) return;

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      await updatePlatformAdminCompany(company.id, form);
      await loadCompany();

      setSuccess("Company information updated successfully.");
    } catch {
      setError(
        "Unable to update company information. Check the submitted fields.",
      );
    } finally {
      setSaving(false);
    }
  }

  // Open the custom confirmation modal.
  function openStatusConfirmation(action: Exclude<StatusAction, null>) {
    setConfirmAction(action);
    setError("");
    setSuccess("");
  }

  // Execute the selected action only after confirmation.
  async function handleStatusChange() {
    if (!company || !confirmAction || statusLoading) return;

    const action = confirmAction;

    setStatusLoading(true);
    setError("");

    try {
      if (action === "suspend") {
        await suspendPlatformAdminCompany(company.id);
      } else {
        await activatePlatformAdminCompany(company.id);
      }

      setConfirmAction(null);

      await loadCompany();

      setSuccess(
        action === "suspend"
          ? "Company suspended successfully."
          : "Company activated successfully.",
      );
    } catch {
      setError(
        `Unable to ${action} this company. Please try again.`,
      );
    } finally {
      setStatusLoading(false);
    }
  }

  if (loading) {
    return <div className="pa-state">Loading company details...</div>;
  }

  if (error && !company) {
    return (
      <div className="pa-page">
        <div className="pa-alert pa-alert-error">{error}</div>

        <button
          className="pa-button pa-button-secondary"
          onClick={() => { setLoading(true); setError(""); void loadCompany(); }}
        >
          Retry
        </button>
      </div>
    );
  }

  if (!company) {
    return <div className="pa-state">Company not found.</div>;
  }

  const isSuspending = confirmAction === "suspend";

  return (
    <div className="pa-page">
      <div className="pa-breadcrumb">
        <Link to="/platform-admin/companies">Companies</Link>
        <span>/</span>
        <span>{company.name}</span>
      </div>

      <div className="pa-page-heading">
        <div>
          <span className="pa-eyebrow">COMPANY MANAGEMENT</span>
          <h1>{company.name}</h1>
          <p>Company ID: {company.id}</p>
        </div>

        <div className="pa-detail-actions">
          <span className={`pa-status pa-status-${company.status}`}>
            {company.status}
          </span>

          {company.status === "suspended" ? (
            <button
              className="pa-button pa-button-primary"
              disabled={statusLoading}
              onClick={() => openStatusConfirmation("activate")}
            >
              Activate company
            </button>
          ) : (
            <button
              className="pa-button pa-button-danger"
              disabled={statusLoading}
              onClick={() => openStatusConfirmation("suspend")}
            >
              Suspend company
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="pa-alert pa-alert-error" role="alert">
          {error}
        </div>
      )}

      {success && (
        <div className="pa-alert pa-alert-success" role="status">
          {success}
        </div>
      )}

      <section className="pa-stat-grid">
        <div className="pa-stat-card">
          <span className="pa-stat-label">Active memberships</span>
          <strong className="pa-stat-value">
            {company.active_memberships_count}
          </strong>
        </div>

        <div className="pa-stat-card">
          <span className="pa-stat-label">Pending memberships</span>
          <strong className="pa-stat-value">
            {company.pending_memberships_count}
          </strong>
        </div>

        <div className="pa-stat-card">
          <span className="pa-stat-label">Installed modules</span>
          <strong className="pa-stat-value">
            {company.installed_modules_count}
          </strong>
        </div>

        <div className="pa-stat-card">
          <span className="pa-stat-label">Onboarding</span>
          <strong className="pa-stat-value pa-stat-text">
            {company.onboarding_completed ? "Completed" : "Incomplete"}
          </strong>
        </div>
      </section>

      <form onSubmit={handleSave} className="pa-panel pa-form-panel">
        <div className="pa-section-heading">
          <div>
            <h2>Company information</h2>
            <p>Update the company's registered profile information.</p>
          </div>
        </div>

        <div className="pa-form-grid">
          {(
            [
              ["name", "Company name"],
              ["industry", "Industry"],
              ["company_size", "Company_size"],
              ["business_email", "Business email"],
              ["phone", "Phone"],
              ["address_line_1", "Address line 1"],
              ["address_line_2", "Address line 2"],
              ["city", "City"],
              ["state", "State"],
              ["postal_code", "Postal code"],
              ["country", "Country"],
              ["website", "Website"],
            ] as [keyof EditableFields, string][]
          ).map(([field, label]) => (
            <label className="pa-field" key={field}>
              <span>{label}</span>

              <input
                className="pa-input"
                type={field === "business_email" ? "email" : "text"}
                value={form[field]}
                onChange={(event) =>
                  updateField(field, event.target.value)
                }
                required={
                  field === "name" || field === "business_email"
                }
              />
            </label>
          ))}
        </div>

        <div className="pa-form-footer">
          <span className="pa-muted">
            Created: {formatDate(company.created_at)}
          </span>

          <button
            type="submit"
            className="pa-button pa-button-primary"
            disabled={saving}
          >
            {saving ? "Saving..." : "Save changes"}
          </button>
        </div>
      </form>

      <div className="pa-panel pa-metadata-panel">
        <h2>System information</h2>

        <div className="pa-metadata-grid">
          <div>
            <span>Company status</span>
            <strong>{company.status}</strong>
          </div>

          <div>
            <span>Created at</span>
            <strong>{formatDate(company.created_at)}</strong>
          </div>

          <div>
            <span>Last updated</span>
            <strong>{formatDate(company.updated_at)}</strong>
          </div>
        </div>
      </div>

      {/* Custom confirmation modal */}
      {confirmAction && (
        <ModalFrame labelledBy="pa-confirm-title" describedBy="pa-confirm-description" alert busy={statusLoading}
            onClose={() => setConfirmAction(null)}>
            <div
              className={`pa-confirm-icon ${
                isSuspending
                  ? "pa-confirm-icon-warning"
                  : "pa-confirm-icon-success"
              }`}
            >
              {isSuspending ? "!" : "✓"}
            </div>

            <h2 id="pa-confirm-title">
              {isSuspending
                ? "Suspend company?"
                : "Activate company?"}
            </h2>

            <p id="pa-confirm-description">
              {isSuspending ? (
                <>
                  Are you sure you want to suspend{" "}
                  <strong>{company.name}</strong>?
                  The company's access to its workspace will be restricted.
                </>
              ) : (
                <>
                  Are you sure you want to activate{" "}
                  <strong>{company.name}</strong>?
                  The company will be able to access its workspace again,
                  subject to its existing permissions and configuration.
                </>
              )}
            </p>

            <div className="pa-confirm-details">
              <span>Company</span>
              <strong>{company.name}</strong>
            </div>

            <div className="pa-confirm-actions">
              <button
                type="button"
                className="pa-button pa-button-secondary"
                disabled={statusLoading}
                onClick={() => setConfirmAction(null)}
              >
                Cancel
              </button>

              <button
                type="button"
                className={`pa-button ${
                  isSuspending
                    ? "pa-button-danger"
                    : "pa-button-primary"
                }`}
                disabled={statusLoading}
                onClick={() => void handleStatusChange()}
              >
                {statusLoading
                  ? "Processing..."
                  : isSuspending
                    ? "Yes, suspend company"
                    : "Yes, activate company"}
              </button>
            </div>
          </ModalFrame>
      )}
    </div>
  );
}

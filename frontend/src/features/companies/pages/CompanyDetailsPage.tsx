
import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import axios from "axios";

import {
  getCompanyProfile,
  updateCompanyProfile,
} from "../api";

import { usePermissions } from "../../authorization/usePermissions";
import type { CompanyProfile } from "../types/company";

type EditableField =
  | "name"
  | "industry"
  | "company_size"
  | "phone"
  | "address_line_1"
  | "address_line_2"
  | "city"
  | "state"
  | "postal_code"
  | "country"
  | "timezone"
  | "website";

type CompanyErrors = Partial<Record<EditableField, string>>;

const sizeOptions = [
  ["1-10", "1–10 employees"],
  ["11-50", "11–50 employees"],
  ["51-200", "51–200 employees"],
  ["201-500", "201–500 employees"],
  ["501-1000", "501–1,000 employees"],
  ["1001-5000", "1,001–5,000 employees"],
  ["5000+", "5,000+ employees"],
] as const;

const industryOptions = [
  "Manufacturing",
  "Retail & Wholesale",
  "Trading & Distribution",
  "Services & Professional Services",
  "Other",
];

const editableFields: EditableField[] = [
  "name",
  "industry",
  "company_size",
  "phone",
  "address_line_1",
  "address_line_2",
  "city",
  "state",
  "postal_code",
  "country",
  "timezone",
  "website",
];

function normalizeIndianPhone(value: string): string | null {
  const trimmed = value.trim();

  if (!/^\+?[\d\s()-]+$/.test(trimmed)) {
    return null;
  }

  let digits = trimmed.replace(/\D/g, "");

  if (digits.length === 12 && digits.startsWith("91")) {
    digits = digits.slice(2);
  }

  if (!/^[6-9]\d{9}$/.test(digits)) {
    return null;
  }

  return `+91${digits}`;
}

function validateCompanyForm(form: CompanyProfile): CompanyErrors {
  const errors: CompanyErrors = {};

  if (!form.name.trim()) {
    errors.name = "Company name is required.";
  }

  if (!form.industry.trim()) {
    errors.industry = "Please enter your industry.";
  }

  if (!form.company_size) {
    errors.company_size = "Please select your company size.";
  }

  if (!form.phone.trim()) {
    errors.phone = "Phone number is required.";
  } else if (!normalizeIndianPhone(form.phone)) {
    errors.phone = "Enter a valid 10-digit Indian mobile number.";
  }

  if (!form.address_line_1.trim()) {
    errors.address_line_1 = "Address line 1 is required.";
  }

  if (!form.city.trim()) {
    errors.city = "City is required.";
  }

  if (!form.state.trim()) {
    errors.state = "State is required.";
  }

  if (!form.postal_code.trim()) {
    errors.postal_code = "PIN code is required.";
  } else if (!/^[1-9]\d{5}$/.test(form.postal_code.trim())) {
    errors.postal_code = "Enter a valid 6-digit Indian PIN code.";
  }

  if (form.country !== "India") {
    errors.country = "Country must be India.";
  }

  if (!form.timezone.trim()) {
    errors.timezone = "Timezone is required.";
  } else {
    try {
      new Intl.DateTimeFormat("en-US", { timeZone: form.timezone }).format();
    } catch {
      errors.timezone = "Enter a valid IANA timezone identifier.";
    }
  }

  const website = form.website.trim();

  if (website) {
    try {
      const parsedUrl = new URL(website);

      if (!["http:", "https:"].includes(parsedUrl.protocol)) {
        errors.website = "Website must use HTTP or HTTPS.";
      }
    } catch {
      errors.website = "Enter a valid website URL, including https://.";
    }
  }

  return errors;
}

function getBackendErrors(data: unknown): {
  fieldErrors: CompanyErrors;
  generalError: string;
} {
  const fieldErrors: CompanyErrors = {};

  if (!data || typeof data !== "object") {
    return {
      fieldErrors,
      generalError: "Unable to update company details. Please try again.",
    };
  }

  const response = data as Record<string, unknown>;

  for (const field of editableFields) {
    const value = response[field];

    if (Array.isArray(value) && value.length > 0) {
      fieldErrors[field] = String(value[0]);
    } else if (typeof value === "string") {
      fieldErrors[field] = value;
    }
  }

  if (typeof response.detail === "string") {
    return {
      fieldErrors,
      generalError: response.detail,
    };
  }

  if (
    Array.isArray(response.non_field_errors) &&
    response.non_field_errors.length > 0
  ) {
    return {
      fieldErrors,
      generalError: String(response.non_field_errors[0]),
    };
  }

  const hasFieldErrors = Object.keys(fieldErrors).length > 0;

  return {
    fieldErrors,
    generalError: hasFieldErrors
      ? ""
      : "Unable to update company details. Please try again.",
  };
}

export default function CompanyDetailsPage() {
  const { hasPermission } = usePermissions();

  const canEdit = hasPermission("company.settings.update");

  const [company, setCompany] = useState<CompanyProfile | null>(null);
  const [form, setForm] = useState<CompanyProfile | null>(null);

  const [fieldErrors, setFieldErrors] = useState<CompanyErrors>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadCompany = useCallback((isCurrent: () => boolean = () => true) => {
    return getCompanyProfile()
      .then((result: CompanyProfile) => {
        if (!isCurrent()) return;
        setError("");
        setCompany(result);
        setForm(result);
        setFieldErrors({});
      }).catch(() => {
        if (!isCurrent()) return;
        setError("Unable to load company details.");
      }).finally(() => {
        if (!isCurrent()) return;
        setLoading(false);
      });
  }, []);

  useEffect(() => {
    let active = true;
    void loadCompany(() => active);
    return () => { active = false; };
  }, [loadCompany]);

  function updateField(field: EditableField, value: string) {
    setForm((current) =>
      current ? { ...current, [field]: value } : current
    );

    setFieldErrors((current) => ({
      ...current,
      [field]: undefined,
    }));

    setError("");
    setSuccess("");
  }

  function validateField(field: EditableField) {
    if (!form) return;

    const validationErrors = validateCompanyForm(form);

    setFieldErrors((current) => ({
      ...current,
      [field]: validationErrors[field],
    }));
  }

  function renderFieldError(field: EditableField) {
    const message = fieldErrors[field];

    if (!message) return null;

    return (
      <small
        className="field-error"
        id={field + "-error"}
        role="alert"
      >
        {message}
      </small>
    );
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!form || !company || !canEdit || saving) return;

    setError("");
    setSuccess("");

    const validationErrors = validateCompanyForm(form);

    setFieldErrors(validationErrors);

    if (Object.keys(validationErrors).length > 0) {
      return;
    }

    const normalizedPhone = normalizeIndianPhone(form.phone);

    if (!normalizedPhone) return;

    setSaving(true);

    try {
      const updated = await updateCompanyProfile({
        name: form.name.trim(),
        industry: form.industry.trim(),
        company_size: form.company_size,
        phone: normalizedPhone,
        address_line_1: form.address_line_1.trim(),
        address_line_2: form.address_line_2.trim(),
        city: form.city.trim(),
        state: form.state.trim(),
        postal_code: form.postal_code.trim(),
        country: "India",
        timezone: form.timezone.trim(),
        website: form.website.trim(),
      });

      setCompany(updated);
      setForm(updated);
      setFieldErrors({});
      setSuccess("Company details updated successfully.");
    } catch (err) {
      if (axios.isAxiosError(err)) {
        const result = getBackendErrors(err.response?.data);

        setFieldErrors(result.fieldErrors);
        setError(result.generalError);
      } else {
        setError("Something went wrong. Please try again.");
      }
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <section className="dashboard-page">
        Loading company details...
      </section>
    );
  }

  if (!company || !form) {
    return (
      <section className="dashboard-page">
        <p className="error-message" role="alert">
          {error || "Company not found."}
        </p>

        <button type="button" onClick={() => { setLoading(true); setError(""); void loadCompany(); }}>
          Retry
        </button>
      </section>
    );
  }

  return (
    <section className="dashboard-page company-details-page">
      <div className="page-heading dashboard-heading">
        <div>
          <h1>Company Details</h1>
          <p>
            View and manage your company's registered information.
          </p>
        </div>
      </div>

      {error && (
        <p className="error-message" role="alert">
          {error}
        </p>
      )}

      {success && (
        <p className="success-message" role="status">
          {success}
        </p>
      )}

      <form onSubmit={handleSubmit} noValidate>
        <div className="dashboard-card company-details-card">
          <h2>Company information</h2>

          <p>
            Registered company profile and contact information.
          </p>

          <div className="company-details-grid">
            {/* Company name */}
            <label className="company-details-field">
              <span>Company name</span>

              <input
                type="text"
                value={form.name}
                readOnly={!canEdit}
                maxLength={255}
                onChange={(event) =>
                  updateField("name", event.target.value)
                }
                onBlur={() => validateField("name")}
                aria-invalid={Boolean(fieldErrors.name)}
                aria-describedby={fieldErrors.name ? "name-error" : undefined}
              />

              {renderFieldError("name")}
            </label>

            {/* Industry */}
            <label className="company-details-field">
              <span>Industry</span>

              <select
                value={form.industry}
                disabled={!canEdit || saving}
                onChange={(event) =>
                  updateField("industry", event.target.value)
                }
                onBlur={() => validateField("industry")}
                aria-invalid={Boolean(fieldErrors.industry)}
                aria-describedby={fieldErrors.industry ? "industry-error" : undefined}
              >
                <option value="">Select your industry</option>

                {industryOptions.map((industry) => (
                  <option key={industry} value={industry}>
                    {industry}
                  </option>
                ))}
              </select>

              {renderFieldError("industry")}
            </label>

            {/* Business email - always read only */}
            <label className="company-details-field">
              <span>Business email</span>

              <input
                type="email"
                value={form.business_email}
                readOnly
                aria-readonly="true"
              />

              <small>
                Business email cannot be changed from the company workspace.
              </small>
            </label>

            {/* Phone */}
            <label className="company-details-field">
              <span>Indian mobile number</span>

              <input
                type="tel"
                inputMode="tel"
                placeholder="9876543210"
                value={form.phone}
                readOnly={!canEdit}
                onChange={(event) =>
                  updateField("phone", event.target.value)
                }
                onBlur={() => validateField("phone")}
                aria-invalid={Boolean(fieldErrors.phone)}
                aria-describedby={fieldErrors.phone ? "phone-error" : undefined}
              />

              {renderFieldError("phone")}
            </label>

            {/* Address line 1 */}
            <label className="company-details-field">
              <span>Address line 1</span>

              <input
                type="text"
                value={form.address_line_1}
                readOnly={!canEdit}
                onChange={(event) =>
                  updateField("address_line_1", event.target.value)
                }
                onBlur={() => validateField("address_line_1")}
                aria-invalid={Boolean(fieldErrors.address_line_1)}
                aria-describedby={fieldErrors.address_line_1 ? "address_line_1-error" : undefined}
              />

              {renderFieldError("address_line_1")}
            </label>

            {/* Address line 2 */}
            <label className="company-details-field">
              <span>Address line 2 (optional)</span>

              <input
                type="text"
                value={form.address_line_2}
                readOnly={!canEdit}
                onChange={(event) =>
                  updateField("address_line_2", event.target.value)
                }
              />
            </label>

            {/* City */}
            <label className="company-details-field">
              <span>City</span>

              <input
                type="text"
                value={form.city}
                readOnly={!canEdit}
                onChange={(event) =>
                  updateField("city", event.target.value)
                }
                onBlur={() => validateField("city")}
                aria-invalid={Boolean(fieldErrors.city)}
                aria-describedby={fieldErrors.city ? "city-error" : undefined}
              />

              {renderFieldError("city")}
            </label>

            {/* State */}
            <label className="company-details-field">
              <span>State</span>

              <input
                type="text"
                value={form.state}
                readOnly={!canEdit}
                onChange={(event) =>
                  updateField("state", event.target.value)
                }
                onBlur={() => validateField("state")}
                aria-invalid={Boolean(fieldErrors.state)}
                aria-describedby={fieldErrors.state ? "state-error" : undefined}
              />

              {renderFieldError("state")}
            </label>

            {/* PIN code */}
            <label className="company-details-field">
              <span>PIN code</span>

              <input
                type="text"
                inputMode="numeric"
                maxLength={6}
                value={form.postal_code}
                readOnly={!canEdit}
                onChange={(event) =>
                  updateField(
                    "postal_code",
                    event.target.value.replace(/\D/g, "").slice(0, 6)
                  )
                }
                onBlur={() => validateField("postal_code")}
                aria-invalid={Boolean(fieldErrors.postal_code)}
                aria-describedby={fieldErrors.postal_code ? "postal_code-error" : undefined}
              />

              {renderFieldError("postal_code")}
            </label>

            {/* Country */}
            <label className="company-details-field">
              <span>Country</span>

              <input
                type="text"
                value={form.country}
                readOnly
                aria-readonly="true"
              />

              {renderFieldError("country")}
            </label>

            <label className="company-details-field">
              <span>Company timezone</span>
              <input
                type="text"
                placeholder="Asia/Kolkata"
                value={form.timezone}
                readOnly={!canEdit}
                onChange={(event) => updateField("timezone", event.target.value)}
                onBlur={() => validateField("timezone")}
                aria-invalid={Boolean(fieldErrors.timezone)}
                aria-describedby={fieldErrors.timezone ? "timezone-error" : undefined}
              />
              <small>IANA identifier used for company-local dates.</small>
              {renderFieldError("timezone")}
            </label>

            {/* Website */}
            <label className="company-details-field">
              <span>Website (optional)</span>

              <input
                type="url"
                placeholder="https://example.com"
                value={form.website}
                readOnly={!canEdit}
                onChange={(event) =>
                  updateField("website", event.target.value)
                }
                onBlur={() => validateField("website")}
                aria-invalid={Boolean(fieldErrors.website)}
                aria-describedby={fieldErrors.website ? "website-error" : undefined}
              />

              {renderFieldError("website")}
            </label>

            {/* Company size */}
            <label className="company-details-field">
              <span>Company size</span>

              <select
                value={form.company_size}
                disabled={!canEdit || saving}
                onChange={(event) =>
                  updateField("company_size", event.target.value)
                }
                onBlur={() => validateField("company_size")}
                aria-invalid={Boolean(fieldErrors.company_size)}
                aria-describedby={fieldErrors.company_size ? "company_size-error" : undefined}
              >
                <option value="">Select company size</option>

                {sizeOptions.map(([value, label]) => (
                  <option value={value} key={value}>
                    {label}
                  </option>
                ))}
              </select>

              {renderFieldError("company_size")}
            </label>
          </div>

          <div className="company-details-footer">
            <span>
              Company status: {company.status}
            </span>

            {canEdit && (
              <button type="submit" disabled={saving}>
                {saving ? "Saving..." : "Save changes"}
              </button>
            )}
          </div>
        </div>
      </form>
    </section>
  );
}

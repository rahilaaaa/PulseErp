import PaginatedRows from "../../../shared/components/PaginatedRows";
import { useCallback, useEffect, useMemo, useState } from "react";
import { isAxiosError } from "axios";

import {
  getPlatformAdminBillingOverview,
  getPlatformAdminModulePricing,
  updatePlatformAdminModulePricing,
} from "../api";
import type {
  AdminPaymentStatus,
  ModulePricingUpdatePayload,
  PlatformAdminBillingOverview,
  PlatformAdminModulePricing,
} from "../types";

import "./PlatformAdminPages.css";
import "./BillingPage.css";

interface PricingDraft {
  requires_subscription: boolean;
  monthly_price: string;
  yearly_price: string;
}

function formatPrice(value: string | null, currency: string): string {
  if (value === null || value === "") return "—";
  const amount = Number(value);
  if (!Number.isFinite(amount)) return "—";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency,
    maximumFractionDigits: 2,
  }).format(amount);
}

function label(value: string): string {
  if (value === "not_applicable") return "Not applicable";
  return value.charAt(0).toUpperCase() + value.slice(1).replaceAll("_", " ");
}

function statusClass(value: string): string {
  return `pab-data-status pab-data-status-${value}`;
}

function getErrorMessage(error: unknown, moduleName?: string): string {
  if (isAxiosError(error)) {
    const data = error.response?.data as Record<string, unknown> | undefined;
    if (data) {
      const messages = Object.entries(data).flatMap(([field, value]) =>
        (Array.isArray(value) ? value : [value])
          .filter((item): item is string => typeof item === "string")
          .map((item) => `${field === "detail" ? "" : `${field}: `}${item}`),
      );
      if (messages.length) return `${moduleName ? `${moduleName}: ` : ""}${messages.join(" ")}`;
    }
  }
  return moduleName
    ? `Unable to update pricing for ${moduleName}. Please try again.`
    : "Unable to load billing information. Please try again.";
}

export default function BillingPage() {
  const [pricing, setPricing] = useState<PlatformAdminModulePricing[]>([]);
  const [overview, setOverview] = useState<PlatformAdminBillingOverview | null>(null);
  const [drafts, setDrafts] = useState<Record<string, PricingDraft>>({});
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [savingModule, setSavingModule] = useState<string | null>(null);

  const applyPricing = useCallback((result: PlatformAdminModulePricing[]) => {
    setPricing(result);
    setDrafts(Object.fromEntries(result.map((item) => [item.module_key, {
      monthly_price: item.monthly_price ?? "",
      yearly_price: item.yearly_price ?? "",
      requires_subscription: item.requires_subscription,
    }])));
  }, []);

  const load = useCallback((isCurrent: () => boolean = () => true) =>
    Promise.all([getPlatformAdminModulePricing(), getPlatformAdminBillingOverview()])
      .then(([pricingResult, overviewResult]) => {
        if (!isCurrent()) return;
        applyPricing(pricingResult);
        setOverview(overviewResult);
      }), [applyPricing]);

  useEffect(() => {
    let active = true;
    void load(() => active)
      .catch((loadError) => { if (active) setError(getErrorMessage(loadError)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [load]);

  function updateDraft(moduleKey: string, field: keyof PricingDraft, value: string | boolean) {
    setDrafts((current) => ({
      ...current,
      [moduleKey]: { ...current[moduleKey], [field]: value },
    }));
    setError("");
    setSuccess("");
  }

  function validateDraft(draft: PricingDraft): string | null {
    if (!draft.requires_subscription) return null;
    const monthly = Number(draft.monthly_price.trim());
    const yearly = Number(draft.yearly_price.trim());
    if (!draft.monthly_price.trim() || !draft.yearly_price.trim()) {
      return "Monthly and yearly prices are required for paid modules.";
    }
    if (!Number.isFinite(monthly) || !Number.isFinite(yearly) || monthly < 0 || yearly < 0) {
      return "Prices must be valid non-negative numbers.";
    }
    return null;
  }

  async function savePricing(module: PlatformAdminModulePricing) {
    const draft = drafts[module.module_key];
    if (!draft || savingModule) return;
    const validationError = validateDraft(draft);
    if (validationError) {
      setError(`${module.module_name}: ${validationError}`);
      return;
    }

    const payload: ModulePricingUpdatePayload = {
      requires_subscription: draft.requires_subscription,
      monthly_price: draft.requires_subscription ? draft.monthly_price.trim() : null,
      yearly_price: draft.requires_subscription ? draft.yearly_price.trim() : null,
    };

    setSavingModule(module.module_key);
    setError("");
    setSuccess("");
    try {
      const updated = await updatePlatformAdminModulePricing(module.module_key, payload);
      setPricing((current) => current.map((item) => item.module_key === module.module_key ? updated : item));
      setDrafts((current) => ({ ...current, [module.module_key]: {
        monthly_price: updated.monthly_price ?? "",
        yearly_price: updated.yearly_price ?? "",
        requires_subscription: updated.requires_subscription,
      }}));
      setSuccess(`Pricing updated for ${module.module_name}.`);
      setOverview(await getPlatformAdminBillingOverview());
    } catch (saveError) {
      setError(getErrorMessage(saveError, module.module_name));
    } finally {
      setSavingModule(null);
    }
  }

  async function refresh() {
    setRefreshing(true);
    setError("");
    try { await load(); } catch (refreshError) { setError(getErrorMessage(refreshError)); }
    finally { setRefreshing(false); }
  }

  const subscriptions = useMemo(() => overview?.subscriptions ?? [], [overview]);

  if (loading) return <div className="pa-state">Loading billing overview...</div>;

  return (
    <div className="pa-page pab-page">
      <div className="pa-page-heading pab-compact-heading">
        <div><span className="pa-eyebrow">PLATFORM MANAGEMENT</span><h1>Billing &amp; Subscriptions</h1></div>
        <button type="button" className="pa-button pa-button-secondary" disabled={refreshing || !!savingModule} onClick={() => void refresh()}>{refreshing ? "Refreshing..." : "Refresh"}</button>
      </div>

      {error && <div className="pa-alert pa-alert-error" role="alert">{error}</div>}
      {success && <div className="pa-alert pa-alert-success" role="status">{success}</div>}

      <section>
        <div className="pa-section-heading pab-section-heading"><h2>Billing overview</h2></div>
        <div className="pa-stat-grid pab-overview-grid">
          <div className="pa-stat-card"><span className="pa-stat-label">Paid modules</span><strong className="pa-stat-value">{overview?.total_paid_modules ?? 0}</strong></div>
          <div className="pa-stat-card"><span className="pa-stat-label">Free modules</span><strong className="pa-stat-value">{overview?.total_free_modules ?? 0}</strong></div>
          <div className="pa-stat-card"><span className="pa-stat-label">Active subscriptions</span><strong className="pa-stat-value">{overview?.active_subscriptions ?? 0}</strong></div>
          <div className="pa-stat-card"><span className="pa-stat-label">Pending payments</span><strong className="pa-stat-value">{overview?.pending_payments ?? 0}</strong></div>
        </div>
      </section>

      <section className="pa-panel pab-pricing-panel">
        <div className="pa-section-heading pab-section-heading"><h2>Module pricing</h2></div>
        <div className="pa-table-wrapper" role="region" tabIndex={0} aria-label="Module pricing">
          <table className="pa-table pab-pricing-table">
            <thead><tr><th>Module</th><th>Pricing type</th><th>Monthly</th><th>Yearly</th><th>Action</th></tr></thead>
            <PaginatedRows><tbody>
              {pricing.map((module) => {
                const draft = drafts[module.module_key];
                const hasChanges = draft && (draft.requires_subscription !== module.requires_subscription || draft.monthly_price !== (module.monthly_price ?? "") || draft.yearly_price !== (module.yearly_price ?? ""));
                return (
                  <tr key={module.module_key}>
                    <td><strong>{module.module_name}</strong></td>
                    <td><div className="pab-pricing-type" role="radiogroup" aria-label={`${module.module_name} pricing type`}>
                      <label className={draft?.requires_subscription ? "" : "selected"}><input type="radio" name={`${module.module_key}-pricing`} checked={!draft?.requires_subscription} disabled={!!savingModule} onChange={() => updateDraft(module.module_key, "requires_subscription", false)} />Free</label>
                      <label className={draft?.requires_subscription ? "selected" : ""}><input type="radio" name={`${module.module_key}-pricing`} checked={!!draft?.requires_subscription} disabled={!!savingModule} onChange={() => updateDraft(module.module_key, "requires_subscription", true)} />Paid</label>
                    </div></td>
                    <td>{draft?.requires_subscription ? <input className="pa-input pab-inline-price" type="number" min="0" step="0.01" value={draft.monthly_price} aria-label={`${module.module_name} monthly price`} onChange={(event) => updateDraft(module.module_key, "monthly_price", event.target.value)} /> : "—"}</td>
                    <td>{draft?.requires_subscription ? <input className="pa-input pab-inline-price" type="number" min="0" step="0.01" value={draft.yearly_price} aria-label={`${module.module_name} yearly price`} onChange={(event) => updateDraft(module.module_key, "yearly_price", event.target.value)} /> : "—"}</td>
                    <td><button type="button" className="pa-button pa-button-primary" disabled={!hasChanges || !!savingModule} onClick={() => void savePricing(module)}>{savingModule === module.module_key ? "Saving..." : "Save"}</button></td>
                  </tr>
                );
              })}
            </tbody></PaginatedRows>
          </table>
        </div>
      </section>

      <section className="pa-panel pab-pricing-panel">
        <div className="pa-section-heading pab-section-heading"><h2>Subscription overview</h2></div>
        <div className="pa-table-wrapper" role="region" tabIndex={0} aria-label="Subscription overview">
          <table className="pa-table pab-subscription-table">
            <thead><tr><th>Company</th><th>Module</th><th>Billing cycle</th><th>Amount</th><th>Subscription</th><th>Payment</th><th>Expiry</th></tr></thead>
            <PaginatedRows><tbody>
              {subscriptions.length === 0 ? <tr><td colSpan={7} className="pab-empty-cell">No subscription records.</td></tr> : subscriptions.map((subscription) => (
                <tr key={subscription.id}>
                  <td><strong>{subscription.company_name}</strong></td><td>{subscription.module_name}</td><td>{label(subscription.billing_cycle)}</td><td>{formatPrice(subscription.amount, subscription.currency)}</td>
                  <td><span className={statusClass(subscription.subscription_status)}>{label(subscription.subscription_status)}</span></td><td><span className={statusClass(subscription.payment_status as AdminPaymentStatus)}>{label(subscription.payment_status)}</span></td><td>{subscription.expires_at ? new Date(subscription.expires_at).toLocaleDateString() : "—"}</td>
                </tr>
              ))}
            </tbody></PaginatedRows>
          </table>
        </div>
      </section>
    </div>
  );
}

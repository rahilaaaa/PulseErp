import PaginatedRows from "../../../shared/components/PaginatedRows";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { cancelSubscription, getSubscriptions } from "../api";
import { billingControls, billingPageMode, shouldLoadBillingHistory } from "../billingAccess";
import ConfirmDialog from "../../../shared/components/ConfirmDialog";
import { useAuth } from "../../auth/useAuth";
import { usePermissions } from "../../authorization/usePermissions";
import type { CompanySubscription, SubscriptionPayment } from "../types";

import "./BillingPage.css";

function formatDate(value: string | null): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric" }).format(new Date(value));
}

function formatAmount(amount: string, currency: string): string {
  const numericAmount = Number(amount);
  if (!Number.isFinite(numericAmount)) return `${currency} ${amount}`;
  return new Intl.NumberFormat("en-IN", { style: "currency", currency, maximumFractionDigits: 2 }).format(numericAmount);
}

function label(value: string): string {
  return value.charAt(0).toUpperCase() + value.slice(1).replaceAll("_", " ");
}

function statusClass(value: string): string {
  return `billing-status billing-status-${value}`;
}

function paymentDate(payment: SubscriptionPayment): string {
  return formatDate(payment.paid_at || payment.created_at);
}

export default function BillingPage() {
  const { activeCompany } = useAuth();
  const { hasPermission } = usePermissions();
  const historyAllowed = shouldLoadBillingHistory(billingControls(hasPermission));
  return <CompanyBilling key={JSON.stringify([activeCompany?.id, historyAllowed])} />;
}

function CompanyBilling() {
  const [subscriptions, setSubscriptions] = useState<CompanySubscription[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [cancellingId, setCancellingId] = useState<number | null>(null);
  const [subscriptionToCancel, setSubscriptionToCancel] = useState<CompanySubscription | null>(null);

  const { hasPermission } = usePermissions();
  const controls = billingControls(hasPermission);
  const mode = billingPageMode(controls);

  const load = useCallback((isCurrent: () => boolean = () => true) =>
    getSubscriptions()
      .then((result) => {
        if (!isCurrent()) return;
        setSubscriptions(result);
        setError("");
      })
      .catch(() => { if (isCurrent()) setError("Billing information could not be loaded."); })
      .finally(() => { if (isCurrent()) setLoading(false); }), []);

  const historyAllowed = shouldLoadBillingHistory(controls);

  useEffect(() => {
    if (!historyAllowed) return;
    let active = true;
    void load(() => active);
    return () => { active = false; };
  }, [historyAllowed, load]);

  async function handleCancel() {
    if (!subscriptionToCancel) return;
    const subscription = subscriptionToCancel;
    setCancellingId(subscription.id);
    setActionError("");
    try {
      await cancelSubscription(subscription.id);
      setLoading(true);
      await load();
      setSubscriptionToCancel(null);
    } catch {
      setActionError("Cancellation could not be completed. Please try again.");
    } finally {
      setCancellingId(null);
    }
  }

  const payments = useMemo(
    () => subscriptions.flatMap((subscription) => subscription.payments.map((payment) => ({ moduleName: subscription.module_name, payment }))),
    [subscriptions],
  );

  return (
    <section className="company-billing-page">
      <header className="company-billing-heading">
        <h1>Billing &amp; Subscriptions</h1>
        <p>Manage your company&apos;s module subscriptions and payments.</p>
      </header>

      {actionError && <div className="company-billing-alert" role="alert">{actionError}</div>}

      {mode === "none" ? (
        <div className="company-billing-card company-billing-state" role="alert">
          <h2>No billing access</h2>
          <p>Your role does not include billing permissions. Ask a company administrator for access.</p>
        </div>
      ) : mode === "manage-only" ? (
        <section className="company-billing-section" aria-labelledby="manage-subscriptions-heading">
          <div className="company-billing-card company-billing-state">
            <h2 id="manage-subscriptions-heading">Manage subscriptions</h2>
            <p>
              Start, renew and pay for module subscriptions from Modules. Billing history is shown to people with billing view access.
            </p>
            <Link className="company-billing-primary-action" to="/modules">Go to Modules</Link>
          </div>
        </section>
      ) : loading ? (
        <div className="company-billing-card company-billing-state"><p>Loading billing information...</p></div>
      ) : error ? (
        <div className="company-billing-card company-billing-state" role="alert">
          <p>{error}</p>
          <button type="button" onClick={() => void load()}>Try again</button>
        </div>
      ) : subscriptions.length === 0 ? (
        <div className="company-billing-card company-billing-state">
          <h2>No subscriptions yet</h2>
          <p>Browse available modules to choose the capabilities your company needs.</p>
          <Link className="company-billing-primary-action" to="/modules">Browse modules</Link>
        </div>
      ) : (
        <>
          {!controls.canManage && (
            <div className="company-billing-card company-billing-state" role="status">
              <p>You can view billing information. Changing subscriptions requires billing management access.</p>
            </div>
          )}
          <section className="company-billing-section" aria-labelledby="current-subscriptions-heading">
            <div className="company-billing-section-heading">
              <div><h2 id="current-subscriptions-heading">Current subscriptions</h2><p>{subscriptions.length} module subscription{subscriptions.length === 1 ? "" : "s"}</p></div>
              <Link className="company-billing-secondary-action" to="/modules">Browse modules</Link>
            </div>
            <div className="company-subscription-grid">
              {subscriptions.map((subscription) => (
                <article className="company-billing-card company-subscription-card" key={subscription.id}>
                  <div className="company-subscription-card-header">
                    <div><p className="company-billing-eyebrow">Module subscription</p><h3>{subscription.module_name}</h3></div>
                    <span className={statusClass(subscription.status)}>{label(subscription.status)}</span>
                  </div>
                  <div className="company-subscription-amount">{formatAmount(subscription.price_amount, subscription.currency)}<span>/ {label(subscription.billing_cycle)}</span></div>
                  <dl className="company-subscription-details">
                    <div><dt>Start date</dt><dd>{formatDate(subscription.starts_at)}</dd></div>
                    <div><dt>Expiry date</dt><dd>{formatDate(subscription.expires_at)}</dd></div>
                    <div><dt>Latest payment</dt><dd><span className={statusClass(subscription.payment_status)}>{label(subscription.payment_status)}</span></dd></div>
                  </dl>
                  {(subscription.status === "active" || subscription.status === "expired") && controls.canManage && (
                      <div className="company-subscription-actions">
                        <Link className="company-billing-primary-action" to="/modules">Renew in Modules</Link>
                        {subscription.status === "active" && <button type="button" className="company-billing-secondary-action" disabled={cancellingId === subscription.id} onClick={() => setSubscriptionToCancel(subscription)}>Cancel</button>}
                      </div>
                  )}
                </article>
              ))}
            </div>
          </section>

          <section className="company-billing-section" aria-labelledby="payment-history-heading">
            <div className="company-billing-section-heading"><div><h2 id="payment-history-heading">Payment history</h2><p>Payments recorded for your company&apos;s subscriptions.</p></div></div>
            {payments.length === 0 ? (
              <div className="company-billing-card company-billing-state"><p>No payment history yet.</p></div>
            ) : (
              <div className="company-billing-card company-billing-table-wrap" role="region" tabIndex={0} aria-label="Payment history">
                <table className="company-billing-table">
                  <thead><tr><th>Module</th><th>Payment date</th><th>Payment reference</th><th>Amount</th><th>Status</th></tr></thead>
                  <PaginatedRows><tbody>{payments.map(({ moduleName, payment }) => <tr key={payment.reference}><td>{moduleName}</td><td>{paymentDate(payment)}</td><td className="company-payment-reference">{payment.reference}</td><td>{formatAmount(payment.amount, payment.currency)}</td><td><span className={statusClass(payment.status)}>{label(payment.status)}</span></td></tr>)}</tbody></PaginatedRows>
                </table>
              </div>
            )}
          </section>
        </>
      )}
      <ConfirmDialog
        open={subscriptionToCancel !== null}
        title="Cancel subscription?"
        message={subscriptionToCancel ? `Cancel the ${subscriptionToCancel.module_name} subscription? Access will remain available until the current paid period ends.` : ""}
        confirmText="Cancel subscription"
        cancelText="Keep subscription"
        loading={cancellingId !== null}
        onConfirm={() => void handleCancel()}
        onCancel={() => setSubscriptionToCancel(null)}
      />
    </section>
  );
}

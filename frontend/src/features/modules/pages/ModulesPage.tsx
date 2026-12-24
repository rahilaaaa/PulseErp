
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { isAxiosError } from "axios";

import {
  getAvailableModules,
  getCompanyModules,
  installCompanyModule,
  enableCompanyModule,
  disableCompanyModule,
} from "../api";

import {
  createPaymentOrder,
  createSubscription,
  getSubscriptions,
  verifyPayment,
} from "../../billing/api";

import { useAuth } from "../../auth/AuthContext";
import { usePermissions } from "../../authorization/PermissionContext";
import {
  billingControls,
  canStartCheckout,
  shouldLoadBillingHistory,
} from "../../billing/billingAccess";

import type {
  AvailableModule,
  ModuleKey,
  ModuleLifecycleStatus,
} from "../types";

import type {
  BillingCycle,
  CompanySubscription,
  CreatePaymentOrderResponse,
} from "../../billing/types";

type RazorpayPaymentSuccessResponse = {
  razorpay_order_id: string;
  razorpay_payment_id: string;
  razorpay_signature: string;
};

type RazorpayPaymentFailedResponse = {
  error?: {
    description?: string;
    reason?: string;
  };
};

type RazorpayCheckoutOptions = {
  key: string;
  amount: number;
  currency: string;
  name: string;
  description: string;
  order_id: string;
  handler: (response: RazorpayPaymentSuccessResponse) => void;
  modal: {
    ondismiss: () => void;
  };
};

type RazorpayCheckoutInstance = {
  open: () => void;
  on: (
    event: "payment.failed",
    handler: (response: RazorpayPaymentFailedResponse) => void,
  ) => void;
};

type RazorpayCheckoutConstructor = new (
  options: RazorpayCheckoutOptions,
) => RazorpayCheckoutInstance;

declare global {
  interface Window {
    Razorpay?: RazorpayCheckoutConstructor;
  }
}

type StatusFilter = "all" | ModuleLifecycleStatus;

type ModuleAction = "install" | "enable" | "disable";

const STATUS_OPTIONS: {
  value: StatusFilter;
  label: string;
}[] = [
  { value: "all", label: "All modules" },
  { value: "available", label: "Available" },
  { value: "coming_soon", label: "Coming soon" },
  { value: "maintenance", label: "Maintenance" },
  { value: "disabled", label: "Disabled" },
  { value: "retired", label: "Retired" },
];

let razorpayScriptPromise: Promise<void> | null = null;

function loadRazorpayCheckout(): Promise<void> {
  if (window.Razorpay) {
    return Promise.resolve();
  }

  if (razorpayScriptPromise) {
    return razorpayScriptPromise;
  }

  razorpayScriptPromise = new Promise<void>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.async = true;

    script.onload = () => {
      if (window.Razorpay) {
        resolve();
      } else {
        reject(new Error("Razorpay Checkout did not load."));
      }
    };

    script.onerror = () => {
      reject(new Error("Unable to load Razorpay Checkout."));
    };

    document.body.appendChild(script);
  }).catch((error) => {
    razorpayScriptPromise = null;
    throw error;
  });

  return razorpayScriptPromise!;
}

function formatModulePrice(
  price: string | null,
  currency: string | null,
): string {
  if (price === null) {
    return "Not configured";
  }

  if (!currency) {
    return price;
  }

  try {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency,
      maximumFractionDigits: 2,
    }).format(Number(price));
  } catch {
    return `${price} ${currency}`;
  }
}

function getBillingErrorMessage(
  error: unknown,
  fallback: string,
): string {
  if (isAxiosError(error)) {
    if (error.response?.status === 403) {
      return "Only company owners and administrators can purchase subscriptions.";
    }

    const responseData = error.response?.data as
      | { detail?: string }
      | undefined;

    if (responseData?.detail) {
      return responseData.detail;
    }
  }

  return fallback;
}

type PendingSubscription = Pick<
  CompanySubscription,
  "id" | "module_key" | "billing_cycle" | "status"
>;

function formatStatus(status: ModuleLifecycleStatus): string {
  return status.replaceAll("_", " ");
}

function getStatusDescription(status: ModuleLifecycleStatus): string {
  switch (status) {
    case "available":
      return "Available for installation.";

    case "coming_soon":
      return "This module will be available in a future release.";

    case "disabled":
      return "New installations are currently disabled.";

    case "maintenance":
      return "New installations are temporarily unavailable.";

    case "retired":
      return "This module is no longer available for new installations.";

    default:
      return "Installation is currently unavailable.";
  }
}

function getStatusClass(status: ModuleLifecycleStatus): string {
  return `module-lifecycle-${status}`;
}

// Keep the provider's checkout iframe outside the app's inert subtree.
function PurchaseOverlay({ children }: { children: ReactNode }) {
  const overlay = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    const app = document.getElementById("root")!;
    const trigger = document.activeElement;
    const wasInert = app.inert;
    app.inert = true;
    overlay.current?.querySelector<HTMLButtonElement>(".module-purchase-close")?.focus();
    return () => {
      app.inert = wasInert;
      if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus();
    };
  }, []);

  return createPortal(
    <div ref={overlay} className="module-purchase-backdrop" role="presentation"
      onKeyDown={event => {
        if (event.key === "Escape") {
          // The existing button is disabled throughout payment processing.
          event.currentTarget.querySelector<HTMLButtonElement>(".module-purchase-close")?.click();
        }
      }}>
      {children}
    </div>,
    document.body,
  );
}

export default function ModulesPage() {
  const { activeCompany } = useAuth();
  const { hasPermission } = usePermissions();
  const billing = billingControls(hasPermission);
  const billingHistoryAllowed = shouldLoadBillingHistory(billing);

  const [modules, setModules] = useState<AvailableModule[]>([]);
  const [subscriptions, setSubscriptions] = useState<CompanySubscription[]>([]);
  const [pendingSubscriptions, setPendingSubscriptions] = useState<
    Record<string, PendingSubscription>
  >({});
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] =
    useState<StatusFilter>("all");

  const [processingModule, setProcessingModule] =
    useState<ModuleKey | null>(null);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [purchaseModule, setPurchaseModule] =
    useState<AvailableModule | null>(null);
  const [billingCycle, setBillingCycle] =
    useState<BillingCycle>("monthly");
  const [purchaseStatus, setPurchaseStatus] = useState<
    "idle" | "creating" | "checkout" | "verifying" | "failed"
  >( "idle");
  const [purchaseError, setPurchaseError] = useState("");

  const loadModules = useCallback(async () => {
    const result = await getAvailableModules();
    setModules(result);
  }, []);

  const loadSubscriptions = useCallback(async () => {
    const result = await getSubscriptions();
    setSubscriptions(result);

    const pending = Object.fromEntries(
      result
        .filter((subscription) => subscription.status === "pending")
        .map((subscription) => [
          subscription.module_key,
          {
            id: subscription.id,
            module_key: subscription.module_key,
            billing_cycle: subscription.billing_cycle,
            status: subscription.status,
          },
        ]),
    );

    setPendingSubscriptions(pending);
  }, []);

  useEffect(() => {
    let active = true;

    setLoading(true);
    setModules([]);
    setSubscriptions([]);
    setPendingSubscriptions({});
    setError("");
    setSuccess("");

    getAvailableModules()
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

    // Subscription listing is restricted to billing administrators. A user
    // who can view modules may legitimately receive 403 here, so this is a
    // best-effort recovery of pending subscriptions only.
    // Billing history is requested only with billing.view.
    if (billingHistoryAllowed) {
      void loadSubscriptions().catch(() => undefined);
    }

    return () => {
      active = false;
    };
  }, [activeCompany?.id, loadSubscriptions, billingHistoryAllowed]);

  const statistics = useMemo(() => ({
    total: modules.length,

    available: modules.filter(
      (module) => module.status === "available",
    ).length,

    installed: modules.filter(
      (module) => module.installation_status === "installed",
    ).length,

    enabled: modules.filter(
      (module) => module.is_enabled,
    ).length,

    unavailable: modules.filter(
      (module) => module.status !== "available",
    ).length,
  }), [modules]);

  const filteredModules = useMemo(() => {
    const normalizedSearch = search.trim().toLowerCase();

    return modules.filter((module) => {
      const matchesSearch =
        !normalizedSearch ||
        module.name.toLowerCase().includes(normalizedSearch) ||
        module.key.toLowerCase().includes(normalizedSearch) ||
        module.description.toLowerCase().includes(normalizedSearch);

      const matchesStatus =
        statusFilter === "all" ||
        module.status === statusFilter;

      return matchesSearch && matchesStatus;
    });
  }, [modules, search, statusFilter]);

  async function refreshCatalog() {
    setRefreshing(true);

    try {
      await loadModules();
    } finally {
      setRefreshing(false);
    }
  }

  function openPurchaseDialog(module: AvailableModule) {
    if (!canStartCheckout(billing)) {
      setError("Billing management access is required to subscribe to this module.");
      return;
    }

    const pending = pendingSubscriptions[module.key];
    const defaultCycle =
      module.monthly_price !== null ? "monthly" : "yearly";

    setPurchaseModule(module);
    setBillingCycle(pending?.billing_cycle ?? defaultCycle);
    setPurchaseStatus("idle");
    setPurchaseError("");
    setError("");
    setSuccess("");
  }

  async function refreshAfterPayment() {
    await loadModules();

    // The catalog carries installation state. Refresh the installed-module
    // endpoint as well so the dashboard and other consumers see the same
    // server-confirmed state after the existing update event is dispatched.
    await getCompanyModules();

    try {
      if (shouldLoadBillingHistory(billing)) {
        await loadSubscriptions();
      }
    } catch {
      // Subscription listing is billing-admin-only. Catalog refresh remains
      // authoritative for the module state when this request is forbidden.
    }
  }

  async function openRazorpayCheckout(
    order: CreatePaymentOrderResponse,
    module: AvailableModule,
  ): Promise<void> {
    await loadRazorpayCheckout();

    const Razorpay = window.Razorpay;

    if (!Razorpay) {
      throw new Error("Razorpay Checkout is unavailable.");
    }

    if (
      !order.key_id ||
      !order.razorpay_order_id ||
      !Number.isInteger(order.amount) ||
      order.amount <= 0 ||
      order.currency !== "INR"
    ) {
      throw new Error("The payment order returned by Pulse is invalid.");
    }

    setPurchaseStatus("checkout");

    await new Promise<void>((resolve) => {
      let settled = false;

      const finish = () => {
        if (!settled) {
          settled = true;
          resolve();
        }
      };

      const checkout = new Razorpay({
        key: order.key_id,
        amount: order.amount,
        currency: order.currency,
        name: "Pulse",
        description: `${module.name} subscription`,
        order_id: order.razorpay_order_id,
        handler: (response) => {
          void (async () => {
            setPurchaseStatus("verifying");

            try {
              await verifyPayment({
                payment_reference: order.payment_reference,
                razorpay_order_id: response.razorpay_order_id,
                razorpay_payment_id: response.razorpay_payment_id,
                razorpay_signature: response.razorpay_signature,
              });

              setPendingSubscriptions((current) => {
                const next = { ...current };
                delete next[module.key];
                return next;
              });

              let refreshWarning = "";

              try {
                await refreshAfterPayment();
              } catch {
                refreshWarning =
                  " Payment was verified, but the module list could not be refreshed automatically. Please refresh the page.";
              }

              window.dispatchEvent(
                new Event("company-modules-updated"),
              );

              setPurchaseModule(null);
              setPurchaseError("");
              setSuccess(
                `${module.name} payment verified and module installed successfully.${refreshWarning}`,
              );
            } catch (error) {
              setPurchaseStatus("failed");
              setPurchaseError(
                getBillingErrorMessage(
                  error,
                  "Payment verification failed. Your subscription remains pending and can be retried.",
                ),
              );
            } finally {
              finish();
            }
          })();
        },
        modal: {
          ondismiss: () => {
            setPurchaseStatus("idle");
            setPurchaseError(
              "Checkout was cancelled. Your pending subscription was kept so you can retry safely.",
            );
            finish();
          },
        },
      });

      checkout.on("payment.failed", (response) => {
        setPurchaseStatus("failed");
        setPurchaseError(
          response.error?.description ||
            response.error?.reason ||
            "Payment failed. Your pending subscription was kept so you can retry.",
        );
        finish();
      });

      checkout.open();
    });
  }

  async function startPaidPurchase() {
    if (
      purchaseModule === null ||
      processingModule !== null ||
      !canStartCheckout(billing)
    ) {
      return;
    }

    const module = purchaseModule;
    const selectedPrice =
      billingCycle === "monthly"
        ? module.monthly_price
        : module.yearly_price;
    const existingPending = pendingSubscriptions[module.key];

    if (existingPending === undefined && selectedPrice === null) {
      setPurchaseStatus("failed");
      setPurchaseError(
        "This billing cycle is not configured for the selected module.",
      );
      return;
    }

    setProcessingModule(module.key);
    setPurchaseStatus("creating");
    setPurchaseError("");
    setError("");
    setSuccess("");

    try {
      let pending = existingPending;

      if (!pending) {
        const created = await createSubscription({
          module_key: module.key,
          billing_cycle: billingCycle,
        });

        pending = created.subscription;

        setPendingSubscriptions((current) => ({
          ...current,
          [module.key]: pending as PendingSubscription,
        }));
      }

      const order = await createPaymentOrder({
        subscription_id: pending.id,
      });

      await openRazorpayCheckout(order, module);
    } catch (error) {
      setPurchaseStatus("failed");
      setPurchaseError(
        getBillingErrorMessage(
          error,
          "Unable to start payment. Your pending subscription was kept if one was created.",
        ),
      );
    } finally {
      setProcessingModule(null);
    }
  }

  async function handleAction(
    module: AvailableModule,
    action: ModuleAction,
  ) {
    if (processingModule !== null) {
      return;
    }

    if (action === "install" && !module.can_install) {
      return;
    }

    if (action === "enable" && !module.can_enable) {
      return;
    }

    if (action === "disable" && !module.can_disable) {
      return;
    }

    if (action === "install" && module.requires_subscription && !canStartCheckout(billing)) {
      setError("Billing management access is required to subscribe to this module.");
      return;
    }

    if (action === "install" && module.requires_subscription) {
      const activeSubscription = subscriptions.some(
        (subscription) =>
          subscription.module_key === module.key &&
          subscription.status === "active",
      );

      if (!activeSubscription) {
        openPurchaseDialog(module);
        return;
      }
    }

    const actionLabels = {
      install: "installed",
      enable: "enabled",
      disable: "disabled",
    };

    try {
      setProcessingModule(module.key);
      setError("");
      setSuccess("");

      if (action === "install") {
        await installCompanyModule(module.key);
      } else if (action === "enable") {
        await enableCompanyModule(module.key);
      } else {
        await disableCompanyModule(module.key);
      }

      // Notify DashboardLayout to refresh its sidebar.
      // The backend action has succeeded at this point.
      window.dispatchEvent(
        new Event("company-modules-updated"),
      );

      await loadModules();

      setSuccess(
        `${module.name} ${actionLabels[action]} successfully.`,
      );
    } catch {
      setError(
        `Unable to ${action} ${module.name}. Check your permissions and try again.`,
      );

      try {
        await loadModules();
      } catch {
        // Preserve the original action error.
      }
    } finally {
      setProcessingModule(null);
    }
  }

  if (loading) {
    return (
      <div className="page-loading">
        <span className="spinner" />
        <p>Loading modules...</p>
      </div>
    );
  }

  return (
    <section className="modules-page">
      <div className="modules-heading">
        <div>
          <span className="modules-eyebrow">
            WORKSPACE MANAGEMENT
          </span>

          <h1>Modules</h1>

          <p>
            Install and manage the modules available for your company.
          </p>
        </div>

        <button
          type="button"
          className="modules-refresh-button"
          disabled={refreshing || processingModule !== null}
          onClick={() => {
            setError("");
            setSuccess("");

            void refreshCatalog().catch(() => {
              setError("Unable to refresh modules.");
            });
          }}
        >
          {refreshing ? "Refreshing..." : "Refresh"}
        </button>
      </div>

      {error && (
        <div className="message error-message" role="alert">
          {error}
        </div>
      )}

      {success && (
        <div className="message success-message" role="status">
          {success}
        </div>
      )}

      <div className="modules-summary">
        <div className="module-summary-card">
          <span>Total modules</span>
          <strong>{statistics.total}</strong>
          <small>In the module catalog</small>
        </div>

        <div className="module-summary-card">
          <span>Available</span>
          <strong>{statistics.available}</strong>
          <small>Open for new installations</small>
        </div>

        <div className="module-summary-card">
          <span>Installed</span>
          <strong>{statistics.installed}</strong>
          <small>In your workspace</small>
        </div>

        <div className="module-summary-card">
          <span>Enabled</span>
          <strong>{statistics.enabled}</strong>
          <small>Currently accessible</small>
        </div>
      </div>

      <div className="modules-toolbar">
        <div className="modules-search">
          <span aria-hidden="true">⌕</span>

          <input
            type="search"
            value={search}
            placeholder="Search modules by name or key..."
            aria-label="Search modules"
            onChange={(event) => setSearch(event.target.value)}
          />
        </div>

        <div className="modules-filters">
          {STATUS_OPTIONS.map((option) => (
            <button
              type="button"
              key={option.value}
              className={`module-filter-button ${
                statusFilter === option.value ? "active" : ""
              }`}
              onClick={() => setStatusFilter(option.value)}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      <div className="modules-list-heading">
        <div>
          <h2>
            {statusFilter === "all"
              ? "All modules"
              : `${
                  STATUS_OPTIONS.find(
                    (option) => option.value === statusFilter,
                  )?.label
                } modules`}
          </h2>

          <p>
            {filteredModules.length}{" "}
            {filteredModules.length === 1 ? "module" : "modules"} found
          </p>
        </div>
      </div>

      {filteredModules.length > 0 ? (
        <div className="modules-grid">
          {filteredModules.map((module) => {
            const installed =
              module.installation_status === "installed";

            const processing =
              processingModule === module.key;

            const canInstall =
              module.can_install && !installed;

            return (
              <article className="module-card" key={module.key}>
                <div className="module-card-header">
                  <div className="module-identity">
                    <div className="module-icon">
                      {module.name.charAt(0).toUpperCase()}
                    </div>

                    <div className="module-title">
                      <h3>{module.name}</h3>

                      <span className="module-version">
                        {module.key} · Version {module.version || "—"}
                      </span>
                    </div>
                  </div>

                  <span
                    className={`module-lifecycle-badge ${getStatusClass(
                      module.status,
                    )}`}
                  >
                    {formatStatus(module.status)}
                  </span>
                </div>

                <p className="module-description">
                  {module.description || "No description available."}
                </p>

                <div className="module-registration">
                  <span
                    className={`module-registration-indicator ${
                      module.is_registered
                        ? "registered"
                        : "unregistered"
                    }`}
                  />

                  <span>
                    {module.is_registered
                      ? "Plugin registered"
                      : "Plugin not registered"}
                  </span>
                </div>

                {module.requires_subscription && (
                  <div className="module-pricing-summary">
                    <span className="module-pricing-label">
                      Subscription required
                    </span>

                    <span>
                      Monthly: {formatModulePrice(
                        module.monthly_price,
                        module.currency,
                      )}
                      {" · "}
                      Yearly: {formatModulePrice(
                        module.yearly_price,
                        module.currency,
                      )}
                    </span>
                  </div>
                )}

                <div className="module-installation-state">
                  {installed ? (
                    <div className="module-installed-message">
                      <span className="module-state-dot installed-dot" />

                      <span>
                        {module.is_enabled
                          ? "Installed and enabled."
                          : "Installed but currently disabled."}
                      </span>
                    </div>
                  ) : (
                    <div className="module-availability-message">
                      <span className="module-state-dot unavailable-dot" />

                      <span>
                        {getStatusDescription(module.status)}
                      </span>
                    </div>
                  )}
                </div>

                <div className="module-card-footer">
                  {processing ? (
                    <button
                      type="button"
                      className="module-button installed-button"
                      disabled
                    >
                      Processing...
                    </button>
                  ) : !installed ? (
                    <button
                      type="button"
                      className="module-button primary"
                      disabled={
                        !canInstall ||
                        processingModule !== null ||
                        (module.requires_subscription && !canStartCheckout(billing))
                      }
                      onClick={() => {
                        void handleAction(module, "install");
                      }}
                      title={
                        !canInstall
                          ? getStatusDescription(module.status)
                          : `Install ${module.name}`
                      }
                    >
                      {module.requires_subscription
                        ? "Subscribe to install"
                        : "Install module"}
                    </button>
                  ) : module.is_enabled ? (
                    <button
                      type="button"
                      className="module-button secondary"
                      disabled={
                        !module.can_disable ||
                        processingModule !== null
                      }
                      onClick={() => {
                        void handleAction(module, "disable");
                      }}
                    >
                      Disable module
                    </button>
                  ) : (
                    <button
                      type="button"
                      className="module-button primary"
                      disabled={
                        !module.can_enable ||
                        processingModule !== null
                      }
                      onClick={() => {
                        void handleAction(module, "enable");
                      }}
                    >
                      Enable module
                    </button>
                  )}
                </div>

                {installed && !module.is_registered && (
                  <div
                    className="module-access-warning"
                    role="status"
                  >
                    This module is installed, but its plugin is not
                    currently registered in the platform deployment.
                    Contact your platform administrator.
                  </div>
                )}
              </article>
            );
          })}
        </div>
      ) : (
        <div className="modules-empty-state">
          <div className="modules-empty-icon">M</div>

          <h3>
            {modules.length === 0
              ? "No modules found in the catalog"
              : "No matching modules"}
          </h3>

          <p>
            {modules.length === 0
              ? "There are currently no modules registered in the platform."
              : "Try changing your search or selecting another status filter."}
          </p>

          {(search || statusFilter !== "all") && (
            <button
              type="button"
              className="module-button secondary"
              onClick={() => {
                setSearch("");
                setStatusFilter("all");
              }}
            >
              Clear filters
            </button>
          )}
        </div>
      )}

      {purchaseModule && (
        <PurchaseOverlay>
          <div
            className="module-purchase-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="module-purchase-title"
          >
            <div className="module-purchase-header">
              <div>
                <span className="modules-eyebrow">
                  MODULE SUBSCRIPTION
                </span>
                <h2 id="module-purchase-title">
                  Install {purchaseModule.name}
                </h2>
              </div>

              <button
                type="button"
                className="module-purchase-close"
                aria-label="Close subscription dialog"
                disabled={
                  purchaseStatus === "creating" ||
                  purchaseStatus === "checkout" ||
                  purchaseStatus === "verifying"
                }
                onClick={() => {
                  setPurchaseModule(null);
                  setPurchaseError("");
                }}
              >
                ×
              </button>
            </div>

            <p className="module-purchase-description">
              Choose a billing cycle. Payment will be verified by Pulse
              before the module is activated.
            </p>

            <div className="module-billing-options">
              {(["monthly", "yearly"] as BillingCycle[]).map((cycle) => {
                const price =
                  cycle === "monthly"
                    ? purchaseModule.monthly_price
                    : purchaseModule.yearly_price;

                return (
                  <label
                    className={`module-billing-option ${
                      billingCycle === cycle ? "selected" : ""
                    }`}
                    key={cycle}
                  >
                    <input
                      type="radio"
                      name="module-billing-cycle"
                      value={cycle}
                      checked={billingCycle === cycle}
                      disabled={
                        price === null ||
                        pendingSubscriptions[purchaseModule.key] !== undefined ||
                        purchaseStatus === "creating" ||
                        purchaseStatus === "checkout" ||
                        purchaseStatus === "verifying"
                      }
                      onChange={() => setBillingCycle(cycle)}
                    />

                    <span>
                      <strong>
                        {cycle === "monthly" ? "Monthly" : "Yearly"}
                      </strong>
                      <small>
                        {formatModulePrice(
                          price,
                          purchaseModule.currency,
                        )}
                      </small>
                    </span>
                  </label>
                );
              })}
            </div>

            {purchaseError && (
              <div className="message error-message" role="alert">
                {purchaseError}
              </div>
            )}

            {pendingSubscriptions[purchaseModule.key] && (
              <p className="module-purchase-status" role="status">
                A pending subscription already exists. Its billing cycle is
                locked while you retry payment.
              </p>
            )}

            {purchaseStatus === "checkout" && (
              <p className="module-purchase-status" role="status">
                Razorpay Checkout is open. Complete or cancel the payment
                to continue.
              </p>
            )}

            {purchaseStatus === "verifying" && (
              <p className="module-purchase-status" role="status">
                Verifying your payment securely...
              </p>
            )}

            <div className="module-purchase-actions">
              <button
                type="button"
                className="module-button secondary"
                disabled={
                  purchaseStatus === "creating" ||
                  purchaseStatus === "checkout" ||
                  purchaseStatus === "verifying"
                }
                onClick={() => {
                  setPurchaseModule(null);
                  setPurchaseError("");
                }}
              >
                Cancel
              </button>

              <button
                type="button"
                className="module-button primary"
                disabled={
                  processingModule !== null ||
                  (pendingSubscriptions[purchaseModule.key] === undefined &&
                    (billingCycle === "monthly"
                    ? purchaseModule.monthly_price === null
                    : purchaseModule.yearly_price === null))
                }
                onClick={() => {
                  void startPaidPurchase();
                }}
              >
                {purchaseStatus === "creating"
                  ? "Preparing payment..."
                  : purchaseStatus === "verifying"
                    ? "Verifying..."
                    : purchaseStatus === "failed"
                      ? "Retry payment"
                      : "Continue to payment"}
              </button>
            </div>
          </div>
        </PurchaseOverlay>
      )}
    </section>
  );
}

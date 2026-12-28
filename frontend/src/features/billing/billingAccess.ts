// Billing authorization in the UI. Pure functions so they can be tested without React.
// The backend is the authority: these choices only decide what is shown and requested.

export interface BillingControls {
  canView: boolean;
  canManage: boolean;
  canCreate: boolean;
}

// none: no billing permission (route guard denies before this renders).
// manage-only: may start, renew, cancel and pay, but must not load billing history.
// read-only: may view subscriptions and payment history, cannot change anything.
// full: may view and manage.
export type BillingPageMode = "none" | "manage-only" | "read-only" | "full";

export function billingControls(hasPermission: (permission: string) => boolean): BillingControls {
  return {
    canView: hasPermission("billing.view"),
    canManage: hasPermission("billing.manage"),
    canCreate: hasPermission("billing.create"),
  };
}

export function billingPageMode(controls: BillingControls): BillingPageMode {
  if (!controls.canView && !controls.canManage) return "none";
  if (!controls.canView) return "manage-only";
  if (!controls.canManage) return "read-only";
  return "full";
}

// Subscription and payment lists are fetched only with billing.view.
export function shouldLoadBillingHistory(controls: BillingControls): boolean {
  return controls.canView;
}

// Module checkout needs billing.create (start) and billing.manage (pay). Subscription lists used to show pending state need billing.view.
export function canStartCheckout(controls: BillingControls): boolean {
  return controls.canCreate && controls.canManage;
}

const assert = require("node:assert/strict");
const path = require("node:path");

const { accessRule, hasAccess } = require(path.join(__dirname, "../src/app/navigation/access.ts"));
const { billingControls, billingPageMode, shouldLoadBillingHistory, canStartCheckout } = require(path.join(__dirname, "../src/features/billing/billingAccess.ts"));

const permissions = (...grants) => (permission) => grants.includes(permission);
const NONE = permissions();
const VIEW = permissions("billing.view");
const MANAGE = permissions("billing.manage");
const CREATE = permissions("billing.create");
const BOTH = permissions("billing.view", "billing.manage");
const ALL = permissions("billing.view", "billing.create", "billing.manage");

// Billing navigation: visible with either permission, hidden with neither.
assert.equal(hasAccess(accessRule("billing"), NONE, [], true), false, "no billing permission hides billing nav");
assert.equal(hasAccess(accessRule("billing"), VIEW, [], true), true, "read-only users see billing nav");
assert.equal(hasAccess(accessRule("billing"), MANAGE, [], true), true, "management-only users see billing nav");
assert.equal(hasAccess(accessRule("billing"), BOTH, [], true), true, "users with both see billing nav");
assert.equal(hasAccess(accessRule("billing"), VIEW, [], false), false, "billing nav needs an active workspace");

// Company Details navigation: requires company.settings.view only.
const companyDetails = permissions("company.settings.view");
assert.equal(hasAccess(accessRule("company-details"), NONE, [], true), false, "members without settings view cannot open Company Details");
assert.equal(hasAccess(accessRule("company-details"), permissions("company.settings.update"), [], true), false, "update alone does not open the page");
assert.equal(hasAccess(accessRule("company-details"), companyDetails, [], true), true, "settings view opens Company Details");
assert.equal(hasAccess(accessRule("company-details"), companyDetails, [], false), false, "Company Details needs an active workspace");

// Controls.
assert.deepEqual(billingControls(NONE), { canView: false, canManage: false, canCreate: false });
assert.deepEqual(billingControls(VIEW), { canView: true, canManage: false, canCreate: false });
assert.deepEqual(billingControls(MANAGE), { canView: false, canManage: true, canCreate: false });
assert.deepEqual(billingControls(BOTH), { canView: true, canManage: true, canCreate: false });
assert.deepEqual(billingControls(CREATE), { canView: false, canManage: false, canCreate: true });
assert.deepEqual(billingControls(ALL), { canView: true, canManage: true, canCreate: true });

// Page modes.
assert.equal(billingPageMode(billingControls(NONE)), "none");
assert.equal(billingPageMode(billingControls(MANAGE)), "manage-only");
assert.equal(billingPageMode(billingControls(VIEW)), "read-only");
assert.equal(billingPageMode(billingControls(BOTH)), "full");

// History is fetched only with billing.view, so management-only users never request it.
assert.equal(shouldLoadBillingHistory(billingControls(MANAGE)), false, "management-only users must not fetch history");
assert.equal(shouldLoadBillingHistory(billingControls(VIEW)), true);
assert.equal(shouldLoadBillingHistory(billingControls(BOTH)), true);
assert.equal(shouldLoadBillingHistory(billingControls(NONE)), false);

// Checkout needs billing.create to start the subscription and billing.manage to pay for it.
assert.equal(canStartCheckout(billingControls(VIEW)), false, "read-only users cannot start checkout");
assert.equal(canStartCheckout(billingControls(MANAGE)), false, "management-only users cannot start checkout");
assert.equal(canStartCheckout(billingControls(CREATE)), false, "create-only users cannot pay");
assert.equal(canStartCheckout(billingControls(BOTH)), false);
assert.equal(canStartCheckout(billingControls(ALL)), true);
assert.equal(canStartCheckout(billingControls(NONE)), false);

console.log("core-authorization-access: all assertions passed");

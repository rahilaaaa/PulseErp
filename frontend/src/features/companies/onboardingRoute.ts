// Maps an onboarding step from GET /companies/onboarding/status/
// to the page the user should continue on.
//
// - dashboard: onboarding complete, open the workspace.
// - workspace_setup: company exists but onboarding is unfinished.
// - company_onboarding_incomplete: non-owner member of such a company.
export function routeForOnboardingStep(step: string): string {
  switch (step) {
    case "dashboard":
      return "/dashboard";

    case "workspace_setup":
    case "company_onboarding_incomplete":
    case "module_selection":
      return "/workspace-setup";

    default:
      return "/companies";
  }
}

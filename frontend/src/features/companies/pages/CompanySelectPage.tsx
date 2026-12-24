
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { useAuth } from "../../auth/AuthContext";
import { routeForOnboardingStep } from "../onboardingRoute";

export default function CompanySelectPage() {
  const navigate = useNavigate();

  const {
    companies,
    loadCompanies,
    chooseCompany,
    refreshOnboardingStatus,
    logout,
  } = useAuth();

  const [loading, setLoading] = useState(true);
  const [selectingId, setSelectingId] = useState<number | null>(null);
  const [error, setError] = useState("");

  // --------------------------------------------------
  // Membership status groups
  // --------------------------------------------------

  const activeCompanies = companies.filter(
    (company) =>
      company.status === "active" &&
      company.company_status === "active",
  );

  const removedCompanies = companies.filter(
    (company) => company.status === "removed",
  );

  const suspendedMemberships = companies.filter(
    (company) => company.status === "suspended",
  );

  const suspendedCompanies = companies.filter(
    (company) => company.company_status === "suspended",
  );

  const pendingCompanies = companies.filter(
    (company) =>
      company.status === "pending" ||
      company.company_status === "pending",
  );

  // --------------------------------------------------
  // Navigate after selecting a company
  // --------------------------------------------------

  const navigateAfterSelection = (step: string) => {
    navigate(routeForOnboardingStep(step), { replace: true });
  };

  // --------------------------------------------------
  // Open company
  // --------------------------------------------------

  const openCompany = async (companyId: number) => {
    await chooseCompany(companyId);

    const onboarding = await refreshOnboardingStatus();

    navigateAfterSelection(onboarding.step);
  };

  // --------------------------------------------------
  // Load memberships
  // --------------------------------------------------

  useEffect(() => {
    let mounted = true;

    const initialize = async () => {
      try {
        const memberships = await loadCompanies();

        if (!mounted) return;

        setError("");

        // Only genuinely new users should go to company setup.
        if (memberships.length === 0) {
          navigate("/company-setup", {
            replace: true,
          });
          return;
        }

        // Automatically open only one available active company.
        const availableCompanies = memberships.filter(
          (membership) =>
            membership.status === "active" &&
            membership.company_status === "active",
        );

        if (availableCompanies.length === 1) {
          await openCompany(availableCompanies[0].company);
        }
      } catch {
        if (mounted) {
          setError(
            "Unable to load your companies. Please try again.",
          );
        }
      } finally {
        if (mounted) {
          setLoading(false);
        }
      }
    };

    void initialize();

    return () => {
      mounted = false;
    };
  }, [
    loadCompanies,
    chooseCompany,
    refreshOnboardingStatus,
    navigate,
  ]);

  // --------------------------------------------------
  // Manually select company
  // --------------------------------------------------

  const handleSelect = async (companyId: number) => {
    setError("");
    setSelectingId(companyId);

    try {
      await openCompany(companyId);
    } catch {
      setError(
        "Unable to open this company. It may be suspended or unavailable.",
      );
    } finally {
      setSelectingId(null);
    }
  };

  // --------------------------------------------------
  // Logout
  // --------------------------------------------------

  const handleLogout = async () => {
    setError("");

    try {
      await logout();

      navigate("/login", {
        replace: true,
      });
    } catch {
      setError("Unable to sign out. Please try again.");
    }
  };

  // --------------------------------------------------
  // Loading screen
  // --------------------------------------------------

  if (loading) {
    return (
      <div className="page-loading">
        <div className="spinner" />
        <p>Loading your companies...</p>
      </div>
    );
  }

  // --------------------------------------------------
  // Company selection screen
  // --------------------------------------------------

  return (
    <main className="company-selection-page">
      <section className="company-selection-card">
        <div className="brand">
          <div className="brand-mark">P</div>
          <span>Pulse</span>
        </div>

        <div className="company-selection-heading">
          <h1>Select your workspace</h1>
          <p>
            Choose an active company to continue to your workspace.
          </p>
        </div>

        {error && (
          <div className="error-message" role="alert">
            {error}
          </div>
        )}

        {/* Permanent membership removal message */}
        {removedCompanies.length > 0 &&
          activeCompanies.length === 0 && (
            <div
              className="company-selection-note"
              role="status"
            >
              <strong>Company membership removed</strong>
              <p>
                Your membership with{" "}
                {removedCompanies.length === 1
                  ? removedCompanies[0].company_name
                  : "one or more companies"}{" "}
                has been permanently removed. You can no longer
                access those workspaces. Please contact the
                relevant company administrator if you need
                assistance.
              </p>
            </div>
          )}

        {/* Suspended membership message */}
        {suspendedMemberships.length > 0 &&
          activeCompanies.length === 0 && (
            <div
              className="company-selection-note"
              role="status"
            >
              <strong>Company membership suspended</strong>
              <p>
                Your membership with the affected company has
                been suspended. Contact your company
                administrator for assistance.
              </p>
            </div>
          )}

        {/* Company list */}
        <div className="company-list">
          {companies.map((company) => {
            const membershipRemoved =
              company.status === "removed";

            const membershipSuspended =
              company.status === "suspended";

            const companySuspended =
              company.company_status === "suspended";

            const pending =
              company.status === "pending" ||
              company.company_status === "pending";

            const active =
              company.status === "active" &&
              company.company_status === "active";

            const disabled =
              !active || selectingId !== null;

            return (
              <button
                key={company.id}
                type="button"
                className={`company-option ${
                  disabled ? "company-option-disabled" : ""
                }`}
                onClick={() => {
                  if (!disabled) {
                    void handleSelect(company.company);
                  }
                }}
                disabled={disabled}
              >
                <span className="company-option-info">
                  <strong>{company.company_name}</strong>

                  <small>
                    {company.company_industry} · {company.role}
                  </small>
                </span>

                {selectingId === company.company ? (
                  <span>Opening...</span>
                ) : membershipRemoved ? (
                  <span className="company-status-removed">
                    Membership removed
                  </span>
                ) : membershipSuspended ? (
                  <span className="company-status-suspended">
                    Membership suspended
                  </span>
                ) : companySuspended ? (
                  <span className="company-status-suspended">
                    Company suspended
                  </span>
                ) : pending ? (
                  <span className="company-status-pending">
                    Pending
                  </span>
                ) : (
                  <span className="company-status-active">
                    Open workspace →
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {removedCompanies.length > 0 &&
          activeCompanies.length > 0 && (
            <p className="company-selection-note">
              Some memberships have been permanently removed.
              You can continue using your active workspace.
            </p>
          )}

        {(suspendedCompanies.length > 0 ||
          suspendedMemberships.length > 0) &&
          activeCompanies.length > 0 && (
            <p className="company-selection-note">
              Some company memberships are suspended.
              You can continue using your active workspace.
            </p>
          )}

        {pendingCompanies.length > 0 && (
          <p className="company-selection-note">
            Some company memberships are awaiting activation.
          </p>
        )}

        <button
          type="button"
          className="company-selection-signout"
          onClick={() => void handleLogout()}
        >
          Sign out
        </button>
      </section>
    </main>
  );
}

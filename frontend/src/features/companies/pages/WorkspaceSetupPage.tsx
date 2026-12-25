
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";

import { completeOnboarding } from "../api";
import { useAuth } from "../../auth/useAuth";

const MIN_SETUP_DISPLAY_MS = 3000;

const wait = (ms: number) =>
  new Promise<void>((resolve) => setTimeout(resolve, ms));

function getErrorMessage(error: unknown): string {
  if (
    typeof error === "object" &&
    error !== null &&
    "response" in error
  ) {
    const response = (
      error as {
        response?: {
          data?: {
            detail?: string;
            message?: string;
          };
        };
      }
    ).response;

    return (
      response?.data?.detail ||
      response?.data?.message ||
      "Unable to complete workspace setup. Please try again."
    );
  }

  return "Unable to complete workspace setup. Please try again.";
}

export default function WorkspaceSetupPage() {
  const navigate = useNavigate();
  const { activeCompany, refreshOnboardingStatus } = useAuth();

  const completion = useRef<ReturnType<typeof completeOnboarding> | null>(null);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let mounted = true;

    const setupWorkspace = async () => {
      setSubmitting(true);

      const startedAt = Date.now();
      let completed = false;

      try {
        completion.current ??= completeOnboarding();
        await completion.current;
        completed = true;

        const remaining =
          MIN_SETUP_DISPLAY_MS - (Date.now() - startedAt);

        if (remaining > 0) {
          await wait(remaining);
        }

        await refreshOnboardingStatus();

        if (mounted) {
          navigate("/dashboard", { replace: true });
        }
      } catch (requestError) {
        if (completed) {
          setError(
            "Workspace setup completed, but refreshing your session failed. Please try again.",
          );
        } else {
          setError(getErrorMessage(requestError));
        }
      } finally {
        if (mounted) {
          setSubmitting(false);
        }
      }
    };

    void setupWorkspace();

    return () => {
      mounted = false;
    };
  }, [navigate, refreshOnboardingStatus]);

  return (
    <main className="auth-page">
      <section className="auth-card module-onboarding-card">
        <div className="brand">
          <div className="brand-mark">P</div>
          <span>Pulse</span>
        </div>

        <div className="onboarding-installation">
          <div className="onboarding-installation-heading">
            <span className="onboarding-installation-icon">
              <span>✓</span>
            </span>

            <div>
              <h1>Setting up your workspace</h1>
              <p>Preparing your company workspace</p>
            </div>

            {submitting && (
              <span className="module-installing-spinner" />
            )}
          </div>

          <div className="module-installing-divider" />

          {activeCompany && (
            <p>
              Setting up <strong>{activeCompany.name}</strong>
            </p>
          )}

          {error ? (
            <div className="error-message" role="alert">
              {error}
            </div>
          ) : (
            <p className="onboarding-installation-message" role="status">
              {submitting
                ? "Finishing your company setup..."
                : "Workspace setup could not be completed."}
            </p>
          )}

          {error && (
            <button
              type="button"
              onClick={() => window.location.reload()}
            >
              Try again
            </button>
          )}

          <p className="onboarding-wait-message">
            Please wait while we prepare your workspace.
          </p>
        </div>
      </section>
    </main>
  );
}

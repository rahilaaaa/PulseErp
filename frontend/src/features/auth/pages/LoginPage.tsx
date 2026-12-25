
import { useEffect, useState, type FormEvent } from "react";

import {
  Link,
  useNavigate,
  useSearchParams,
} from "react-router-dom";

import axios from "axios";

import GoogleAuthSection from "../components/GoogleAuthSection";
import { useAuth } from "../useAuth";

import {
  acceptInvitation,
  validateInvitation,
  type ValidateInvitationResponse,
} from "../../members/api/invitations";

import PasswordInput from "../../../shared/components/PasswordInput";

type InvitationStatus = "loading" | "valid" | "error";

// --------------------------------------------------
// Login API error handling.
// --------------------------------------------------

function getLoginErrorMessage(data: unknown): string {
  const fallback =
    "Unable to sign in. Please check your credentials.";

  if (!data || typeof data !== "object") {
    return fallback;
  }

  const response = data as Record<string, unknown>;

  // Membership suspension.
  if (response.code === "membership_suspended") {
    return typeof response.detail === "string"
      ? response.detail
      : "Your company membership has been suspended. Please contact your company administrator for assistance.";
  }

  // Other application-level errors.
  if (typeof response.detail === "string") {
    return response.detail;
  }

  if (typeof response.message === "string") {
    return response.message;
  }

  // DRF non-field validation errors.
  if (Array.isArray(response.non_field_errors)) {
    const messages = response.non_field_errors.filter(
      (item): item is string => typeof item === "string",
    );

    if (messages.length > 0) {
      return messages.join(" ");
    }
  }

  // DRF field validation errors.
  for (const field of ["email", "password"]) {
    const fieldError = response[field];

    if (Array.isArray(fieldError)) {
      const messages = fieldError.filter(
        (item): item is string => typeof item === "string",
      );

      if (messages.length > 0) {
        return messages.join(" ");
      }
    }

    if (typeof fieldError === "string") {
      return fieldError;
    }
  }

  return fallback;
}

// --------------------------------------------------
// Invitation error handling.
// --------------------------------------------------

function getInvitationErrorMessage(data: unknown): string {
  if (!data || typeof data !== "object") {
    return "This invitation is invalid, expired, or unavailable.";
  }

  const response = data as Record<string, unknown>;

  if (typeof response.detail === "string") {
    return response.detail;
  }

  if (typeof response.message === "string") {
    return response.message;
  }

  return "This invitation is invalid, expired, or unavailable.";
}

export default function LoginPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const suspensionReason =
    searchParams.get("reason") === "membership_suspended";

  const invitationToken = searchParams.get("invitation_token");
  const invitationMode = Boolean(invitationToken);

  const { login, chooseCompany } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const [error, setError] = useState(() =>
    suspensionReason
      ? "Your company membership has been suspended. You cannot access this company workspace at the moment. Please contact your company administrator for assistance."
      : "",
  );

  const [submitting, setSubmitting] = useState(false);

  const [invitationStatus, setInvitationStatus] =
    useState<InvitationStatus>(
      invitationMode ? "loading" : "valid",
    );

  const [invitation, setInvitation] =
    useState<ValidateInvitationResponse | null>(null);

  // --------------------------------------------------
  // Validate invitation and retrieve authoritative email.
  // --------------------------------------------------

  const [validatedToken, setValidatedToken] = useState(invitationToken);
  if (validatedToken !== invitationToken) {
    setValidatedToken(invitationToken);
    setInvitationStatus(invitationToken ? "loading" : "valid");
    setError("");
  }

  useEffect(() => {
    if (!invitationToken) return;
    let active = true;

    validateInvitation(invitationToken)
      .then((response) => {
        if (!active) return;

        if (!response.account_exists) {
          navigate(
            `/register?invitation_token=${encodeURIComponent(
              invitationToken,
            )}`,
            { replace: true },
          );

          return;
        }

        setInvitation(response);
        setEmail(response.email);
        setInvitationStatus("valid");
      })
      .catch((err: unknown) => {
        if (!active) return;

        setInvitationStatus("error");

        if (axios.isAxiosError(err)) {
          setError(
            getInvitationErrorMessage(err.response?.data),
          );
        } else {
          setError("Unable to validate this invitation.");
        }
      });

    return () => {
      active = false;
    };
  }, [invitationToken, navigate]);

  // --------------------------------------------------
  // Login submission.
  // --------------------------------------------------

  const handleSubmit = async (
    event: FormEvent<HTMLFormElement>,
  ) => {
    event.preventDefault();

    if (submitting) return;

    setError("");

    if (invitationMode && invitationStatus !== "valid") {
      setError("Please wait until your invitation is validated.");
      return;
    }

    if (!email.trim() || !password) {
      setError("Enter your email address and password.");
      return;
    }

    setSubmitting(true);

    try {
      // 1. Authenticate the existing Pulse account.
      await login(
        {
          email: email.trim(),
          password,
        },
        // Invitation sign-in completes company selection below.
        { resolveRoute: !invitationMode },
      );

      // 2. Preserve invitation acceptance flow.
      if (invitationMode && invitationToken) {
        const response = await acceptInvitation(invitationToken);

        await chooseCompany(response.company.id);

        navigate("/dashboard", { replace: true });
        return;
      }

      // 3. Normal sign-in: GuestRoute redirects to postSignInRoute
      //    (platform console, company setup, dashboard or companies).
    } catch (err: unknown) {
      if (axios.isAxiosError(err)) {
        setError(
          getLoginErrorMessage(err.response?.data),
        );
      } else if (err instanceof Error) {
        setError(err.message);
      } else {
        setError("Something went wrong. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  // --------------------------------------------------
  // Invitation loading screen.
  // --------------------------------------------------

  if (invitationMode && invitationStatus === "loading") {
    return (
      <main className="auth-page">
        <section className="verification-card">
          <div className="brand">
            <div className="brand-mark">P</div>
            <span>Pulse</span>
          </div>

          <div className="spinner" />

          <h1>Validating invitation</h1>

          <p>
            Please wait while we verify your invitation.
          </p>
        </section>
      </main>
    );
  }

  // --------------------------------------------------
  // Invitation error screen.
  // --------------------------------------------------

  if (invitationMode && invitationStatus === "error") {
    return (
      <main className="auth-page">
        <section className="verification-card">
          <div className="brand">
            <div className="brand-mark">P</div>
            <span>Pulse</span>
          </div>

          <div className="verification-symbol error-symbol">
            !
          </div>

          <h1>Invitation unavailable</h1>

          <p>{error}</p>

          <Link
            to="/login"
            className="verification-button"
          >
            Back to sign in
          </Link>
        </section>
      </main>
    );
  }

  // --------------------------------------------------
  // Main login screen.
  // --------------------------------------------------

  return (
    <main className="auth-page">
      <section className="auth-card">
        <div className="brand">
          <div className="brand-mark">P</div>
          <span>Pulse</span>
        </div>

        <div className="auth-heading">
          <h1>
            {suspensionReason
              ? "Company access suspended"
              : invitationMode
                ? "Accept your invitation"
                : "Welcome back"}
          </h1>

          <p>
            {suspensionReason
              ? "Your company membership is currently suspended."
              : invitationMode
                ? "Sign in to join your invited company."
                : "Sign in to continue to your workspace."}
          </p>
        </div>

        {invitation && (
          <div className="invitation-summary">
            <p>You have been invited to join</p>
            <strong>{invitation.company.name}</strong>
          </div>
        )}

        <form
          onSubmit={handleSubmit}
          className="auth-form"
        >
          {error && (
            <div
              className="error-message"
              role="alert"
              aria-live="polite"
            >
              {error}
            </div>
          )}

          <label htmlFor="email">
            Email address
          </label>

          <input
            id="email"
            type="email"
            autoComplete="email"
            placeholder="you@company.com"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            readOnly={invitationMode}
            aria-readonly={invitationMode}
            required
          />

          <div className="password-label-row">
            <label htmlFor="password">
              Password
            </label>

            <Link to="/forgot-password">
              Forgot password?
            </Link>
          </div>

          <PasswordInput
            id="password"
            name="password"
            value={password}
            onChange={setPassword}
            placeholder="Enter your password"
            autoComplete="current-password"
          />

          <button
            type="submit"
            disabled={submitting}
          >
            {submitting
              ? invitationMode
                ? "Accepting invitation..."
                : "Signing in..."
              : invitationMode
                ? "Sign in and join company"
                : "Sign in"}
          </button>
        </form>

        {!invitationMode && <GoogleAuthSection />}

        {!invitationMode && (
          <p className="auth-footer">
            Don't have an account?{" "}
            <Link to="/register">
              Create an account
            </Link>
          </p>
        )}
      </section>
    </main>
  );
}


import { useEffect, useState, type FormEvent } from "react";
import GoogleAuthSection from "../components/GoogleAuthSection";
import {
  Link,
  useNavigate,
  useSearchParams,
} from "react-router-dom";
import axios from "axios";

import { registerUser } from "../api";
import {
  acceptNewUserInvitation,
  validateInvitation,
  type ValidateInvitationResponse,
} from "../../members/api/invitations";

import { useAuth } from "../useAuth";
import PasswordInput from "../../../shared/components/PasswordInput";

type RegistrationForm = {
  first_name: string;
  last_name: string;
  email: string;
  password: string;
};

type RegistrationErrors = Partial<
  Record<keyof RegistrationForm, string>
>;

type InvitationStatus = "loading" | "valid" | "error";

const initialForm: RegistrationForm = {
  first_name: "",
  last_name: "",
  email: "",
  password: "",
};

function validateForm(
  form: RegistrationForm,
  confirmPassword: string,
  invitationMode: boolean,
): RegistrationErrors {
  const errors: RegistrationErrors = {};

  const validateName = (
  value: string,
  fieldLabel: string,
): string | undefined => {
  const name = value.trim();

  if (!name) {
    return `${fieldLabel} is required.`;
  }

  if (name.length < 2) {
    return `${fieldLabel} must contain at least 2 characters.`;
  }

  if (name.length > 150) {
    return `${fieldLabel} cannot exceed 150 characters.`;
  }

  // Supports Unicode letters, spaces, hyphens, apostrophes and periods.
  const namePattern = /^[\p{L}\p{M}]+(?:[ .'-][\p{L}\p{M}]+)*$/u;

  if (!namePattern.test(name)) {
    return `${fieldLabel} can contain only letters, spaces, hyphens, apostrophes and periods.`;
  }

  return undefined;
};

const firstNameError = validateName(form.first_name, "First name");
const lastNameError = validateName(form.last_name, "Last name");

if (firstNameError) {
  errors.first_name = firstNameError;
}

if (lastNameError) {
  errors.last_name = lastNameError;
}

  if (!form.email.trim()) {
    errors.email = "Email address is required.";
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) {
    errors.email = "Enter a valid email address.";
  }

  if (!form.password) {
    errors.password = "Password is required.";
  } else if (form.password.length < 6) {
    errors.password = "Password must contain at least 6 characters.";
  }

  if (invitationMode && form.password !== confirmPassword) {
    errors.password = "Passwords do not match.";
  }

  return errors;
}

function getBackendErrors(data: unknown): {
  fieldErrors: RegistrationErrors;
  generalError: string;
} {
  const fieldErrors: RegistrationErrors = {};

  if (!data || typeof data !== "object") {
    return {
      fieldErrors,
      generalError: "Registration failed. Please try again.",
    };
  }

  const response = data as Record<string, unknown>;

  const fields: (keyof RegistrationForm)[] = [
    "first_name",
    "last_name",
    "email",
    "password",
  ];

  for (const field of fields) {
    const value = response[field];

    if (Array.isArray(value) && value.length > 0) {
      fieldErrors[field] = String(value[0]);
    } else if (typeof value === "string") {
      fieldErrors[field] = value;
    }
  }

  const nonFieldErrors = response.non_field_errors;

  if (Array.isArray(nonFieldErrors) && nonFieldErrors.length > 0) {
    return {
      fieldErrors,
      generalError: String(nonFieldErrors[0]),
    };
  }

  if (typeof response.detail === "string") {
    return {
      fieldErrors,
      generalError: response.detail,
    };
  }

  if (typeof response.message === "string") {
    return {
      fieldErrors,
      generalError: response.message,
    };
  }

  return {
    fieldErrors,
    generalError:
      Object.keys(fieldErrors).length > 0
        ? ""
        : "Registration failed. Please try again.",
  };
}

export default function RegisterPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const invitationToken = searchParams.get("invitation_token");
  const invitationMode = Boolean(invitationToken);

  const { completeInvitationRegistration } = useAuth();

  const [form, setForm] = useState<RegistrationForm>(initialForm);
  const [confirmPassword, setConfirmPassword] = useState("");

  const [fieldErrors, setFieldErrors] =
    useState<RegistrationErrors>({});

  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [invitationStatus, setInvitationStatus] =
    useState<InvitationStatus>(
      invitationMode ? "loading" : "valid",
    );

  const [invitation, setInvitation] =
    useState<ValidateInvitationResponse | null>(null);

  // Validate invitation independently of the form submission.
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

        // The account may have been created since the invitation
        // landing page was first opened.
        if (response.account_exists) {
          navigate(
            `/login?invitation_token=${encodeURIComponent(invitationToken)}`,
            { replace: true },
          );
          return;
        }

        setInvitation(response);

        setForm((current) => ({
          ...current,
          email: response.email,
        }));

        setInvitationStatus("valid");
      })
      .catch((err: unknown) => {
        if (!active) return;

        setInvitationStatus("error");

        if (axios.isAxiosError(err)) {
          const result = getBackendErrors(err.response?.data);

          setError(
            result.generalError ||
              "This invitation is invalid, expired, or unavailable.",
          );
        } else {
          setError("Unable to validate this invitation.");
        }
      });

    return () => {
      active = false;
    };
  }, [invitationToken, navigate]);

  const updateField = (
    field: keyof RegistrationForm,
    value: string,
  ) => {
    setForm((current) => ({
      ...current,
      [field]: value,
    }));

    setFieldErrors((current) => ({
      ...current,
      [field]: undefined,
    }));

    setError("");
  };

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

    const validationErrors = validateForm(
      form,
      confirmPassword,
      invitationMode,
    );

    setFieldErrors(validationErrors);

    if (Object.keys(validationErrors).length > 0) {
      return;
    }

    setSubmitting(true);

    const normalizedEmail = form.email.trim().toLowerCase();

    try {
      if (invitationMode && invitationToken) {
        // Invitation-specific registration.
        // Email and company are derived from the backend invitation.
        const response = await acceptNewUserInvitation({
          token: invitationToken,
          first_name: form.first_name.trim(),
          last_name: form.last_name.trim(),
          password: form.password,
        });

        // Establish authentication and select the invited company.
        await completeInvitationRegistration(
          response.user,
          response.access,
          response.company.id,
        );

        // Invited employees bypass company onboarding.
        navigate("/dashboard", { replace: true });
      } else {
        // Existing normal registration flow remains unchanged.
        await registerUser({
          first_name: form.first_name.trim(),
          last_name: form.last_name.trim(),
          email: normalizedEmail,
          password: form.password,
        });

        navigate(
          `/registration-success?email=${encodeURIComponent(
            normalizedEmail,
          )}`,
          { replace: true },
        );
      }
    } catch (err: unknown) {
      if (axios.isAxiosError(err)) {
        const result = getBackendErrors(err.response?.data);

        setFieldErrors(result.fieldErrors);
        setError(result.generalError);
      } else if (err instanceof Error) {
        setError(err.message);
      } else {
        setError("Something went wrong. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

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
          <p>Please wait while we verify your invitation.</p>
        </section>
      </main>
    );
  }

  if (invitationMode && invitationStatus === "error") {
    return (
      <main className="auth-page">
        <section className="verification-card">
          <div className="brand">
            <div className="brand-mark">P</div>
            <span>Pulse</span>
          </div>

          <div className="verification-symbol error-symbol">!</div>

          <h1>Invitation unavailable</h1>
          <p>{error}</p>

          <Link to="/login" className="verification-button">
            Back to sign in
          </Link>
        </section>
      </main>
    );
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <div className="brand">
          <div className="brand-mark">P</div>
          <span>Pulse</span>
        </div>

        <div className="auth-heading">
          <h1>
            {invitationMode
              ? "Join your company"
              : "Create your account"}
          </h1>

          <p>
            {invitationMode
              ? "Complete your account to join your invited company."
              : "Start by creating your personal Pulse account."}
          </p>
        </div>

        {invitation && (
          <div className="invitation-summary">
            <p>
              You have been invited to join
            </p>
            <strong>{invitation.company.name}</strong>
          </div>
        )}

        <form
          className="auth-form"
          onSubmit={handleSubmit}
          noValidate
        >
          {error && (
            <div className="error-message" role="alert">
              {error}
            </div>
          )}

          <label htmlFor="first_name">First name</label>
          <input
            id="first_name"
            name="first_name"
            type="text" 
            value={form.first_name}
            onChange={(e) => updateField("first_name", e.target.value)}
            autoComplete="given-name"
            maxLength={150}
            required
            aria-invalid={Boolean(fieldErrors.first_name)}
            aria-describedby={fieldErrors.first_name ? "first_name-error" : undefined}
            disabled={submitting}
          />

          {fieldErrors.first_name && (
            <p className="field-error" id="first_name-error" role="alert">
              {fieldErrors.first_name}
            </p>
          )}

          <label htmlFor="last_name">Last name</label>
        <input
          id="last_name"
          name="last_name"
          type="text"
          value={form.last_name}
          onChange={(e) => updateField("last_name", e.target.value)}
          autoComplete="family-name"
          maxLength={150}
          required
          aria-invalid={Boolean(fieldErrors.last_name)}
            aria-describedby={fieldErrors.last_name ? "last_name-error" : undefined}
          disabled={submitting}
        />

          {fieldErrors.last_name && (
            <p className="field-error" id="last_name-error" role="alert">
              {fieldErrors.last_name}
            </p>
          )}

          <label htmlFor="email">Email address</label>
          <input
            id="email"
            name="email"
            type="email"
            value={form.email}
            onChange={(e) =>
              updateField("email", e.target.value)
            }
            autoComplete="email"
            readOnly={invitationMode}
            aria-readonly={invitationMode}
            aria-invalid={Boolean(fieldErrors.email)}
            aria-describedby={fieldErrors.email ? "email-error" : undefined}
            disabled={submitting}
          />

          {fieldErrors.email && (
            <p className="field-error" id="email-error" role="alert">
              {fieldErrors.email}
            </p>
          )}

          <label htmlFor="password">Password</label>
          <PasswordInput
            id="password"
            name="password"
            value={form.password}
            onChange={(value) => updateField("password", value)}
            placeholder="Create a password"
            invalid={Boolean(fieldErrors.password)}
            describedBy={fieldErrors.password ? "password-error password-hint" : "password-hint"}
            autoComplete="new-password"
          />

          {fieldErrors.password && (
            <p className="field-error" id="password-error" role="alert">
              {fieldErrors.password}
            </p>
          )}

          {invitationMode && (
            <>
              <label htmlFor="confirm_password">
                Confirm password
              </label>

              <PasswordInput
                id="confirm_password"
                name="confirm_password"
                value={confirmPassword}
                onChange={setConfirmPassword}
                placeholder="Confirm your password"
                autoComplete="new-password"
              />
            </>
          )}

          <p className="registration-hint" id="password-hint">
            Use at least 6 characters for your password.
          </p>

          <button type="submit" disabled={submitting}>
            {submitting
              ? invitationMode
                ? "Joining company..."
                : "Creating account..."
              : invitationMode
                ? "Accept invitation"
                : "Create account"}
          </button>
        </form>
        {!invitationMode && <GoogleAuthSection />}
        
        <p className="auth-footer">
          Already have an account?{" "}
          <Link
            to={
              invitationToken
                ? `/login?invitation_token=${encodeURIComponent(invitationToken)}`
                : "/login"
            }
          >
            Sign in
          </Link>
        </p>
      </section>
    </main>
  );
}

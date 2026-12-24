import { useEffect, useRef, useState, type FormEvent } from "react";
import axios from "axios";
import { GoogleLogin } from "@react-oauth/google";

import { useAuth } from "../AuthContext";
import PasswordInput from "../../../shared/components/PasswordInput";

// Shared Google SSO for Register and Login. The backend decides whether
// the verified Google identity signs in, creates an account, or needs the
// existing manual account's password to link Google.

const LINK_REQUIRED_CODE = "google_account_link_required";
const LINK_PASSWORD_INVALID_CODE = "google_link_password_invalid";
const GENERIC_ERROR = "Google sign-in failed. Please try again.";

interface PendingLink {
  credential: string;
  email: string;
}

interface GoogleErrorInfo {
  status?: number;
  code?: string;
  detail?: string;
  email?: string;
}

function readGoogleError(error: unknown): GoogleErrorInfo {
  if (!axios.isAxiosError(error)) {
    return {};
  }

  const data = error.response?.data;
  const body: Record<string, unknown> =
    data && typeof data === "object"
      ? (data as Record<string, unknown>)
      : {};

  return {
    status: error.response?.status,
    code: typeof body.code === "string" ? body.code : undefined,
    detail: typeof body.detail === "string" ? body.detail : undefined,
    email: typeof body.email === "string" ? body.email : undefined,
  };
}

export default function GoogleAuthSection() {
  const { googleLogin } = useAuth();
  const container = useRef<HTMLDivElement>(null);
  const [buttonWidth, setButtonWidth] = useState(240);

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => {
      setButtonWidth(Math.min(320, Math.floor(entry.contentRect.width)));
    });
    observer.observe(container.current!);
    return () => observer.disconnect();
  }, []);

  const [pendingLink, setPendingLink] = useState<PendingLink | null>(null);
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const signIn = async (credential: string, linkPassword?: string) => {
    setError("");
    setSubmitting(true);

    try {
      // On success AuthContext resolves the destination and GuestRoute
      // redirects to it, identically from Register and Login.
      await googleLogin(credential, linkPassword);
    } catch (err) {
      const info = readGoogleError(err);

      if (
        info.status === 409 &&
        info.code === LINK_REQUIRED_CODE &&
        info.email
      ) {
        setPendingLink({ credential, email: info.email });
        setPassword("");
        return;
      }

      if (info.code === LINK_PASSWORD_INVALID_CODE) {
        // Keep the prompt so the user can retry the password.
        setError(info.detail ?? "The password you entered is incorrect.");
        return;
      }

      // Any other failure ends the linking step.
      setPendingLink(null);
      setPassword("");
      setError(info.detail ?? GENERIC_ERROR);
    } finally {
      setSubmitting(false);
    }
  };

  const handleLinkSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (!pendingLink || submitting) return;

    if (!password) {
      setError("Enter your password to link Google.");
      return;
    }

    void signIn(pendingLink.credential, password);
  };

  const cancelLink = () => {
    setPendingLink(null);
    setPassword("");
    setError("");
  };

  return (
    <div className="social-login" ref={container}>
      <div className="auth-divider">
        <span>OR</span>
      </div>

      {error && (
        <div className="error-message" role="alert">
          {error}
        </div>
      )}

      {pendingLink ? (
        <form
          className="auth-form"
          onSubmit={handleLinkSubmit}
          noValidate
        >
          <p className="registration-hint">
            An account already exists for{" "}
            <strong>{pendingLink.email}</strong>. Enter its password to
            link Google and continue.
          </p>

          <label htmlFor="google_link_password">Password</label>
          <PasswordInput
            id="google_link_password"
            name="password"
            value={password}
            onChange={setPassword}
            placeholder="Enter your password"
            autoComplete="current-password"
          />

          <button type="submit" disabled={submitting}>
            {submitting ? "Linking Google..." : "Link Google and continue"}
          </button>

          <button
            type="button"
            onClick={cancelLink}
            disabled={submitting}
          >
            Cancel
          </button>
        </form>
      ) : (
        <GoogleLogin
          onSuccess={(credentialResponse) => {
            if (!credentialResponse.credential) {
              setError("Google did not return an authentication credential.");
              return;
            }

            void signIn(credentialResponse.credential);
          }}
          onError={() => {
            setError("Google authentication was unsuccessful.");
          }}
          text="continue_with"
          shape="rectangular"
          theme="outline"
          size="large"
          width={String(buttonWidth)}
        />
      )}
    </div>
  );
}

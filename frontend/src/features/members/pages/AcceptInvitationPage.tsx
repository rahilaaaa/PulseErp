import { useEffect, useState } from "react";
import axios from "axios";
import {
  Link,
  useNavigate,
  useSearchParams,
} from "react-router-dom";

import {
  acceptInvitation,
  validateInvitation,
  type ValidateInvitationResponse,
} from "../api/invitations";

import { useAuth } from "../../auth/useAuth";

type Status = "loading" | "ready" | "accepting" | "error";

function getErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as
      | Record<string, unknown>
      | undefined;

    if (typeof data?.detail === "string") return data.detail;
    if (typeof data?.message === "string") return data.message;
  }

  return "Unable to process this invitation. Please try again.";
}

export default function AcceptInvitationPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token");
  const { isAuthenticated, user } = useAuth();
  return <InvitationResult key={JSON.stringify([token, isAuthenticated, user?.id, user?.email])} token={token} />;
}

function InvitationResult({ token }: { token: string | null }) {
  const navigate = useNavigate();
  const { isAuthenticated, user, chooseCompany } = useAuth();
  const userEmail = user?.email?.trim().toLowerCase() ?? "";

  const [status, setStatus] = useState<Status>(token ? "loading" : "error");
  const [invitation, setInvitation] =
    useState<ValidateInvitationResponse | null>(null);
  const [message, setMessage] = useState(
    token ? "Checking your invitation..." : "This invitation link is incomplete or invalid.",
  );

  useEffect(() => {
    if (!token) return;
    let active = true;

    validateInvitation(token)
      .then((result) => {
        if (!active) return;

        setInvitation(result);

        if (!isAuthenticated) {
          const destination = result.account_exists
            ? `/login?invitation_token=${encodeURIComponent(token)}`
            : `/register?invitation_token=${encodeURIComponent(token)}`;

          navigate(destination, { replace: true });
          return;
        }

        if (!userEmail || userEmail !== result.email.trim().toLowerCase()) {
          setStatus("error");
          setMessage(
            `This invitation was sent to ${result.email}. You are currently signed in with ${user?.email ?? "another account"}. Sign in with the invited email to continue.`,
          );
          return;
        }

        if (!result.account_exists) {
          setStatus("error");
          setMessage(
            "This invitation is not associated with an existing account. Please sign out and continue using the invitation registration link.",
          );
          return;
        }

        setStatus("ready");
        setMessage(
          `You have been invited to join ${result.company.name}.`,
        );
      })
      .catch((error: unknown) => {
        if (!active) return;

        setStatus("error");
        setMessage(getErrorMessage(error));
      });

    return () => {
      active = false;
    };
  }, [token, navigate, isAuthenticated, userEmail, user?.email]);

  const handleAcceptInvitation = async () => {
    if (!token || !invitation || status !== "ready") return;

    try {
      setStatus("accepting");
      setMessage("Accepting your invitation...");

      const response = await acceptInvitation(token);

      await chooseCompany(response.company.id);

      navigate("/dashboard", { replace: true });
    } catch (error: unknown) {
      setStatus("error");
      setMessage(getErrorMessage(error));
    }
  };

  return (
    <main className="auth-page">
      <section className="verification-card">
        <Link to="/login" className="brand">
          <div className="brand-mark">P</div>
          <span>Pulse</span>
        </Link>

        {(status === "loading" || status === "accepting") && (
          <div className="spinner" />
        )}

        {status === "error" && (
          <div className="verification-symbol error-symbol">
            !
          </div>
        )}

        {status === "ready" && (
          <div className="verification-symbol">
            ✓
          </div>
        )}

        <h1>
          {status === "loading"
            ? "Validating invitation"
            : status === "accepting"
              ? "Accepting invitation"
              : status === "ready"
                ? "You're invited"
                : "Invitation unavailable"}
        </h1>

        <p>{message}</p>

        {status === "ready" && invitation && (
          <>
            <p>
              <strong>Company:</strong> {invitation.company.name}
            </p>

            <p>
              <strong>Invited email:</strong> {invitation.email}
            </p>

            <button
              type="button"
              className="verification-button"
              onClick={handleAcceptInvitation}
            >
              Accept invitation
            </button>
          </>
        )}

        {status === "error" && (
          <Link to="/login" className="verification-button">
            Back to sign in
          </Link>
        )}
      </section>
    </main>
  );
}

import {
  Navigate,
  Outlet,
  useSearchParams,
} from "react-router-dom";

import { useAuth } from "../../features/auth/AuthContext";

export default function GuestRoute() {
  const { isAuthenticated, loading, postSignInRoute } = useAuth();
  const [searchParams] = useSearchParams();

  const isInvitationFlow = Boolean(
    searchParams.get("invitation_token"),
  );

  // Suspended users must be allowed to see the login page
  // and understand why their company access is restricted.
  const isMembershipSuspensionFlow =
    searchParams.get("reason") === "membership_suspended";

  if (loading) {
    return (
      <div className="page-loading">
        <div className="spinner" />
        <p>Restoring your session...</p>
      </div>
    );
  }

  // Allow invitation and membership-suspension flows
  // even when the user is already authenticated.
  if (
    isAuthenticated &&
    !isInvitationFlow &&
    !isMembershipSuspensionFlow
  ) {
    return <Navigate to={postSignInRoute ?? "/companies"} replace />;
  }

  return <Outlet />;
}

import ConfirmDialog from "../../../shared/components/ConfirmDialog";

import { useState } from "react";
import { Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../../auth/AuthContext";
import "./OnboardingLayout.css";

export default function OnboardingLayout() {
  const navigate = useNavigate();
  const { logout } = useAuth();

  const [showLogoutModal, setShowLogoutModal] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);

  const handleLogout = async () => {
    if (loggingOut) return;

    setLoggingOut(true);

    try {
      await logout();
    } catch {
      // AuthContext clears local authentication state.
    } finally {
      navigate("/login", { replace: true });
    }
  };

  return (
    <div className="onboarding-layout">
      <header className="onboarding-header">

        <button
          type="button"
          className="onboarding-signout"
          onClick={() => setShowLogoutModal(true)}
          disabled={loggingOut}
        >
          Sign out
        </button>
      </header>

      <div className="onboarding-content">
        <Outlet />
      </div>

      <ConfirmDialog open={showLogoutModal} title="Sign out"
        message="Are you sure you want to sign out of your account?"
        confirmText="Sign out" loading={loggingOut} loadingText="Signing out..."
        onConfirm={() => void handleLogout()} onCancel={() => setShowLogoutModal(false)} />
    </div>
  );
}

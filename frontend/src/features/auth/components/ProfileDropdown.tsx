
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";

import { useAuth } from "../useAuth";
import ConfirmDialog from "../../../shared/components/ConfirmDialog";
import { useRoleTitle } from "../useRoleTitle";

export default function ProfileDropdown() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const dropdownRef = useRef<HTMLDivElement>(null);

  const [isOpen, setIsOpen] = useState(false);
  const [showLogoutDialog, setShowLogoutDialog] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);

  const displayName =
    [user?.first_name, user?.last_name].filter(Boolean).join(" ") ||
    user?.email ||
    "User";



  const roleName = useRoleTitle(isOpen);

  useEffect(() => {
    function handleOutsideClick(event: MouseEvent) {
      if (
        dropdownRef.current &&
        !dropdownRef.current.contains(event.target as Node)
      ) {
        setIsOpen(false);
      }
    }

    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        if (dropdownRef.current?.querySelector(".profile-menu")) {
          dropdownRef.current.querySelector<HTMLButtonElement>(".profile-trigger")?.focus();
        }
        setIsOpen(false);
      }
    }

    document.addEventListener("mousedown", handleOutsideClick);
    document.addEventListener("keydown", handleEscape);

    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
      document.removeEventListener("keydown", handleEscape);
    };
  }, []);

  const handleProfileClick = () => {
    setIsOpen(false);
    navigate("/profile");
  };

  const handleLogout = async () => {
    if (loggingOut) return;

    setLoggingOut(true);

    try {
      await logout();
    } finally {
      navigate("/login", { replace: true });
    }
  };

  return (
    <>
      <div className="profile-dropdown" ref={dropdownRef}>
        <button
          type="button"
          className="profile-trigger"
          onClick={() => setIsOpen((previous) => !previous)}
          aria-expanded={isOpen}
          aria-label="Open account menu"
        >
          <span className="profile-avatar" aria-hidden="true">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.7"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <circle cx="12" cy="8" r="3.5" />
              <path d="M5 20c.5-3.5 3.2-5.5 7-5.5s6.5 2 7 5.5" />
            </svg>
          </span>

          <span className="profile-trigger-details">
            <strong>{displayName}</strong>
            <small>{roleName}</small>
          </span>

          <svg
            className={`profile-chevron ${isOpen ? "open" : ""}`}
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="m6 9 6 6 6-6" />
          </svg>
        </button>

        {isOpen && (
          <div className="profile-menu" role="group" aria-label="Account actions">
            <button
              type="button"
              className="profile-menu-item"
              onClick={handleProfileClick}
            >
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <circle cx="12" cy="8" r="3.5" />
                <path d="M5 20c.5-3.5 3.2-5.5 7-5.5s6.5 2 7 5.5" />
              </svg>
              Profile
            </button>

            <div className="profile-menu-divider" />

            <button
              type="button"
              className="profile-menu-item profile-menu-logout"
              onClick={() => {
                setIsOpen(false);
                dropdownRef.current?.querySelector<HTMLButtonElement>(".profile-trigger")?.focus();
                setShowLogoutDialog(true);
              }}
            >
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M10 17l5-5-5-5" />
                <path d="M15 12H3" />
                <path d="M12 3h6a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-6" />
              </svg>
              Sign out
            </button>
          </div>
        )}
      </div>

      <ConfirmDialog
        open={showLogoutDialog}
        title="Sign out"
        message="Are you sure you want to sign out of your account?"
        confirmText="Sign out"
        cancelText="Cancel"
        loading={loggingOut}
        onCancel={() => setShowLogoutDialog(false)}
        onConfirm={() => void handleLogout()}
      />
    </>
  );
}

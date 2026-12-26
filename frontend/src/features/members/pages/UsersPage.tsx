import PaginatedRows from "../../../shared/components/PaginatedRows";
import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type FormEvent,
} from "react";

import {
  createCompanyInvitation,
  getCompanyInvitations,
  resendCompanyInvitation,
  revokeCompanyInvitation,
} from "../api/invitations";

import {
  getCompanyMembers,
  updateCompanyMember,
} from "../api/memberships";

import { getCompanyRoles } from "../../authorization/api";

import ConfirmDialog from "../../../shared/components/ConfirmDialog";
import { useAuth } from "../../auth/useAuth";
import { usePermissions } from "../../authorization/usePermissions";

import type { CompanyRole } from "../../authorization/types";
import type {
  CompanyInvitation,
  InvitationStatus,
} from "../types/invitations";
import type {
  CompanyMember,
  MembershipStatus,
} from "../types/memberships";

type Tab = "members" | "invitations";

type PendingAction =
  | { type: "suspend-member"; member: CompanyMember }
  | { type: "activate-member"; member: CompanyMember }
  | { type: "remove-member"; member: CompanyMember }
  | { type: "revoke-invitation"; invitation: CompanyInvitation };




function getErrorMessage(error: unknown): string {
  if (typeof error === "object" && error !== null && "response" in error) {
    const response = (
      error as {
        response?: {
          data?: unknown;
        };
      }
    ).response;

    const data = response?.data;

    // Django or a proxy may return a plain-text error.
   if (typeof data === "string" && data.trim()) {
  const message = data.trim();

  // Never display Django HTML debug pages inside the application.
  if (
    /<!doctype html|<html[\s>]|<body[\s>]/i.test(message)
  ) {
    return "The server encountered an internal error. Please check the backend logs.";
  }

  return message;
}

    if (typeof data === "object" && data !== null) {
      const record = data as Record<string, unknown>;

      // Prefer standard DRF error fields.
      for (const key of ["detail", "message", "error"]) {
        const value = record[key];

        if (typeof value === "string" && value.trim()) {
          return value.trim();
        }

        if (Array.isArray(value)) {
          const messages = value.filter(
            (item): item is string =>
              typeof item === "string" && item.trim().length > 0,
          );

          if (messages.length > 0) {
            return messages.join(" ");
          }
        }
      }

      // Handle field-level validation errors.
      for (const value of Object.values(record)) {
        if (typeof value === "string" && value.trim()) {
          return value.trim();
        }

        if (Array.isArray(value)) {
          const messages = value.filter(
            (item): item is string =>
              typeof item === "string" && item.trim().length > 0,
          );

          if (messages.length > 0) {
            return messages.join(" ");
          }
        }
      }
    }
  }

  if (error instanceof Error && error.message) {
    return error.message;
  }

  return "Something went wrong. Please try again.";
}


function formatDate(value: string | null): string {
  if (!value) return "—";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "—";

  return new Intl.DateTimeFormat(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(date);
}

function getStatusLabel(
  status: MembershipStatus | InvitationStatus,
): string {
  return status.charAt(0).toUpperCase() + status.slice(1);
}

export default function UsersPage() {
  const { user } = useAuth();
  const { hasPermission } = usePermissions();

  const canViewUsers = hasPermission("users.view");
  const canViewRoles = hasPermission("roles.view");
  const canAssignRoles = hasPermission("roles.assign");
  const canInviteUsers = hasPermission("users.invite");
  const canUpdateUsers = hasPermission("users.update");
  const canDeactivateUsers = hasPermission("users.deactivate");

  const [activeTab, setActiveTab] = useState<Tab>("members");

  const [members, setMembers] = useState<CompanyMember[]>([]);
  const [invitations, setInvitations] = useState<CompanyInvitation[]>([]);
  const [roles, setRoles] = useState<CompanyRole[]>([]);

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);

  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [search, setSearch] = useState("");

  const [showInviteForm, setShowInviteForm] = useState(false);
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRoleIds, setInviteRoleIds] = useState<number[]>([]);

  const [selectedMember, setSelectedMember] =
    useState<CompanyMember | null>(null);
  const [selectedRoleIds, setSelectedRoleIds] = useState<number[]>([]);

  const [pendingAction, setPendingAction] =
    useState<PendingAction | null>(null);

  const assignableRoles = useMemo(
    () => roles.filter((role) => !role.is_protected),
    [roles],
  );

  const loadData = useCallback(
    (isCurrent: () => boolean = () => true) => {
      return Promise.all([
            getCompanyMembers(),
            getCompanyInvitations(),
            canViewRoles
              ? getCompanyRoles()
              : Promise.resolve([] as CompanyRole[]),
          ])
        .then(([memberData, invitationData, roleData]) => {
          if (!isCurrent()) return;
          setError(null);
          setMembers(memberData);
          setInvitations(invitationData);
          setRoles(roleData);
        }).catch((loadError) => {
          if (!isCurrent()) return;
          setError(getErrorMessage(loadError));
        }).finally(() => {
          if (!isCurrent()) return;
          setLoading(false);
          setRefreshing(false);
        });
    },
    [canViewRoles],
  );

  useEffect(() => {
    let active = true;
    if (canViewUsers) {
      void loadData(() => active);
    }
    return () => { active = false; };
  }, [canViewUsers, loadData]);

  async function refreshData() {
    setRefreshing(true);
    setError(null);
    await loadData();
  }

  const filteredMembers = useMemo(() => {
    const normalizedSearch = search.trim().toLowerCase();

    if (!normalizedSearch) return members;

    return members.filter((member) => {
      const fullName =
        `${member.first_name} ${member.last_name}`.toLowerCase();

      return (
        fullName.includes(normalizedSearch) ||
        member.email.toLowerCase().includes(normalizedSearch) ||
        member.assigned_roles.some((role) =>
          role.name.toLowerCase().includes(normalizedSearch),
        )
      );
    });
  }, [members, search]);

  const pendingInvitations = invitations.filter(
    (invitation) => invitation.status === "pending",
  );

  const toggleRole = (
    roleId: number,
    selectedIds: number[],
    setter: (ids: number[]) => void,
  ) => {
    setter(
      selectedIds.includes(roleId)
        ? selectedIds.filter((id) => id !== roleId)
        : [...selectedIds, roleId],
    );
  };

  const handleInvite = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (!canInviteUsers || !canAssignRoles || !canViewRoles) {
      setError("You do not have all required permissions to invite members.");
      return;
    }

    if (inviteRoleIds.length === 0) {
      setError("Select at least one role for the invitation.");
      return;
    }

    setSubmitting(true);
    setError(null);
    setSuccess(null);

    try {
      await createCompanyInvitation({
        email: inviteEmail.trim().toLowerCase(),
        role_ids: inviteRoleIds,
      });

      setInviteEmail("");
      setInviteRoleIds([]);
      setShowInviteForm(false);

      setSuccess("Invitation sent successfully.");
      await refreshData();
    } catch (inviteError) {
      setError(getErrorMessage(inviteError));
    } finally {
      setSubmitting(false);
    }
  };

  const openMemberRoleEditor = (member: CompanyMember) => {
    setSelectedMember(member);

    setSelectedRoleIds(
      member.assigned_roles
        .filter((assignedRole) =>
          assignableRoles.some(
            (availableRole) => availableRole.id === assignedRole.id,
          ),
        )
        .map((role) => role.id),
    );

    setError(null);
    setSuccess(null);
  };

  const handleSaveMemberRoles = async () => {
    if (!selectedMember || !canAssignRoles) return;

    setSubmitting(true);
    setError(null);
    setSuccess(null);

    try {
      await updateCompanyMember(selectedMember.id, {
        role_ids: selectedRoleIds,
      });

      setSelectedMember(null);
      setSuccess("Member roles updated successfully.");

      await refreshData();
    } catch (updateError) {
      setError(getErrorMessage(updateError));
    } finally {
      setSubmitting(false);
    }
  };

  const executePendingAction = async () => {
    if (!pendingAction) return;

    setActionLoading(true);
    setError(null);
    setSuccess(null);

    try {
      switch (pendingAction.type) {
        case "suspend-member":
          await updateCompanyMember(pendingAction.member.id, {
            status: "suspended",
          });
          setSuccess("Member suspended successfully.");
          break;

        case "activate-member":
          await updateCompanyMember(pendingAction.member.id, {
            status: "active",
          });
          setSuccess("Member activated successfully.");
          break;

        case "remove-member":
          await updateCompanyMember(pendingAction.member.id, {
            status: "removed",
          });
          setSuccess("Member removed successfully.");
          break;

        case "revoke-invitation":
          await revokeCompanyInvitation(pendingAction.invitation.id);
          setSuccess("Invitation revoked successfully.");
          break;
      }

      setPendingAction(null);
      await refreshData();
    } catch (actionError) {
      setError(getErrorMessage(actionError));
    } finally {
      setActionLoading(false);
    }
  };

  const handleResendInvitation = async (invitationId: string) => {
    setSubmitting(true);
    setError(null);
    setSuccess(null);

    try {
      await resendCompanyInvitation(invitationId);
      setSuccess("Invitation resent successfully.");
      await refreshData();
    } catch (resendError) {
      setError(getErrorMessage(resendError));
    } finally {
      setSubmitting(false);
    }
  };

  if (!canViewUsers) {
    return (
      <section className="management-page">
        <div className="management-empty-state">
          You do not have permission to view company members.
        </div>
      </section>
    );
  }

  if (loading) {
    return (
      <div className="page-loading">
        <div className="spinner" />
        <p>Loading company members...</p>
      </div>
    );
  }

  return (
    <section className="management-page">
      <div className="management-heading users-page-heading">
        <div className="page-heading">
          <h1>Users & Members</h1>
          <p>Manage company members, access roles and invitations.</p>
        </div>

        <button
          type="button"
          className="management-primary-button"
          onClick={() => {
            setShowInviteForm((current) => !current);
            setSelectedMember(null);
            setError(null);
            setSuccess(null);
          }}
          disabled={!canInviteUsers || !canAssignRoles || !canViewRoles}
          title={
            !canInviteUsers
              ? "You do not have permission to invite users."
              : !canAssignRoles
                ? "You do not have permission to assign roles."
                : !canViewRoles
                  ? "You do not have permission to view roles."
                  : undefined
          }
        >
          + Invite member
        </button>
      </div>

      {error && (
        <div className="management-alert error" role="alert">
          {error}
        </div>
      )}

      {success && (
        <div className="management-alert success" role="status">
          {success}
        </div>
      )}

      {showInviteForm && (
        <div className="management-form-card">
          <div className="management-card-heading">
            <div>
              <h2>Invite a member</h2>
              <p>Send an invitation and assign company roles.</p>
            </div>
          </div>

          <form onSubmit={handleInvite}>
            <label htmlFor="invite-email">Email address</label>
            <input
              id="invite-email"
              type="email"
              value={inviteEmail}
              onChange={(event) => setInviteEmail(event.target.value)}
              placeholder="name@company.com"
              maxLength={254}
              required
              disabled={submitting}
            />

            <label>Assign roles</label>

            <div className="users-role-options">
              {assignableRoles.length === 0 ? (
                <p className="management-empty-state">
                  No assignable roles are available.
                </p>
              ) : (
                assignableRoles.map((role) => (
                  <label className="users-role-option" key={role.id}>
                    <input
                      type="checkbox"
                      checked={inviteRoleIds.includes(role.id)}
                      onChange={() =>
                        toggleRole(
                          role.id,
                          inviteRoleIds,
                          setInviteRoleIds,
                        )
                      }
                      disabled={submitting}
                    />

                    <span>
                      <strong>{role.name}</strong>
                      {role.description && <small>{role.description}</small>}
                    </span>
                  </label>
                ))
              )}
            </div>

            <div className="management-form-actions">
              <button
                type="button"
                className="management-secondary-button"
                onClick={() => {
                  setShowInviteForm(false);
                  setInviteEmail("");
                  setInviteRoleIds([]);
                }}
                disabled={submitting}
              >
                Cancel
              </button>

              <button
                type="submit"
                className="management-primary-button"
                disabled={
                  submitting ||
                  !inviteEmail.trim() ||
                  inviteRoleIds.length === 0 ||
                  assignableRoles.length === 0
                }
              >
                {submitting ? "Sending..." : "Send invitation"}
              </button>
            </div>
          </form>
        </div>
      )}

      <div className="users-tabs" role="group" aria-label="User management">
        <button
          type="button"
          aria-pressed={activeTab === "members"}
          className={activeTab === "members" ? "active" : ""}
          onClick={() => {
            setActiveTab("members");
            setSelectedMember(null);
          }}
        >
          Members
          <span>{members.length}</span>
        </button>

        <button
          type="button"
          aria-pressed={activeTab === "invitations"}
          className={activeTab === "invitations" ? "active" : ""}
          onClick={() => {
            setActiveTab("invitations");
            setSelectedMember(null);
          }}
        >
          Invitations
          <span>{pendingInvitations.length} pending</span>
        </button>
      </div>

      {activeTab === "members" && (
        <>
          <div className="users-toolbar">
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search by name, email or role..."
              aria-label="Search company members"
            />

            <button
              type="button"
              className="management-secondary-button"
              onClick={() => void refreshData()}
              disabled={refreshing}
            >
              {refreshing ? "Refreshing..." : "Refresh"}
            </button>
          </div>

          {selectedMember && (
            <div className="management-form-card">
              <div className="management-card-heading">
                <div>
                  <h2>Manage member roles</h2>
                  <p>
                    {selectedMember.first_name} {selectedMember.last_name}
                    {" · "}
                    {selectedMember.email}
                  </p>
                </div>
              </div>

              {assignableRoles.length === 0 ? (
                <p className="management-empty-state">
                  No assignable roles are available.
                </p>
              ) : (
                assignableRoles.map((role) => (
                  <label className="users-role-option" key={role.id}>
                    <input
                      type="checkbox"
                      checked={selectedRoleIds.includes(role.id)}
                      onChange={() =>
                        toggleRole(
                          role.id,
                          selectedRoleIds,
                          setSelectedRoleIds,
                        )
                      }
                      disabled={submitting}
                    />

                    <span>
                      <strong>{role.name}</strong>
                      {role.description && <small>{role.description}</small>}
                    </span>
                  </label>
                ))
              )}

              <div className="management-form-actions">
                <button
                  type="button"
                  className="management-secondary-button"
                  onClick={() => setSelectedMember(null)}
                  disabled={submitting}
                >
                  Cancel
                </button>

                <button
                  type="button"
                  className="management-primary-button"
                  onClick={() => void handleSaveMemberRoles()}
                  disabled={submitting || !canAssignRoles}
                >
                  {submitting ? "Saving..." : "Save roles"}
                </button>
              </div>
            </div>
          )}

          <div className="users-table-card">
            <div className="users-table-heading">
              <div>
                <h2>Company members</h2>
                <p>{filteredMembers.length} members found</p>
              </div>
            </div>

            {filteredMembers.length === 0 ? (
              <div className="management-empty-state">
                {search
                  ? "No members match your search."
                  : "No company members found."}
              </div>
            ) : (
              <div className="users-table-scroll" role="region" tabIndex={0} aria-label="Company members">
                <table className="users-table">
                  <thead>
                    <tr>
                      <th>Member</th>
                      <th>Assigned roles</th>
                      <th>Status</th>
                      <th>Joined</th>
                      <th>Actions</th>
                    </tr>
                  </thead>

                  <PaginatedRows><tbody>
                    {filteredMembers.map((member) => {
                      const isCurrentUser = member.user_id === user?.id;

                      const holdsProtectedRole =
                        member.assigned_roles.some((assignedRole) =>
                          roles.some(
                            (availableRole) =>
                              availableRole.id === assignedRole.id &&
                              availableRole.is_protected,
                          ),
                        );

                      const canEditRoles =
                        canAssignRoles &&
                        canViewRoles &&
                        !isCurrentUser &&
                        !holdsProtectedRole &&
                        member.status !== "removed";

                      return (
                        <tr key={member.id}>
                          <td>
                            <div className="users-member-cell">
                              <strong>
                                {[member.first_name, member.last_name]
                                  .filter(Boolean)
                                  .join(" ") || member.email}
                              </strong>
                              <small>{member.email}</small>

                              {isCurrentUser && (
                                <small className="users-you-label">You</small>
                              )}
                            </div>
                          </td>

                          <td>
                            <div className="users-role-badges">
                              {member.assigned_roles.length > 0 ? (
                                member.assigned_roles.map((role) => (
                                  <span key={role.id}>{role.name}</span>
                                ))
                              ) : (
                                <small>No roles assigned</small>
                              )}
                            </div>
                          </td>

                          <td>
                            <span className={`users-status ${member.status}`}>
                              {getStatusLabel(member.status)}
                            </span>
                          </td>

                          <td>{formatDate(member.joined_at)}</td>

                          <td>
                            <div className="users-row-actions">
                              {canEditRoles && (
                                <button
                                  type="button"
                                  className="management-secondary-button"
                                  onClick={() => openMemberRoleEditor(member)}
                                >
                                  Roles
                                </button>
                              )}

                              {!isCurrentUser && member.status !== "removed" && (
                                <>
                                  {member.status === "active" &&
                                    canDeactivateUsers && (
                                      <button
                                        type="button"
                                        className="management-secondary-button"
                                        onClick={() =>
                                          setPendingAction({
                                            type: "suspend-member",
                                            member,
                                          })
                                        }
                                      >
                                        Suspend
                                      </button>
                                    )}

                                  {member.status === "suspended" &&
                                    canUpdateUsers && (
                                      <button
                                        type="button"
                                        className="management-secondary-button"
                                        onClick={() =>
                                          setPendingAction({
                                            type: "activate-member",
                                            member,
                                          })
                                        }
                                      >
                                        Activate
                                      </button>
                                    )}

                                  {canDeactivateUsers && (
                                    <button
                                      type="button"
                                      className="management-danger-button"
                                      onClick={() =>
                                        setPendingAction({
                                          type: "remove-member",
                                          member,
                                        })
                                      }
                                    >
                                      Remove
                                    </button>
                                  )}
                                </>
                              )}

                              {isCurrentUser && (
                                <small className="users-muted">
                                  Current account
                                </small>
                              )}

                              {holdsProtectedRole && !isCurrentUser && (
                                <small className="users-muted">
                                  Protected role
                                </small>
                              )}
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody></PaginatedRows>
                </table>
              </div>
            )}
          </div>
        </>
      )}

      {activeTab === "invitations" && (
        <div className="users-table-card">
          <div className="users-table-heading">
            <div>
              <h2>Company invitations</h2>
              <p>Track invitations sent to prospective members.</p>
            </div>

            <button
              type="button"
              className="management-secondary-button"
              onClick={() => void refreshData()}
              disabled={refreshing}
            >
              {refreshing ? "Refreshing..." : "Refresh"}
            </button>
          </div>

          {invitations.length === 0 ? (
            <div className="management-empty-state">
              No invitations found.
            </div>
          ) : (
            <div className="users-table-scroll" role="region" tabIndex={0} aria-label="Company invitations">
              <table className="users-table">
                <thead>
                  <tr>
                    <th>Email</th>
                    <th>Assigned roles</th>
                    <th>Status</th>
                    <th>Expires</th>
                    <th>Invited by</th>
                    <th>Actions</th>
                  </tr>
                </thead>

                <PaginatedRows><tbody>
                  {invitations.map((invitation) => (
                    <tr key={invitation.id}>
                      <td>
                        <strong>{invitation.email}</strong>
                      </td>

                      <td>
                        <div className="users-role-badges">
                          {invitation.assigned_roles.map((role) => (
                            <span key={role.role_id}>{role.role_name}</span>
                          ))}
                        </div>
                      </td>

                      <td>
                        <span
                          className={`users-status ${invitation.status}`}
                        >
                          {getStatusLabel(invitation.status)}
                        </span>
                      </td>

                      <td>{formatDate(invitation.expires_at)}</td>

                      <td>{invitation.invited_by_email || "—"}</td>

                      <td>
                        <div className="users-row-actions">
                          {invitation.status === "pending" &&
                            canInviteUsers && (
                              <>
                                <button
                                  type="button"
                                  className="management-secondary-button"
                                  onClick={() =>
                                    void handleResendInvitation(invitation.id)
                                  }
                                  disabled={submitting}
                                >
                                  Resend
                                </button>

                                <button
                                  type="button"
                                  className="management-danger-button"
                                  onClick={() =>
                                    setPendingAction({
                                      type: "revoke-invitation",
                                      invitation,
                                    })
                                  }
                                >
                                  Revoke
                                </button>
                              </>
                            )}

                          {invitation.status !== "pending" && (
                            <small className="users-muted">
                              No actions available
                            </small>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody></PaginatedRows>
              </table>
            </div>
          )}
        </div>
      )}

      <ConfirmDialog
        open={pendingAction !== null}
        title={
          pendingAction?.type === "suspend-member"
            ? "Suspend member?"
            : pendingAction?.type === "activate-member"
              ? "Activate member?"
              : pendingAction?.type === "remove-member"
                ? "Remove member?"
                : "Revoke invitation?"
        }
        message={
          pendingAction?.type === "suspend-member"
            ? `Suspend ${pendingAction.member.email}? They will lose access while suspended.`
            : pendingAction?.type === "activate-member"
              ? `Reactivate ${pendingAction.member.email}'s company membership?`
              : pendingAction?.type === "remove-member"
                ? `Remove ${pendingAction.member.email} from this company? Their membership status will become removed.`
                : pendingAction?.type === "revoke-invitation"
                  ? `Revoke the invitation sent to ${pendingAction.invitation.email}?`
                  : ""
        }
        confirmText={
          pendingAction?.type === "suspend-member"
            ? "Suspend"
            : pendingAction?.type === "activate-member"
              ? "Activate"
              : pendingAction?.type === "remove-member"
                ? "Remove member"
                : "Revoke invitation"
        }
        loading={actionLoading}
        onCancel={() => {
          if (!actionLoading) setPendingAction(null);
        }}
        onConfirm={() => void executePendingAction()}
      />
    </section>
  );
}
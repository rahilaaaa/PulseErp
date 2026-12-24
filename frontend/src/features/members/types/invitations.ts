export type InvitationStatus =
  | "pending"
  | "accepted"
  | "expired"
  | "revoked";

export interface InvitationRole {
  role_id: number;
  role_name: string;
  role_slug: string;
}

export interface CompanyInvitation {
  id: string;
  email: string;
  assigned_roles: InvitationRole[];
  status: InvitationStatus;
  invited_by_email: string | null;
  expires_at: string;
  accepted_at: string | null;
  created_at: string;
}

export interface CreateInvitationPayload {
  email: string;
  role_ids: number[];
}

export interface InvitationActionResponse {
  message: string;
  invitation?: CompanyInvitation;
}

export interface CreateInvitationResponse {
  message: string;
  invitation: CompanyInvitation;
}

import api from "../../../shared/api/axios";

import type {
  CompanyInvitation,
  CreateInvitationPayload,
  CreateInvitationResponse,
  InvitationActionResponse,
} from "../types/invitations";

import type { User } from "../../auth/types";

// -----------------------------------------------------------------------------
// Invitation flow types
// -----------------------------------------------------------------------------

export interface ValidateInvitationResponse {
  email: string;
  company: {
    id: number;
    name: string;
  };
  account_exists: boolean;
  expires_at: string;
}

export interface AcceptInvitationResponse {
  message: string;
  company: {
    id: number;
    name: string;
  };
  membership: {
    id: number;
    status: string;
    roles: {
      id: number;
      name: string;
      slug: string;
    }[];
    joined_at?: string | null;
  };
}

export interface AcceptNewUserInvitationResponse
  extends AcceptInvitationResponse {
  user: User;
  access: string;
}

export interface AcceptNewUserInvitationRequest {
  token: string;
  first_name: string;
  last_name: string;
  password: string;
}

// -----------------------------------------------------------------------------
// Company invitation management
// -----------------------------------------------------------------------------

export const getCompanyInvitations = async (): Promise<
  CompanyInvitation[]
> => {
  const response = await api.get<CompanyInvitation[]>(
    "/invitations/",
  );

  return response.data;
};

export const createCompanyInvitation = async (
  payload: CreateInvitationPayload,
): Promise<CreateInvitationResponse> => {
  const response = await api.post<CreateInvitationResponse>(
    "/invitations/",
    payload,
  );

  return response.data;
};

export const resendCompanyInvitation = async (
  invitationId: string,
): Promise<InvitationActionResponse> => {
  const response = await api.post<InvitationActionResponse>(
    `/invitations/${invitationId}/resend/`,
  );

  return response.data;
};

export const revokeCompanyInvitation = async (
  invitationId: string,
): Promise<InvitationActionResponse> => {
  const response = await api.patch<InvitationActionResponse>(
    `/invitations/${invitationId}/revoke/`,
  );

  return response.data;
};

// -----------------------------------------------------------------------------
// Public invitation acceptance
// -----------------------------------------------------------------------------

export const validateInvitation = async (
  token: string,
): Promise<ValidateInvitationResponse> => {
  const response = await api.get<ValidateInvitationResponse>(
    "/invitations/validate/",
    {
      params: { token },
    },
  );

  return response.data;
};

export const acceptInvitation = async (
  token: string,
): Promise<AcceptInvitationResponse> => {
  const response = await api.post<AcceptInvitationResponse>(
    "/invitations/accept/",
    { token },
  );

  return response.data;
};

export const acceptNewUserInvitation = async (
  data: AcceptNewUserInvitationRequest,
): Promise<AcceptNewUserInvitationResponse> => {
  // Fetch CSRF cookie before submitting the public POST request.
  await api.get("/accounts/csrf/");

  const response = await api.post<AcceptNewUserInvitationResponse>(
    "/invitations/accept-new-user/",
    data,
  );

  return response.data;
};

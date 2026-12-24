import api from "../../../shared/api/axios";

import type {
  CompanyMembership,
  CompanySelectionResponse,
} from "../../auth/types";

import type {
  CompanyContextResponse,
} from "../../authorization/types";

import type {
  CompanyMember,
  UpdateCompanyMemberPayload,
} from "../types/memberships";

export const getMyCompanies = async (): Promise<CompanyMembership[]> => {
  const response = await api.get<CompanyMembership[]>(
    "/memberships/my-companies/",
  );

  return response.data;
};

export const selectCompany = async (
  companyId: number,
): Promise<CompanySelectionResponse> => {
  const response = await api.post<CompanySelectionResponse>(
    "/memberships/select-company/",
    { company_id: companyId },
  );

  return response.data;
};

export const getCompanyContext =
  async (): Promise<CompanyContextResponse> => {
    const response = await api.get<CompanyContextResponse>(
      "/memberships/company-context/",
    );

    return response.data;
  };

export const getCompanyMembers = async (): Promise<CompanyMember[]> => {
  const response = await api.get<CompanyMember[]>(
    "/memberships/members/",
  );

  return response.data;
};

export const updateCompanyMember = async (
  memberId: number,
  payload: UpdateCompanyMemberPayload,
): Promise<CompanyMember> => {
  const response = await api.patch<CompanyMember>(
    `/memberships/members/${memberId}/`,
    payload,
  );

  return response.data;
};  
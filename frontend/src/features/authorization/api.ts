
import api from "../../shared/api/axios";

import type {
  CompanyRole,
  CreateCompanyRolePayload,
  Permission,
  ReplaceRolePermissionsPayload,
  UpdateCompanyRolePayload,
} from "./types";

export const getCompanyRoles = async (): Promise<CompanyRole[]> => {
  const response = await api.get<CompanyRole[]>("/authorization/roles/");
  return response.data;
};

export const createCompanyRole = async (
  payload: CreateCompanyRolePayload,
): Promise<CompanyRole> => {
  const response = await api.post<CompanyRole>(
    "/authorization/roles/",
    payload,
  );
  return response.data;
};

export const updateCompanyRole = async (
  roleId: number,
  payload: UpdateCompanyRolePayload,
): Promise<CompanyRole> => {
  const response = await api.patch<CompanyRole>(
    `/authorization/roles/${roleId}/`,
    payload,
  );
  return response.data;
};

export const deleteCompanyRole = async (
  roleId: number,
): Promise<void> => {
  await api.delete(`/authorization/roles/${roleId}/`);
};

export const getAvailablePermissions = async (): Promise<Permission[]> => {
  const response = await api.get<Permission[]>(
    "/authorization/permissions/",
  );
  return response.data;
};

export const replaceRolePermissions = async (
  roleId: number,
  payload: ReplaceRolePermissionsPayload,
): Promise<CompanyRole> => {
  const response = await api.put<CompanyRole>(
    `/authorization/roles/${roleId}/permissions/`,
    payload,
  );
  return response.data;
};

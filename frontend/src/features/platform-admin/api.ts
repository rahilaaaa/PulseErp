import api from "../../shared/api/axios";

import type {
  PlatformAdminAccessResponse,
  PlatformAdminOverview,
  PlatformAdminCompany,
  PlatformAdminCompanyDetail,
  PlatformAdminModule,
  PlatformAdminModuleCompany,
  CompanyListParams,
  CompanyUpdatePayload,
  ListResponse,
  PlatformAdminModulePricing,
  ModulePricingUpdatePayload,
  PlatformAdminBillingOverview,
} from "./types";


import type { ModuleLifecycleStatus } from "./types";

export async function checkPlatformAdminAccess(): Promise<PlatformAdminAccessResponse> {
  const response = await api.get<PlatformAdminAccessResponse>(
    "/platform-admin/access/",
  );

  return response.data;
}

export async function getPlatformAdminOverview(): Promise<PlatformAdminOverview> {
  const response = await api.get<PlatformAdminOverview>(
    "/platform-admin/overview/",
  );

  return response.data;
}

export async function getPlatformAdminCompanies(
  params: CompanyListParams = {},
): Promise<ListResponse<PlatformAdminCompany>> {
  const response = await api.get<ListResponse<PlatformAdminCompany>>(
    "/platform-admin/companies/",
    { params },
  );

  return response.data;
}

export async function getPlatformAdminCompany(
  companyId: number,
): Promise<PlatformAdminCompanyDetail> {
  const response = await api.get<PlatformAdminCompanyDetail>(
    `/platform-admin/companies/${companyId}/`,
  );

  return response.data;
}

export async function updatePlatformAdminCompany(
  companyId: number,
  payload: CompanyUpdatePayload,
): Promise<PlatformAdminCompanyDetail> {
  const response = await api.patch<PlatformAdminCompanyDetail>(
    `/platform-admin/companies/${companyId}/`,
    payload,
  );

  return response.data;
}

export async function suspendPlatformAdminCompany(
  companyId: number,
) {
  const response = await api.post(
    `/platform-admin/companies/${companyId}/suspend/`,
  );

  return response.data;
}

export async function activatePlatformAdminCompany(
  companyId: number,
) {
  const response = await api.post(
    `/platform-admin/companies/${companyId}/activate/`,
  );

  return response.data;
}

export async function getPlatformAdminModules(): Promise<
  PlatformAdminModule[]
> {
  const response = await api.get<PlatformAdminModule[]>(
    "/platform-admin/modules/",
  );

  return response.data;
}

export async function getPlatformAdminModuleCompanies(
  moduleKey: string,
): Promise<ListResponse<PlatformAdminModuleCompany>> {
  const response = await api.get<
    ListResponse<PlatformAdminModuleCompany>
  >(`/platform-admin/modules/${encodeURIComponent(moduleKey)}/companies/`);

  return response.data;
}


export async function updatePlatformAdminModuleStatus(
  moduleKey: string,
  status: ModuleLifecycleStatus,
) {
  const response = await api.patch(
    `/platform-admin/modules/${encodeURIComponent(moduleKey)}/availability/`,
    { status },
  );

  return response.data;
}


export async function getPlatformAdminModulePricing(): Promise<
  PlatformAdminModulePricing[]
> {
  const response = await api.get<PlatformAdminModulePricing[]>(
    "/platform-admin/billing/pricing/",
  );

  return response.data;
}

export async function updatePlatformAdminModulePricing(
  moduleKey: string,
  payload: ModulePricingUpdatePayload,
): Promise<PlatformAdminModulePricing> {
  const response = await api.put<PlatformAdminModulePricing>(
    `/platform-admin/billing/pricing/${encodeURIComponent(moduleKey)}/`,
    payload,
  );

  return response.data;
}

export async function getPlatformAdminBillingOverview(): Promise<PlatformAdminBillingOverview> {
  const response = await api.get<PlatformAdminBillingOverview>(
    "/platform-admin/billing/overview/",
  );

  return response.data;
}

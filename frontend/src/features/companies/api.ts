import api from "../../shared/api/axios";
import type {
  CompanySetupRequest,
  OnboardingStatusResponse,
  CompleteOnboardingResponse,
} from "./types/onboarding";

export const createCompany = async (data: CompanySetupRequest) => {
  const response = await api.post("/companies/onboarding/setup/", data);
  return response.data;
};

export const getOnboardingStatus = async () => {
  const response = await api.get<OnboardingStatusResponse>(
    "/companies/onboarding/status/",
  );
  return response.data;
};

export const completeOnboarding = async () => {
  const response = await api.post<CompleteOnboardingResponse>(
    "/companies/onboarding/complete/",
  );

  return response.data;
};

export const getCompanyProfile = async () => {
  const response = await api.get("/companies/profile/");
  return response.data;
};

export const updateCompanyProfile = async (
  data: Record<string, string>,
) => {
  const response = await api.patch("/companies/profile/", data);
  return response.data;
};
